"""Phase-8 ship-rule metrics aggregator (PR-L).

Consumes PR-K's :class:`~optionsr.pipeline.models.WalkForwardReport` and
PR-J's :class:`~optionsr.pipeline.models.TrainingMatrix`, computes the
four ship-rule metrics (AUC, path-IC, DSR, post-cost Sharpe), and
returns a :class:`~optionsr.pipeline.models.ShipMetricsReport` whose
JSON shape matches ``docs/design/phase8.md`` §3.4 verbatim.

Two pre-flight corrections to PR-L.md §13 (both spec errors caught
before coding — see PROGRESS.md "Locked-design honor roll" for the
audit trail):

* **§13.3 SUPERSEDED.** Phase8.md §8.1's
  ``dsr(fold_sharpes, n_trials)`` signature contradicted the AFML lib
  (``deflated_sharpe(returns, trial_count)`` with ``T >= 30``).
  PR-L feeds per-event post-cost PnL as the returns series — the
  canonical AFML §14.2 input — and ``dsr`` and ``sharpe_post_cost``
  share a ``_realised_pnl`` helper for identical semantics.
* **§13.4 SUPERSEDED.** Phase8.md §8.1's ``(y != 0)`` AUC
  binarisation was sign-broken: ``oos_proba`` is ``P(y=+1)``, so a
  confident ``-1`` prediction has *low* proba and would rank below an
  indecisive ``0``-event. PR-L uses the same ``{-1, +1}`` binarisation
  PR-K's per-fold AUC uses (mask to non-zero rows, then
  ``y_pos = (y == +1)``). One binarisation across PR-K and PR-L.

The remaining locks (§13.1 ``meta_ret`` re-read, §13.2 ``path_ic``
overall-Spearman fallback, §13.5 soft-mode override) stand.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
import pyarrow.dataset as ds
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

from optionsr.io.labels_writer import LABELS_SCHEMA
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
    ShipRuleDecision,
    ShipRuleMetrics,
    TrainingMatrix,
    WalkForwardReport,
)

__all__ = [
    "auc_oos",
    "compute_ship_metrics",
    "dsr",
    "path_ic",
    "sharpe_post_cost",
]

logger = logging.getLogger(__name__)


# --- Internal helpers --------------------------------------------------------


def _read_meta_ret(events: pd.DataFrame, labels_root: Path) -> pd.Series:
    """Re-read ``meta_ret`` from PR-I's labels Parquet aligned to ``events``.

    PR-J §13.5 froze ``TrainingMatrix.events`` to 5 columns — ``meta_ret``
    is not in there.  This helper joins the events on ``(ticker, as_of)``
    against the labels store written by
    :func:`optionsr.io.labels_writer.write_labels_partition`.
    """
    labels_dir = Path(labels_root) / "_labels"
    if not labels_dir.is_dir():
        raise ValueError(f"labels_root does not contain a `_labels/` subdir: {labels_root}")

    # PR-I's writer nests label_name under _labels/.  We don't know the
    # caller's label_name here, so read the union and join on
    # (ticker, as_of); duplicates across label_names would only matter
    # for callers training on multiple labels in the same run, which
    # Phase-8 PoC does not do.
    dataset = ds.dataset(labels_dir, format="parquet", partitioning="hive", schema=LABELS_SCHEMA)
    tickers = events["ticker"].astype(str).str.upper().unique().tolist()
    if not tickers:
        raise ValueError("events DataFrame has no tickers to look up")
    table = dataset.to_table(
        columns=["ticker", "as_of", "meta_ret"],
        filter=ds.field("ticker").isin(tickers),
    )
    labels_df = table.to_pandas()

    events_keys = events[["ticker", "as_of"]].copy()
    events_keys["ticker"] = events_keys["ticker"].str.upper()
    merged = events_keys.merge(labels_df, on=["ticker", "as_of"], how="left", validate="one_to_one")
    if merged["meta_ret"].isna().any():
        n_missing = int(merged["meta_ret"].isna().sum())
        raise ValueError(
            f"sharpe/dsr: {n_missing} events have no matching meta_ret "
            f"in labels Parquet at {labels_root}"
        )
    return merged["meta_ret"].reset_index(drop=True)


def _position(oos_proba: pd.Series) -> np.ndarray:
    """Convert OOS proba into a flat / long / short position.

    Phase8.md §8.1's sketch:
    ``pos = sign(proba - 0.5) * (|proba - 0.5| > 0.05)``.  Yields
    ``-1, 0, +1`` per event; the ``0.05`` dead-zone keeps low-confidence
    predictions flat.
    """
    delta = oos_proba.to_numpy(dtype=np.float64) - 0.5
    direction = np.sign(delta)
    active = (np.abs(delta) > 0.05).astype(np.float64)
    return direction * active


def _realised_pnl(
    *,
    oos_proba: pd.Series,
    events: pd.DataFrame,
    labels_root: Path,
    cost_bps: float,
) -> pd.Series:
    """Per-event post-cost realised PnL series.

    Shared by :func:`sharpe_post_cost` (annualised Sharpe of this
    series) and :func:`dsr` (passed as the ``returns`` argument to
    :func:`deflated_sharpe`).  Identical semantics across both metrics
    is the whole point of the helper.
    """
    if cost_bps < 0:
        raise ValueError(f"cost_bps must be >= 0 (got {cost_bps})")
    if len(oos_proba) != len(events):
        raise ValueError(
            "oos_proba and events length mismatch "
            f"(oos_proba={len(oos_proba)}, events={len(events)})"
        )
    meta_ret = _read_meta_ret(events, labels_root).to_numpy(dtype=np.float64)
    pos = _position(oos_proba)
    cost_arr = cost_bps * 1e-4 * (pos != 0).astype(np.float64)
    pnl = pos * meta_ret - cost_arr
    return pd.Series(pnl, name="pnl", dtype=np.float64)


def _annualisation_factor(events: pd.DataFrame) -> float:
    """Annualisation factor for Sharpe based on median inter-event Δas_of.

    Returns ``len(events)`` (treat each event as one period) when the
    median gap is non-positive or undefined — degenerate cadence.
    """
    deltas = events["as_of"].diff().dropna().dt.total_seconds()
    if len(deltas) == 0:
        return float(len(events))
    median_gap = float(deltas.median())
    if not np.isfinite(median_gap) or median_gap <= 0:
        return float(len(events))
    return 365.25 * 24 * 3600 / median_gap


# --- The four metrics --------------------------------------------------------


def auc_oos(y: pd.Series, oos_proba: pd.Series) -> float:
    """OOS AUC on ``(y != 0)`` rows, binarised to ``(y == +1)``.

    Single binarisation across PR-K (per-fold) and PR-L (OOS) —
    ``oos_proba`` is ``P(y=+1)``, so the AUC measures whether the
    model ranks +1 events above -1 events on the non-zero subset.
    The ``y == 0`` rows are not used for AUC because the proba does
    not encode a "no event" prediction directly.
    """
    if len(y) != len(oos_proba):
        raise ValueError(
            f"y and oos_proba length mismatch (y={len(y)}, oos_proba={len(oos_proba)})"
        )
    mask = (y != 0).to_numpy()
    if int(mask.sum()) < 2:
        raise ValueError(f"AUC requires >= 2 non-zero events (got {int(mask.sum())} non-zero rows)")
    y_pos = (y[mask] == 1).astype(int)
    if y_pos.nunique() < 2:
        raise ValueError(
            "AUC requires both +1 and -1 events in the non-zero subset "
            f"(found uniques={sorted(y_pos.unique().tolist())})"
        )
    return float(roc_auc_score(y_pos, oos_proba[mask]))


def path_ic(
    y: pd.Series,
    oos_proba: pd.Series,
    fold_paths: Sequence[Sequence[int]],
    fold_results: Sequence[FoldResult],
) -> float:
    """OVERALL OOS rank-IC: Spearman rank correlation of ``oos_proba`` vs ``y``.

    NOTE ON THE NAME (LOCK-025): despite the function name this is NOT the
    per-path IC of AFML §11.4 — it is the *overall* OOS rank-IC across all
    rows.  True per-path IC requires each CPCV path's own OOS-prediction
    attribution (compute the IC within each backtest path, then average), but
    :class:`WalkForwardReport` does not retain that: ``paths`` holds fold-index
    lists, ``oos_predictions`` is already averaged over folds, and
    :class:`FoldResult` exposes no test-row indices.  Computing true per-path
    IC therefore requires extending the frozen PR-K walk-forward contract and
    is deferred to phase-9.

    Because applying the 0.04 *per-path* hurdle to an *overall* statistic is a
    category error, :func:`compute_ship_metrics` REPORTS this value but treats
    it as INFORMATIONAL (non-blocking) under LOCK-025 — see that function.
    ``fold_paths`` / ``fold_results`` are accepted for API compatibility but
    unused.
    """
    if len(y) != len(oos_proba):
        raise ValueError(
            f"y and oos_proba length mismatch (y={len(y)}, oos_proba={len(oos_proba)})"
        )
    logger.warning(
        "path_ic using overall-rank fallback (PR-L.md §13.2) — "
        "per-path IC deferred to phase-9 (requires FoldResult.test_indices)"
    )
    rho, _ = spearmanr(oos_proba.to_numpy(), y.to_numpy())
    if not np.isfinite(rho):
        return 0.0
    return float(rho)


def dsr(
    oos_proba: pd.Series,
    events: pd.DataFrame,
    labels_root: Path,
    n_trials: int,
    cost_bps: float = 5.0,
) -> float:
    """Deflated Sharpe Ratio on per-event post-cost PnL.

    §13.3 SUPERSEDED: phase8.md §8.1's ``dsr(fold_sharpes, n_trials)``
    signature contradicted the AFML lib.  PR-L wraps
    :func:`deflated_sharpe` with the canonical AFML §14.2 input — the
    per-event post-cost PnL series — produced by the shared
    :func:`_realised_pnl` helper.  ``T >= 30`` (lib requirement) is
    satisfied for any real Phase-8 PoC run; an explicit guard exists
    so a tiny-fixture caller gets a clear message.
    """
    if n_trials < 1:
        raise ValueError(f"n_trials must be >= 1 (got {n_trials})")
    pnl = _realised_pnl(
        oos_proba=oos_proba,
        events=events,
        labels_root=labels_root,
        cost_bps=cost_bps,
    )
    if len(pnl) < 30:
        raise ValueError(
            f"DSR requires >= 30 events for stable skew/kurtosis "
            f"(got {len(pnl)} — matches lib/afml/dsr.deflated_sharpe T>=30)"
        )
    return float(deflated_sharpe(pnl, trial_count=n_trials))


def sharpe_post_cost(
    oos_proba: pd.Series,
    events: pd.DataFrame,
    labels_root: Path,
    cost_bps: float = 5.0,
) -> float:
    """Annualised Sharpe of the per-event post-cost PnL.

    Uses the shared :func:`_realised_pnl` helper (so this is the same
    PnL series :func:`dsr` consumes).  Annualisation factor is
    ``sqrt(n_events_per_year)`` where the per-year count is inferred
    from the median ``Δas_of`` (degenerates to ``sqrt(n)`` when cadence
    is undefined).
    """
    pnl = _realised_pnl(
        oos_proba=oos_proba,
        events=events,
        labels_root=labels_root,
        cost_bps=cost_bps,
    )
    pos = _position(oos_proba)
    if int((pos != 0).sum()) == 0:
        return 0.0
    mu = float(np.mean(pnl))
    sigma = float(np.std(pnl, ddof=1))
    if sigma == 0.0:
        return 0.0
    n_per_year = _annualisation_factor(events)
    return mu / sigma * float(np.sqrt(n_per_year))


# --- Aggregator --------------------------------------------------------------


def compute_ship_metrics(
    *,
    wf_report: WalkForwardReport,
    matrix: TrainingMatrix,
    sleeve: str,
    git_sha: str,
    labels_root: Path,
    n_trials: int | None = None,
    cost_bps: float = 5.0,
    mode: Literal["hard", "soft"] = "hard",
) -> ShipMetricsReport:
    """Compute the §3.4 ship-rule report from PR-K's WalkForwardReport."""
    # --- Hard guards (phase8.md §8.3 + PR-L.md §7) -------------------------
    if len(wf_report.oos_predictions) != len(matrix.X):
        raise ValueError(
            f"oos_predictions row count ({len(wf_report.oos_predictions)}) "
            f"must match matrix.X row count ({len(matrix.X)})"
        )
    resolved_n_trials = n_trials if n_trials is not None else wf_report.n_trials
    if resolved_n_trials < 1:
        raise ValueError(f"n_trials must be >= 1 (got {resolved_n_trials})")
    if cost_bps < 0:
        raise ValueError(f"cost_bps must be >= 0 (got {cost_bps})")
    if mode not in ("hard", "soft"):
        raise ValueError(f"mode must be 'hard' or 'soft' (got {mode!r})")

    # --- Soft-mode overrides (phase8.md §8.2 / PR-L.md §13.5) --------------
    # Thresholds are single-sourced from lib/afml/gates.py (LOCK-027 §7); no
    # ship-rule literal is hand-rolled here. Soft mode relaxes only the DSR
    # hurdle to 0.5 and zeroes costs (phase8.md §8.2 / PR-L.md §13.5).
    auc_threshold = SHIP_AUC_MIN
    path_ic_threshold = SHIP_PATH_IC_MIN
    sharpe_threshold = SHIP_SHARPE_MIN
    if mode == "soft":
        effective_cost_bps = 0.0
        dsr_threshold = 0.5
    else:
        effective_cost_bps = cost_bps
        dsr_threshold = SHIP_DSR_MIN

    # --- Compute the four metrics -----------------------------------------
    auc_v = auc_oos(matrix.y, wf_report.oos_predictions)
    path_ic_v = path_ic(
        matrix.y,
        wf_report.oos_predictions,
        wf_report.paths,
        wf_report.fold_results,
    )
    dsr_v = dsr(
        wf_report.oos_predictions,
        matrix.events,
        labels_root,
        n_trials=resolved_n_trials,
        cost_bps=effective_cost_bps,
    )
    sharpe_v = sharpe_post_cost(
        wf_report.oos_predictions,
        matrix.events,
        labels_root,
        cost_bps=effective_cost_bps,
    )

    failures: list[str] = []
    if auc_v < auc_threshold:
        failures.append("auc")
    # path_ic DEMOTED TO INFORMATIONAL (LOCK-025, Phase-0 gate hardening).
    # :func:`path_ic` returns the OVERALL OOS rank-IC, not the per-path IC the
    # 0.04 hurdle was calibrated for (true per-path IC needs per-fold OOS
    # attribution that WalkForwardReport does not retain — deferred to
    # phase-9).  Enforcing a per-path threshold against an overall statistic is
    # a category error, so the value + threshold stay in the §3.4 JSON for
    # continuity but path_ic is NOT a blocking failure here.  (The production
    # gate optionsr.promotion.gate keeps its own path_ic gate, governed by
    # config/ship_rule.yaml's path_ic_exempt_grades — out of scope for this
    # demotion.)
    if path_ic_v < path_ic_threshold:
        logger.warning(
            "path_ic %.4f < %.2f but NON-BLOCKING (overall-IC fallback, not "
            "per-path IC; LOCK-025). per-path IC deferred to phase-9.",
            path_ic_v,
            path_ic_threshold,
        )
    # DSR is a STRICT-greater hurdle (DSR > 0.95), matching
    # gates.stage_b_gate / gates.delta1_oos_verdict and promotion.gate; so
    # dsr == threshold FAILS. (Was `< dsr_threshold`, which let dsr == 0.95
    # pass — the single boundary drift the LOCK-027 canonical never had.)
    if dsr_v <= dsr_threshold:
        failures.append("dsr")
    if sharpe_v < sharpe_threshold:
        failures.append("sharpe_post_cost")

    n_train_events = sum(f.n_train for f in wf_report.fold_results)
    n_test_events = len(wf_report.oos_predictions)

    return ShipMetricsReport(
        sleeve=sleeve,
        git_sha=git_sha,
        as_of=dt.datetime.now(tz=dt.UTC),
        n_train_events=n_train_events,
        n_test_events=n_test_events,
        cpcv_n_groups=wf_report.n_groups,
        cpcv_n_test_groups=wf_report.n_test_groups,
        embargo_pct=wf_report.embargo_pct,
        n_trials=resolved_n_trials,
        metrics=ShipRuleMetrics(
            auc=auc_v,
            path_ic=path_ic_v,
            dsr=dsr_v,
            sharpe_post_cost=sharpe_v,
        ),
        ship_rule=ShipRuleDecision(
            mode=mode,
            auc_threshold=auc_threshold,
            path_ic_threshold=path_ic_threshold,
            dsr_threshold=dsr_threshold,
            sharpe_threshold=sharpe_threshold,
            cost_bps=effective_cost_bps,
            passed=(len(failures) == 0),
            blocking_failures=failures,
        ),
    )
