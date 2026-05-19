"""Ship-rule metrics tests — phase8.md §8.4 anchors (PR-L).

Nine tests covering the four metric functions + the aggregator's
hard/soft-mode switch.  Synthetic events + synthetic OOS proba; labels
Parquet written via PR-I's ``write_labels_partition`` (never raw
``pq.write_table``).

§13.3 and §13.4 of PR-L.md were SUPERSEDED before this file was written
— tests target the corrected signatures (DSR consumes per-event PnL via
shared ``_realised_pnl``; AUC binarises ``(y == +1)`` on ``(y != 0)``
rows).  See PROGRESS.md for the audit trail.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from optionsr.io.labels_writer import write_labels_partition
from optionsr.lib.afml.dsr import deflated_sharpe
from optionsr.pipeline.models import (
    FoldResult,
    ShipMetricsReport,
    StitchReport,
    TrainingMatrix,
    WalkForwardReport,
)
from optionsr.pipeline.ship_metrics import (
    auc_oos,
    compute_ship_metrics,
    dsr,
    path_ic,
    sharpe_post_cost,
)

UTC = dt.UTC
LABEL_NAME = "tb_h30m_tp1.5sigma_sl1.0sigma"
TICKER = "AAPL"


# --- Synthetic fixtures ------------------------------------------------------


def _make_events(n: int = 120) -> pd.DataFrame:
    """``n`` events at 1-day cadence — gives a non-degenerate annualisation."""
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
    *,
    labels_root: Path,
    events: pd.DataFrame,
    labels: np.ndarray,
    meta_ret: np.ndarray,
) -> None:
    """Write one labels partition per (ticker, as_of_date) bucket."""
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


def _make_training_matrix(events: pd.DataFrame, labels: np.ndarray) -> TrainingMatrix:
    n = len(events)
    rng = np.random.default_rng(20260519)
    x_df = pd.DataFrame(rng.standard_normal((n, 2)), columns=["f8", "f9"])
    y = pd.Series(labels.astype("int8"), name="label")
    w = pd.Series(np.ones(n, dtype=np.float64), name="w")
    return TrainingMatrix(
        X=x_df,
        y=y,
        w=w,
        events=events,
        report=StitchReport(
            n_features_pre_join=n,
            n_labels_pre_join=n,
            n_inner_join_rows=n,
            n_after_nan_drop=n,
        ),
    )


def _make_wf_report(
    *, oos_proba: pd.Series, n_groups: int = 6, n_test_groups: int = 2
) -> WalkForwardReport:
    return WalkForwardReport(
        n_groups=n_groups,
        n_test_groups=n_test_groups,
        embargo_pct=0.01,
        fold_results=[FoldResult(fold_idx=i, n_train=80, n_test=40, auc=0.6) for i in range(15)],
        paths=[[0, 9, 14], [1, 7, 13], [4, 5, 12], [3, 6, 11], [2, 8, 10]],
        oos_predictions=oos_proba,
        fold_sharpes=[0.6, 0.7, 0.8, 0.9, 1.0],
        n_trials=1,
    )


# --- §8.4 #1 -----------------------------------------------------------------


def test_auc_perfect_separation():
    # Build {-1, +1} labels; +1 events get high proba, -1 events get low.
    y = pd.Series([0, 0, -1, -1, 1, 1])
    proba = pd.Series([0.5, 0.5, 0.1, 0.2, 0.8, 0.9])
    assert auc_oos(y, proba) == pytest.approx(1.0)


# --- §8.4 #2 -----------------------------------------------------------------


def test_auc_rejects_single_class_in_non_zero_subset():
    # Only +1 events in the non-zero subset → can't compute AUC.
    y = pd.Series([0, 0, 1, 1, 1, 1])
    proba = pd.Series([0.5, 0.5, 0.6, 0.7, 0.8, 0.9])
    with pytest.raises(ValueError, match="both \\+1 and -1"):
        auc_oos(y, proba)


def test_auc_rejects_fewer_than_two_non_zero_events():
    y = pd.Series([0, 0, 0, 0, 0, 1])
    proba = pd.Series([0.5, 0.5, 0.5, 0.5, 0.5, 0.9])
    with pytest.raises(ValueError, match=">= 2 non-zero events"):
        auc_oos(y, proba)


# --- §8.4 #3 -----------------------------------------------------------------


def test_path_ic_constant_proba_is_zero():
    n = 30
    y = pd.Series(np.tile([-1, 0, 1], n // 3))
    proba = pd.Series([0.5] * n)
    # Constant proba ⇒ spearmanr returns NaN; helper falls back to 0.0.
    ic = path_ic(y, proba, fold_paths=[], fold_results=[])
    assert ic == pytest.approx(0.0, abs=1e-12)


# --- §8.4 #4 -----------------------------------------------------------------


def test_dsr_matches_afml_lib_on_realised_pnl(tmp_path: Path):
    """The §13.3 supersession makes DSR equivalent to
    ``deflated_sharpe(realised_pnl, n_trials)``.  This test pins
    that equivalence so any future refactor of `_realised_pnl` is
    caught at the metric level.
    """
    rng = np.random.default_rng(42)
    n = 120
    events = _make_events(n=n)
    labels = rng.choice([-1, 0, 1], size=n, p=[0.4, 0.2, 0.4]).astype("int8")
    meta_ret = rng.normal(0.001, 0.02, size=n).astype(np.float64)
    _write_labels(
        labels_root=tmp_path,
        events=events,
        labels=labels,
        meta_ret=meta_ret,
    )
    proba = pd.Series(rng.uniform(0.0, 1.0, size=n))

    dsr_v = dsr(proba, events, tmp_path, n_trials=1, cost_bps=5.0)

    # Recompute the realised PnL manually to verify equivalence.
    delta = proba.to_numpy() - 0.5
    pos = np.sign(delta) * (np.abs(delta) > 0.05).astype(float)
    pnl = pos * meta_ret - 5.0 * 1e-4 * (pos != 0).astype(float)
    expected = float(deflated_sharpe(pd.Series(pnl), trial_count=1))
    assert dsr_v == pytest.approx(expected, rel=1e-9, abs=1e-12)


# --- §8.4 #5 -----------------------------------------------------------------


def test_dsr_rejects_fewer_than_30_events(tmp_path: Path):
    n = 20
    rng = np.random.default_rng(0)
    events = _make_events(n=n)
    labels = rng.choice([-1, 0, 1], size=n).astype("int8")
    meta_ret = rng.normal(0.001, 0.02, size=n).astype(np.float64)
    _write_labels(labels_root=tmp_path, events=events, labels=labels, meta_ret=meta_ret)
    proba = pd.Series(rng.uniform(0.6, 0.9, size=n))
    with pytest.raises(ValueError, match=">= 30 events"):
        dsr(proba, events, tmp_path, n_trials=1)


# --- §8.4 #6 -----------------------------------------------------------------


def test_sharpe_post_cost_zero_position_zero_sharpe(tmp_path: Path):
    n = 60
    rng = np.random.default_rng(0)
    events = _make_events(n=n)
    labels = rng.choice([-1, 0, 1], size=n).astype("int8")
    meta_ret = rng.normal(0.005, 0.01, size=n).astype(np.float64)
    _write_labels(labels_root=tmp_path, events=events, labels=labels, meta_ret=meta_ret)
    proba = pd.Series([0.5] * n)  # all flat → position = 0 everywhere
    assert sharpe_post_cost(proba, events, tmp_path, cost_bps=5.0) == 0.0


# --- §8.4 #7 -----------------------------------------------------------------


def test_sharpe_post_cost_costs_eat_alpha(tmp_path: Path):
    n = 60
    events = _make_events(n=n)
    labels = np.full(n, 1, dtype="int8")
    # meta_ret = +1bp ± small noise so sigma > 0 and the test can
    # distinguish "negative" from "zero" Sharpe.
    base = np.full(n, 0.0001, dtype=np.float64)
    noise = np.where(np.arange(n) % 2 == 0, 0.00005, -0.00005)
    meta_ret = base + noise
    _write_labels(labels_root=tmp_path, events=events, labels=labels, meta_ret=meta_ret)
    # Confident long: proba=0.9 everywhere → position = +1.
    proba = pd.Series([0.9] * n)
    sharpe_v = sharpe_post_cost(proba, events, tmp_path, cost_bps=5.0)
    assert sharpe_v < 0, f"5bp cost on 1bp alpha should yield negative Sharpe, got {sharpe_v}"


# --- §8.4 #8 -----------------------------------------------------------------


def test_sharpe_post_cost_missing_meta_ret_raises(tmp_path: Path):
    n = 30
    events = _make_events(n=n)
    # Write labels for only half the events; the rest will have no match.
    rng = np.random.default_rng(0)
    labels = rng.choice([-1, 0, 1], size=n).astype("int8")
    meta_ret = rng.normal(0.001, 0.02, size=n).astype(np.float64)
    half = n // 2
    _write_labels(
        labels_root=tmp_path,
        events=events.iloc[:half].reset_index(drop=True),
        labels=labels[:half],
        meta_ret=meta_ret[:half],
    )
    proba = pd.Series(rng.uniform(0.6, 0.9, size=n))
    with pytest.raises(ValueError, match="no matching meta_ret"):
        sharpe_post_cost(proba, events, tmp_path, cost_bps=5.0)


# --- §8.4 #9 -----------------------------------------------------------------


def test_soft_mode_relaxes_thresholds_and_zeros_cost(tmp_path: Path):
    """Soft mode overrides dsr_threshold 0.95→0.5 and cost_bps→0.0
    per PR-L §13.5.  Other thresholds stay put.  The ``ship_rule.mode``
    field is the canonical record (CI greps on it).
    """
    rng = np.random.default_rng(0)
    n = 120
    events = _make_events(n=n)
    labels = rng.choice([-1, 1], size=n, p=[0.5, 0.5]).astype("int8")
    meta_ret = rng.normal(0.0, 0.01, size=n).astype(np.float64)
    _write_labels(labels_root=tmp_path, events=events, labels=labels, meta_ret=meta_ret)
    matrix = _make_training_matrix(events, labels)
    proba = pd.Series(rng.uniform(0.0, 1.0, size=n))
    wf_report = _make_wf_report(oos_proba=proba)

    soft_report = compute_ship_metrics(
        wf_report=wf_report,
        matrix=matrix,
        sleeve="S_FLOW_meta",
        git_sha="0" * 40,
        labels_root=tmp_path,
        cost_bps=5.0,
        mode="soft",
    )
    assert isinstance(soft_report, ShipMetricsReport)
    assert soft_report.ship_rule.mode == "soft"
    assert soft_report.ship_rule.dsr_threshold == 0.5
    assert soft_report.ship_rule.cost_bps == 0.0
    # Other thresholds unchanged in soft mode.
    assert soft_report.ship_rule.auc_threshold == 0.55
    assert soft_report.ship_rule.path_ic_threshold == 0.04
    assert soft_report.ship_rule.sharpe_threshold == 1.0

    hard_report = compute_ship_metrics(
        wf_report=wf_report,
        matrix=matrix,
        sleeve="S_FLOW_meta",
        git_sha="0" * 40,
        labels_root=tmp_path,
        cost_bps=5.0,
        mode="hard",
    )
    assert hard_report.ship_rule.mode == "hard"
    assert hard_report.ship_rule.dsr_threshold == 0.95
    assert hard_report.ship_rule.cost_bps == 5.0
