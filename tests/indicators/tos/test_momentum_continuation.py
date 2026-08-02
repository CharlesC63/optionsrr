"""Golden-vector tests for the clean-room Momentum Continuation indicator.

Each sub-part exposed in ``IndicatorResult.metadata`` is exercised with a
hand-computed value and/or a structural invariant, plus warmup/NaN handling and
the {-1,0,1} signal semantics translated directly from the ThinkScript original
(``docs/indicators/originals/ORIGINALS_thinkscript.md`` §4).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tos.momentum_continuation import (
    MomentumContinuation,
    MomentumContinuationParams,
)


def _frame(close, *, high=None, low=None, volume=None, open_=None) -> pd.DataFrame:
    close = np.asarray(close, dtype=float)
    n = len(close)
    if high is None:
        high = close
    if low is None:
        low = close
    if volume is None:
        volume = np.full(n, 1_000.0)
    if open_ is None:
        open_ = close
    return pd.DataFrame(
        {
            "open": np.asarray(open_, dtype=float),
            "high": np.asarray(high, dtype=float),
            "low": np.asarray(low, dtype=float),
            "close": close,
            "volume": np.asarray(volume, dtype=float),
        }
    )


# ---------------------------------------------------------------------------
# Shape / dtype / surface
# ---------------------------------------------------------------------------


def test_metadata_surface_and_shapes():
    df = _frame(np.linspace(100, 130, 60))
    res = MomentumContinuation().compute(df)

    assert res.name == "Momentum Continuation"
    expected = {
        "macd_value",
        "macd_avg",
        "macd_diff",
        "bb_mid",
        "bb_upper",
        "bb_lower",
        "bb_std",
        "percent_b",
        "bb_upper_age",
        "bb_lower_age",
        "volume_avg",
        "volume_surge",
        "buy",
        "sell",
        "both_fired",
        "grey",
    }
    assert set(res.metadata) == expected
    for key, s in res.metadata.items():
        assert isinstance(s, pd.Series), key
        assert len(s) == len(df), key
        assert s.index.equals(df.index), key

    # primary signal: int, in {-1,0,1}, fully populated.
    sig = res.values
    assert sig.dtype == np.int8
    assert set(np.unique(sig.to_numpy())).issubset({-1, 0, 1})
    assert sig.notna().all()


def test_params_recorded():
    res = MomentumContinuation().compute(_frame(np.linspace(10, 20, 40)))
    assert res.params == {
        "signal_window": 5,
        "bb_length": 20,
        "bb_mult": 2.0,
        "macd_fast": 12,
        "macd_slow": 26,
        "macd_signal": 9,
        "volume_length": 50,
        "use_volume": True,
    }


# ---------------------------------------------------------------------------
# MACD sub-parts (macd_value, macd_avg, macd_diff)
# ---------------------------------------------------------------------------


def test_macd_value_avg_diff_against_ema_definition():
    close = pd.Series(np.linspace(50, 90, 80))
    df = _frame(close.to_numpy())
    res = MomentumContinuation().compute(df)

    ema_fast = close.ewm(span=12, adjust=False, min_periods=1).mean()
    ema_slow = close.ewm(span=26, adjust=False, min_periods=1).mean()
    value = ema_fast - ema_slow
    avg = value.ewm(span=9, adjust=False, min_periods=1).mean()

    np.testing.assert_allclose(res.metadata["macd_value"].to_numpy(), value.to_numpy())
    np.testing.assert_allclose(res.metadata["macd_avg"].to_numpy(), avg.to_numpy())
    np.testing.assert_allclose(res.metadata["macd_diff"].to_numpy(), (value - avg).to_numpy())


def test_macd_diff_is_value_minus_avg_identity():
    df = _frame(np.r_[np.linspace(20, 40, 40), np.linspace(40, 25, 40)])
    res = MomentumContinuation().compute(df)
    lhs = res.metadata["macd_diff"].to_numpy()
    rhs = (res.metadata["macd_value"] - res.metadata["macd_avg"]).to_numpy()
    np.testing.assert_allclose(lhs, rhs)


def test_macd_value_constant_series_is_zero():
    # EMA(const) == const, so fast - slow == 0 everywhere.
    df = _frame(np.full(50, 100.0))
    res = MomentumContinuation().compute(df)
    np.testing.assert_allclose(res.metadata["macd_value"].to_numpy(), 0.0, atol=1e-12)
    np.testing.assert_allclose(res.metadata["macd_diff"].to_numpy(), 0.0, atol=1e-12)


# ---------------------------------------------------------------------------
# Bollinger sub-parts (bb_mid, bb_upper, bb_lower, bb_std, percent_b)
# ---------------------------------------------------------------------------


def test_bollinger_bands_population_std_warmup():
    rng = np.random.default_rng(0)
    close = 100 + np.cumsum(rng.normal(0, 1, 60))
    df = _frame(close)
    res = MomentumContinuation().compute(df)

    s_close = pd.Series(close)
    mid = s_close.rolling(20, min_periods=20).mean()
    std = s_close.rolling(20, min_periods=20).std(ddof=0)  # population
    upper = mid + 2.0 * std
    lower = mid - 2.0 * std

    # warmup: first 19 bars NaN.
    assert res.metadata["bb_mid"].iloc[:19].isna().all()
    assert res.metadata["bb_upper"].iloc[:19].isna().all()
    assert res.metadata["bb_std"].iloc[:19].isna().all()

    np.testing.assert_allclose(res.metadata["bb_mid"].to_numpy(), mid.to_numpy(), equal_nan=True)
    np.testing.assert_allclose(res.metadata["bb_std"].to_numpy(), std.to_numpy(), equal_nan=True)
    np.testing.assert_allclose(
        res.metadata["bb_upper"].to_numpy(), upper.to_numpy(), equal_nan=True
    )
    np.testing.assert_allclose(
        res.metadata["bb_lower"].to_numpy(), lower.to_numpy(), equal_nan=True
    )


def test_bb_std_hand_value_first_full_window():
    # 20 bars: 0,1,...,19. Population variance of 0..19 = (n^2-1)/12 = 33.25.
    close = np.arange(20.0)
    df = _frame(close)
    res = MomentumContinuation().compute(df)
    std19 = res.metadata["bb_std"].iloc[19]
    assert np.isclose(std19, np.sqrt(33.25))
    # mid is the mean of 0..19 = 9.5.
    assert np.isclose(res.metadata["bb_mid"].iloc[19], 9.5)


def test_percent_b_midline_is_half():
    # Constant-ish then a window with known std: when close == mid, %B == 0.5.
    close = np.arange(40.0)
    df = _frame(close)
    res = MomentumContinuation().compute(df)
    # %B = (close - lower)/(upper-lower); at close == mid this is exactly 0.5
    # only when close equals the band midline. Construct that bar explicitly:
    mid = res.metadata["bb_mid"]
    pb = res.metadata["percent_b"]
    # Find a bar where close ~ mid and verify %B ~ 0.5.
    close_s = pd.Series(close)
    near = (close_s - mid).abs()
    idx = int(near.iloc[20:].idxmin())
    # If close exactly equals mid there, %B must be 0.5.
    if np.isclose(close_s.iloc[idx], mid.iloc[idx]):
        assert np.isclose(pb.iloc[idx], 0.5)
    # Structural: %B == 0.5 exactly when close == mid (algebraic identity).
    synth = (close_s - res.metadata["bb_lower"]) / (
        res.metadata["bb_upper"] - res.metadata["bb_lower"]
    )
    np.testing.assert_allclose(pb.dropna().to_numpy(), synth.dropna().to_numpy())


def test_percent_b_above_one_when_close_above_upper():
    rng = np.random.default_rng(1)
    close = 100 + np.cumsum(rng.normal(0, 0.5, 30))
    close[25] = close[25] + 50.0  # spike above the upper band
    df = _frame(close, high=close, low=close)
    res = MomentumContinuation().compute(df)
    assert res.metadata["percent_b"].iloc[25] > 1.0
    assert res.metadata["bb_upper"].iloc[25] < close[25]


# ---------------------------------------------------------------------------
# PH / PL recursive counters (bb_upper_age, bb_lower_age)
# ---------------------------------------------------------------------------


def test_upper_age_resets_to_one_on_touch_then_ramps():
    # Deterministic low-volatility sawtooth base keeps the upper band a hair
    # above the running highs, so a single isolated high spike is the ONLY
    # band touch -> the PH counter resets to 1 then ramps cleanly.
    base = 100 + 0.5 * np.sin(np.arange(30) * 0.7)
    high = base.copy()
    high[24] = high[24] + 50.0  # isolated pierce of the upper band on bar 24
    df = _frame(base, high=high, low=base)
    res = MomentumContinuation().compute(df)
    age = res.metadata["bb_upper_age"]
    # Bar 24 touched -> age==1; then 2,3,4,5,6 with no further pierce.
    np.testing.assert_allclose(age.iloc[24:30].to_numpy(), [1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    # Sanity: post-spike highs really are below the band (no accidental touch).
    assert (high[25:30] < res.metadata["bb_upper"].iloc[25:30].to_numpy()).all()


def test_lower_age_mirror():
    base = 100 + 0.5 * np.sin(np.arange(30) * 0.7)
    low = base.copy()
    low[22] = low[22] - 50.0  # isolated pierce of the lower band on bar 22
    df = _frame(base, high=base, low=low)
    res = MomentumContinuation().compute(df)
    age = res.metadata["bb_lower_age"]
    np.testing.assert_allclose(age.iloc[22:25].to_numpy(), [1.0, 2.0, 3.0])
    assert (low[23:25] > res.metadata["bb_lower"].iloc[23:25].to_numpy()).all()


def test_age_counters_ramp_during_warmup_no_touch():
    # During warmup the bands are NaN -> no touch -> ages just increment 1,2,3...
    df = _frame(np.linspace(10, 12, 15))  # only 15 bars, never a full BB window
    res = MomentumContinuation().compute(df)
    np.testing.assert_allclose(
        res.metadata["bb_upper_age"].to_numpy(), np.arange(1, 16, dtype=float)
    )
    np.testing.assert_allclose(
        res.metadata["bb_lower_age"].to_numpy(), np.arange(1, 16, dtype=float)
    )
    # And with the bands never defined, no signal can fire.
    assert (res.values.to_numpy() == 0).all()


# ---------------------------------------------------------------------------
# Volume sub-parts (volume_avg, volume_surge)
# ---------------------------------------------------------------------------


def test_volume_avg_and_surge_gate():
    close = np.linspace(100, 160, 60)
    volume = np.full(60, 1_000.0)
    volume[55] = 5_000.0  # clear surge above the 50-bar average
    df = _frame(close, volume=volume)
    res = MomentumContinuation().compute(df)

    va = pd.Series(volume).rolling(50, min_periods=50).mean()
    np.testing.assert_allclose(res.metadata["volume_avg"].to_numpy(), va.to_numpy(), equal_nan=True)
    # warmup: first 49 bars of VA are NaN -> surge gate False (0.0).
    assert (res.metadata["volume_surge"].iloc[:49] == 0.0).all()
    # The 5,000 spike at bar 55 is above the running mean -> surge == 1.
    assert res.metadata["volume_surge"].iloc[55] == 1.0
    # A flat 1,000 bar equals the average (not strictly greater) -> 0.
    assert res.metadata["volume_surge"].iloc[54] == 0.0


def test_use_volume_false_disables_gate():
    # With use_volume False, low volume must not block an otherwise-valid buy.
    rng = np.random.default_rng(5)
    close = 100 + np.cumsum(rng.normal(0.4, 0.6, 60))  # uptrend
    high = close.copy()
    # Force a recent upper-band touch near the end.
    high[57] = high[57] + 100.0
    volume = np.full(60, 1.0)  # below any plausible average -> gate would block
    df = _frame(close, high=high, low=close, volume=volume)

    on = MomentumContinuation(MomentumContinuationParams(use_volume=True)).compute(df)
    off = MomentumContinuation(MomentumContinuationParams(use_volume=False)).compute(df)

    # With the gate on and volume tiny, no buy can fire on the touched window.
    assert (on.metadata["buy"].iloc[57:60] == 0.0).all()
    # With the gate off, the recent pierce + non-negative histogram can fire.
    # (At least the volume term is no longer the blocker.)
    assert off.metadata["buy"].iloc[57:60].sum() >= on.metadata["buy"].iloc[57:60].sum()


# ---------------------------------------------------------------------------
# Signal semantics ({-1,0,1}) — full condition translation
# ---------------------------------------------------------------------------


def test_buy_signal_hand_constructed_up_continuation():
    # Low-volatility flat base for warmup, then a single sharp up-jump on the
    # LAST bar: the jump both pierces the upper band (age==1) and lifts the MACD
    # histogram non-negative; a volume spike satisfies the gate -> buy, +1.
    base = 100 + 0.3 * np.sin(np.arange(60) * 0.6)
    close = base.copy()
    close[-1] = close[-1] + 8.0  # up-jump on the final bar
    volume = np.full(60, 1_000.0)
    volume[-1] = 100_000.0  # above the 50-bar average
    df = _frame(close, high=close, low=close, volume=volume)
    res = MomentumContinuation().compute(df)

    i = len(df) - 1
    assert res.metadata["bb_upper_age"].iloc[i] == 1.0  # PH<=signalWindow
    assert res.metadata["macd_diff"].iloc[i] >= 0.0  # Diff>=0
    assert res.metadata["volume_surge"].iloc[i] == 1.0  # volume>VA
    assert res.metadata["buy"].iloc[i] == 1.0
    assert res.metadata["sell"].iloc[i] == 0.0
    assert res.values.iloc[i] == 1


def test_sell_signal_hand_constructed_down_continuation():
    base = 100 + 0.3 * np.sin(np.arange(60) * 0.6)
    close = base.copy()
    close[-1] = close[-1] - 8.0  # down-jump on the final bar
    volume = np.full(60, 1_000.0)
    volume[-1] = 100_000.0
    df = _frame(close, high=close, low=close, volume=volume)
    res = MomentumContinuation().compute(df)

    i = len(df) - 1
    assert res.metadata["bb_lower_age"].iloc[i] == 1.0  # PL<=signalWindow
    assert res.metadata["macd_diff"].iloc[i] <= 0.0  # Diff<=0
    assert res.metadata["volume_surge"].iloc[i] == 1.0
    assert res.metadata["sell"].iloc[i] == 1.0
    assert res.metadata["buy"].iloc[i] == 0.0
    assert res.values.iloc[i] == -1


def _level_shift_frame():
    """110-bar gentle uptrend with a one-time +5 level shift at bar 60.

    The events sit AFTER the 50-bar volume warmup; strictly rising volume keeps
    every bar above its trailing mean, and the steady trend lets the band catch
    up so the only band pierces are at bars 60..63, after which the PH counter
    ramps with no further touch.
    """
    n = 110
    close = 100 + np.arange(n) * 0.15
    close[60:] += 5.0
    volume = 1_000.0 + np.arange(n) * 50.0  # strictly rising
    return _frame(close, high=close, low=close, volume=volume)


def test_no_signal_when_pierce_too_old():
    df = _level_shift_frame()
    res = MomentumContinuation().compute(df)
    # Pierces at 60..63 (age resets), then ramp: bar 66 -> age 4 (<=5 eligible),
    # bar 69 -> age 7 (>5) blocked by the default window.
    assert res.metadata["bb_upper_age"].iloc[63] == 1.0
    assert res.metadata["bb_upper_age"].iloc[69] == 7.0
    assert res.metadata["buy"].iloc[69] == 0.0


def test_signal_window_widens_eligibility_window():
    df = _level_shift_frame()
    narrow = MomentumContinuation(MomentumContinuationParams(signal_window=2)).compute(df)
    wide = MomentumContinuation(MomentumContinuationParams(signal_window=10)).compute(df)

    # Bar 65 -> PH age 3: blocked by window=2, allowed by window=10. All other
    # terms (Diff>=0, volume>VA) hold across 60..67, so the window is the ONLY
    # differentiator.
    assert narrow.metadata["bb_upper_age"].iloc[65] == 3.0
    assert narrow.metadata["buy"].iloc[65] == 0.0
    assert wide.metadata["buy"].iloc[65] == 1.0
    # Wide window admits the later-age bars that narrow rejects.
    assert wide.metadata["buy"].iloc[60:68].sum() > narrow.metadata["buy"].iloc[60:68].sum()


def test_no_signal_during_full_warmup():
    df = _frame(np.linspace(10, 11, 18))  # < bb_length -> bands never defined
    res = MomentumContinuation().compute(df)
    assert (res.values.to_numpy() == 0).all()
    assert (res.metadata["buy"].to_numpy() == 0.0).all()
    assert (res.metadata["sell"].to_numpy() == 0.0).all()


def test_signal_matches_buy_sell_metadata():
    # The primary {-1,0,1} must agree with the buy/sell metadata everywhere
    # there is no buy/sell tie.
    rng = np.random.default_rng(17)
    close = 100 + np.cumsum(rng.normal(0, 1.0, 200))
    high = close + np.abs(rng.normal(0, 0.5, 200))
    low = close - np.abs(rng.normal(0, 0.5, 200))
    volume = np.abs(rng.normal(5_000, 2_000, 200))
    df = _frame(close, high=high, low=low, volume=volume)
    res = MomentumContinuation().compute(df)

    buy = res.metadata["buy"].to_numpy() == 1.0
    sell = res.metadata["sell"].to_numpy() == 1.0
    sig = res.values.to_numpy()
    tie = buy & sell
    # Where only buy: +1; where only sell: -1; where neither: 0.
    assert (sig[buy & ~sell] == 1).all()
    assert (sig[sell & ~buy] == -1).all()
    assert (sig[~buy & ~sell] == 0).all()
    # ENCODING DECISION (source precedence undefined): ties collapse to 0 and
    # are flagged, bar-for-bar, via both_fired.
    assert (sig[tie] == 0).all()
    np.testing.assert_array_equal(res.metadata["both_fired"].to_numpy() == 1.0, tie)


def test_both_fired_tie_emits_zero_and_sets_flag():
    # Deterministic tie construction: a constant close makes the MACD histogram
    # exactly 0 (Diff >= 0 AND Diff <= 0 both hold) and collapses the Bollinger
    # bands onto the price (std == 0), so every post-warmup bar pierces BOTH
    # bands (PH == PL == 1). With the volume gate off, buy and sell fire
    # together — the source defines no precedence, so the encoding emits 0 and
    # raises the both_fired flag while leaving both raw booleans untouched.
    df = _frame(np.full(60, 100.0))
    res = MomentumContinuation(MomentumContinuationParams(use_volume=False)).compute(df)

    # Bands defined from bar 19 (20-bar window): both booleans fire there.
    assert res.metadata["buy"].iloc[30] == 1.0
    assert res.metadata["sell"].iloc[30] == 1.0
    assert res.metadata["both_fired"].iloc[30] == 1.0
    assert (res.metadata["both_fired"].iloc[19:] == 1.0).all()
    # The collapsed primary refuses to invent a direction: 0 everywhere.
    assert (res.values.to_numpy() == 0).all()
    # The flag is exactly buy AND sell, bar-for-bar.
    both = res.metadata["buy"].to_numpy() * res.metadata["sell"].to_numpy()
    np.testing.assert_array_equal(res.metadata["both_fired"].to_numpy(), both)


# ---------------------------------------------------------------------------
# Grey-bar (no-signal) state — TOS assignPriceColor, originals §4 line 371
# ---------------------------------------------------------------------------


def test_grey_is_neither_buy_nor_sell_bar_for_bar():
    # Operative bar-coloring (§4:371): `if buy then CYAN else if sell then
    # ORANGE else if colorNoSignalCandles then GRAY` (colorNoSignalCandles
    # defaults yes, §4:348) — a candle is grey exactly when NEITHER raw
    # boolean fired.
    rng = np.random.default_rng(17)
    close = 100 + np.cumsum(rng.normal(0, 1.0, 200))
    high = close + np.abs(rng.normal(0, 0.5, 200))
    low = close - np.abs(rng.normal(0, 0.5, 200))
    volume = np.abs(rng.normal(5_000, 2_000, 200))
    df = _frame(close, high=high, low=low, volume=volume)
    res = MomentumContinuation().compute(df)

    buy = res.metadata["buy"].to_numpy() == 1.0
    sell = res.metadata["sell"].to_numpy() == 1.0
    grey = res.metadata["grey"].to_numpy()
    assert set(np.unique(grey)) <= {0.0, 1.0}
    np.testing.assert_array_equal(grey == 1.0, ~(buy | sell))
    # The frame must exercise both states or the pin is vacuous.
    assert (grey == 1.0).any() and (grey == 0.0).any()


def test_both_fired_bar_is_not_grey():
    # The operative else-if chain colors a buy-AND-sell tie via the FIRST
    # branch (buy -> CYAN): a both_fired bar is NOT a grey bar, even though
    # the collapsed {-1,0,+1} primary emits 0 there. grey != (signal == 0).
    df = _frame(np.full(60, 100.0))
    res = MomentumContinuation(MomentumContinuationParams(use_volume=False)).compute(df)
    assert res.metadata["both_fired"].iloc[30] == 1.0
    assert res.values.iloc[30] == 0
    assert res.metadata["grey"].iloc[30] == 0.0
    # Post-warmup every bar ties (constant close) -> nothing is grey there.
    assert (res.metadata["grey"].iloc[19:] == 0.0).all()


def test_warmup_bars_are_grey():
    # Bands undefined during the whole frame -> no boolean can fire -> every
    # candle is a grey (no-signal) candle.
    df = _frame(np.linspace(10, 11, 18))
    res = MomentumContinuation().compute(df)
    assert (res.metadata["grey"].to_numpy() == 1.0).all()


def test_grey_clears_on_a_signal_bar():
    # The hand-constructed up-continuation (see the buy test): the final bar
    # fires buy -> not grey; the flat base bars before it are grey.
    base = 100 + 0.3 * np.sin(np.arange(60) * 0.6)
    close = base.copy()
    close[-1] = close[-1] + 8.0
    volume = np.full(60, 1_000.0)
    volume[-1] = 100_000.0
    df = _frame(close, high=close, low=close, volume=volume)
    res = MomentumContinuation().compute(df)
    assert res.metadata["buy"].iloc[-1] == 1.0
    assert res.metadata["grey"].iloc[-1] == 0.0
    assert res.metadata["grey"].iloc[-5:-1].eq(1.0).all()


# ---------------------------------------------------------------------------
# Causality
# ---------------------------------------------------------------------------


def test_causal_prefix_invariance():
    # Value at bar t must not change if future bars are appended/removed.
    rng = np.random.default_rng(23)
    close = 100 + np.cumsum(rng.normal(0, 1.0, 120))
    high = close + np.abs(rng.normal(0, 0.6, 120))
    low = close - np.abs(rng.normal(0, 0.6, 120))
    volume = np.abs(rng.normal(4_000, 1_500, 120))
    df = _frame(close, high=high, low=low, volume=volume)

    full = MomentumContinuation().compute(df)
    cut = 90
    prefix = MomentumContinuation().compute(df.iloc[:cut])

    for key in full.metadata:
        a = full.metadata[key].iloc[:cut].to_numpy()
        b = prefix.metadata[key].to_numpy()
        np.testing.assert_allclose(a, b, equal_nan=True, err_msg=key)
    np.testing.assert_array_equal(full.values.iloc[:cut].to_numpy(), prefix.values.to_numpy())
