"""Golden-vector tests for the clean-room ``MovAvgExponential`` indicator.

Ground truth: the TOS built-in MovAvgExponential study — ``ExpAverage(close,
length)`` via the layer's audited ``_primitives.ema`` (recursive
``adjust=False`` seeded at bar 0), plus the TOS chart slope coloring
(``avg > avg[1]`` rising / ``avg < avg[1]`` falling, bar 0 both False) and the
Monster-MOMO deck position flags (``above`` = close > ema, ``above_rising`` =
above & rising — THE deck entry filter). Default ``length=8`` is the
operator-confirmed Monster-MOMO deck constant (``docs/sleeves/catalog.md:47``),
not the TOS study's generic default.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos.momentum_continuation import MomentumContinuation
from optionsr.indicators.tos.mov_avg_exponential import (
    MovAvgExponential,
    MovAvgExponentialParams,
)


def _ohlcv(
    close: np.ndarray,
    volume: np.ndarray | None = None,
    spread: float = 0.5,
) -> pd.DataFrame:
    """Minimal valid OHLCV frame around a close path."""
    close = np.asarray(close, dtype="float64")
    if volume is None:
        volume = np.full(close.shape, 1000.0)
    return pd.DataFrame(
        {
            "open": close,
            "high": close + spread,
            "low": close - spread,
            "close": close,
            "volume": np.asarray(volume, dtype="float64"),
        }
    )


# ---------------------------------------------------------------------------
# Shape / dtype / contract
# ---------------------------------------------------------------------------


def test_subparts_present_shape_and_dtype() -> None:
    n = 60
    close = 100.0 + np.arange(n, dtype="float64")
    df = _ohlcv(close)

    res = MovAvgExponential().compute(df)

    assert res.name == "MovAvgExponential"
    assert isinstance(res.values, pd.Series)
    assert res.values.name == "ema"

    expected_subparts = {"ema", "rising", "falling", "above", "above_rising"}
    assert set(res.metadata.keys()) == expected_subparts

    for key, series in res.metadata.items():
        assert isinstance(series, pd.Series), key
        assert len(series) == n, key
        assert series.index.equals(df.index), key

    assert res.metadata["ema"].dtype == np.float64
    for key in ("rising", "falling", "above", "above_rising"):
        assert res.metadata[key].dtype == np.int64, key
        assert set(np.unique(res.metadata[key].to_numpy())) <= {0, 1}, key

    # primary values IS the ema series exposed in metadata.
    pd.testing.assert_series_equal(res.values, res.metadata["ema"])

    assert res.params == {"length": 8, "price": "close"}


def test_default_length_is_the_deck_constant() -> None:
    # 8 = the Monster-MOMO DECK constant (operator-confirmed catalog thesis,
    # docs/sleeves/catalog.md:47), NOT the TOS study's generic default.
    assert MovAvgExponentialParams().length == 8


def test_missing_columns_raises() -> None:
    bad = pd.DataFrame({"close": [1.0, 2.0, 3.0]})
    with pytest.raises(ValueError, match="missing required OHLCV"):
        MovAvgExponential().compute(bad)


def test_unsorted_index_raises() -> None:
    df = _ohlcv(np.array([1.0, 2.0, 3.0]))
    df.index = [2, 1, 0]
    with pytest.raises(ValueError, match="monotonically increasing"):
        MovAvgExponential().compute(df)


def test_invalid_length_raises() -> None:
    df = _ohlcv(np.array([1.0, 2.0, 3.0]))
    with pytest.raises(ValueError, match="length must be >= 1"):
        MovAvgExponential(MovAvgExponentialParams(length=0)).compute(df)


# ---------------------------------------------------------------------------
# Hand-computed EMA pins (seed + recursion, 1e-9)
# ---------------------------------------------------------------------------


def test_ema_hand_pin_length3() -> None:
    # alpha = 2/(3+1) = 0.5 on close [2, 4, 6, 5]:
    #   e0 = 2                        (seed = first close, defined from bar 0)
    #   e1 = 0.5*4 + 0.5*2   = 3
    #   e2 = 0.5*6 + 0.5*3   = 4.5
    #   e3 = 0.5*5 + 0.5*4.5 = 4.75
    df = _ohlcv(np.array([2.0, 4.0, 6.0, 5.0]))
    res = MovAvgExponential(MovAvgExponentialParams(length=3)).compute(df)
    np.testing.assert_allclose(res.values.to_numpy(), [2.0, 3.0, 4.5, 4.75], rtol=0.0, atol=1e-9)
    # Defined from bar 0 (TOS ExpAverage back-fills the seed) — no NaN warmup.
    assert not res.values.isna().any()


def test_ema_hand_pin_deck_length8() -> None:
    # Deck constant length=8 -> alpha = 2/9 on close [10, 11, 12]:
    #   e0 = 10
    #   e1 = (2/9)*11 + (7/9)*10 = 92/9
    #   e2 = (2/9)*12 + (7/9)*(92/9) = 860/81
    df = _ohlcv(np.array([10.0, 11.0, 12.0]))
    res = MovAvgExponential().compute(df)
    np.testing.assert_allclose(
        res.values.to_numpy(), [10.0, 92.0 / 9.0, 860.0 / 81.0], rtol=0.0, atol=1e-9
    )


# ---------------------------------------------------------------------------
# rising / falling / above / above_rising truth table
# ---------------------------------------------------------------------------


def test_bar0_slope_flags_false() -> None:
    # Bar 0 has no avg[1]; TOS colors by avg > avg[1] which is False against
    # the missing prior bar — the layer convention pins both flags to 0.
    df = _ohlcv(np.array([50.0, 51.0, 52.0]))
    res = MovAvgExponential().compute(df)
    assert res.metadata["rising"].iloc[0] == 0
    assert res.metadata["falling"].iloc[0] == 0
    # above on bar 0: close == ema (seed) -> strictly-greater is False.
    assert res.metadata["above"].iloc[0] == 0
    assert res.metadata["above_rising"].iloc[0] == 0


def test_truth_table_realizable_cases() -> None:
    # length=3 (alpha=0.5) on close [10, 12, 12, 8, 8, 8]:
    #   e = [10, 11, 11.5, 9.75, 8.875, 8.4375]
    #   t=1: e 10->11    rising,  close 12 > 11     above  -> above_rising 1
    #   t=2: e 11->11.5  rising,  close 12 > 11.5   above  -> above_rising 1
    #   t=3: e 11.5->9.75 falling, close 8 < 9.75   not above -> 0
    #   t=4: e falling,  close 8 < 8.875  not above -> 0
    df = _ohlcv(np.array([10.0, 12.0, 12.0, 8.0, 8.0, 8.0]))
    res = MovAvgExponential(MovAvgExponentialParams(length=3)).compute(df)
    np.testing.assert_allclose(
        res.values.to_numpy(), [10.0, 11.0, 11.5, 9.75, 8.875, 8.4375], atol=1e-9
    )
    assert res.metadata["rising"].tolist() == [0, 1, 1, 0, 0, 0]
    assert res.metadata["falling"].tolist() == [0, 0, 0, 1, 1, 1]
    assert res.metadata["above"].tolist() == [0, 1, 1, 0, 0, 0]
    assert res.metadata["above_rising"].tolist() == [0, 1, 1, 0, 0, 0]


def test_flat_close_neither_rising_nor_falling() -> None:
    # Constant close: ema == close everywhere -> no slope, not strictly above.
    df = _ohlcv(np.full(20, 77.0))
    res = MovAvgExponential().compute(df)
    assert (res.metadata["rising"] == 0).all()
    assert (res.metadata["falling"] == 0).all()
    assert (res.metadata["above"] == 0).all()
    assert (res.metadata["above_rising"] == 0).all()


def test_same_bar_equivalence_rising_iff_above() -> None:
    """Documented property (module docstring): at price=close, rising <=> above.

    ema[t]-ema[t-1] = alpha*(close[t]-ema[t-1]) and close[t]-ema[t] =
    (1-alpha)*(close[t]-ema[t-1]) share sign, so a bar cannot close above a
    falling same-bar EMA of close — the falling&above truth-table row is
    UNREALIZABLE, and above_rising == above == rising. Pinned here so any
    future price-input/displace variant that breaks the equivalence forces a
    conscious doc update.
    """
    rng = np.random.default_rng(42)
    close = 100.0 + np.cumsum(rng.normal(0.0, 1.5, size=500))
    res = MovAvgExponential().compute(_ohlcv(close))
    rising = res.metadata["rising"]
    above = res.metadata["above"]
    above_rising = res.metadata["above_rising"]
    pd.testing.assert_series_equal(rising, above, check_names=False)
    pd.testing.assert_series_equal(above_rising, above, check_names=False)
    # falling & above never co-occur; non-vacuity: both states occur.
    assert not bool((res.metadata["falling"].astype(bool) & above.astype(bool)).any())
    assert above.sum() > 0 and res.metadata["falling"].sum() > 0


# ---------------------------------------------------------------------------
# causality — value at bar t depends only on bars 0..t
# ---------------------------------------------------------------------------


def test_causal_no_lookahead() -> None:
    rng = np.random.default_rng(11)
    n = 120
    close = 100.0 + np.cumsum(rng.normal(0.0, 1.0, size=n))
    df_full = _ohlcv(close)
    res_full = MovAvgExponential().compute(df_full)

    cut = 90
    res_trunc = MovAvgExponential().compute(_ohlcv(close[:cut]))

    for key in ("ema", "rising", "falling", "above", "above_rising"):
        a = res_full.metadata[key].iloc[:cut].to_numpy(dtype="float64")
        b = res_trunc.metadata[key].to_numpy(dtype="float64")
        np.testing.assert_allclose(a, b, rtol=1e-12, atol=1e-12, err_msg=key)


# ---------------------------------------------------------------------------
# Deck-filter composition: MomentumContinuation buy AND above_rising
# ---------------------------------------------------------------------------


def test_deck_filter_composition_with_momentum_continuation_buy() -> None:
    """The Monster-MOMO H1 mechanical entry is expressible from the two
    clean-rooms: a bar where the tos MomentumContinuation ``buy`` fires AND
    MovAvgExponential ``above_rising`` is 1 (operator-confirmed 2026-07-31).

    Frame construction: 50 flat bars (close 100, volume 1000) build the BB(20)
    and SMA(volume,50) warmups without firing (flat bars pierce the zero-width
    band but ``volume > volume_avg`` is strictly False at 1000 vs 1000, and the
    volume average is NaN before bar 49) — then a +2/bar breakout ramp on 5x
    volume from bar 50. At bar 50: the upper band (~101) is pierced by
    high=102.5 (age 1 <= signalWindow 5), volume 5000 > SMA50 (~1080), and the
    MACD histogram turns positive -> MC buy. Simultaneously EMA8 turns rising
    with close above it -> above_rising = 1.
    """
    close = np.concatenate([np.full(50, 100.0), 100.0 + 2.0 * np.arange(1, 7)])
    volume = np.concatenate([np.full(50, 1000.0), np.full(6, 5000.0)])
    df = _ohlcv(close, volume=volume)

    mc = MomentumContinuation().compute(df)
    mar = MovAvgExponential().compute(df)

    buy = mc.metadata["buy"].astype(bool)
    above_rising = mar.metadata["above_rising"].astype(bool)

    # The composed deck entry — continuation buy AND close above rising EMA8.
    entry = buy & above_rising

    # No entry anywhere in the flat warmup region.
    assert not entry.iloc[:50].any()
    # The breakout bar composes: both legs fire on bar 50.
    assert bool(buy.iloc[50])
    assert bool(above_rising.iloc[50])
    assert bool(entry.iloc[50])
    # MC's collapsed primary is +1 there (buy without a simultaneous sell).
    assert mc.values.iloc[50] == 1
