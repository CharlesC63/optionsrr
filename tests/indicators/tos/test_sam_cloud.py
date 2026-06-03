"""Golden-vector tests for the clean-room ``SamCloud`` indicator.

Ground truth: ThinkScript "Sam Cloud" (ORIGINALS_thinkscript.md lines 473-483):
fast EMA(20) of close vs slow SMA(50) of close, shaded green when fast > slow,
red when fast < slow. Tests exercise every exposed sub-part: ``fast_ma``,
``slow_ma``, ``cloud_bull``, ``cloud_diff``, ``signal`` (primary ``values``).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos.sam_cloud import SamCloud, SamCloudParams


def _ohlcv(close: np.ndarray) -> pd.DataFrame:
    """Build a minimal valid OHLCV frame around a close path."""
    close = np.asarray(close, dtype="float64")
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": np.full(close.shape, 1000.0),
        }
    )


def _ema_ref(values: np.ndarray, length: int) -> np.ndarray:
    """Reference recursive EMA, adjust=False, seeded at the first value."""
    alpha = 2.0 / (length + 1.0)
    out = np.empty_like(values, dtype="float64")
    out[0] = values[0]
    for i in range(1, len(values)):
        out[i] = alpha * values[i] + (1.0 - alpha) * out[i - 1]
    return out


# ---------------------------------------------------------------------------
# Shape / dtype / contract
# ---------------------------------------------------------------------------


def test_subparts_present_shape_and_dtype() -> None:
    n = 120
    close = 100.0 + np.arange(n, dtype="float64")
    df = _ohlcv(close)

    res = SamCloud().compute(df)

    assert res.name == "Sam Cloud"
    # primary values is the signal series
    assert isinstance(res.values, pd.Series)
    assert res.values.name == "signal"

    expected_subparts = {"fast_ma", "slow_ma", "cloud_bull", "cloud_diff", "signal"}
    assert set(res.metadata.keys()) == expected_subparts

    for key, series in res.metadata.items():
        assert isinstance(series, pd.Series), key
        assert len(series) == n, key
        assert series.dtype == np.float64, key
        assert series.index.equals(df.index), key

    # signal exposed in metadata is the same object/values as primary values
    pd.testing.assert_series_equal(res.values, res.metadata["signal"])

    assert res.params == {
        "fast_length": 20,
        "slow_length": 50,
        "fast_type": "EXPONENTIAL",
        "slow_type": "SIMPLE",
    }


# ---------------------------------------------------------------------------
# fast_ma — recursive EMA(20), defined from bar 0, golden-vector check
# ---------------------------------------------------------------------------


def test_fast_ma_matches_reference_ema() -> None:
    rng = np.random.default_rng(7)
    n = 80
    close = 100.0 + np.cumsum(rng.normal(0.0, 1.0, size=n))
    df = _ohlcv(close)

    res = SamCloud().compute(df)
    fast = res.metadata["fast_ma"].to_numpy()

    ref = _ema_ref(close, 20)
    np.testing.assert_allclose(fast, ref, rtol=1e-12, atol=1e-12)

    # EMA is defined from the very first bar (TOS back-fills its seed).
    assert not np.isnan(fast).any()
    # First bar equals the first close exactly (seed).
    assert fast[0] == pytest.approx(close[0])


def test_fast_ma_hand_value_small_series() -> None:
    # Hand-computed EMA(span=3 -> alpha=0.5) on [2, 4, 6]:
    #   e0 = 2
    #   e1 = 0.5*4 + 0.5*2 = 3
    #   e2 = 0.5*6 + 0.5*3 = 4.5
    close = np.array([2.0, 4.0, 6.0])
    df = _ohlcv(close)
    res = SamCloud(SamCloudParams(fast_length=3, slow_length=2)).compute(df)
    fast = res.metadata["fast_ma"].to_numpy()
    np.testing.assert_allclose(fast, [2.0, 3.0, 4.5], rtol=0, atol=1e-12)


# ---------------------------------------------------------------------------
# slow_ma — trailing SMA(50): NaN warmup then equals rolling mean
# ---------------------------------------------------------------------------


def test_slow_ma_warmup_and_value() -> None:
    n = 120
    close = 100.0 + np.arange(n, dtype="float64")
    df = _ohlcv(close)

    res = SamCloud().compute(df)
    slow = res.metadata["slow_ma"]

    # NaN for the first 49 bars, defined from bar index 49 onward.
    assert slow.iloc[:49].isna().all()
    assert slow.iloc[49:].notna().all()

    # Bar 49 is the mean of close[0..49] (50 values). For close = 100..149,
    # that is the mean of an arithmetic run 100..149 = (100 + 149)/2 = 124.5.
    assert slow.iloc[49] == pytest.approx(124.5)
    # Spot-check a later bar against an explicit rolling mean.
    assert slow.iloc[60] == pytest.approx(close[11:61].mean())


# ---------------------------------------------------------------------------
# cloud_diff — signed band width = fast_ma - slow_ma
# ---------------------------------------------------------------------------


def test_cloud_diff_is_fast_minus_slow() -> None:
    rng = np.random.default_rng(3)
    n = 90
    close = 100.0 + np.cumsum(rng.normal(0.0, 0.5, size=n))
    df = _ohlcv(close)

    res = SamCloud().compute(df)
    fast = res.metadata["fast_ma"]
    slow = res.metadata["slow_ma"]
    diff = res.metadata["cloud_diff"]

    pd.testing.assert_series_equal(diff, (fast - slow).rename("cloud_diff"), check_names=True)
    # diff is NaN exactly where slow_ma is NaN (fast is always defined).
    assert diff.isna().equals(slow.isna())


# ---------------------------------------------------------------------------
# cloud_bull — 1 where fast > slow, 0 where fast <= slow, NaN on warmup
# ---------------------------------------------------------------------------


def test_cloud_bull_uptrend_is_green() -> None:
    # Strictly rising close: recent-weighted fast EMA(20) sits above the
    # 50-bar trailing SMA once both exist -> bullish (green) cloud.
    n = 120
    close = 100.0 + np.arange(n, dtype="float64")
    df = _ohlcv(close)

    res = SamCloud().compute(df)
    bull = res.metadata["cloud_bull"]
    diff = res.metadata["cloud_diff"]

    # warmup: NaN exactly where the slow SMA is undefined.
    assert bull.iloc[:49].isna().all()
    assert bull.iloc[49:].notna().all()

    # Where defined and diff > 0 -> bull == 1; consistency with cloud_diff.
    defined = diff.notna()
    expected = (diff[defined] > 0).astype("float64")
    pd.testing.assert_series_equal(bull[defined], expected, check_names=False)
    # In a clean uptrend every defined bar is bullish.
    assert (bull.dropna() == 1.0).all()


def test_cloud_bull_downtrend_is_red() -> None:
    # Strictly falling close: fast EMA tracks lower recent values, sits below
    # the slow trailing SMA -> bearish (red) cloud, bull == 0 everywhere.
    n = 120
    close = 300.0 - np.arange(n, dtype="float64")
    df = _ohlcv(close)

    res = SamCloud().compute(df)
    bull = res.metadata["cloud_bull"]
    assert (bull.dropna() == 0.0).all()


# ---------------------------------------------------------------------------
# signal — sign of cloud_diff in {-1, 0, +1}, NaN on warmup
# ---------------------------------------------------------------------------


def test_signal_values_and_warmup() -> None:
    n = 120
    close = 100.0 + np.arange(n, dtype="float64")
    df = _ohlcv(close)

    res = SamCloud().compute(df)
    sig = res.values
    diff = res.metadata["cloud_diff"]

    # warmup NaN aligns with undefined slow SMA.
    assert sig.iloc[:49].isna().all()
    assert sig.iloc[49:].notna().all()

    # only {-1, 0, +1} where defined.
    assert set(np.unique(sig.dropna().to_numpy())) <= {-1.0, 0.0, 1.0}

    # signal == sign(cloud_diff) where defined.
    defined = diff.notna()
    np.testing.assert_allclose(sig[defined].to_numpy(), np.sign(diff[defined].to_numpy()))
    # Clean uptrend -> all +1 where defined.
    assert (sig.dropna() == 1.0).all()


def test_signal_flat_when_averages_equal() -> None:
    # Constant close: EMA == SMA == const, so cloud_diff == 0 and signal == 0
    # (flat cloud / exact tie) once the slow SMA is defined.
    n = 80
    close = np.full(n, 123.0)
    df = _ohlcv(close)

    res = SamCloud().compute(df)
    diff = res.metadata["cloud_diff"]
    sig = res.values
    bull = res.metadata["cloud_bull"]

    np.testing.assert_allclose(diff.dropna().to_numpy(), 0.0, atol=1e-9)
    assert (sig.dropna() == 0.0).all()
    # exact tie is not bullish.
    assert (bull.dropna() == 0.0).all()


# ---------------------------------------------------------------------------
# causality — value at bar t depends only on bars 0..t
# ---------------------------------------------------------------------------


def test_causal_no_lookahead() -> None:
    rng = np.random.default_rng(11)
    n = 100
    close = 100.0 + np.cumsum(rng.normal(0.0, 1.0, size=n))
    df_full = _ohlcv(close)
    res_full = SamCloud().compute(df_full)

    cut = 75
    df_trunc = _ohlcv(close[:cut])
    res_trunc = SamCloud().compute(df_trunc)

    for key in ("fast_ma", "slow_ma", "cloud_diff", "cloud_bull", "signal"):
        a = res_full.metadata[key].iloc[:cut].to_numpy()
        b = res_trunc.metadata[key].to_numpy()
        # NaNs must line up, finite values must match exactly.
        assert np.array_equal(np.isnan(a), np.isnan(b)), key
        mask = ~np.isnan(a)
        np.testing.assert_allclose(a[mask], b[mask], rtol=1e-12, atol=1e-12)


# ---------------------------------------------------------------------------
# contract guards
# ---------------------------------------------------------------------------


def test_missing_columns_raises() -> None:
    bad = pd.DataFrame({"close": [1.0, 2.0, 3.0]})
    with pytest.raises(ValueError, match="missing required OHLCV"):
        SamCloud().compute(bad)


def test_unsorted_index_raises() -> None:
    df = _ohlcv(np.array([1.0, 2.0, 3.0]))
    df.index = [2, 1, 0]
    with pytest.raises(ValueError, match="monotonically increasing"):
        SamCloud().compute(df)
