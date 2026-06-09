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

    def test_annualization_uses_events_per_year_not_252(self):
        net = np.random.default_rng(3).normal(0.001, 0.01, 144)
        r = g.stage_b_gate(
            net_pnls=net, edges=np.arange(144.0), event_times=_times(144, 2.0), n_study=2
        )
        assert r.events_per_year == pytest.approx(72.0, rel=0.02)  # 144 / 2yr
        ratio = r.net_sharpe / r.sharpe_legacy252
        assert ratio == pytest.approx(math.sqrt(r.events_per_year / g.TRADING_DAYS_YEAR), rel=1e-6)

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
        v = g.delta1_oos_verdict(
            net_stopfill=arr, binom_p=0.5, event_times=None, n_trials=10
        )
        # DSR=NaN -> crit_delta1 False; n=60>=30 but min-BTL may still gate.
        assert v.verdict in ("FAIL", "UNDERPOWERED")
        assert math.isnan(v.dsr)
