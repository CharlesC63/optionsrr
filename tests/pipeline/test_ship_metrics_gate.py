"""Four-metric ship-rule gate — end-to-end CI exercise (P0.4 / LOCK-025).

The real ship-rule CI job (``.github/workflows/ship-rule.yml``) skips the
``compute_ship_metrics.py`` CLI invocation when no real feature data is present
in the repo (the intentional lines 90-95 guard; real runs are the phase-9
scheduled job, issue #27).  That left the *four-metric gate logic itself*
unexercised on every PR.

This module closes that gap WITHOUT committing fake parquet to the tree: it
builds a small synthetic in-memory feature matrix + a labels partition under a
``tmp_path`` and runs the gate end-to-end for a known-PASS and a known-FAIL
case across all four metrics (AUC / path-IC / DSR / post-cost Sharpe).  It also
exercises the production advancement gate
(``optionsr.promotion.gate.check_promotion_eligibility``), which routes through
the sigma_SR-scaled :func:`deflated_sharpe` fixed in the same PR.

It additionally pins the LOCK-025 demotion of ``path_ic`` in
:func:`compute_ship_metrics` to INFORMATIONAL: the metric is the overall OOS
rank-IC (not the per-path IC the 0.04 hurdle was calibrated for), so it is
reported but must never appear in ``blocking_failures``.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import optionsr.pipeline.ship_metrics as ship_metrics_mod
from optionsr.io.labels_writer import write_labels_partition
from optionsr.lib.afml.dsr import deflated_sharpe
from optionsr.lib.afml.gates import (
    SHIP_AUC_MIN,
    SHIP_DSR_MIN,
    SHIP_PATH_IC_MIN,
    SHIP_SHARPE_MIN,
)
from optionsr.pipeline.models import (
    FoldResult,
    ShipMetricsReport,
    StitchReport,
    TrainingMatrix,
    WalkForwardReport,
)
from optionsr.pipeline.ship_metrics import compute_ship_metrics
from optionsr.promotion.gate import (
    PromotionInputs,
    ShipRule,
    check_promotion_eligibility,
)

UTC = dt.UTC
LABEL_NAME = "tb_h30m_tp1.5sigma_sl1.0sigma"
TICKER = "AAPL"
N = 120
HALF = N // 2


# --- Synthetic fixtures (mirror tests/pipeline/test_ship_metrics.py) ---------


def _make_events(n: int = N) -> pd.DataFrame:
    """``n`` events at 1-day cadence → non-degenerate annualisation."""
    as_of = pd.date_range("2025-01-01T14:30:00Z", periods=n, freq="1D", tz=UTC)
    return pd.DataFrame(
        {
            "ticker": [TICKER] * n,
            "as_of": as_of,
            "t1": as_of + pd.Timedelta(minutes=30),
            "h_seconds": [1800] * n,
            "sigma_t": [0.01] * n,
        }
    )


def _write_labels(
    *, labels_root: Path, events: pd.DataFrame, labels: np.ndarray, meta_ret: np.ndarray
) -> None:
    df = pd.DataFrame(
        {
            "ticker": [TICKER] * len(events),
            "as_of": events["as_of"].to_numpy(),
            "t1": events["t1"].to_numpy(),
            "label": labels.astype("int8"),
            "pt_touch": np.where(labels == 1, meta_ret, np.nan),
            "sl_touch": np.where(labels == -1, meta_ret, np.nan),
            "meta_ret": meta_ret.astype(np.float64),
            "sigma_t": np.full(len(events), 0.01, dtype=np.float64),
            "h_seconds": np.full(len(events), 1800, dtype=np.int64),
            "label_name": [LABEL_NAME] * len(events),
        }
    )
    df["_asof_date"] = df["as_of"].dt.tz_convert("UTC").dt.date
    for asof_date, group in df.groupby("_asof_date", sort=True):
        write_labels_partition(
            label_name=LABEL_NAME,
            ticker=TICKER,
            asof_date=asof_date,
            rows=group.drop(columns=["_asof_date"]),
            root=labels_root,
        )


def _make_matrix(events: pd.DataFrame, labels: np.ndarray) -> TrainingMatrix:
    n = len(events)
    return TrainingMatrix(
        X=pd.DataFrame(np.zeros((n, 2)), columns=["f8", "f9"]),
        y=pd.Series(labels.astype("int8"), name="label"),
        w=pd.Series(np.ones(n, dtype=np.float64), name="w"),
        events=events,
        report=StitchReport(
            n_features_pre_join=n,
            n_labels_pre_join=n,
            n_inner_join_rows=n,
            n_after_nan_drop=n,
        ),
    )


def _make_wf(oos_proba: pd.Series) -> WalkForwardReport:
    return WalkForwardReport(
        n_groups=6,
        n_test_groups=2,
        embargo_pct=0.01,
        fold_results=[FoldResult(fold_idx=i, n_train=80, n_test=40, auc=0.6) for i in range(15)],
        paths=[[0, 9, 14], [1, 7, 13], [4, 5, 12], [3, 6, 11], [2, 8, 10]],
        oos_predictions=oos_proba,
        fold_sharpes=[0.6, 0.7, 0.8, 0.9, 1.0],
        n_trials=1,
    )


def _run_gate(
    tmp_path: Path, labels: np.ndarray, proba: np.ndarray, meta_ret: np.ndarray
) -> ShipMetricsReport:
    events = _make_events(len(labels))
    _write_labels(labels_root=tmp_path, events=events, labels=labels, meta_ret=meta_ret)
    return compute_ship_metrics(
        wf_report=_make_wf(pd.Series(proba)),
        matrix=_make_matrix(events, labels),
        sleeve="S_TEST",
        git_sha="0" * 40,
        labels_root=tmp_path,
        cost_bps=5.0,
        mode="hard",
    )


# Strong, consistent edge: +1 events ranked high & paid off; -1 events ranked
# low & paid off on the short side.  Deterministic jitter gives nonzero PnL
# variance so DSR/Sharpe are well-defined (no zero-sigma degeneracy).
_JITTER = np.where(np.arange(N) % 2 == 0, 0.012, -0.012)
_LABELS_2CLASS = np.concatenate([np.full(HALF, 1), np.full(HALF, -1)]).astype("int8")
_META_RET_EDGE = np.concatenate([np.full(HALF, 0.020), np.full(HALF, -0.020)]) + _JITTER

_PROBA_RIGHT = np.concatenate([np.full(HALF, 0.90), np.full(HALF, 0.10)])  # ranks +1 high
_PROBA_WRONG = np.concatenate([np.full(HALF, 0.10), np.full(HALF, 0.90)])  # ranks +1 low


# --- compute_ship_metrics: known-PASS ----------------------------------------


def test_ship_rule_gate_known_pass(tmp_path: Path) -> None:
    """Strong edge clears all four hard hurdles → passed, no blocking."""
    report = _run_gate(tmp_path, _LABELS_2CLASS, _PROBA_RIGHT, _META_RET_EDGE)
    m = report.metrics
    assert m.auc >= 0.55
    assert m.dsr >= 0.95
    assert m.sharpe_post_cost >= 1.0
    assert m.path_ic >= 0.04  # passes too here (informational regardless)
    assert report.ship_rule.passed is True
    assert report.ship_rule.blocking_failures == []


# --- compute_ship_metrics: known-FAIL ----------------------------------------


def test_ship_rule_gate_known_fail(tmp_path: Path) -> None:
    """A model wrong on every axis fails the three hard hurdles."""
    report = _run_gate(tmp_path, _LABELS_2CLASS, _PROBA_WRONG, _META_RET_EDGE)
    m = report.metrics
    assert m.auc < 0.55
    assert m.dsr < 0.95
    assert m.sharpe_post_cost < 1.0
    assert report.ship_rule.passed is False
    # The three hard hurdles block; order is deterministic in the aggregator.
    assert set(report.ship_rule.blocking_failures) == {"auc", "dsr", "sharpe_post_cost"}


# --- LOCK-025: path_ic is informational, never blocking ----------------------


def test_path_ic_is_never_a_blocking_failure(tmp_path: Path) -> None:
    """Even when the overall-IC is far below 0.04 it must NOT block (LOCK-025).

    In the known-FAIL case path_ic ≈ -1.0 (model ranks labels backwards), well
    under the 0.04 hurdle, yet it is reported — not blocked.
    """
    report = _run_gate(tmp_path, _LABELS_2CLASS, _PROBA_WRONG, _META_RET_EDGE)
    assert report.metrics.path_ic < report.ship_rule.path_ic_threshold
    assert "path_ic" not in report.ship_rule.blocking_failures
    # The §3.4 JSON still carries the value + threshold for auditability.
    assert report.ship_rule.path_ic_threshold == 0.04


def test_path_ic_threshold_retained_in_json_contract(tmp_path: Path) -> None:
    """Demotion does not drop the §3.4 ship_rule field set (test_models pins it)."""
    report = _run_gate(tmp_path, _LABELS_2CLASS, _PROBA_RIGHT, _META_RET_EDGE)
    payload = report.model_dump(mode="json")
    assert set(payload["ship_rule"].keys()) == {
        "mode",
        "auc_threshold",
        "path_ic_threshold",
        "dsr_threshold",
        "sharpe_threshold",
        "cost_bps",
        "passed",
        "blocking_failures",
    }
    assert set(payload["metrics"].keys()) == {"auc", "path_ic", "dsr", "sharpe_post_cost"}


# --- Production advancement gate (uses the sigma_SR-scaled DSR) -------------------


def _ship_rule() -> ShipRule:
    """Explicit ShipRule mirroring config/ship_rule.yaml — decoupled from disk."""
    return ShipRule(
        schema_version=1,
        version="1.0.0",
        auc_min=0.55,
        path_ic_min=0.04,
        dsr_min=0.95,
        post_cost_sharpe_min=1.0,
        history_min_days=252,
        cpcv_splits=6,
        cpcv_embargo_pct=0.01,
        cpcv_min_trades=30,
        grade_caps={
            "single-layer": "current_paper",
            "double-stack": "current_paper",
            "triple-stack": "current_live",
            "quadruple-stack": "current_live",
            "macro-overlay": "current_live",
        },
        path_ic_exempt_grades=frozenset({"macro-overlay"}),
    )


def _returns_with_sr(per_obs_sr: float, t: int = 300, seed: int = 7) -> pd.Series:
    """Standardised series with per-observation Sharpe exactly ``per_obs_sr``."""
    r = np.random.default_rng(seed).normal(0.0, 1.0, t)
    r = (r - r.mean()) / r.std(ddof=1)
    return pd.Series(r + per_obs_sr)


def test_promotion_gate_known_pass() -> None:
    """All four metrics + history + grade cap clear → eligible for live."""
    inputs = PromotionInputs(
        auc=0.65,
        path_ic=0.08,
        returns=_returns_with_sr(0.30),  # strong per-obs SR over 300 obs
        post_cost_sharpe=1.5,
        trial_count=5,
        confluence_grade="triple-stack",
        history_days=504,
    )
    result = check_promotion_eligibility(inputs, "current_live", _ship_rule())
    assert result.metrics["dsr"] > 0.95
    assert result.eligible is True
    assert result.failures == ()


def test_promotion_gate_known_fail_deflates_weak_edge() -> None:
    """A weak edge searched across many trials fails — DSR + Sharpe + AUC.

    This is the path the sigma_SR-scaling fix repairs: a small per-obs Sharpe under
    a large trial count must deflate below the 0.95 hurdle (pre-fix the lib
    DSR collapsed for *any* trial_count > 1, but here we assert the metric is
    genuinely sub-threshold, not spuriously zeroed).
    """
    inputs = PromotionInputs(
        auc=0.51,
        path_ic=0.01,
        returns=_returns_with_sr(0.05),  # tiny per-obs edge
        post_cost_sharpe=0.4,
        trial_count=200,
        confluence_grade="triple-stack",
        history_days=504,
    )
    result = check_promotion_eligibility(inputs, "current_live", _ship_rule())
    assert result.eligible is False
    joined = " | ".join(result.failures)
    assert "AUC" in joined
    assert "DSR" in joined
    assert "post-cost Sharpe" in joined
    # DSR is a real probability in (0,1) — deflated, not collapsed to 0.
    assert 0.0 < result.metrics["dsr"] <= 0.95


def test_promotion_gate_dsr_matches_lib() -> None:
    """The gate's DSR is exactly the sigma_SR-scaled lib value (no re-implementation)."""
    returns = _returns_with_sr(0.20)
    inputs = PromotionInputs(
        auc=0.60,
        path_ic=0.06,
        returns=returns,
        post_cost_sharpe=1.2,
        trial_count=10,
        confluence_grade="triple-stack",
        history_days=504,
    )
    result = check_promotion_eligibility(inputs, "current_paper", _ship_rule())
    assert result.metrics["dsr"] == pytest.approx(
        float(deflated_sharpe(returns, trial_count=10)), abs=1e-12
    )


