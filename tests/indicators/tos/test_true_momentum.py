"""Hand-computed / structural golden-vector tests for the clean-room True Momentum.

Each sub-part of the ThinkScript original (DAILY branch) is exercised: shape and
dtype, a hand-checked value or a structural invariant, and NaN/warmup handling.
The HTF weekly-close path is checked for leak-freedom (no future bar consulted).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos import _primitives as P
from optionsr.indicators.tos.true_momentum import (
    TrueMomentum,
    TrueMomentumParams,
    _weekly_close_causal,
)

# --- fixtures ---------------------------------------------------------------


def _daily_index(n: int, start: str = "2021-01-04") -> pd.DatetimeIndex:
    # business days so ISO weeks group naturally (Mon-Fri).
    return pd.bdate_range(start=start, periods=n)


def _ohlcv(close: np.ndarray, index: pd.DatetimeIndex) -> pd.DataFrame:
    close = np.asarray(close, dtype=float)
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": np.full(len(close), 1000.0),
        },
        index=index,
    )


def _ramp_df(n: int = 260) -> pd.DataFrame:
    idx = _daily_index(n)
    # gently trending + sinusoid so the oscillator moves through its range.
    t = np.arange(n, dtype=float)
    close = 100.0 + 0.05 * t + 5.0 * np.sin(t / 9.0)
    return _ohlcv(close, idx)


# --- core: weekly close leak-freedom ----------------------------------------


def test_weekly_close_is_current_bar_and_prev_week_last():
    # Two full ISO weeks of business days.
    idx = _daily_index(10, start="2021-01-04")  # Mon 2021-01-04 .. Fri 2021-01-15
    close = pd.Series(np.arange(10, dtype=float) + 10.0, index=idx)  # 10..19
    hc, hc_prev = _weekly_close_causal(close, idx)

    # higher_close[t] == close[t] (running last == this bar). No future peek.
    np.testing.assert_allclose(hc.to_numpy(), close.to_numpy())

    # Week 1 = bars 0..4 (10..14), week 2 = bars 5..9 (15..19).
    # During week 1 there is no completed prior week -> NaN.
    assert hc_prev.iloc[:5].isna().all()
    # During week 2, prev-week last close is the LAST close of week 1 = 14.
    np.testing.assert_allclose(hc_prev.iloc[5:].to_numpy(), np.full(5, 14.0))


def test_weekly_close_causal_truncation_no_lookahead():
    # Truncating the series must not change earlier weekly-close values.
    df = _ramp_df(120)
    hc_full, hcp_full = _weekly_close_causal(df["close"], df.index)
    cut = 73
    hc_cut, hcp_cut = _weekly_close_causal(df["close"].iloc[:cut], df.index[:cut])
    np.testing.assert_allclose(hc_cut.to_numpy(), hc_full.iloc[:cut].to_numpy())
    np.testing.assert_allclose(
        np.nan_to_num(hcp_cut.to_numpy(), nan=-1.0),
        np.nan_to_num(hcp_full.iloc[:cut].to_numpy(), nan=-1.0),
    )


# --- core oscillator: tm / tm_signal / spread -------------------------------


def test_tm_matches_weekly_cadence_primitive():
    # A1/A2 and the tm_signal EMA step once per completed ISO WEEK (TOS
    # developing-bar semantics), NOT per daily bar — so TM must equal the shared
    # P.tm_weekly_cadence primitive exactly, never a daily EMA of the weekly delta.
    df = _ramp_df(200)
    res = TrueMomentum().compute(df)
    p = TrueMomentumParams()

    week_id = P.iso_week_id(df.index)
    _, _, _a3, tm_a, sig_a = P.tm_weekly_cadence(
        df["close"].to_numpy(dtype=float), week_id, p.l1, p.l2
    )
    np.testing.assert_allclose(res.metadata["tm"].to_numpy(), tm_a, atol=1e-9, equal_nan=True)
    np.testing.assert_allclose(res.values.to_numpy(), tm_a, atol=1e-9, equal_nan=True)
    np.testing.assert_allclose(
        res.metadata["tm_signal"].to_numpy(), sig_a, atol=1e-9, equal_nan=True
    )
    np.testing.assert_allclose(
        res.metadata["spread"].to_numpy(), (tm_a - sig_a), atol=1e-9, equal_nan=True
    )


def test_tm_bounded_and_midline_on_flat_series():
    # A perfectly flat close -> every weekly Δ == 0 -> A3 == 0 -> TM == 50.
    # The first ISO week has no prior completed week, so TM is NaN there
    # (weekly-cadence warmup); from the seed week on, TM is exactly 50.
    idx = _daily_index(120)
    df = _ohlcv(np.full(120, 100.0), idx)
    res = TrueMomentum().compute(df)
    tm = res.metadata["tm"]
    sig = res.metadata["tm_signal"]
    assert tm.isna().any()  # the warmup week is NaN, not silently filled
    np.testing.assert_allclose(tm.dropna().to_numpy(), 50.0, atol=1e-9)
    np.testing.assert_allclose(sig.dropna().to_numpy(), 50.0, atol=1e-9)
    np.testing.assert_allclose(res.metadata["spread"].dropna().to_numpy(), 0.0, atol=1e-9)


def test_tm_in_zero_to_hundred_range():
    df = _ramp_df(260)
    res = TrueMomentum().compute(df)
    tm = res.values.to_numpy()
    # A3 in [-1, 1] -> TM in [0, 100].
    assert np.nanmin(tm) >= -1e-9
    assert np.nanmax(tm) <= 100.0 + 1e-9


def test_strong_uptrend_pushes_tm_high():
    # Monotonic up -> every delta positive -> A1==A2 -> A3==1 -> TM->100.
    idx = _daily_index(120)
    close = 100.0 + np.arange(120, dtype=float)
    df = _ohlcv(close, idx)
    res = TrueMomentum().compute(df)
    assert res.values.iloc[-1] > 99.0


# --- shape / dtype / metadata surface ---------------------------------------


def test_result_shape_and_all_subparts_present():
    df = _ramp_df(200)
    res = TrueMomentum().compute(df)
    assert res.name == "True Momentum"
    assert len(res.values) == len(df)
    assert res.values.index.equals(df.index)

    required = {
        "tm",
        "tm_signal",
        "spread",
        "higher_close",
        "a1",
        "a2",
        "a3",
        "trend_direction",
        "new_bull_signal",
        "new_bear_signal",
        "cross_up",
        "cross_down",
        "trend_active",
        "caution",
        "bull_double",
        "bear_double",
        "bull_osc_only",
        "bear_osc_only",
        "bullish_override",
        "bearish_override",
        "divergence",
        "bull_div",
        "bear_div",
        "trap",
        "bull_trap",
        "bear_trap",
        "extreme",
        "atr_trail",
        "atr_up",
        "atr_down",
    }
    assert required.issubset(set(res.metadata.keys()))
    for k in required:
        s = res.metadata[k]
        assert isinstance(s, pd.Series), k
        assert len(s) == len(df), k
        assert s.index.equals(df.index), k
        assert np.issubdtype(s.to_numpy().dtype, np.number), k


def test_params_recorded():
    res = TrueMomentum().compute(_ramp_df(120))
    assert res.params["l1"] == 21
    assert res.params["l2"] == 21
    assert res.params["htf"] == "WEEK"
    assert res.params["start_bar"] == max(21, 21) + 25  # == 46


# --- trend_direction machine ------------------------------------------------


def test_trend_direction_ternary_and_warmup_zero():
    df = _ramp_df(220)
    res = TrueMomentum().compute(df)
    td = res.metadata["trend_direction"].to_numpy()
    # values are exactly {-1, 0, 1}
    assert set(np.unique(td)).issubset({-1.0, 0.0, 1.0})
    # before startBar (1-based bn < 46 -> i < 45) trend is forced to 0.
    assert np.all(td[:45] == 0.0)
    # after warmup it must commit to a non-zero direction (latch).
    assert np.all(td[45:] != 0.0)


def test_new_signal_flags_are_subset_of_direction_changes():
    df = _ramp_df(240)
    res = TrueMomentum().compute(df)
    nb = res.metadata["new_bull_signal"].to_numpy().astype(bool)
    ns = res.metadata["new_bear_signal"].to_numpy().astype(bool)
    td = res.metadata["trend_direction"].to_numpy()
    # a new-bull flag implies trend_direction is +1 on that bar.
    assert np.all(td[nb] == 1.0)
    assert np.all(td[ns] == -1.0)
    # mutually exclusive
    assert not np.any(nb & ns)


def test_cross_up_down_match_primitive():
    df = _ramp_df(200)
    res = TrueMomentum().compute(df)
    tm = res.metadata["tm"]
    sig = res.metadata["tm_signal"]
    np.testing.assert_array_equal(
        res.metadata["cross_up"].to_numpy().astype(bool),
        P.crosses_above(tm, sig).to_numpy(),
    )
    np.testing.assert_array_equal(
        res.metadata["cross_down"].to_numpy().astype(bool),
        P.crosses_below(tm, sig).to_numpy(),
    )


# --- spread classifier (TrendActive family) ---------------------------------


def test_caution_definition_matches_ema_only_flags():
    df = _ramp_df(260)
    res = TrueMomentum().compute(df)
    tm = res.metadata["tm"]
    sig = res.metadata["tm_signal"]
    bull_ema_only = (~(tm >= 69)) & (sig >= 69)
    bear_ema_only = (~(tm <= 31)) & (sig <= 31)
    expected = (bull_ema_only | bear_ema_only).to_numpy()
    np.testing.assert_array_equal(res.metadata["caution"].to_numpy().astype(bool), expected)


def test_trend_active_and_bull_double_on_down_then_up_regime():
    # A perfectly-linear ramp saturates the weekly TM at ~100 with no crosses;
    # a regime change (down then a strong up-leg) makes the weekly TM rise THROUGH
    # its signal EMA — a genuine bullish cross that trips TrendActive & bull_double.
    idx = _daily_index(220)
    close = np.concatenate([np.linspace(150.0, 110.0, 90), np.linspace(110.0, 230.0, 130)])
    df = _ohlcv(close, idx)
    res = TrueMomentum().compute(df)
    assert res.metadata["trend_active"].to_numpy().any()
    assert res.metadata["bull_double"].to_numpy().any()


def test_overrides_are_boolean_valued():
    df = _ramp_df(200)
    res = TrueMomentum().compute(df)
    for k in ("bullish_override", "bearish_override", "bull_osc_only", "bear_osc_only"):
        vals = set(np.unique(res.metadata[k].to_numpy()))
        assert vals.issubset({0.0, 1.0}), k


# --- extreme ----------------------------------------------------------------


def test_extreme_signed_state():
    df = _ramp_df(260)
    res = TrueMomentum().compute(df)
    tm = res.metadata["tm"].to_numpy()
    sig = res.metadata["tm_signal"].to_numpy()
    ext = res.metadata["extreme"].to_numpy()
    assert set(np.unique(ext)).issubset({-1.0, 0.0, 1.0})
    # where extreme == 1, both tm>69 and sig>69.
    bull = ext == 1.0
    assert np.all(tm[bull] > 69.0) and np.all(sig[bull] > 69.0)
    bear = ext == -1.0
    assert np.all(tm[bear] < 31.0) and np.all(sig[bear] < 31.0)


def test_strong_uptrend_reaches_bull_extreme():
    idx = _daily_index(160)
    close = 100.0 + np.arange(160, dtype=float)
    df = _ohlcv(close, idx)
    res = TrueMomentum().compute(df)
    assert (res.metadata["extreme"].to_numpy() == 1.0).any()


# --- ATR trailing stop ------------------------------------------------------


def test_atr_trail_matches_primitive_and_up_down_exclusive():
    df = _ramp_df(200)
    res = TrueMomentum().compute(df)
    expected = P.atr_trailing_stop(df["high"], df["close"], df["low"], 10, 3.1)
    np.testing.assert_allclose(res.metadata["atr_trail"].to_numpy(), expected.to_numpy())
    up = res.metadata["atr_up"].to_numpy().astype(bool)
    dn = res.metadata["atr_down"].to_numpy().astype(bool)
    assert not np.any(up & dn)  # can't be above and below the same stop


# --- divergence machine -----------------------------------------------------


def test_divergence_signed_countdown_and_bounds():
    df = _ramp_df(260)
    res = TrueMomentum().compute(df)
    dm = res.metadata["divergence"].to_numpy()
    # divMachine lives in {0} U [100, 100+visible) for bull, mirror for bear.
    p = TrueMomentumParams()
    pos = dm[dm > 0]
    neg = dm[dm < 0]
    if pos.size:
        assert pos.min() >= 100.0
        assert pos.max() < 100.0 + p.label_visible_bars
    if neg.size:
        assert neg.max() <= -100.0
        assert neg.min() > -(100.0 + p.label_visible_bars)


def test_divergence_flags_align_with_machine_arming():
    df = _ramp_df(260)
    res = TrueMomentum().compute(df)
    bd = res.metadata["bull_div"].to_numpy().astype(bool)
    xd = res.metadata["bear_div"].to_numpy().astype(bool)
    dm = res.metadata["divergence"].to_numpy()
    # every bull_div bar arms the machine to exactly +100.
    assert np.all(dm[bd] == 100.0)
    assert np.all(dm[xd] == -100.0)
    # bull and bear divergence never coincide on the same bar.
    assert not np.any(bd & xd)


def test_divergence_warmup_is_neutral():
    df = _ramp_df(120)
    res = TrueMomentum().compute(df)
    # first pivot_strength bars cannot host a confirmed pivot -> no firing.
    s = TrueMomentumParams().pivot_strength
    assert not res.metadata["bull_div"].iloc[: 2 * s].to_numpy().astype(bool).any()
    assert not res.metadata["bear_div"].iloc[: 2 * s].to_numpy().astype(bool).any()


# --- trap machine -----------------------------------------------------------


def test_trap_signed_state_and_label_subset():
    df = _ramp_df(260)
    res = TrueMomentum().compute(df)
    trap = res.metadata["trap"].to_numpy()
    bt = res.metadata["bull_trap"].to_numpy().astype(bool)
    rt = res.metadata["bear_trap"].to_numpy().astype(bool)
    assert set(np.unique(trap)).issubset({-1.0, 0.0, 1.0})
    # a labeled bull trap implies finalActive == 1.
    assert np.all(trap[bt] == 1.0)
    assert np.all(trap[rt] == -1.0)
    assert not np.any(bt & rt)


def test_trap_pure_uptrend_no_bull_trap():
    # Monotonic up: price never closes back below an armed swing high -> no
    # bull trap should ever fire.
    idx = _daily_index(120)
    close = 100.0 + np.arange(120, dtype=float)
    df = _ohlcv(close, idx)
    res = TrueMomentum().compute(df)
    assert not res.metadata["bull_trap"].to_numpy().astype(bool).any()


# --- global causality (truncation invariance) -------------------------------


def test_truncation_invariance_core_and_state():
    df = _ramp_df(180)
    full = TrueMomentum().compute(df)
    cut = 121
    part = TrueMomentum().compute(df.iloc[:cut])
    for key in ("tm", "tm_signal", "spread", "trend_direction", "divergence", "trap"):
        a = full.metadata[key].iloc[:cut].to_numpy()
        b = part.metadata[key].to_numpy()
        np.testing.assert_allclose(
            np.nan_to_num(a, nan=-7.0), np.nan_to_num(b, nan=-7.0), atol=1e-9, err_msg=key
        )


def test_positional_index_fallback_runs():
    # No DatetimeIndex -> each bar treated as its own "week"; must still run.
    n = 120
    close = 100.0 + 0.1 * np.arange(n) + np.sin(np.arange(n) / 7.0)
    df = pd.DataFrame(
        {
            "open": close,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": np.full(n, 1.0),
        }
    )
    res = TrueMomentum().compute(df)
    assert len(res.values) == n
    assert res.values.notna().any()


def test_missing_columns_raises():
    df = pd.DataFrame({"close": [1.0, 2.0, 3.0]})
    with pytest.raises(ValueError):
        TrueMomentum().compute(df)
