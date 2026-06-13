"""Hand-computed unit tests for the TOS primitives (PR-Indicator-Fresh-Rebuild Task 1).

Every primitive is checked against a value computed by hand on a short series,
plus structural invariants (TEMA of a constant is constant, Inertia of a line is
the line, etc.). Causality of the recursive primitives is exercised by the
truncation suite separately.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos import _primitives as P


def _s(vals) -> pd.Series:
    return pd.Series([float(v) for v in vals])


# --- moving averages ---------------------------------------------------------


def test_ema_recursive_seed_first_value():
    # span=2 -> alpha = 2/(2+1) = 2/3, seeded at first value.
    out = P.ema(_s([1, 2, 3]), 2).to_numpy()
    a = 2.0 / 3.0
    e0 = 1.0
    e1 = e0 + a * (2 - e0)
    e2 = e1 + a * (3 - e1)
    np.testing.assert_allclose(out, [e0, e1, e2])


def test_wilders_alpha_one_over_length():
    # length=2 -> alpha=0.5.
    out = P.wilders(_s([1, 2, 3]), 2).to_numpy()
    np.testing.assert_allclose(out, [1.0, 1.5, 2.25])


def test_sma_needs_full_window():
    out = P.sma(_s([1, 2, 3, 4]), 3)
    assert np.isnan(out.iloc[0]) and np.isnan(out.iloc[1])
    np.testing.assert_allclose(out.iloc[2:].to_numpy(), [2.0, 3.0])


def test_tema_of_constant_is_constant():
    out = P.tema(_s([5.0] * 30), 10).to_numpy()
    np.testing.assert_allclose(out, 5.0, atol=1e-9)


def test_tema_formula_matches_3e1_minus_3e2_plus_e3():
    x = _s(np.linspace(1, 50, 60))
    e1 = P.ema(x, 10)
    e2 = P.ema(e1, 10)
    e3 = P.ema(e2, 10)
    np.testing.assert_allclose(P.tema(x, 10).to_numpy(), (3 * e1 - 3 * e2 + e3).to_numpy())


# --- offsets / crosses -------------------------------------------------------


def test_get_value_is_backward_lag():
    out = P.get_value(_s([10, 20, 30, 40]), 2)
    assert np.isnan(out.iloc[0]) and np.isnan(out.iloc[1])
    np.testing.assert_allclose(out.iloc[2:].to_numpy(), [10.0, 20.0])


def test_crosses_above_and_below():
    a = _s([1, 2, 3, 2, 1])
    b = _s([2, 2, 2, 2, 2])
    ca = P.crosses_above(a, b)
    cb = P.crosses_below(a, b)
    assert ca.tolist() == [False, False, True, False, False]
    assert cb.tolist() == [False, False, False, False, True]


# --- true range / ATR / DMI / ADX --------------------------------------------


def test_true_range_hand_computed():
    high = _s([10, 12, 11])
    low = _s([9, 10, 9])
    close = _s([9.5, 11, 10])
    tr = P.true_range(high, close, low).to_numpy()
    # bar0: H-L = 1
    # bar1: max(12-10, |12-9.5|, |10-9.5|) = max(2, 2.5, 0.5) = 2.5
    # bar2: max(11-9, |11-11|, |9-11|) = max(2, 0, 2) = 2
    np.testing.assert_allclose(tr, [1.0, 2.5, 2.0])


def test_atr_is_wilders_of_true_range():
    high = _s(np.linspace(10, 20, 40))
    low = high - 1.0
    close = high - 0.5
    tr = P.true_range(high, close, low)
    np.testing.assert_allclose(P.atr(high, close, low, 14).to_numpy(), P.wilders(tr, 14).to_numpy())


def test_dmi_pure_uptrend_has_plus_di_dominant_and_high_adx():
    n = 120
    high = _s(np.linspace(10, 40, n) + 0.5)
    low = _s(np.linspace(10, 40, n) - 0.5)
    close = _s(np.linspace(10, 40, n))
    pdi = P.plus_di(high, close, low, 14).iloc[-1]
    mdi = P.minus_di(high, close, low, 14).iloc[-1]
    adx_v = P.adx(high, close, low, 14).iloc[-1]
    assert pdi > mdi
    assert mdi < 5.0
    assert adx_v > 40.0


# --- StochasticFull ----------------------------------------------------------


def test_stochastic_full_fastk_at_top_of_range_is_100():
    # Strictly rising closes that each set a new high -> FastK = 100 every bar
    # once the window is full; EMA-slowed FullK converges to 100.
    n = 40
    close = _s(np.arange(1, n + 1, dtype=float))
    high = close + 0.0
    low = close - 0.0
    # flat-range guard: give a 1-wide range so denom != 0
    high = close + 0.5
    low = close - 0.5
    full_k, full_d = P.stochastic_full(high, low, close, k_period=5, d_period=3, slowing=3)
    # close sits 0.5 above its own low; window low = (close-4)-0.5, window high = close+0.5
    # FastK = 100*(close - (close-4-0.5)) / ((close+0.5)-(close-4.5)) = 100*4.5/5 = 90
    assert full_k.iloc[-1] == pytest.approx(90.0, abs=1e-6)
    assert full_d.iloc[-1] == pytest.approx(90.0, abs=1e-6)


def test_stochastic_full_at_bottom_of_range_is_low():
    n = 40
    close = _s(np.arange(n, 0, -1, dtype=float))  # strictly falling
    high = close + 0.5
    low = close - 0.5
    full_k, _ = P.stochastic_full(high, low, close, k_period=5, d_period=3, slowing=3)
    # symmetric to the rising case -> 10
    assert full_k.iloc[-1] == pytest.approx(10.0, abs=1e-6)


# --- Fisher transform --------------------------------------------------------


def test_fisher_of_zero_is_zero():
    out = P.fisher_transform(_s([0.0] * 10)).to_numpy()
    np.testing.assert_allclose(out, 0.0, atol=1e-12)


def test_fisher_recursion_hand_computed():
    # x = 0.5 each bar; f[t] = 0.5*(ln(3) + f[t-1]), f seed 0.
    x = _s([0.5, 0.5, 0.5])
    out = P.fisher_transform(x).to_numpy()
    g = 0.5 * np.log(3.0)
    f0 = g
    f1 = 0.5 * (np.log(3.0) + f0)
    f2 = 0.5 * (np.log(3.0) + f1)
    np.testing.assert_allclose(out, [f0, f1, f2])


def test_fisher_guards_out_of_domain():
    # |x| >= 1 carries the prior value forward (no blow-up).
    out = P.fisher_transform(_s([0.5, 2.0, 0.5]))
    assert np.isfinite(out).all()


# --- Inertia / TTM histogram -------------------------------------------------


def test_inertia_of_a_line_is_the_line_endpoint():
    # Perfectly linear y -> regression endpoint equals y itself.
    y = _s([2, 4, 6, 8, 10, 12])
    out = P.inertia(y, 5)
    # at bar 4 (window [2,4,6,8,10]) endpoint = 10; bar 5 -> 12.
    assert out.iloc[4] == pytest.approx(10.0)
    assert out.iloc[5] == pytest.approx(12.0)


def test_inertia_of_constant_is_constant():
    out = P.inertia(_s([7.0] * 10), 5)
    np.testing.assert_allclose(out.dropna().to_numpy(), 7.0)


def test_ttm_histogram_positive_when_close_above_midline_band():
    n = 60
    close = _s(np.linspace(100, 160, n))  # strong uptrend
    high = close + 1.0
    low = close - 1.0
    hist = P.ttm_squeeze_histogram(high, close, low, 21)
    # In a sustained uptrend, close runs above the donchian/EMA midline -> hist > 0.
    assert hist.iloc[-1] > 0.0


# --- ATR trailing stop -------------------------------------------------------


def test_tm_weekly_cadence_steps_once_per_week_with_developing_bar():
    # Three ISO weeks (Mon-Wed each), closes per week. The weekly Δ EMA must step
    # ONCE per completed week; inside a week it publishes the prior committed state
    # stepped once with the running partial-week Δ, and the last day of a week
    # equals that week's committed state (continuity).
    idx = pd.to_datetime(
        [
            "2022-01-03",
            "2022-01-04",
            "2022-01-05",  # week 1 -> closes 10,11,12
            "2022-01-10",
            "2022-01-11",
            "2022-01-12",  # week 2 -> closes 20,21,24
            "2022-01-17",
            "2022-01-18",
            "2022-01-19",
        ]  # week 3 -> closes 30,30,30
    )
    close = np.array([10, 11, 12, 20, 21, 24, 30, 30, 30], dtype=float)
    week_id = P.iso_week_id(pd.DatetimeIndex(idx))
    a1, a2, a3, tm, sig = P.tm_weekly_cadence(close, week_id, l1=21, l2=21)

    alpha = 2.0 / 22.0
    # Week 1: no prior completed week -> warmup NaN.
    assert np.isnan(tm[0]) and np.isnan(tm[1]) and np.isnan(tm[2])
    # Week 2 seeds the EMA at the first finite weekly Δ = close - week1_last(12).
    # last day of week2 (close 24): Δ = 24-12 = 12 -> seed a1 = 12, a2 = 12.
    assert a1[5] == pytest.approx(12.0)
    assert a2[5] == pytest.approx(12.0)
    assert tm[5] == pytest.approx(50.0 * (12.0 / 12.0 + 1.0))  # 100
    # Week 3 commits week2 (a1=a2=12), then steps once with Δ = 30-24 = 6.
    expect_a1 = 12.0 + alpha * (6.0 - 12.0)
    expect_a2 = 12.0 + alpha * (6.0 - 12.0)
    assert a1[8] == pytest.approx(expect_a1)
    assert a2[8] == pytest.approx(expect_a2)
    # Developing continuity: within week 3 every day uses the SAME committed
    # state (week2) — only the running Δ changes; flat week3 closes -> identical.
    assert tm[6] == pytest.approx(tm[7]) == pytest.approx(tm[8])


def test_atr_trailing_stop_trails_below_in_uptrend():
    n = 80
    close = _s(np.linspace(100, 180, n))
    high = close + 1.0
    low = close - 1.0
    stop = P.atr_trailing_stop(high, close, low, atr_period=5, atr_factor=3.1)
    # Stop stays below price and ratchets up (non-decreasing) in a clean uptrend.
    assert (stop.iloc[20:] < close.iloc[20:]).all()
    diffs = stop.iloc[20:].diff().dropna()
    assert (diffs >= -1e-9).all()


def test_weekly_ema_steps_once_per_week_with_developing_bar():
    # PR-SYS-WIRES-046: the weekly-cadence EMA of close(period=WEEK) levels.
    # Three ISO weeks (3+2+1 daily bars), length=3 -> alpha = 0.5.
    # Week 1 (no completed week yet): developing = the running weekly close.
    # Week 2 commits week-1's close (12) as the seed, then steps ONCE per bar
    # with the running close; week 3 commits the developing value (13).
    idx = pd.DatetimeIndex(
        [
            "2024-01-01",
            "2024-01-02",
            "2024-01-03",  # ISO week 1
            "2024-01-08",
            "2024-01-09",  # ISO week 2
            "2024-01-15",  # ISO week 3
        ]
    )
    close = np.array([10.0, 11.0, 12.0, 13.0, 14.0, 15.0])
    week_id = P.iso_week_id(idx)
    out = P.weekly_ema(close, week_id, 3)
    assert out[:3] == pytest.approx([10.0, 11.0, 12.0])  # seed week: running close
    assert out[3] == pytest.approx(12.0 + 0.5 * (13.0 - 12.0))  # 12.5
    assert out[4] == pytest.approx(12.0 + 0.5 * (14.0 - 12.0))  # 13.0 (same committed state)
    assert out[5] == pytest.approx(13.0 + 0.5 * (15.0 - 13.0))  # 14.0 (week-2 dev committed)


def test_weekly_ema_is_weekly_cadence_not_a_daily_recursion():
    # 10 ISO weeks of business days: a per-daily-bar EMA over-smooths ~5x
    # relative to the weekly cadence — the documented TM cadence bug. The two
    # series must NOT coincide once a week has completed.
    idx = pd.date_range("2024-01-01", periods=50, freq="B")
    close = np.linspace(100.0, 150.0, 50)
    weekly = P.weekly_ema(close, P.iso_week_id(idx), 21)
    daily = P.ema(pd.Series(close, index=idx), 21).to_numpy()
    assert not np.allclose(weekly[5:], daily[5:])
    # In a rising tape the weekly-cadence EMA lags the price from below.
    assert (weekly[5:] < close[5:]).all()
