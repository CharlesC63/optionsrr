"""Tests for MAEC — Market Absorption & Efficiency Classifier (``tsp.maec``).

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` —
"Verbatim script 2 — MAEC" (lines ~478-923).

The original was authored against TrendSpider's vendor feed (NVDA / TSLA / $SPX
and intraday-index series) which is NOT in the local data lake (SPY only).
There is therefore no importable numeric golden vector. Every test here is
CONSTRUCTIVE: small synthetic OHLCV fixtures whose absorption branch / efficiency
ratio / purple sequence / divergence / exhaustion / S-R levels are hand-computed,
asserted exactly. The final test is the self-contained truncation-invariance
gate proving every numeric sub-part is causal. No test touches the network or a
vendor token.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tsp.maec import (
    _STATE_CONSOLIDATION,
    _STATE_DEMAND_ABSORPTION,
    _STATE_EFFICIENT_DOWN,
    _STATE_EXHAUSTION,
    _STATE_SUPPLY_ABSORPTION,
    Maec,
    MaecParams,
)

WINDOW = 20  # default absorption_window


def _quiet_prefix(
    n: int,
    *,
    vol: float = 100.0,
    rng: float = 1.0,
    base: float = 100.0,
) -> dict[str, list[float]]:
    """A flat, low-volume prefix: ``n`` bars of constant volume and range.

    Each bar is a tiny up-candle [base, base+rng] with open==low, close==high,
    so range == ``rng`` and volume == ``vol`` for every bar. Used so the bar
    under test sees a known ``avgVolume`` and ``avgRange``.
    """
    return {
        "open": [base] * n,
        "high": [base + rng] * n,
        "low": [base] * n,
        "close": [base + rng] * n,
        "volume": [vol] * n,
    }


def _frame(cols: dict[str, list[float]]) -> pd.DataFrame:
    n = len(cols["open"])
    idx = pd.date_range("2020-01-01", periods=n, freq="D")
    return pd.DataFrame(cols, index=idx)


def _append_bar(
    cols: dict[str, list[float]],
    o: float,
    h: float,
    lo: float,
    c: float,
    v: float,
) -> None:
    cols["open"].append(o)
    cols["high"].append(h)
    cols["low"].append(lo)
    cols["close"].append(c)
    cols["volume"].append(v)


# --------------------------------------------------------------------------- #
# Construction / API                                                          #
# --------------------------------------------------------------------------- #
def test_no_arg_constructible_and_defaults() -> None:
    m = Maec()
    assert m.params.absorption_window == 20
    assert m.params.efficiency_period == 14
    assert m.params.volume_multiple == 1.5
    assert m.params.exhaustion_volume_multiple == 2.5
    assert m.params.purple_sequence_min == 2


def test_runs_on_900_bar_daily_frame_and_exposes_all_subparts() -> None:
    rng = np.random.default_rng(0)
    n = 900
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    high = close + rng.uniform(0.1, 1.0, n)
    low = close - rng.uniform(0.1, 1.0, n)
    open_ = close + rng.normal(0, 0.3, n)
    vol = rng.uniform(1e5, 5e5, n)
    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol},
        index=pd.date_range("2018-01-01", periods=n, freq="D"),
    )
    res = Maec().compute(df)
    expected = {
        "efficiency_ratio",
        "market_state_code",
        "absorption_strength",
        "purple_sequence",
        "demand_absorption",
        "supply_absorption",
        "efficient_up",
        "efficient_down",
        "consolidation",
        "exhaustion",
        "purple_warning",
        "purple_reversal",
        "purple_extreme",
        "efficiency_breakout",
        "absorption_breakdown",
        "volume_divergence",
        "support_level_1",
        "support_level_2",
        "resistance_level_1",
        "resistance_level_2",
    }
    assert set(res.metadata) == expected
    for name, sub in res.metadata.items():
        assert isinstance(sub, pd.Series)
        assert len(sub) == n
        assert sub.name == name
    # Primary values is the efficiency ratio.
    pd.testing.assert_series_equal(res.values, res.metadata["efficiency_ratio"])


# --------------------------------------------------------------------------- #
# Efficiency ratio (hand-computed)                                            #
# --------------------------------------------------------------------------- #
def test_efficiency_ratio_known_series() -> None:
    # Use efficiency_period=4 for an easy hand-computation. A monotone up move
    # has efficiency == 1 (netMove == totalMove). closes: 10,11,12,13,14.
    closes = [10.0, 11.0, 12.0, 13.0, 14.0]
    cols = {
        "open": closes,
        "high": [c + 0.1 for c in closes],
        "low": [c - 0.1 for c in closes],
        "close": closes,
        "volume": [100.0] * 5,
    }
    res = Maec(MaecParams(efficiency_period=4)).compute(_frame(cols))
    eff = res.metadata["efficiency_ratio"]
    # i < 4 -> 0; at i=4 netMove=|14-10|=4, totalMove=4 -> 1.0
    assert eff.iloc[0] == 0.0
    assert eff.iloc[3] == 0.0  # i=3 < period=4
    assert eff.iloc[4] == 1.0

    # A choppy series: 10,12,10,12,10 with period 4.
    # netMove=|10-10|=0 -> efficiency 0 (zero net move over a round trip).
    closes2 = [10.0, 12.0, 10.0, 12.0, 10.0]
    cols2 = {
        "open": closes2,
        "high": [c + 0.1 for c in closes2],
        "low": [c - 0.1 for c in closes2],
        "close": closes2,
        "volume": [100.0] * 5,
    }
    res2 = Maec(MaecParams(efficiency_period=4)).compute(_frame(cols2))
    assert res2.metadata["efficiency_ratio"].iloc[4] == 0.0

    # Half-efficiency: closes 10,11,10,11,12 period 4.
    # netMove=|12-10|=2; totalMove=1+1+1+1=4 -> 0.5
    closes3 = [10.0, 11.0, 10.0, 11.0, 12.0]
    cols3 = {
        "open": closes3,
        "high": [c + 0.1 for c in closes3],
        "low": [c - 0.1 for c in closes3],
        "close": closes3,
        "volume": [100.0] * 5,
    }
    res3 = Maec(MaecParams(efficiency_period=4)).compute(_frame(cols3))
    assert res3.metadata["efficiency_ratio"].iloc[4] == 0.5


# --------------------------------------------------------------------------- #
# Absorption branches (hand-computed) — each at bar WINDOW (=20)              #
# --------------------------------------------------------------------------- #
def _absorption_at_window(o: float, h: float, lo: float, c: float, v: float) -> tuple[int, float]:
    """Build quiet prefix (vol=100, range=1.0) + one test bar; return state, strength."""
    cols = _quiet_prefix(WINDOW, vol=100.0, rng=1.0)
    _append_bar(cols, o, h, lo, c, v)
    # Keep efficiency from accidentally firing: prefix is monotone up, but the
    # test bar's state is dominated by absorption (first priority) when high-vol.
    res = Maec().compute(_frame(cols))
    state = int(res.metadata["market_state_code"].iloc[WINDOW])
    strength = float(res.metadata["absorption_strength"].iloc[WINDOW])
    return state, strength


def test_absorption_small_range_bullish() -> None:
    # avgVolume(20)=100, avgRange(min(14,20)=14)=1.0. Test bar:
    # volume=200 -> isHighVolume (200>150). range=0.5 < 0.7 -> small-range.
    # closePosition=(close-low)/range. low=100, close=100.45, range=0.5 ->
    # (0.45)/0.5 = 0.9 > 0.7 -> bullish_absorption. strength=200/100=2.0
    state, strength = _absorption_at_window(o=100.2, h=100.5, lo=100.0, c=100.45, v=200.0)
    assert state == _STATE_DEMAND_ABSORPTION
    assert strength == 2.0


def test_absorption_small_range_bearish() -> None:
    # range=0.5 small. close near low: close=100.1 -> closePosition=0.1/0.5=0.2 <0.3
    state, strength = _absorption_at_window(o=100.3, h=100.5, lo=100.0, c=100.1, v=200.0)
    assert state == _STATE_SUPPLY_ABSORPTION
    assert strength == 2.0


def test_absorption_small_range_churning() -> None:
    # range=0.5 small. close mid: close=100.25 -> 0.25/0.5=0.5 in [0.3,0.7] -> churning
    state, strength = _absorption_at_window(o=100.2, h=100.5, lo=100.0, c=100.25, v=200.0)
    assert state == _STATE_CONSOLIDATION
    assert strength == 2.0


def test_absorption_rejection_wick_bullish() -> None:
    # Large range (so small-range branch does NOT fire): range=2.0 > 0.7*1.0.
    # Need lowerWick > body*2 and lowerWick > upperWick*2.
    # open=101.0, close=101.1 -> body=0.1; high=101.2, low=99.2 -> range=2.0.
    # upperWick = high - max(close,open) = 101.2 - 101.1 = 0.1
    # lowerWick = min(close,open) - low = 101.0 - 99.2 = 1.8
    # 1.8 > 0.2 (body*2) and 1.8 > 0.2 (upperWick*2) -> bullish_absorption
    state, strength = _absorption_at_window(o=101.0, h=101.2, lo=99.2, c=101.1, v=200.0)
    assert state == _STATE_DEMAND_ABSORPTION
    assert strength == 2.0


def test_absorption_rejection_wick_bearish() -> None:
    # Large range, upper rejection wick.
    # open=99.0, close=98.9 -> body=0.1; high=100.8, low=98.8 -> range=2.0.
    # upperWick = 100.8 - max(98.9,99.0)=100.8-99.0 = 1.8
    # lowerWick = min(98.9,99.0)-98.8 = 98.9-98.8 = 0.1
    # 1.8 > 0.2 and 1.8 > 0.2 -> bearish_absorption
    state, strength = _absorption_at_window(o=99.0, h=100.8, lo=98.8, c=98.9, v=200.0)
    assert state == _STATE_SUPPLY_ABSORPTION
    assert strength == 2.0


def test_low_volume_no_absorption() -> None:
    # volume 120 -> 120 > 150 False -> not high volume -> no absorption.
    # Large range and a non-extreme efficiency keeps state NEUTRAL (0).
    cols = _quiet_prefix(WINDOW, vol=100.0, rng=1.0)
    _append_bar(cols, 100.2, 100.5, 100.0, 100.45, 120.0)
    res = Maec().compute(_frame(cols))
    assert res.metadata["absorption_strength"].iloc[WINDOW] == 0.0
    assert int(res.metadata["market_state_code"].iloc[WINDOW]) != _STATE_DEMAND_ABSORPTION


# --------------------------------------------------------------------------- #
# Purple sequence counter incl. negative end-of-streak marker                 #
# --------------------------------------------------------------------------- #
def _efficient_down_bar(c_prev: float, drop: float, vol: float = 100.0) -> tuple[float, ...]:
    """A down candle (close<open) that is efficient (caller arranges efficiency>0.7)."""
    o = c_prev
    c = c_prev - drop
    h = o + 0.01
    lo = c - 0.01
    return (o, h, lo, c, vol)


def test_purple_sequence_counts_and_negative_marker() -> None:
    # Build a clean straight-line DOWN move (efficiency=1.0 once primed) so the
    # state is EFFICIENT_DOWN on each down bar. efficiency_period=3 to prime fast.
    # Then one flat/up bar ends the streak -> negative marker on that bar.
    # Volume kept LOW relative to avg so absorption never pre-empts efficiency.
    o0 = 100.0
    # Prime: a few bars so i>=period. Straight monotone down.
    closes = [o0]
    for _ in range(10):
        closes.append(closes[-1] - 1.0)
    # closes is monotone down: efficiency over period 3 == 1.0 for i>=3.
    cols: dict[str, list[float]] = {
        "open": [],
        "high": [],
        "low": [],
        "close": [],
        "volume": [],
    }
    for i in range(len(closes)):
        c = closes[i]
        o = closes[i - 1] if i > 0 else c + 1.0
        # down candle: open above close
        hi = max(o, c) + 0.01
        lo = min(o, c) - 0.01
        cols["open"].append(o)
        cols["high"].append(hi)
        cols["low"].append(lo)
        cols["close"].append(c)
        cols["volume"].append(100.0)
    # Append a clear UP bar that breaks the streak (close > open, efficiency low).
    last_c = closes[-1]
    up_c = last_c + 0.5
    cols["open"].append(last_c)
    cols["high"].append(up_c + 0.01)
    cols["low"].append(last_c - 0.01)
    cols["close"].append(up_c)
    cols["volume"].append(100.0)

    res = Maec(MaecParams(efficiency_period=3, purple_sequence_min=2)).compute(_frame(cols))
    seq = res.metadata["purple_sequence"].to_numpy()
    state = res.metadata["market_state_code"].to_numpy()

    # Down bars from i=3..10 are EFFICIENT_DOWN (efficiency 1.0 > 0.7, close<open).
    down_idxs = [i for i in range(len(state)) if int(state[i]) == _STATE_EFFICIENT_DOWN]
    assert down_idxs, "expected an EFFICIENT_DOWN run"
    # The counter increments 1,2,3,... over the run.
    run_vals = [seq[i] for i in down_idxs]
    assert run_vals == [float(k + 1) for k in range(len(down_idxs))]
    # The bar AFTER the run (the up bar, last index) ends a streak >= 2 ->
    # negative marker == -(run length).
    end_bar = len(state) - 1
    assert int(state[end_bar]) != _STATE_EFFICIENT_DOWN
    assert seq[end_bar] == -float(len(down_idxs))

    # purple_reversal fires at the negative end-of-streak bar.
    assert res.metadata["purple_reversal"].iloc[end_bar] == 1.0
    # purple_warning fires where seq == purple_sequence_min (==2).
    warn_idx = down_idxs[1]  # second down bar -> seq==2
    assert res.metadata["purple_warning"].iloc[warn_idx] == 1.0
    # purple_extreme fires where seq >= 4 (the 4th down bar onward).
    if len(down_idxs) >= 4:
        assert res.metadata["purple_extreme"].iloc[down_idxs[3]] == 1.0


def test_short_streak_no_negative_marker() -> None:
    # A run shorter than purple_sequence_min (=2) must NOT produce a negative
    # end-of-streak marker when it ends. A single lone down bar surrounded by up
    # bars yields run length 1 -> no negative trace anywhere in purple_sequence.
    closes = [100.0, 101.0, 100.0, 101.0, 102.0]
    cols: dict[str, list[float]] = {k: [] for k in ("open", "high", "low", "close", "volume")}
    prev = 99.0
    for c in closes:
        o = prev
        hi = max(o, c) + 0.01
        lo = min(o, c) - 0.01
        cols["open"].append(o)
        cols["high"].append(hi)
        cols["low"].append(lo)
        cols["close"].append(c)
        cols["volume"].append(100.0)
        prev = c
    res = Maec(MaecParams(efficiency_period=2, purple_sequence_min=2)).compute(_frame(cols))
    seq = res.metadata["purple_sequence"].to_numpy()
    # The lone down bar (close<open at index 2) is run length 1; ending it must
    # NOT mark a negative value anywhere.
    assert (seq >= 0).all()


# --------------------------------------------------------------------------- #
# Divergence (hand-computed)                                                  #
# --------------------------------------------------------------------------- #
def test_volume_divergence_bullish_and_bearish() -> None:
    # efficiency_period=4 -> lag=2. recentPriceMove=close[i]-close[i-2],
    # recentVolTrend=volume[i]-volume[i-2].
    # Bullish divergence: price down, volume up.
    closes = [100.0, 100.0, 100.0, 100.0, 98.0]  # close[4]-close[2] = -2 <0
    vols = [100.0, 100.0, 100.0, 100.0, 200.0]  # vol[4]-vol[2] = +100 >0
    cols = {
        "open": closes,
        "high": [c + 0.1 for c in closes],
        "low": [c - 0.1 for c in closes],
        "close": closes,
        "volume": vols,
    }
    res = Maec(MaecParams(efficiency_period=4)).compute(_frame(cols))
    assert res.metadata["volume_divergence"].iloc[4] == 1.0

    # Bearish divergence: price up, volume down.
    closes2 = [100.0, 100.0, 100.0, 100.0, 102.0]  # +2 >0
    vols2 = [100.0, 100.0, 200.0, 100.0, 100.0]  # vol[4]-vol[2] = -100 <0
    cols2 = {
        "open": closes2,
        "high": [c + 0.1 for c in closes2],
        "low": [c - 0.1 for c in closes2],
        "close": closes2,
        "volume": vols2,
    }
    res2 = Maec(MaecParams(efficiency_period=4)).compute(_frame(cols2))
    assert res2.metadata["volume_divergence"].iloc[4] == 1.0

    # No divergence: price up, volume up.
    vols3 = [100.0, 100.0, 100.0, 100.0, 200.0]
    cols3 = {
        "open": closes2,
        "high": [c + 0.1 for c in closes2],
        "low": [c - 0.1 for c in closes2],
        "close": closes2,
        "volume": vols3,
    }
    res3 = Maec(MaecParams(efficiency_period=4)).compute(_frame(cols3))
    assert res3.metadata["volume_divergence"].iloc[4] == 0.0


# --------------------------------------------------------------------------- #
# Exhaustion (hand-computed)                                                  #
# --------------------------------------------------------------------------- #
def _choppy_prefix(
    n: int, *, vol: float = 100.0, rng: float = 1.0, base: float = 100.0
) -> dict[str, list[float]]:
    """A choppy, low-volume prefix: close oscillates +/- so efficiency is LOW.

    Each bar has range == ``rng`` and volume == ``vol``. The close alternates
    base, base+0.2, base, base+0.2, ... so that over any window the cumulative
    ``totalMove`` is large while ``netMove`` is tiny -> low efficiency. Used so
    the bar under test can reach the EXHAUSTION branch (efficiency < 0.2).
    """
    cols: dict[str, list[float]] = {k: [] for k in ("open", "high", "low", "close", "volume")}
    for i in range(n):
        c = base + (0.2 if i % 2 == 1 else 0.0)
        o = c
        # Center a fixed-width range around the close so range == rng.
        hi = c + rng / 2.0
        lo = c - rng / 2.0
        cols["open"].append(o)
        cols["high"].append(hi)
        cols["low"].append(lo)
        cols["close"].append(c)
        cols["volume"].append(vol)
    return cols


def test_exhaustion_state() -> None:
    # Exhaustion needs ALL of: efficiency<0.2, vol>avgVol*2.5, body<avgRange*0.3,
    # range>avgRange*1.5, divergence. Choppy prefix (vol=100, range=1.0, close
    # oscillating) so efficiency over period 14 is tiny. avgVolume(20)=100;
    # avgRange(14)=1.0. The test bar must NOT trigger absorption (checked first):
    # large range (no small-range branch) and symmetric wicks (no rejection).
    cols = _choppy_prefix(WINDOW, vol=100.0, rng=1.0, base=100.0)
    # close[13]=base (even index) =100.0; close[19]=100.2 (odd). lag=7.
    # Test bar i=20: recentPriceMove = close[20]-close[13].
    # Make close[20]=99.99 -> move = -0.01 < 0 (down).
    # recentVolTrend = vol[20]-vol[13] = 300-100 = +200 > 0 -> bullish divergence.
    o = 100.0
    c = 99.99  # body 0.01 < avgRange*0.3 = 0.3
    hi = 101.0  # upperWick = 101 - max(c,o)=101-100 = 1.0
    lo = 98.99  # lowerWick = min(c,o)-lo = 99.99-98.99 = 1.0 (symmetric)
    # range = 101 - 98.99 = 2.01 > 1.5 (avgRange*1.5); not < 0.7 -> small-range skip.
    # rejection: lowerWick(1.0) > body*2(0.02) but lowerWick > upperWick*2
    # (1.0 > 2.0) FALSE -> no wick branch. extreme volume 300 > 100*2.5=250.
    _append_bar(cols, o, hi, lo, c, 300.0)
    res = Maec().compute(_frame(cols))
    i = WINDOW
    assert res.metadata["efficiency_ratio"].iloc[i] < 0.2
    assert res.metadata["volume_divergence"].iloc[i] == 1.0
    assert int(res.metadata["market_state_code"].iloc[i]) == _STATE_EXHAUSTION
    assert res.metadata["exhaustion"].iloc[i] == 1.0


def test_absorption_breakdown_transition() -> None:
    # Bar i-1 in DEMAND/SUPPLY_ABSORPTION, bar i in EXHAUSTION -> breakdown.
    # Choppy prefix (low efficiency) then a strong absorption bar then exhaustion.
    cols = _choppy_prefix(WINDOW, vol=100.0, rng=1.0, base=100.0)
    # Bar i=20: strong bearish absorption (high vol, small range, close near low).
    # avgRange at i=20 = 1.0; range=0.5<0.7. close near low. low=100.0.
    _append_bar(cols, 100.3, 100.5, 100.0, 100.1, 200.0)  # supply absorption, strength 2.0
    # Bar i=21: exhaustion. avgVolume(21,20) uses vols[1..20]; vols[20]=200 so
    # avgVolume = (19*100 + 200)/20 = 105. Need vol > 105*2.5 = 262.5 -> use 300.
    # avgRange(21,14) uses ranges[7..20]; range[20]=0.5, rest 1.0 -> (13*1.0+0.5)/14
    # = 0.9643. Need range>1.5*0.9643=1.4464; body<0.3*0.9643=0.289.
    # efficiency over 14: choppy closes -> <0.2. divergence: lag=7, close[21]-
    # close[14]; close[14]=100.0 (even). Make close[21]=99.9 -> move -0.1<0;
    # vol[21]-vol[14]=300-100=+200>0 -> bullish divergence.
    o = 100.0
    c = 99.9
    hi = 101.0  # upperWick=101-100=1.0
    lo = 98.9  # lowerWick=99.9-98.9=1.0 symmetric
    _append_bar(cols, o, hi, lo, c, 300.0)
    res = Maec().compute(_frame(cols))
    assert int(res.metadata["market_state_code"].iloc[WINDOW]) == _STATE_SUPPLY_ABSORPTION
    assert int(res.metadata["market_state_code"].iloc[WINDOW + 1]) == _STATE_EXHAUSTION
    assert res.metadata["absorption_breakdown"].iloc[WINDOW + 1] == 1.0


# --------------------------------------------------------------------------- #
# Causal absorption S/R level publication                                     #
# --------------------------------------------------------------------------- #
def test_causal_level_publication() -> None:
    # A strong support zone (bullish_absorption, strength>2) at bar k must make
    # support_level_1 appear AT k (price==low[k]) and hold forward, NEVER before.
    cols = _quiet_prefix(WINDOW, vol=100.0, rng=1.0, base=100.0)
    # Bar k=20: strong bullish absorption. vol=400 -> strength=400/100=4 >2.
    # small range 0.5, close near high. low[20]=100.0.
    _append_bar(cols, 100.2, 100.5, 100.0, 100.45, 400.0)
    # A few quiet trailing bars (low volume, no new zone).
    for _ in range(5):
        _append_bar(cols, 100.0, 100.2, 100.0, 100.1, 90.0)
    res = Maec().compute(_frame(cols))
    sup1 = res.metadata["support_level_1"]
    # Before k=20: NaN (no zone yet).
    assert sup1.iloc[:WINDOW].isna().all()
    # At and after k=20: low[20] == 100.0, held forward.
    assert sup1.iloc[WINDOW] == 100.0
    assert (sup1.iloc[WINDOW:] == 100.0).all()
    # support_level_2 still NaN (only one support zone).
    assert res.metadata["support_level_2"].isna().all()
    # No resistance zone -> resistance levels all NaN.
    assert res.metadata["resistance_level_1"].isna().all()


def test_two_support_levels_track_most_recent_two() -> None:
    cols = _quiet_prefix(WINDOW, vol=100.0, rng=1.0, base=100.0)
    # First strong support at i=20, low=100.0.
    _append_bar(cols, 100.2, 100.5, 100.0, 100.45, 400.0)
    # A couple of quiet bars.
    _append_bar(cols, 100.0, 100.2, 100.0, 100.1, 90.0)
    _append_bar(cols, 100.0, 100.2, 100.0, 100.1, 90.0)
    # Second strong support at i=23, low=99.0. avgVolume(23,20) ~ (17*100+...)/20
    # well below the 400 here -> still high volume. Make it strong: vol large.
    _append_bar(cols, 99.2, 99.5, 99.0, 99.45, 600.0)
    res = Maec().compute(_frame(cols))
    sup1 = res.metadata["support_level_1"]
    sup2 = res.metadata["support_level_2"]
    # After first zone (i=20..22): level1=100.0, level2=NaN.
    assert sup1.iloc[20] == 100.0
    assert sup2.iloc[20:23].isna().all()
    # After second zone (i=23): most-recent becomes 99.0, second-most 100.0.
    assert sup1.iloc[23] == 99.0
    assert sup2.iloc[23] == 100.0


# --------------------------------------------------------------------------- #
# Truncation invariance (the causality gate)                                  #
# --------------------------------------------------------------------------- #
def _synthetic_ohlcv(n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 100 + np.cumsum(rng.normal(0, 1.2, n))
    spread = rng.uniform(0.2, 2.5, n)
    open_ = close + rng.normal(0, 0.5, n)
    high = np.maximum(open_, close) + spread * rng.uniform(0.1, 1.0, n)
    low = np.minimum(open_, close) - spread * rng.uniform(0.1, 1.0, n)
    # Volume with occasional spikes so absorption / exhaustion branches activate.
    vol = rng.uniform(8e4, 2e5, n)
    spikes = rng.integers(0, n, size=n // 15)
    vol[spikes] *= rng.uniform(3.0, 6.0, size=spikes.shape[0])
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol},
        index=pd.date_range("2017-01-01", periods=n, freq="D"),
    )


def test_truncation_invariance_all_subparts() -> None:
    n = 500
    df = _synthetic_ohlcv(n, seed=42)
    full = Maec().compute(df)

    numeric_subparts = list(full.metadata.keys())
    cut_points = [80, 150, 275, 400, 499]
    for t in cut_points:
        trunc = Maec().compute(df.iloc[: t + 1])
        for name in numeric_subparts:
            fv = float(full.metadata[name].iloc[t])
            tv = float(trunc.metadata[name].iloc[t])
            if np.isnan(fv) or np.isnan(tv):
                assert np.isnan(fv) and np.isnan(
                    tv
                ), f"{name}@{t}: NaN mismatch full={fv} trunc={tv}"
            else:
                assert fv == tv, f"{name}@{t}: full={fv} trunc={tv} (look-ahead!)"
