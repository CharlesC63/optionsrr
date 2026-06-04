"""Tests for the causal Turtle Trading Strategy (Long-Only) port.

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` "Verbatim
script 3 — Turtle Trading Strategy (Long-Only)" (lines ~925-1109) and the
Group-A chart golden (line ~135).

The chart golden references NVDA 15-minute data which is NOT in the local data
lake, so it is a DOCUMENTED reference only::

    [chan20Hi, chan10Lo, chan55Hi, chan20Lo, atrStop]
      = 217.550  214.510  232.280  214.510  217.725   (params yes,yes,yes,yes,2)

All executable tests below are CONSTRUCTIVE: hand-built OHLCV fixtures whose
channels / ATR / breakout / exit / pyramid bars are known exactly, plus a
truncation-invariance gate over every numeric sub-part.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos._primitives import atr as ref_atr
from optionsr.indicators.tsp.turtle import Turtle, TurtleParams


def _daily_index(n: int) -> pd.DatetimeIndex:
    return pd.date_range("2020-01-01", periods=n, freq="B")


def _df(o, h, lo, c, v=None) -> pd.DataFrame:
    o = np.asarray(o, dtype=float)
    h = np.asarray(h, dtype=float)
    lo = np.asarray(lo, dtype=float)
    c = np.asarray(c, dtype=float)
    n = len(c)
    if v is None:
        v = np.full(n, 1000.0)
    return pd.DataFrame(
        {"open": o, "high": h, "low": lo, "close": c, "volume": v},
        index=_daily_index(n),
    )


# --------------------------------------------------------------------------- #
# 1. Construction / contract                                                   #
# --------------------------------------------------------------------------- #


def test_no_arg_constructible_with_ground_truth_defaults() -> None:
    t = Turtle()
    assert t.params == TurtleParams()
    assert t.params.entry_len1 == 20
    assert t.params.entry_len2 == 55
    assert t.params.exit_len1 == 10
    assert t.params.exit_len2 == 20
    assert t.params.atr_len == 20
    assert t.params.atr_mult == 2.0
    assert t.params.pyramid_step == 0.5
    assert t.params.max_units == 4


def test_metadata_surface_complete() -> None:
    # 900-bar generic daily frame (the package-wide truncation suite shape).
    rng = np.random.default_rng(7)
    n = 900
    steps = rng.normal(0, 1, n).cumsum()
    base = 100.0 + steps
    o = base
    c = base + rng.normal(0, 0.2, n)
    h = np.maximum(o, c) + np.abs(rng.normal(0, 0.5, n))
    lo = np.minimum(o, c) - np.abs(rng.normal(0, 0.5, n))
    res = Turtle().compute(_df(o, h, lo, c))

    expected = {
        "chan20_hi",
        "chan55_hi",
        "chan10_lo",
        "chan20_lo",
        "atr_n",
        "stop_line",
        "units",
        "in_trade",
        "system1_entry_signal",
        "system2_entry_signal",
        "system1_exit_signal",
        "system2_exit_signal",
        "atr_stop_exit_signal",
        "pyramid_add_signal",
        "long_breakout_signal",
    }
    assert set(res.metadata) == expected
    for key, s in res.metadata.items():
        assert isinstance(s, pd.Series), key
        assert len(s) == n, key
        assert s.index.equals(res.values.index), key
        assert np.issubdtype(s.dtype, np.number), key

    # primary values mirror in_trade and are a {0,1} state series.
    assert res.values.name == "turtle_long_state"
    pd.testing.assert_series_equal(res.values, res.metadata["in_trade"], check_names=False)
    assert set(np.unique(res.values.to_numpy())) <= {0.0, 1.0}


# --------------------------------------------------------------------------- #
# 2. Channel + ATR sub-parts: exact hand-computable golden                     #
# --------------------------------------------------------------------------- #


def test_channels_and_atr_exact() -> None:
    """Channels = trailing rolling extremes; atr_n = Wilder ATR(atr_len)."""
    n = 80
    rng = np.random.default_rng(3)
    base = 100.0 + np.linspace(0, 20, n)
    h = base + 1.0 + np.abs(rng.normal(0, 0.3, n))
    lo = base - 1.0 - np.abs(rng.normal(0, 0.3, n))
    o = base
    c = base + rng.normal(0, 0.1, n)
    df = _df(o, h, lo, c)

    p = TurtleParams()
    res = Turtle(p).compute(df)

    exp_c20h = df["high"].rolling(20, min_periods=20).max()
    exp_c55h = df["high"].rolling(55, min_periods=55).max()
    exp_c10l = df["low"].rolling(10, min_periods=10).min()
    exp_c20l = df["low"].rolling(20, min_periods=20).min()
    exp_atr = ref_atr(df["high"], df["close"], df["low"], 20)

    pd.testing.assert_series_equal(res.metadata["chan20_hi"], exp_c20h, check_names=False)
    pd.testing.assert_series_equal(res.metadata["chan55_hi"], exp_c55h, check_names=False)
    pd.testing.assert_series_equal(res.metadata["chan10_lo"], exp_c10l, check_names=False)
    pd.testing.assert_series_equal(res.metadata["chan20_lo"], exp_c20l, check_names=False)
    pd.testing.assert_series_equal(res.metadata["atr_n"], exp_atr, check_names=False)


def test_channel_values_tiny_hand_computed() -> None:
    """Fully hand-checkable rolling extremes with short lengths."""
    h = [10, 11, 12, 9, 13, 8, 14]
    lo = [5, 6, 4, 7, 3, 8, 2]
    o = [7, 8, 8, 8, 8, 8, 8]
    c = [8, 9, 8, 8, 9, 8, 9]
    df = _df(o, h, lo, c)
    p = TurtleParams(entry_len1=3, entry_len2=3, exit_len1=2, exit_len2=3, atr_len=3)
    res = Turtle(p).compute(df)

    # highest(high, 3): NaN,NaN,12,12,13,13,14
    c20h = res.metadata["chan20_hi"].to_numpy()
    np.testing.assert_array_equal(c20h[2:], [12, 12, 13, 13, 14])
    assert np.isnan(c20h[0]) and np.isnan(c20h[1])
    # lowest(low, 2): NaN,5,4,4,3,3,2
    c10l = res.metadata["chan10_lo"].to_numpy()
    np.testing.assert_array_equal(c10l[1:], [5, 4, 4, 3, 3, 2])
    # lowest(low, 3): NaN,NaN,4,4,3,3,2
    c20l = res.metadata["chan20_lo"].to_numpy()
    np.testing.assert_array_equal(c20l[2:], [4, 4, 3, 3, 2])


# --------------------------------------------------------------------------- #
# 3. System-2 (55-high) breakout entry on the right bar (constructed)          #
# --------------------------------------------------------------------------- #


def _build_system2_entry_frame() -> tuple[pd.DataFrame, TurtleParams, int]:
    """Flat highs at 100 for a long base, then a single 55-high breakout.

    Using entry_len2=5 keeps the 55-day-high channel hand-computable. The prior
    bars all have high == 100, so chan55Hi[i-1] == 100; the breakout bar pushes
    high to 105 (> 100) -> System-2 entry at the broken level (100).
    """
    n = 30
    h = np.full(n, 100.0)
    lo = np.full(n, 95.0)
    o = np.full(n, 97.0)
    c = np.full(n, 98.0)
    breakout = 12
    h[breakout] = 105.0
    c[breakout] = 104.0
    lo[breakout] = 99.0  # stays above any stop / exit channel on entry bar
    df = _df(o, h, lo, c)
    # entry_len2 small so the 55-channel exists early; entry_len1 large so S1
    # never fires (no 20-style early breakout interferes).
    p = TurtleParams(
        entry_len1=50,
        entry_len2=5,
        exit_len1=3,
        exit_len2=4,
        atr_len=5,
        atr_mult=2.0,
        pyramid_step=0.5,
        max_units=4,
    )
    return df, p, breakout


def test_system2_entry_fires_on_breakout_bar() -> None:
    df, p, breakout = _build_system2_entry_frame()
    res = Turtle(p).compute(df)

    s2 = res.metadata["system2_entry_signal"].to_numpy()
    s1 = res.metadata["system1_entry_signal"].to_numpy()
    longb = res.metadata["long_breakout_signal"].to_numpy()

    # exactly one System-2 entry, on the breakout bar; no System-1 entries.
    assert s2[breakout] == 1.0
    assert s2.sum() == 1.0
    assert s1.sum() == 0.0
    assert longb[breakout] == 1.0

    # CAUSAL fill at the broken channel level (prior 55-high == 100), so the
    # stop is fill - atr_mult*ATR == 100 - 2*ATR[breakout].
    atr_b = res.metadata["atr_n"].to_numpy()[breakout]
    expected_stop = 100.0 - p.atr_mult * atr_b
    assert res.metadata["stop_line"].to_numpy()[breakout] == pytest.approx(expected_stop)
    assert res.metadata["in_trade"].to_numpy()[breakout] == 1.0
    assert res.metadata["units"].to_numpy()[breakout] == 1.0


# --------------------------------------------------------------------------- #
# 4. ATR-stop exit and channel exit on a constructed path                      #
# --------------------------------------------------------------------------- #


def test_atr_stop_exit_on_constructed_drop() -> None:
    """Enter System 2, then drop the low through the ATR stop -> ATR exit."""
    df, p, breakout = _build_system2_entry_frame()
    h = df["high"].to_numpy().copy()
    lo = df["low"].to_numpy().copy()
    c = df["close"].to_numpy().copy()
    o = df["open"].to_numpy().copy()

    res0 = Turtle(p).compute(df)
    stop = res0.metadata["stop_line"].to_numpy()[breakout]

    # On the bar after entry, crash the low well below the stop; keep the high
    # below nextAdd so the pyramid branch does not pre-empt the stop.
    drop = breakout + 1
    lo[drop] = stop - 5.0
    h[drop] = 100.5  # below nextAdd (= 100 + 0.5*ATR) for these magnitudes
    c[drop] = 99.0  # below entry (100) -> loser
    df2 = _df(o, h, lo, c)
    res = Turtle(p).compute(df2)

    assert res.metadata["atr_stop_exit_signal"].to_numpy()[drop] == 1.0
    assert res.metadata["in_trade"].to_numpy()[drop] == 0.0
    assert res.metadata["units"].to_numpy()[drop] == 0.0
    # stop_line is NaN on the exit bar (trade closed).
    assert np.isnan(res.metadata["stop_line"].to_numpy()[drop])


def test_system2_channel_exit_on_prior_20low() -> None:
    """Enter System 2, then break the prior exit_len2-low without hitting stop."""
    df, p, breakout = _build_system2_entry_frame()
    h = df["high"].to_numpy().copy()
    lo = df["low"].to_numpy().copy()
    c = df["close"].to_numpy().copy()
    o = df["open"].to_numpy().copy()

    res0 = Turtle(p).compute(df)
    stop = res0.metadata["stop_line"].to_numpy()[breakout]
    c20l_prev = res0.metadata["chan20_lo"].to_numpy()  # exit_len2 channel

    drop = breakout + 1
    prior_chan = c20l_prev[drop - 1]  # the exit channel referenced on `drop`
    # set low to touch the channel exit but stay ABOVE the ATR stop:
    target = prior_chan - 0.01
    assert target > stop  # channel exit, not ATR stop
    lo[drop] = target
    h[drop] = 100.5  # below nextAdd
    c[drop] = 99.0
    df2 = _df(o, h, lo, c)
    res = Turtle(p).compute(df2)

    assert res.metadata["system2_exit_signal"].to_numpy()[drop] == 1.0
    assert res.metadata["atr_stop_exit_signal"].to_numpy()[drop] == 0.0
    assert res.metadata["in_trade"].to_numpy()[drop] == 0.0


# --------------------------------------------------------------------------- #
# 5. Pyramid add re-anchors the stop and the next-add trigger                  #
# --------------------------------------------------------------------------- #


def test_pyramid_add_reanchors_stop() -> None:
    """After entry, push the high through nextAdd -> a unit is added causally."""
    df, p, breakout = _build_system2_entry_frame()
    h = df["high"].to_numpy().copy()
    lo = df["low"].to_numpy().copy()
    c = df["close"].to_numpy().copy()
    o = df["open"].to_numpy().copy()

    res0 = Turtle(p).compute(df)
    atr_b = res0.metadata["atr_n"].to_numpy()[breakout]
    entry_fill = 100.0  # prevChan55Hi
    next_add = entry_fill + p.pyramid_step * atr_b

    add_bar = breakout + 1
    # high reaches next_add; low stays above the stop and above the exit channel.
    h[add_bar] = next_add + 0.5
    lo[add_bar] = 99.5
    c[add_bar] = 101.0
    df2 = _df(o, h, lo, c)
    res = Turtle(p).compute(df2)

    assert res.metadata["pyramid_add_signal"].to_numpy()[add_bar] == 1.0
    assert res.metadata["units"].to_numpy()[add_bar] == 2.0
    # re-anchored stop = fill(=next_add) - atr_mult * ATR[add_bar]
    atr_add = res.metadata["atr_n"].to_numpy()[add_bar]
    expected_stop = next_add - p.atr_mult * atr_add
    assert res.metadata["stop_line"].to_numpy()[add_bar] == pytest.approx(expected_stop)


def test_system1_skipped_once_after_winner() -> None:
    """A winning trade disarms the next System-1 (20-high) breakout exactly once.

    Path: System-1 entry, hold a few bars, WINNING channel exit (close > entry),
    then a fresh 20-high breakout that MUST be skipped, then another that MUST
    fire (the flag is re-armed after the single skip). ``atr_mult`` is large so
    the ATR stop never pre-empts the designed channel exit, and ``pyramid_step``
    is large so no add intervenes.
    """
    p = TurtleParams(
        entry_len1=5,
        entry_len2=50,  # S2 never fires (no 50-high breakout)
        exit_len1=3,
        exit_len2=4,
        atr_len=5,
        atr_mult=20.0,  # ATR stop pushed far below -> exits are channel exits
        pyramid_step=100.0,  # no pyramids interfere
        max_units=4,
    )
    n = 44
    h = np.full(n, 100.0)
    lo = np.full(n, 99.0)
    o = np.full(n, 99.5)
    c = np.full(n, 99.5)

    # --- trade 1: System-1 entry at b1 (fill = prevChan(entry_len1)Hi = 100) ---
    b1 = 10
    h[b1], c[b1], lo[b1] = 110.0, 109.0, 100.0
    # hold elevated so the prior exit_len1-low channel sits high (108)
    for i in range(11, 14):
        h[i], lo[i], c[i] = 112.0, 108.0, 111.0
    # winning channel exit at bar 14: low 108 <= prior chan3-low (108, weak <=),
    # close 111 > entry 100 -> WINNER.
    ex1 = 14
    h[ex1], lo[ex1], c[ex1] = 112.0, 108.0, 111.0
    for i in range(15, 20):  # baseline back down (lows above the 99 channel)
        h[i], lo[i], c[i] = 100.0, 99.0, 99.5

    # --- trade 2 attempt: 20-high breakout at b2 must be SKIPPED (winner flag) -
    b2 = 22
    h[b2], c[b2], lo[b2] = 113.0, 112.0, 100.0
    for i in range(23, 30):
        h[i], lo[i], c[i] = 100.0, 99.0, 99.5

    # --- trade 3: 20-high breakout at b3 must FIRE (flag re-armed) -------------
    b3 = 30
    h[b3], c[b3], lo[b3] = 114.0, 113.0, 100.0

    df = _df(o, h, lo, c)
    res = Turtle(p).compute(df)

    s1 = res.metadata["system1_entry_signal"].to_numpy()
    s1x = res.metadata["system1_exit_signal"].to_numpy()
    # entry at b1, a winning exit (so the skip flag arms), skipped at b2, fires at b3.
    assert s1[b1] == 1.0
    assert s1x[ex1] == 1.0
    assert s1[b2] == 0.0  # skipped exactly once after the winner
    assert s1[b3] == 1.0  # flag re-armed -> fires again
    # no spurious System-2 entries anywhere on this path.
    assert res.metadata["system2_entry_signal"].sum() == 0.0


# --------------------------------------------------------------------------- #
# 6. CAUSALITY: truncation-invariance over EVERY numeric sub-part              #
# --------------------------------------------------------------------------- #


def _random_walk_ohlcv(n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    steps = rng.normal(0, 1.0, n).cumsum()
    base = 100.0 + steps
    o = base + rng.normal(0, 0.2, n)
    c = base + rng.normal(0, 0.2, n)
    h = np.maximum(o, c) + np.abs(rng.normal(0, 0.6, n))
    lo = np.minimum(o, c) - np.abs(rng.normal(0, 0.6, n))
    v = np.abs(rng.normal(1e6, 1e5, n))
    return _df(o, h, lo, c, v)


def test_truncation_invariance_all_subparts() -> None:
    """Appending future bars must never change any sub-part at bar t.

    Compute on df[:cut+1] and on the full frame; assert every numeric sub-part
    AND the primary values agree on [0..cut]. This is the look-ahead gate.
    """
    full = _random_walk_ohlcv(420, seed=11)
    res_full = Turtle().compute(full)

    keys = list(res_full.metadata.keys())
    for cut in (90, 150, 230, 300, 380, 419):
        sub = full.iloc[: cut + 1]
        res_sub = Turtle().compute(sub)
        for key in keys:
            a = res_sub.metadata[key].to_numpy()
            b = res_full.metadata[key].to_numpy()[: cut + 1]
            np.testing.assert_allclose(
                a,
                b,
                rtol=0,
                atol=1e-9,
                equal_nan=True,
                err_msg=f"truncation mismatch in {key} at cut={cut}",
            )
        np.testing.assert_allclose(
            res_sub.values.to_numpy(),
            res_full.values.to_numpy()[: cut + 1],
            rtol=0,
            atol=1e-9,
            equal_nan=True,
            err_msg=f"truncation mismatch in values at cut={cut}",
        )


def test_truncation_invariance_trending_path() -> None:
    """Same gate on a strongly trending path that exercises entries + pyramids."""
    n = 360
    rng = np.random.default_rng(5)
    # up-trend with shakeouts so entries, adds, and exits all occur.
    trend = np.linspace(0, 60, n)
    wobble = 6.0 * np.sin(np.linspace(0, 18 * np.pi, n))
    noise = rng.normal(0, 0.8, n).cumsum() * 0.1
    base = 100.0 + trend + wobble + noise
    o = base + rng.normal(0, 0.2, n)
    c = base + rng.normal(0, 0.2, n)
    h = np.maximum(o, c) + np.abs(rng.normal(0, 0.7, n))
    lo = np.minimum(o, c) - np.abs(rng.normal(0, 0.7, n))
    full = _df(o, h, lo, c)
    res_full = Turtle().compute(full)

    # Confirm the path actually exercises the state machine (not a vacuous gate).
    assert res_full.metadata["long_breakout_signal"].sum() > 0
    assert res_full.metadata["in_trade"].sum() > 0

    for cut in (70, 140, 220, 300, 359):
        res_sub = Turtle().compute(full.iloc[: cut + 1])
        for key in res_full.metadata:
            np.testing.assert_allclose(
                res_sub.metadata[key].to_numpy(),
                res_full.metadata[key].to_numpy()[: cut + 1],
                rtol=0,
                atol=1e-9,
                equal_nan=True,
                err_msg=f"{key} cut={cut}",
            )


def test_validates_ohlcv() -> None:
    bad = pd.DataFrame({"open": [1.0], "high": [1.0], "low": [1.0], "close": [1.0]})
    with pytest.raises(ValueError, match="missing required OHLCV"):
        Turtle().compute(bad)