# --- R3 single-source: thresholds derive from gates.py -----------------------


def test_hard_thresholds_are_sourced_from_gates(tmp_path: Path) -> None:
    """The hard-mode ship_rule thresholds are the canonical gates.py constants,
    not hand-rolled literals (LOCK-027 §7 single-source)."""
    report = _run_gate(tmp_path, _LABELS_2CLASS, _PROBA_RIGHT, _META_RET_EDGE)
    sr = report.ship_rule
    assert sr.mode == "hard"
    assert sr.auc_threshold == SHIP_AUC_MIN
    assert sr.path_ic_threshold == SHIP_PATH_IC_MIN
    assert sr.dsr_threshold == SHIP_DSR_MIN
    assert sr.sharpe_threshold == SHIP_SHARPE_MIN


# --- R3 DSR boundary: strict-greater (dsr == 0.95 FAILS) ---------------------


def test_dsr_boundary_is_strict_greater(tmp_path: Path, monkeypatch) -> None:
    """dsr == SHIP_DSR_MIN (0.95) must FAIL the rule here exactly as it does in
    gates.stage_b_gate / gates.delta1_oos_verdict / promotion.gate. Pins the
    boundary against a `<`-vs-`<=` regression: pre-fix `dsr_v < dsr_threshold`
    let an exact-0.95 DSR pass. Everything else is a known-PASS edge, so `dsr`
    is the sole blocking failure."""
    monkeypatch.setattr(ship_metrics_mod, "dsr", lambda *a, **k: SHIP_DSR_MIN)
    report = _run_gate(tmp_path, _LABELS_2CLASS, _PROBA_RIGHT, _META_RET_EDGE)
    assert report.metrics.dsr == SHIP_DSR_MIN
    assert "dsr" in report.ship_rule.blocking_failures
    assert report.ship_rule.passed is False
