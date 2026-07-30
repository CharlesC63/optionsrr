"""Hermetic tests for the LOCK-027 canonical study gate (``lib/afml/gates.py``).

Golden, hand-computed fixtures for every primitive — no network, deterministic:
Benjamini-Hochberg, the drift-null binomial, Newey-West HAC t, the Wilson
interval + paper-protocol kill, and the Stage-A / Stage-B / delta-1 verdicts
(minBTL/UNDERPOWERED, constant-edge N/A-by-design, √(events/yr) annualization).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from optionsr.lib.afml import gates as g

# --- Benjamini-Hochberg FDR (LOCK-027 §1c) -----------------------------------


class TestBenjaminiHochberg:
    def test_step_up_golden(self):
        # q=0.10, m=4 -> thresholds 0.025/0.05/0.075/0.10; largest k with p<=thresh
        # is k=3 (p=0.04<=0.075), so ranks 1..3 reject, the 0.20 does not.
        rej = g.benjamini_hochberg([0.001, 0.008, 0.04, 0.20], 0.10)
        assert rej.tolist() == [True, True, True, False]

    def test_step_up_recovers_earlier_below_threshold(self):
        # 0.05 fails its own threshold but a later p passes -> step-up rejects all
        # up to the largest passing rank.
        rej = g.benjamini_hochberg([0.001, 0.05, 0.005, 0.009], 0.10)
        assert rej.tolist() == [True, True, True, True]

    def test_nonfinite_excluded_from_family(self):
        # NaN cells neither reject nor inflate m; m=2 -> thresholds 0.05/0.10.
        rej = g.benjamini_hochberg([0.001, np.nan, 0.30], 0.10)
        assert rej.tolist() == [True, False, False]

    def test_none_reject_when_all_large(self):
        assert not g.benjamini_hochberg([0.5, 0.6, 0.7], 0.10).any()


# --- drift-null binomial (LOCK-027 §1a) --------------------------------------


class TestDriftNull:
    def test_drift_null_prob(self):
        assert g.drift_null_prob([1.0, -1.0, 2.0, -3.0, 0.0, 4.0]) == pytest.approx(0.5)
        assert g.drift_null_prob([]) == 0.5  # empty -> coin flip

    def test_binomial_vs_drift_golden(self):
        # 3/3 wins: P(X>=3 | p0) = p0^3. vs 0.5 -> 0.125; vs 0.8 -> 0.512.
        s_half = g.stage_a_screen([0.01, 0.02, 0.03], drift_null=0.5, path_ic=0.0, nw_lag=0)
        assert s_half.binom_p == pytest.approx(0.125)
        assert s_half.binom_p_vs_half == pytest.approx(0.125)
        s_drift = g.stage_a_screen([0.01, 0.02, 0.03], drift_null=0.8, path_ic=0.0, nw_lag=0)
        assert s_drift.binom_p == pytest.approx(0.8**3)
        # a drift tape makes the SAME wins less significant than the 0.5 null
        assert s_drift.binom_p > s_drift.binom_p_vs_half


# --- Newey-West HAC t (LOCK-027 §1b) -----------------------------------------


class TestNeweyWest:
    def test_lag0_matches_population_t(self):
        # x=[1,2,3,4]: mean 2.5, gamma0=1.25, se=sqrt(1.25/4) -> t=4.4721
        assert g.newey_west_tstat([1, 2, 3, 4], 0) == pytest.approx(2.5 / math.sqrt(1.25 / 4))

    def test_lag1_bartlett_golden(self):
        # gamma1=0.3125, weight=0.5 -> lrv=1.5625, se=0.625, t=2.5/0.625=4.0
        assert g.newey_west_tstat([1, 2, 3, 4], 1) == pytest.approx(4.0)

    def test_zero_variance_is_nan(self):
        assert math.isnan(g.newey_west_tstat([2.0, 2.0, 2.0], 0))

    def test_max_overlapping_holds(self):
        # events at 0,1,2 within hold_bars=3 -> event 0 has {1,2} following = 2
        assert g.max_overlapping_holds([0, 1, 2, 10, 11], 3) == 2
        assert g.max_overlapping_holds([0, 5, 10], 3) == 0  # never overlap
        assert g.max_overlapping_holds([3], 5) == 0  # single event


# --- Wilson interval + paper protocol (LOCK-027 §5) --------------------------


class TestWilsonAndPaperProtocol:
    def test_two_sided_interval_golden(self):
        # The general two-sided interval (z=Φ⁻¹(0.90)=1.2816) — NOT what the kill rule uses.
        lo, hi = g.wilson_score_interval(30, 50, 0.80)
        assert lo == pytest.approx(0.5094, abs=1e-3)
        assert hi == pytest.approx(0.6843, abs=1e-3)

    def test_one_sided_upper_bound_golden(self):
        # LOCK-027 §5 "Wilson 80% upper bound" = one-sided (z=Φ⁻¹(0.80)=0.8416).
        assert g.wilson_upper_bound(30, 50, 0.80) == pytest.approx(0.6565, abs=1e-3)
        # the kill rule reads the one-sided bound, NOT the two-sided edge
        assert g.paper_protocol_kill(30, 50)["wilson_upper"] == pytest.approx(0.6565, abs=1e-3)

    def test_calibration_reproduces_audit_finding5(self):
        # Exact-binomial: one-sided 80% upper-bound kill at N=50 -> false-kill ~5.7%
        # on a true 60% edge, null-kill ~44.5% on a true 50% (LOCK-027 §5 / Finding 5).
        from scipy.stats import binom

        def false_kill(p_true: float, n: int = 50, floor: float = 0.55) -> float:
            ks = np.arange(n + 1)
            up = np.array([g.wilson_upper_bound(int(k), n, 0.80) for k in ks])
            return float(binom.pmf(ks, n, p_true)[up < floor].sum())

        assert false_kill(0.60) == pytest.approx(0.057, abs=0.005)
        assert false_kill(0.50) == pytest.approx(0.445, abs=0.01)

    def test_kill_when_wilson_upper_below_floor(self):
        # 22/50 (44%): one-sided upper ~0.4995 < 0.55 -> kill
        k = g.paper_protocol_kill(22, 50)
        assert k["wilson_upper"] < 0.55 and k["kill_hit_rate"] and k["kill"]

    def test_no_kill_on_borderline_56pct(self):
        # 28/50 (56%): one-sided upper ~0.6178 >= 0.55 -> survives
        k = g.paper_protocol_kill(28, 50)
        assert not k["kill_hit_rate"] and not k["kill"]

    def test_cum_net_kill_only_at_n100(self):
        assert g.paper_protocol_kill(60, 100, cum_net=-5.0)["kill_cum_net"]
        assert not g.paper_protocol_kill(30, 50, cum_net=-5.0)["kill_cum_net"]  # n<100


# --- Stage-A screen conjunction (LOCK-027 §1) --------------------------------


class TestStageAScreen:
    def test_path_ic_is_diagnostic_not_gating(self):
        # 40 events, strong effect + significance, but path_ic far below the old
        # 0.04 bar -> still crit_n & crit_economic (IC no longer gates).
        rng = np.random.default_rng(0)
        net = rng.normal(0.0005, 0.0003, 40)  # mean ~5bp, tight -> high t
        s = g.stage_a_screen(net, drift_null=0.5, path_ic=-0.014, nw_lag=0)
        assert s.crit_n and s.crit_economic
        assert s.path_ic == pytest.approx(-0.014)  # carried, reported, not gating

    def test_economic_floor_kills_trivial_effect(self):
        # mean ~0.05 bp (< 1 bp floor) -> crit_economic False even if significant
        s = g.stage_a_screen(np.full(40, 5e-6) + 1e-9, drift_null=0.5, path_ic=0.5, nw_lag=0)
        assert not s.crit_economic

    def test_finalize_grid_requires_all_three(self):
        df = pd.DataFrame(
            {
                "binom_p": [0.001, 0.001, 0.30],
                "crit_n": [True, True, True],
                "crit_economic": [True, False, True],
            }
        )
        out = g.finalize_stage_a_grid(df, q=0.10)
        # row0: passes BH + economic -> passed; row1: economic False -> fail;
        # row2: p=0.30 fails BH -> fail.
        assert out["passed"].tolist() == [True, False, False]


# --- Stage-B gate: minBTL / UNDERPOWERED / N-A-by-design / annualization -----


def _times(n: int, years: float = 2.0) -> pd.Series:
    return pd.Series(pd.date_range("2024-06-03", periods=n, freq=f"{years * 365.25 / n}D"))


class TestStageBGate:
    def test_underpowered_at_huge_trial_count(self):
        # N_study=844 over ~2yr is structurally underpowered (bracket^2 ~ 10yr).
        r = g.stage_b_gate(
            net_pnls=np.random.default_rng(1).normal(0.001, 0.01, 40),
            edges=np.arange(40.0),
            event_times=_times(40),
            n_study=844,
        )
        assert r.verdict == "UNDERPOWERED" and not r.advanced and r.underpowered
        assert r.min_btl_events > r.n_events

    def test_constant_edge_is_na_by_design_and_can_advance(self):
        # Powered (N=2), constant edge -> AUC/IC N/A-by-design (not NaN->FAIL);
        # strong economics -> ADVANCE despite undefined AUC/IC.
        rng = np.random.default_rng(2)
        net = rng.normal(0.02, 0.01, 200)
        r = g.stage_b_gate(
            net_pnls=net, edges=np.full(200, 1.0), event_times=_times(200, 4.0), n_study=2
        )
        assert r.auc_na_by_design and r.path_ic_na_by_design
        assert math.isnan(r.auc) and math.isnan(r.path_ic)
        assert r.verdict == "ADVANCE" and r.advanced

    def test_annualization_is_hac_on_the_calendar_day_series(self):
        """D1 RE-MEASUREMENT of ``test_annualization_uses_events_per_year_not_252``.

        WHAT CHANGED. Before D1 this test pinned the identity
        ``net_sharpe / sharpe_legacy252 == sqrt(events_per_year / 252)``, which
        held because BOTH columns were ``mean/std`` on the PER-EVENT series and
        differed only by the annualization factor. D1.1/D1.2 moved ``net_sharpe``
        onto the calendar-day-aggregated series with a Newey-West long-run
        variance, so that identity is deliberately gone: the two columns no
        longer share a denominator.

        WHY. The old identity could not distinguish a correctly-sized statistic
        from a badly-sized one — it is true for any ``epy`` whatsoever, including
        the ~7 300 events/year the fund's own 20-legs-per-session geometry
        produces. Measured on pure noise at that geometry, the pre-D1 statistic
        had a null standard deviation of 7.47 where 1.00 is correctly sized.

        WHAT IS PINNED NOW. The three columns' exact definitions, recomputed
        independently in this test, plus the published concurrency ratio. On this
        fixture there is one event per trade date, so the aggregation is a
        cardinality no-op and the whole move is the HAC denominator: the
        deflation ``net_sharpe / sharpe_legacy252`` is 0.7157, i.e. the ramp-free
        Gaussian draw's long-run variance is ~2x its plain variance at ``L = 42``.
        """
        net = np.random.default_rng(3).normal(0.001, 0.01, 144)
        times = _times(144, 2.0)
        r = g.stage_b_gate(net_pnls=net, edges=np.arange(144.0), event_times=times, n_study=2)

        # events_per_year is UNCHANGED by D1 -- it still measures the per-event
        # series and it still feeds the minBTL span precondition.
        assert r.events_per_year == pytest.approx(72.0, rel=0.02)  # 144 / 2yr

        # One event per trade date on this fixture -> aggregation is a no-op in
        # cardinality, and the trade-date rate matches the event rate.
        assert r.calendar_aggregated is True
        assert r.n_trade_dates == 144
        assert r.trade_dates_per_year == pytest.approx(72.0, rel=0.02)
        assert r.h_max == g.DEFAULT_H_MAX_TRADING_DAYS  # nothing declared
        assert r.h_max_declared is False
        assert r.hac_lag == 2 * g.DEFAULT_H_MAX_TRADING_DAYS

        agg = g.calendar_day_aggregate(net, times)
        daily = agg.daily_pnl

        # D1.2 exactly: sqrt(trade_dates_per_year) * mean(daily) / sqrt(LRV),
        # expressed through the module's own newey_west_tstat.
        assert r.net_sharpe == pytest.approx(
            g.newey_west_tstat(daily, r.hac_lag) * math.sqrt(r.trade_dates_per_year / daily.size),
            rel=1e-12,
        )
        # D1.1: the legacy column is plain sqrt(252) on the SAME daily series.
        assert r.sharpe_legacy252 == pytest.approx(
            daily.mean() / daily.std(ddof=1) * math.sqrt(g.TRADING_DAYS_YEAR), rel=1e-12
        )
        # D1.5: the naive per-event sqrt(events/yr) reading survives as a
        # published diagnostic and still carries the OLD identity against the
        # per-event sqrt(252) column.
        assert r.sharpe_naive_events == pytest.approx(
            net.mean() / net.std(ddof=1) * math.sqrt(r.events_per_year), rel=1e-12
        )
        assert r.sharpe_naive_events / (
            net.mean() / net.std(ddof=1) * math.sqrt(g.TRADING_DAYS_YEAR)
        ) == pytest.approx(math.sqrt(r.events_per_year / g.TRADING_DAYS_YEAR), rel=1e-6)
        # D1.5: the published ratio is naive / HAC.
        assert r.concurrency_ratio == pytest.approx(r.sharpe_naive_events / r.net_sharpe, rel=1e-12)
        # Measured values, so a silent change of denominator cannot ship green.
        assert r.net_sharpe == pytest.approx(1.2389, abs=1e-4)
        assert r.sharpe_naive_events == pytest.approx(0.9284, abs=1e-4)
        assert r.concurrency_ratio == pytest.approx(0.7494, abs=1e-4)
        assert r.net_sharpe / r.sharpe_legacy252 == pytest.approx(0.7157, abs=1e-4)

    def test_n_below_30_is_underpowered_not_fail(self):
        r = g.stage_b_gate(
            net_pnls=np.random.default_rng(4).normal(0.01, 0.01, 20),
            edges=np.arange(20.0),
            event_times=_times(20),
            n_study=2,
        )
        assert r.verdict == "UNDERPOWERED" and not r.advanced


# --- Delta-1 OOS verdict (LOCK-027 §2/§3/§4) ---------------------------------


class TestDelta1Verdict:
    def test_survive_when_powered_and_significant(self):
        net = np.random.default_rng(5).normal(0.004, 0.001, 200)  # strong edge
        v = g.delta1_oos_verdict(
            net_stopfill=net, binom_p=0.001, event_times=_times(200, 4.0), n_trials=2
        )
        assert not v.underpowered and v.crit_binom and v.crit_delta1
        assert v.verdict == "SURVIVE"

    def test_fail_when_binomial_not_significant(self):
        net = np.random.default_rng(6).normal(0.004, 0.001, 200)
        v = g.delta1_oos_verdict(
            net_stopfill=net, binom_p=0.40, event_times=_times(200, 4.0), n_trials=2
        )
        assert not v.crit_binom and v.verdict == "FAIL"

    def test_underpowered_few_events(self):
        net = np.random.default_rng(7).normal(0.004, 0.001, 20)
        v = g.delta1_oos_verdict(
            net_stopfill=net, binom_p=0.001, event_times=_times(20), n_trials=2
        )
        assert v.underpowered and v.verdict == "UNDERPOWERED"

    def test_handles_constant_pnl(self):
        # Smoke #3 regression (CAMP-3da2033600d24256): when the iron-condor sim
        # produces identical PnL across all trades, std==0 -> DSR=NaN; the gate
        # must produce a verdict rather than crash inside deflated_sharpe.
        arr = np.full(60, 5.0)  # 60 identical wins -> zero variance
        v = g.delta1_oos_verdict(net_stopfill=arr, binom_p=0.5, event_times=None, n_trials=10)
        # DSR=NaN -> crit_delta1 False; n=60>=30 but min-BTL may still gate.
        assert v.verdict in ("FAIL", "UNDERPOWERED")
        assert math.isnan(v.dsr)


# --- D1 (STAGED LOCK-027 amendment 001): calendar-day aggregation + HAC size --


class TestCalendarDayAggregate:
    """D1.1 — same-day cross-sectional concurrency is handled by SUMMATION."""

    def test_sums_events_sharing_a_trade_date(self):
        times = pd.Series(pd.to_datetime(["2024-01-02", "2024-01-02", "2024-01-03"]))
        agg = g.calendar_day_aggregate([1.0, 2.0, 5.0], times)
        assert agg.aggregated is True
        assert agg.n_events == 3
        assert agg.n_trade_dates == 2
        assert agg.daily_pnl.tolist() == [3.0, 5.0]

    def test_intraday_timestamps_collapse_onto_one_session(self):
        times = pd.Series(pd.to_datetime(["2024-01-02 09:31", "2024-01-02 15:59"]))
        agg = g.calendar_day_aggregate([1.0, 4.0], times)
        assert agg.n_trade_dates == 1 and agg.daily_pnl.tolist() == [5.0]

    def test_non_finite_pnl_rows_are_dropped_before_grouping(self):
        times = pd.Series(pd.to_datetime(["2024-01-02", "2024-01-02", "2024-01-03"]))
        agg = g.calendar_day_aggregate([1.0, float("nan"), 5.0], times)
        assert agg.n_events == 2 and agg.daily_pnl.tolist() == [1.0, 5.0]

    def test_missing_event_times_reports_the_degradation_rather_than_guessing(self):
        agg = g.calendar_day_aggregate([1.0, 2.0, 3.0], None)
        assert agg.aggregated is False
        assert agg.n_trade_dates == agg.n_events == 3
        assert agg.trade_dates_per_year == g.TRADING_DAYS_YEAR

    def test_length_mismatch_reports_the_degradation(self):
        times = pd.Series(pd.to_datetime(["2024-01-02"]))
        agg = g.calendar_day_aggregate([1.0, 2.0], times)
        assert agg.aggregated is False and agg.n_trade_dates == 2

    def test_unparseable_trade_date_reports_the_degradation(self):
        # An NaT must not silently drop a row or mis-bucket it into a NaN key.
        times = pd.Series(["2024-01-02", "not-a-date"])
        agg = g.calendar_day_aggregate([1.0, 2.0], times)
        assert agg.aggregated is False and agg.n_trade_dates == 2

    def test_trade_dates_per_year_is_the_measured_rate(self):
        times = pd.Series(pd.date_range("2024-01-01", periods=100, freq="D"))
        agg = g.calendar_day_aggregate(np.ones(100), times)
        # 100 dates spanning 99 days -> 100 / (99/365.25).
        assert agg.trade_dates_per_year == pytest.approx(100.0 / (99.0 / 365.25), rel=1e-9)


class TestHacBandwidthResolution:
    """D1.3 — the H_max default is EXPLICIT, published, and fails closed."""

    def test_default_is_used_when_nothing_is_declared(self):
        assert g.resolve_hac_bandwidth(None) == (g.DEFAULT_H_MAX_TRADING_DAYS, 42)

    def test_default_value_is_pinned(self):
        # Chosen by the minimax null-sd measurement in the constant's own
        # docstring, over true holds 1..42 trading days (the span of the four
        # holding-period books). Moving it is a methodology change and must
        # re-publish that measurement.
        assert g.DEFAULT_H_MAX_TRADING_DAYS == 21

    def test_declared_value_wins_and_sets_L_to_twice_itself(self):
        assert g.resolve_hac_bandwidth(5) == (5, 10)

    def test_nonsense_declaration_fails_closed(self):
        with pytest.raises(ValueError, match="positive number of TRADING DAYS"):
            g.resolve_hac_bandwidth(0)
        with pytest.raises(ValueError, match="positive number of TRADING DAYS"):
            g.resolve_hac_bandwidth(-3)

    def test_the_gate_publishes_which_of_the_two_it_used(self):
        net = np.random.default_rng(11).normal(0.001, 0.01, 200)
        times = _times(200, 4.0)
        default = g.stage_b_gate(net_pnls=net, edges=np.arange(200.0), event_times=times, n_study=2)
        declared = g.stage_b_gate(
            net_pnls=net, edges=np.arange(200.0), event_times=times, n_study=2, h_max=5
        )
        assert default.h_max_declared is False and default.hac_lag == 42
        assert declared.h_max_declared is True and declared.h_max == 5 and declared.hac_lag == 10


class TestHacAnnualizedSharpe:
    """D1.2 — the statistic is newey_west_tstat, re-scaled. Nothing new is coded."""

    def test_reduces_to_the_plain_annualized_sharpe_at_lag_zero(self):
        x = np.random.default_rng(12).normal(0.001, 0.01, 300)
        # lag 0 -> LRV == gamma0 (population variance), so the HAC Sharpe is the
        # plain mean/std(ddof=0) annualization.
        expected = x.mean() / x.std(ddof=0) * math.sqrt(252.0)
        assert g.hac_annualized_sharpe(x, 0, 252.0) == pytest.approx(expected, rel=1e-12)

    def test_is_newey_west_tstat_rescaled(self):
        x = np.random.default_rng(13).normal(0.001, 0.01, 300)
        assert g.hac_annualized_sharpe(x, 42, 252.0) == pytest.approx(
            g.newey_west_tstat(x, 42) * math.sqrt(252.0 / 300.0), rel=1e-12
        )

    def test_positive_serial_correlation_shrinks_the_statistic(self):
        rng = np.random.default_rng(14)
        shocks = rng.normal(0.0, 0.01, 400)
        # 5-day overlapping holds -> a strongly positively autocorrelated series.
        overlapping = np.convolve(shocks, np.ones(5), mode="valid") + 0.002
        plain = overlapping.mean() / overlapping.std(ddof=0) * math.sqrt(252.0)
        hac = g.hac_annualized_sharpe(overlapping, 10, 252.0)
        assert abs(hac) < abs(plain)

    def test_nan_on_degenerate_input(self):
        assert math.isnan(g.hac_annualized_sharpe([1.0], 4, 252.0))
        assert math.isnan(g.hac_annualized_sharpe(np.full(50, 3.0), 4, 252.0))


class TestD1RoutesFewTradeDatesToUnderpowered:
    """D1.4 consequence — too few DISTINCT SESSIONS is a refusal, not a FAIL.

    ``dsr.deflated_sharpe`` requires ``T >= 30`` and now receives the daily
    series, so a campaign with plenty of events crammed onto a handful of
    sessions has no computable DSR. That must route to UNDERPOWERED (reported,
    no cemetery row) exactly as too-few-events already does, and must NOT fall
    through to FAIL via the non-finite DSR.
    """

    @staticmethod
    def _four_sessions(n_per_day: int = 25) -> tuple[list[float], pd.Series]:
        rng = np.random.default_rng(15)
        days = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"])
        pnl = rng.normal(0.01, 0.001, 4 * n_per_day).tolist()
        times = pd.Series([d for d in days for _ in range(n_per_day)])
        return pnl, times

    def test_delta1_is_underpowered_not_fail(self):
        pnl, times = self._four_sessions()
        v = g.delta1_oos_verdict(net_stopfill=pnl, binom_p=1e-6, event_times=times, n_trials=1)
        assert v.n_events == 100 and v.n_trade_dates == 4
        assert math.isnan(v.dsr)
        assert v.underpowered is True
        assert v.verdict == "UNDERPOWERED"

    def test_stage_b_is_underpowered_not_fail(self):
        pnl, times = self._four_sessions()
        r = g.stage_b_gate(net_pnls=pnl, edges=np.arange(100.0), event_times=times, n_study=1)
        assert r.n_trade_dates == 4 and math.isnan(r.dsr)
        assert r.verdict == "UNDERPOWERED"


class TestD1MovesNoShipConstant:
    """LOCK-027 §7 tripwire: D1 changes the STATISTIC, never a threshold."""

    def test_ship_rule_constants_are_unchanged(self):
        assert g.SHIP_AUC_MIN == 0.55
        assert g.SHIP_PATH_IC_MIN == 0.04
        assert g.SHIP_DSR_MIN == 0.95
        assert g.SHIP_SHARPE_MIN == 1.0
        assert g.STAGE_A_MIN_EVENTS == 30
        assert g.STAGE_A_MIN_EFFECT_BPS == 1.0
        assert g.STAGE_A_MIN_TSTAT == 2.0
        assert g.BH_FDR_Q == 0.10
        assert g.BINOM_ALPHA == 0.05
        assert g.TRADING_DAYS_YEAR == 252.0

    def test_minbtl_span_precondition_still_reads_the_per_event_series(self):
        """D1 leaves the minBTL floor alone -- relaxing it is D3, a later PR."""
        net = np.random.default_rng(16).normal(0.001, 0.01, 40)
        r = g.stage_b_gate(net_pnls=net, edges=np.arange(40.0), event_times=_times(40), n_study=844)
        assert r.min_btl_events > r.n_events
        assert r.verdict == "UNDERPOWERED"
        # events_per_year, the minBTL basis, is still the PER-EVENT rate.
        assert r.events_per_year == pytest.approx(g.events_per_year(_times(40)), rel=1e-12)


class TestD1ConcurrencyIsWhatMoves:
    """The defect D1 exists to close, demonstrated on one pair of series.

    Same 250 sessions and the same total P&L per session; the only difference is
    whether the session's P&L arrives as ONE event or as 20 perfectly correlated
    ones. The pre-D1 statistic reads the 20-leg version as sqrt(20)x better; the
    D1 statistic reads them as identical, because the day's P&L is the day's
    P&L.
    """

    def test_splitting_a_session_into_twenty_legs_no_longer_inflates_the_sharpe(self):
        rng = np.random.default_rng(17)
        days = pd.date_range("2024-01-01", periods=250, freq="D")
        daily = rng.normal(0.002, 0.01, 250)

        one = g.delta1_oos_verdict(
            net_stopfill=daily, binom_p=1e-6, event_times=pd.Series(days), n_trials=1
        )
        split_pnl = np.repeat(daily / 20.0, 20)
        split_times = pd.Series([d for d in days for _ in range(20)])
        twenty = g.delta1_oos_verdict(
            net_stopfill=split_pnl, binom_p=1e-6, event_times=split_times, n_trials=1
        )

        assert twenty.n_events == 5000 and twenty.n_trade_dates == 250
        # D1: identical, to floating-point.
        assert twenty.net_sharpe == pytest.approx(one.net_sharpe, rel=1e-9)
        assert twenty.dsr == pytest.approx(one.dsr, rel=1e-9)
        # The pre-D1 reading is the one that moved: sqrt(20) = 4.4721x, exact in
        # the limit and 4.4807 as measured (the residual 0.19% is the ddof=1
        # correction, applied over 5000 points on one side and 250 on the other).
        inflation = twenty.sharpe_naive_events / one.sharpe_naive_events
        assert inflation == pytest.approx(4.4807, abs=1e-4)
        assert inflation == pytest.approx(math.sqrt(20.0), rel=3e-3)
        # ...and the published ratio says so out loud, by the same factor.
        assert twenty.concurrency_ratio / one.concurrency_ratio == pytest.approx(
            inflation, rel=1e-9
        )


# --- STAGED LOCK-027 amendment 003: the DSR leg on the SAME HAC basis --------


class TestAmendment003DsrHac:
    """The DSR leg consumes the SAME daily-aggregated, HAC-standardized series
    the amendment-001 Sharpe leg uses.

    The pre-am-003 defect (am-001 record §3a): ``deflated_sharpe`` divided by
    ``(T - 1)`` on a series D1 made daily but not independent, so on
    multi-day-hold campaigns the DSR leg passed pure noise 23-40 %. These
    tests pin the repair: identity with the Sharpe leg's own statistic, the
    daily series (not the per-event one) as the input, and a seeded
    sparse-geometry noise draw whose legacy DSR reading passes while the gate
    now refuses.
    """

    @staticmethod
    def _sparse_37_noise(seed: int = 4, n_days: int = 251) -> tuple[np.ndarray, pd.Series]:
        """One draw of the am-001 §7 panel generator at the SPARSE geometry:
        1 event/session, 3-7 business-day holds, PURE NOISE (true Sharpe 0)."""
        rng = np.random.default_rng(seed)
        days = pd.bdate_range("2024-07-01", periods=n_days)
        e = rng.standard_normal(n_days)
        h = rng.integers(3, 8, size=n_days)
        cs = np.concatenate([[0.0], np.cumsum(e)])
        end = np.minimum(np.arange(n_days) + h, n_days)
        pnl = 0.01 * (cs[end] - cs[np.arange(n_days)])
        return pnl, pd.Series(days)

    def test_dsr_consumes_the_daily_series_with_T_equal_trade_dates(self):
        """T == n trade dates: the gate DSR equals an independent recomputation
        on the calendar-day-aggregated series at the gate's own lag — and does
        NOT equal the same recomputation on the per-event series."""
        from optionsr.lib.afml.dsr import deflated_sharpe

        rng = np.random.default_rng(17)
        days = pd.date_range("2024-01-01", periods=250, freq="D")
        daily = rng.normal(0.002, 0.01, 250)
        split_pnl = np.repeat(daily / 20.0, 20) + rng.normal(0.0, 1e-4, 5000)
        split_times = pd.Series([d for d in days for _ in range(20)])

        v = g.delta1_oos_verdict(
            net_stopfill=split_pnl, binom_p=1e-6, event_times=split_times, n_trials=1
        )
        agg = g.calendar_day_aggregate(split_pnl, split_times)
        assert agg.n_trade_dates == 250
        expected = float(
            deflated_sharpe(pd.Series(agg.daily_pnl), trial_count=1, hac_lag=v.hac_lag)
        )
        assert v.dsr == pytest.approx(expected, rel=1e-12)
        per_event = float(
            deflated_sharpe(pd.Series(split_pnl), trial_count=1, hac_lag=v.hac_lag)
        )
        assert v.dsr != pytest.approx(per_event, rel=1e-6)

    def test_dsr_observed_sr_is_the_sharpe_legs_statistic_in_per_date_units(self):
        """The coherence identity: the DSR's probit at N=1 is built from
        ``net_sharpe / sqrt(trade_dates_per_year)`` — the SAME number the
        Sharpe leg thresholds, in per-trade-date units."""
        from scipy.stats import kurtosis, norm, skew

        pnl, times = self._sparse_37_noise()
        v = g.delta1_oos_verdict(net_stopfill=pnl, binom_p=1e-6, event_times=times, n_trials=1)
        agg = g.calendar_day_aggregate(pnl, times)
        daily = agg.daily_pnl
        sr = v.net_sharpe / math.sqrt(v.trade_dates_per_year)
        g3 = float(skew(daily, bias=False))
        g4 = float(kurtosis(daily, fisher=False, bias=False))
        sr_var = (1.0 - g3 * sr + ((g4 - 1.0) / 4.0) * sr**2) / (daily.size - 1)
        assert v.dsr == pytest.approx(float(norm.cdf(sr / math.sqrt(sr_var))), rel=1e-12)

    def test_sparse_geometry_regression_noise_no_longer_passes_the_dsr_leg(self):
        """Seed 4 of the sparse 3-7d-hold noise panel: the pre-am-003 DSR
        reading (iid basis on the daily series) is 0.9580 > SHIP_DSR_MIN and
        the Sharpe leg passes (1.0277 > 1.0), so the pre-am-003 gate verdict
        was SURVIVE — pure noise advancing on the DSR leg's un-HAC'd variance.
        Under am-003 the SAME draw scores DSR 0.8415 and FAILs, with the DSR
        the only leg that moved."""
        from optionsr.lib.afml.dsr import deflated_sharpe

        pnl, times = self._sparse_37_noise(seed=4)
        v = g.delta1_oos_verdict(net_stopfill=pnl, binom_p=1e-6, event_times=times, n_trials=1)
        agg = g.calendar_day_aggregate(pnl, times)
        legacy = float(deflated_sharpe(pd.Series(agg.daily_pnl), trial_count=1))
        assert legacy == pytest.approx(0.9580, abs=1e-4)
        assert legacy > g.SHIP_DSR_MIN  # the pre-am-003 leg passed this noise
        assert v.net_sharpe == pytest.approx(1.0277, abs=1e-4)
        assert v.net_sharpe > g.SHIP_SHARPE_MIN  # Sharpe leg unchanged, passing
        assert v.dsr == pytest.approx(0.8415, abs=1e-4)
        assert v.dsr < g.SHIP_DSR_MIN
        assert v.verdict == "FAIL"

    def test_stage_b_dsr_is_on_the_same_basis(self):
        from optionsr.lib.afml.dsr import deflated_sharpe

        pnl, times = self._sparse_37_noise(seed=6)
        r = g.stage_b_gate(
            net_pnls=pnl, edges=np.arange(float(pnl.size)), event_times=times, n_study=1
        )
        agg = g.calendar_day_aggregate(pnl, times)
        expected = float(
            deflated_sharpe(pd.Series(agg.daily_pnl), trial_count=1, hac_lag=r.hac_lag)
        )
        assert r.dsr == pytest.approx(expected, rel=1e-12)

    def test_declared_h_max_reaches_the_dsr_lag(self):
        """D1.3 pre-registration reaches the DSR leg too: a declared horizon
        changes the DSR through L = 2*h_max, not only the Sharpe."""
        pnl, times = self._sparse_37_noise(seed=6)
        default = g.delta1_oos_verdict(
            net_stopfill=pnl, binom_p=1e-6, event_times=times, n_trials=1
        )
        declared = g.delta1_oos_verdict(
            net_stopfill=pnl, binom_p=1e-6, event_times=times, n_trials=1, h_max=7
        )
        assert default.hac_lag == 42 and declared.hac_lag == 14
        assert default.dsr != pytest.approx(declared.dsr, rel=1e-9)

    def test_under_30_trade_dates_still_underpowered_never_fail(self):
        """am-003 does not disturb the D1.4(a) routing: too few distinct
        sessions is still a refusal to measure, not a refutation."""
        rng = np.random.default_rng(15)
        days = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"])
        pnl = rng.normal(0.01, 0.001, 100).tolist()
        times = pd.Series([d for d in days for _ in range(25)])
        v = g.delta1_oos_verdict(net_stopfill=pnl, binom_p=1e-6, event_times=times, n_trials=1)
        assert math.isnan(v.dsr) and v.verdict == "UNDERPOWERED"

    def test_trial_sharpes_through_the_gate_now_fails_closed(self):
        """A future populator that supplies trial_sharpes through a gate leg
        hits the dsr-side basis guard and RAISES: no silent per-event pool can
        be priced against the daily-HAC observed_sr (LOCK-035 am-002 D4)."""
        pnl, times = self._sparse_37_noise(seed=6)
        with pytest.raises(ValueError, match="hac_lag"):
            g.delta1_oos_verdict(
                net_stopfill=pnl,
                binom_p=1e-6,
                event_times=times,
                n_trials=2,
                trial_sharpes=[0.1, 0.2],
                trial_sharpes_units="per_event",
                trial_sharpes_periods_per_year=1.0,
            )
