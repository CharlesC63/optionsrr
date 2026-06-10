"""Tests for the plainly-named Price Channels indicator (layupSAT toolkit).

PR-IND-GAPS-040 item 2 — closes import-audit Gap 4. No TOS original exists;
the spec is the layupSAT deck's stated rules (21d/252d rolling channels +
channel-%), so these tests pin the canonical spec: shape/contract, exact
hand-computed goldens, structural invariants, warm-up/NaN behaviour, and the
same truncation-invariance probe the tos/tsp layers use (BLOCKING).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.price_channels import PriceChannels, PriceChannelsParams

DEFAULT_WINDOWS = (21, 252)
DEFAULT_KEYS = [f"{part}_{n}" for n in DEFAULT_WINDOWS for part in ("upper", "lower", "mid", "pct")]


# --- synthetic data ------------------------------------------------------------


def _ohlcv(
    close: np.ndarray,
    high: np.ndarray | None = None,
    low: np.ndarray | None = None,
    index: pd.Index | None = None,
) -> pd.DataFrame:
    close = np.asarray(close, dtype=float)
    high = close + 1.0 if high is None else np.asarray(high, dtype=float)
    low = close - 1.0 if low is None else np.asarray(low, dtype=float)
    df = pd.DataFrame(
        {
            "open": close,
            "high": np.maximum(high, close),
            "low": np.minimum(low, close),
            "close": close,
            "volume": np.full(len(close), 1000.0),
        }
    )
    if index is not None:
        df.index = index
    return df


def _mixed_regime(n: int = 600, seed: int = 7) -> pd.DataFrame:
    """Trend, drawdown, chop — long enough to clear the 252-bar warm-up."""
    rng = np.random.default_rng(seed)
    seg = n // 3
    base = np.concatenate(
        [
            np.linspace(100.0, 150.0, seg),
            np.linspace(150.0, 110.0, seg),
            110.0 + np.cumsum(rng.normal(0.0, 0.8, n - 2 * seg)) * 0.3,
        ]
    )
    close = base + rng.normal(0.0, 0.5, n)
    high = close + rng.uniform(0.2, 1.5, n)
    low = close - rng.uniform(0.2, 1.5, n)
    idx = pd.date_range("2022-01-03", periods=n, freq="B")
    return _ohlcv(close, high, low, index=idx)


# --- shape / contract ----------------------------------------------------------


def test_result_shape_name_and_index_alignment():
    df = _mixed_regime()
    res = PriceChannels().compute(df)
    assert isinstance(res, IndicatorResult)
    assert res.name == "Price Channels"
    assert isinstance(res.values, pd.Series)
    assert len(res.values) == len(df)
    for k, s in res.metadata.items():
        assert isinstance(s, pd.Series), k
        assert len(s) == len(df), k
        assert s.index.equals(df.index), k


def test_metadata_key_roster_default():
    res = PriceChannels().compute(_mixed_regime())
    assert list(res.metadata) == DEFAULT_KEYS  # exact roster AND stable order
    # default sub-part count stated in the catalog/PR: 8 metadata + values = 9
    assert len(res.metadata) == 8


def test_values_is_pct_of_first_window():
    res = PriceChannels().compute(_mixed_regime())
    assert res.values is res.metadata["pct_21"]
    # honoured for a reordered window tuple too
    res2 = PriceChannels(PriceChannelsParams(windows=(252, 21))).compute(_mixed_regime())
    assert res2.values is res2.metadata["pct_252"]


def test_all_subparts_are_float64():
    res = PriceChannels().compute(_mixed_regime())
    for k, s in res.metadata.items():
        assert s.dtype == np.float64, k
    assert res.values.dtype == np.float64


def test_params_recorded():
    res = PriceChannels().compute(_mixed_regime())
    assert res.params == {"windows": (21, 252)}
    res2 = PriceChannels(PriceChannelsParams(windows=(5,))).compute(_mixed_regime(60))
    assert res2.params == {"windows": (5,)}


# --- hand-computed golden (window = 3) ------------------------------------------


def test_hand_computed_golden_window3():
    """Every sub-part hand-checked on a 5-bar frame with window 3.

    highs  = [11, 13, 12, 16, 10]; lows = [9, 11, 10, 14, 8]; close = [10, 12, 11, 15, 9]
    upper3 = [-, -, 13, 16, 16]; lower3 = [-, -, 9, 10, 8]; mid3 = [-, -, 11, 13, 12]
    pct3   = [-, -, 100*(11-9)/4 = 50, 100*(15-10)/6 = 83.33.., 100*(9-8)/8 = 12.5]
    """
    df = _ohlcv(
        close=np.array([10.0, 12.0, 11.0, 15.0, 9.0]),
        high=np.array([11.0, 13.0, 12.0, 16.0, 10.0]),
        low=np.array([9.0, 11.0, 10.0, 14.0, 8.0]),
    )
    res = PriceChannels(PriceChannelsParams(windows=(3,))).compute(df)
    np.testing.assert_allclose(
        res.metadata["upper_3"].to_numpy(), [np.nan, np.nan, 13.0, 16.0, 16.0]
    )
    np.testing.assert_allclose(res.metadata["lower_3"].to_numpy(), [np.nan, np.nan, 9.0, 10.0, 8.0])
    np.testing.assert_allclose(res.metadata["mid_3"].to_numpy(), [np.nan, np.nan, 11.0, 13.0, 12.0])
    np.testing.assert_allclose(
        res.metadata["pct_3"].to_numpy(),
        [np.nan, np.nan, 50.0, 100.0 * 5.0 / 6.0, 12.5],
        rtol=0,
        atol=1e-12,
    )


def test_upper_lower_match_pandas_rolling_extremes():
    df = _mixed_regime()
    res = PriceChannels().compute(df)
    for n in DEFAULT_WINDOWS:
        np.testing.assert_array_equal(
            res.metadata[f"upper_{n}"].to_numpy(),
            df["high"].astype(float).rolling(n, min_periods=n).max().to_numpy(),
        )
        np.testing.assert_array_equal(
            res.metadata[f"lower_{n}"].to_numpy(),
            df["low"].astype(float).rolling(n, min_periods=n).min().to_numpy(),
        )


# --- structural invariants -------------------------------------------------------


def test_mid_is_average_of_bounds():
    res = PriceChannels().compute(_mixed_regime())
    for n in DEFAULT_WINDOWS:
        expected = (res.metadata[f"upper_{n}"] + res.metadata[f"lower_{n}"]) / 2.0
        np.testing.assert_array_equal(res.metadata[f"mid_{n}"].to_numpy(), expected.to_numpy())


def test_pct_within_0_100():
    res = PriceChannels().compute(_mixed_regime())
    for n in DEFAULT_WINDOWS:
        pct = res.metadata[f"pct_{n}"].dropna()
        assert (pct >= 0.0).all() and (pct <= 100.0).all(), n


def test_channel_order_upper_ge_mid_ge_lower():
    res = PriceChannels().compute(_mixed_regime())
    for n in DEFAULT_WINDOWS:
        upper = res.metadata[f"upper_{n}"]
        mid = res.metadata[f"mid_{n}"]
        lower = res.metadata[f"lower_{n}"]
        ok = upper.notna()
        assert (upper[ok] >= mid[ok]).all() and (mid[ok] >= lower[ok]).all(), n


def test_close_always_inside_its_own_channel():
    """The current bar belongs to its trailing window, so close ∈ [lower, upper]."""
    df = _mixed_regime()
    res = PriceChannels().compute(df)
    close = df["close"].astype(float)
    for n in DEFAULT_WINDOWS:
        upper = res.metadata[f"upper_{n}"]
        lower = res.metadata[f"lower_{n}"]
        ok = upper.notna()
        assert (close[ok] <= upper[ok]).all() and (close[ok] >= lower[ok]).all(), n


def test_window_independence():
    """pct_21 from windows=(21, 252) equals pct_21 from windows=(21,)."""
    df = _mixed_regime()
    both = PriceChannels().compute(df)
    only = PriceChannels(PriceChannelsParams(windows=(21,))).compute(df)
    for part in ("upper", "lower", "mid", "pct"):
        np.testing.assert_array_equal(
            both.metadata[f"{part}_21"].to_numpy(),
            only.metadata[f"{part}_21"].to_numpy(),
            err_msg=part,
        )


# --- warm-up / degenerate cases ---------------------------------------------------


def test_warmup_nan_until_window_bars():
    df = _mixed_regime()
    res = PriceChannels().compute(df)
    for n in DEFAULT_WINDOWS:
        for part in ("upper", "lower", "mid", "pct"):
            s = res.metadata[f"{part}_{n}"]
            assert s.iloc[: n - 1].isna().all(), f"{part}_{n} defined during warm-up"
            assert s.iloc[n - 1 :].notna().all(), f"{part}_{n} NaN after warm-up"


def test_short_frame_is_all_nan_not_an_error():
    df = _mixed_regime(60)  # < 252 bars
    res = PriceChannels().compute(df)
    assert res.metadata["upper_252"].isna().all()
    assert res.metadata["pct_252"].isna().all()
    # the 21-bar channel is still defined
    assert res.metadata["pct_21"].iloc[20:].notna().all()


def test_flat_channel_pct_is_50():
    n = 30
    df = _ohlcv(np.full(n, 100.0), high=np.full(n, 100.0), low=np.full(n, 100.0))
    res = PriceChannels(PriceChannelsParams(windows=(5,))).compute(df)
    pct = res.metadata["pct_5"]
    assert pct.iloc[:4].isna().all()
    assert (pct.iloc[4:] == 50.0).all()
    # bounds collapse onto the price
    assert (res.metadata["upper_5"].iloc[4:] == 100.0).all()
    assert (res.metadata["mid_5"].iloc[4:] == 100.0).all()


def test_monotonic_rising_close_at_high_pins_pct_100():
    n = 40
    close = np.linspace(100.0, 140.0, n)
    df = _ohlcv(close, high=close, low=close - 1.0)
    res = PriceChannels(PriceChannelsParams(windows=(10,))).compute(df)
    assert (res.metadata["pct_10"].iloc[9:] == 100.0).all()


def test_flat_channel_with_nan_close_stays_nan():
    """The flat-channel 50.0 convention never invents a value for a NaN close."""
    n = 12
    close = np.full(n, 100.0)
    close[8] = np.nan
    df = _ohlcv(close, high=np.full(n, 100.0), low=np.full(n, 100.0))
    df.loc[df.index[8], "high"] = 100.0
    df.loc[df.index[8], "low"] = 100.0
    res = PriceChannels(PriceChannelsParams(windows=(5,))).compute(df)
    assert np.isnan(res.metadata["pct_5"].iloc[8])
    # bars with a valid close over a flat window still publish 50.0
    assert res.metadata["pct_5"].iloc[7] == 50.0


def test_monotonic_falling_close_at_low_pins_pct_0():
    n = 40
    close = np.linspace(140.0, 100.0, n)
    df = _ohlcv(close, high=close + 1.0, low=close)
    res = PriceChannels(PriceChannelsParams(windows=(10,))).compute(df)
    assert (res.metadata["pct_10"].iloc[9:] == 0.0).all()


# --- input validation --------------------------------------------------------------


def test_missing_columns_raise():
    df = _mixed_regime(30).drop(columns=["volume"])
    with pytest.raises(ValueError, match="missing required OHLCV"):
        PriceChannels().compute(df)


def test_unsorted_index_raises():
    df = _mixed_regime(30).iloc[::-1]
    with pytest.raises(ValueError, match="monotonically increasing"):
        PriceChannels().compute(df)


def test_empty_windows_raise():
    with pytest.raises(ValueError, match="at least one window"):
        PriceChannels(PriceChannelsParams(windows=())).compute(_mixed_regime(30))


def test_non_positive_or_non_int_windows_raise():
    for bad in ((0,), (-3,), (21, 0), (21.0,)):
        with pytest.raises(ValueError, match="positive ints"):
            PriceChannels(PriceChannelsParams(windows=bad)).compute(_mixed_regime(30))


def test_duplicate_windows_raise():
    with pytest.raises(ValueError, match="unique"):
        PriceChannels(PriceChannelsParams(windows=(21, 21))).compute(_mixed_regime(30))


def test_integer_index_supported():
    df = _mixed_regime(80).reset_index(drop=True)
    res = PriceChannels(PriceChannelsParams(windows=(21,))).compute(df)
    assert res.metadata["pct_21"].iloc[20:].notna().all()


# --- causality / truncation invariance (BLOCKING) ----------------------------------


def test_every_subpart_is_truncation_invariant():
    """Same probe as the tos/tsp suites: value at t must not change when
    future bars are appended. Trailing-window channels are causal by
    construction; this pins it forever."""
    df = _mixed_regime(600)
    full_res = PriceChannels().compute(df)
    full = {"values": full_res.values, **full_res.metadata}
    cuts = (300, 420, 540, 599)
    tol = 1e-6
    offenders: list[str] = []
    for name, series in full.items():
        max_abs = 0.0
        for t in cuts:
            ts = df.index[t]
            trunc_res = PriceChannels().compute(df.iloc[: t + 1])
            trunc = {"values": trunc_res.values, **trunc_res.metadata}
            fv = series.loc[ts]
            tv = trunc[name].loc[ts]
            if pd.isna(fv) and pd.isna(tv):
                continue
            if pd.isna(fv) != pd.isna(tv):
                max_abs = np.inf
                continue
            max_abs = max(max_abs, abs(float(fv) - float(tv)))
        if max_abs > tol:
            offenders.append(f"{name} (maxΔ={max_abs:.3e})")
    assert not offenders, f"PriceChannels has LOOK-AHEAD sub-part(s): {offenders}"


def test_truncation_comparison_is_not_vacuous():
    """All four cut points sit past the 252-bar warm-up — real comparisons."""
    df = _mixed_regime(600)
    res = PriceChannels().compute(df)
    for t in (300, 420, 540, 599):
        assert res.metadata["pct_252"].iloc[t] == res.metadata["pct_252"].iloc[t]
