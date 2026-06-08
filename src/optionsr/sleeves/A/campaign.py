"""Sleeve-A (Strategy 006) v2 meta-label campaign — CPCV + LOCK-025 gate.

Judges the meta-labeler on **modeled option P&L** (the directional debit-
vertical sim), never the underlying price. The economic per-event return is
``ret_on_debit`` (net, post-cost / entry debit at risk); the meta-label is
the binary option-PnL win (``net_pnl > 0``).

* **H0 (control)** — take every bull_aligned-onset event (raw v2 side-model,
  no meta-labeler): the "before".
* **H1 / H2 (promotable, N=2)** — XGBoost binary take/pass over the feature
  set, OOS via ``PurgedCPCV(6, 2, 0.01)``; position = take iff OOS
  ``P(win) > 0.5``; the per-event economic series (taken → ret_on_debit,
  passed → 0) is fed to ``optionsr.promotion.gate.check_promotion_eligibility``
  (the sigma_SR-fixed DSR + minBTL guard, LOCK-025) at ``trial_count = 2``.

Reuses ``lib/afml`` (PurgedCPCV, importance) + ``promotion.gate``; does NOT
import ``optionsr.pipeline`` (that gate judges underlying ``meta_ret`` — the
trap LOCK-026 punished — and the import-linter forbids sleeves→pipeline).

NOTE on CPCV: ``PurgedCPCV`` purges positionally with a fixed-fraction
embargo (not t1-based). We sort events chronologically (pooled across
tickers) so contiguous groups are time blocks and the embargo drops
temporally-adjacent rows. Cross-ticker concurrency is not purged — a known
limitation of the shared splitter, recorded in the REPORT.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd
from scipy.stats import skew as _scipy_skew
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

from optionsr.lib.afml.cpcv import PurgedCPCV
from optionsr.lib.afml.gates import SHIP_AUC_MIN, SHIP_DSR_MIN, SHIP_SHARPE_MIN
from optionsr.lib.afml.importance import mda
from optionsr.promotion.gate import PromotionInputs, check_promotion_eligibility
from optionsr.sleeves.A.meta_labeler import SleeveAMetaLabeler

__all__ = [
    "HypothesisResult",
    "annualized_sharpe",
    "compute_oos_predictions",
    "run_baseline",
    "run_meta_hypothesis",
    "score_hypothesis",
    "taken_subset_skew",
]

LOGGER = logging.getLogger("sleeve_A.campaign")
TAKE_THRESHOLD = 0.5


@dataclass
class HypothesisResult:
    name: str
    n_events: int
    n_taken: int
    win_rate_all: float
    win_rate_taken: float
    mean_ret_on_debit: float
    auc: float | None
    path_ic: float | None
    post_cost_sharpe: float
    dsr: float
    minbtl_required_days: float
    history_days: int
    confluence_grade: str
    trial_count: int
    gate_eligible: bool
    gate_failures: list[str]
    lock025_pass: (
        bool  # AUC≥0.55 ∧ DSR>0.95 ∧ Sharpe≥1.0 ∧ history≥minBTL (path-IC informational, D4)
    )
    top_features: list[tuple[str, float]] = field(default_factory=list)
    skew: float = float("nan")  # skewness of the taken-subset per-event returns
    mean_ret_taken: float = float("nan")
    median_ret_taken: float = float("nan")

    def to_dict(self) -> dict:
        return asdict(self)


def annualized_sharpe(returns: np.ndarray, *, n_per_year: float) -> float:
    """Annualised Sharpe of an irregular per-event return series.

    ``n_per_year`` = events / span-in-years (avoids the median-gap pooling
    pathology when many tickers' events overlap in calendar time).
    """
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    if r.size < 2:
        return 0.0
    sd = float(np.std(r, ddof=1))
    if sd < 1e-12:  # degenerate (zero-variance) series → undefined Sharpe
        return 0.0
    return float(np.mean(r) / sd * np.sqrt(max(n_per_year, 1e-9)))


def _events_per_year(events: pd.DataFrame) -> float:
    entry = pd.to_datetime(events["trade_date"])
    exit_ = pd.to_datetime(events["exit_date"]) if "exit_date" in events else entry
    span_days = max((exit_.max() - entry.min()).days, 1)
    return len(events) * 365.25 / span_days


def _history_days(events: pd.DataFrame) -> int:
    entry = pd.to_datetime(events["trade_date"])
    exit_ = pd.to_datetime(events["exit_date"]) if "exit_date" in events else entry
    return int(max((exit_.max() - entry.min()).days, 1))


def _lock025_verdict(
    auc: float | None, dsr: float, sharpe: float, history_days: int, minbtl: float
) -> bool:
    """The LOCK-025 binding hurdles (path-IC demoted to informational, D4).

    Thresholds reference the single source of truth in ``lib/afml/gates`` rather
    than hand-rolled literals (LOCK-027 §7): ``SHIP_AUC_MIN`` == 0.55,
    ``SHIP_DSR_MIN`` == 0.95, ``SHIP_SHARPE_MIN`` == 1.0 — behavior unchanged.
    """
    return bool(
        auc is not None
        and auc >= SHIP_AUC_MIN
        and dsr > SHIP_DSR_MIN
        and sharpe >= SHIP_SHARPE_MIN
        and history_days >= minbtl
    )


def taken_subset_skew(ret: np.ndarray, take: np.ndarray) -> float:
    """Skewness of the taken-subset per-event returns (negative ⇒ small wins / big losers)."""
    r = np.asarray(ret, dtype=float)[np.asarray(take, dtype=bool)]
    r = r[np.isfinite(r)]
    if r.size < 3 or float(np.std(r)) < 1e-12:
        return float("nan")
    return float(_scipy_skew(r))


def run_baseline(
    ret_on_debit: pd.Series,
    win: pd.Series,
    events: pd.DataFrame,
    *,
    confluence_grade: str = "double-stack",
) -> HypothesisResult:
    """H0 control: take ALL events (raw v2 side-model, no meta-labeler)."""
    r = ret_on_debit.to_numpy(dtype=float)
    npy = _events_per_year(events)
    hist = _history_days(events)
    sharpe = annualized_sharpe(r, n_per_year=npy)
    gate = check_promotion_eligibility(
        PromotionInputs(
            auc=0.5,  # no classifier in the control; AUC undefined → neutral sentinel
            path_ic=0.0,
            returns=pd.Series(r),
            post_cost_sharpe=sharpe,
            trial_count=1,  # control is not a selected/promotable trial
            confluence_grade=confluence_grade,  # type: ignore[arg-type]
            history_days=hist,
        ),
        target_status="current_paper",
    )
    dsr = float(gate.metrics.get("dsr", float("nan")))
    minbtl = float(gate.metrics.get("minbtl_required_days", 0.0))
    return HypothesisResult(
        name="H0_baseline",
        n_events=len(r),
        n_taken=len(r),
        win_rate_all=float(np.mean(win.to_numpy())),
        win_rate_taken=float(np.mean(win.to_numpy())),
        mean_ret_on_debit=float(np.mean(r)),
        auc=None,
        path_ic=None,
        post_cost_sharpe=sharpe,
        dsr=dsr,
        minbtl_required_days=minbtl,
        history_days=hist,
        confluence_grade=confluence_grade,
        trial_count=1,
        gate_eligible=gate.eligible,
        gate_failures=list(gate.failures),
        lock025_pass=_lock025_verdict(None, dsr, sharpe, hist, minbtl),
        skew=taken_subset_skew(r, np.ones(len(r), dtype=bool)),
        mean_ret_taken=float(np.mean(r)) if len(r) else float("nan"),
        median_ret_taken=float(np.median(r)) if len(r) else float("nan"),
    )


def _oos_predictions(
    x: np.ndarray,
    y: np.ndarray,
    w: np.ndarray | None,
    *,
    n_groups: int,
    n_test_groups: int,
    embargo: float,
) -> np.ndarray:
    splitter = PurgedCPCV(n_splits=n_groups, test_groups=n_test_groups, embargo_pct=embargo)
    acc: dict[int, list[float]] = defaultdict(list)
    for train_idx, test_idx in splitter.split(x):
        model = SleeveAMetaLabeler()
        sw = w[train_idx] if w is not None else None
        model.fit(x[train_idx], y[train_idx], sample_weight=sw)
        proba = model.predict_win_proba(x[test_idx])
        for ridx, p in zip(test_idx.tolist(), proba, strict=True):
            acc[int(ridx)].append(float(p))
    n = len(x)
    out = np.full(n, np.nan)
    for i in range(n):
        if acc[i]:
            out[i] = float(np.mean(acc[i]))
    return out


def _feature_importance(
    x: np.ndarray, y: np.ndarray, feat_names: list[str], w: np.ndarray | None, *, top: int = 15
) -> list[tuple[str, float]]:
    """MDA on a full-data fit (AFML §8.5.2); falls back to model gain on error."""
    xdf = pd.DataFrame(x, columns=feat_names)
    ydf = pd.Series(y)
    try:
        model = SleeveAMetaLabeler().fit(x, y, sample_weight=w)

        def _auc_scorer(y_true, y_pred):
            try:
                return float(roc_auc_score(y_true, y_pred))
            except ValueError:
                return 0.5

        # mda expects a fitted estimator exposing predict; wrap proba as predict.
        class _Wrap:
            classes_ = np.array([0, 1])

            def predict(self, xx):
                return model.predict_win_proba(xx)

        imp = mda(_Wrap(), xdf, ydf, _auc_scorer)
        ranked = imp.sort_values(ascending=False)
        return [(str(k), float(v)) for k, v in ranked.head(top).items()]
    except Exception as exc:
        LOGGER.warning("MDA failed (%s); using model gain importances", exc)
        model = SleeveAMetaLabeler().fit(x, y, sample_weight=w)
        imp = pd.Series(model.feature_importances_, index=feat_names).sort_values(ascending=False)
        return [(str(k), float(v)) for k, v in imp.head(top).items()]


def compute_oos_predictions(
    features: pd.DataFrame,
    win: pd.Series,
    ret: pd.Series,
    *,
    n_groups: int = 6,
    n_test_groups: int = 2,
    embargo: float = 0.01,
) -> np.ndarray:
    """Train the meta-labeler under CPCV and return per-event OOS ``P(win)``.

    Building block reused by both ``run_meta_hypothesis`` and the underlying
    diagnostic (which trains ONE model and scores it on two economic reads).
    Sample weights are the return-attribution form (``|ret|``; uniqueness≈1 for
    sparse non-overlapping onsets).
    """
    x = features.to_numpy(dtype=float)
    y = win.to_numpy(dtype=int)
    w = np.abs(ret.to_numpy(dtype=float)) + 1e-6
    return _oos_predictions(
        x, y, w, n_groups=n_groups, n_test_groups=n_test_groups, embargo=embargo
    )


def score_hypothesis(
    name: str,
    p_oos: np.ndarray,
    win: pd.Series,
    ret: pd.Series,
    events: pd.DataFrame,
    *,
    trial_count: int = 2,
    confluence_grade: str = "double-stack",
    threshold: float = TAKE_THRESHOLD,
    top_features: list[tuple[str, float]] | None = None,
) -> HypothesisResult:
    """Score given OOS predictions + a (win label, economic return) read through the gate.

    Building block: ``take = P(win) > threshold``; the economic series is
    ``take · ret`` (passed events → 0). AUC/path-IC are computed against the
    supplied ``win``/``ret``, so the SAME ``p_oos`` can be re-scored against a
    different label/return read (e.g. the diagnostic's horizon check) without
    retraining.
    """
    y = win.to_numpy(dtype=int)
    r = ret.to_numpy(dtype=float)
    valid = np.isfinite(p_oos)
    take = valid & (p_oos > threshold)
    econ = np.where(take, r, 0.0)

    auc: float | None
    try:
        auc = (
            float(roc_auc_score(y[valid], p_oos[valid]))
            if len(set(y[valid].tolist())) > 1
            else None
        )
    except ValueError:
        auc = None
    rho, _ = spearmanr(p_oos[valid], r[valid])
    path_ic = float(rho) if np.isfinite(rho) else 0.0

    npy = _events_per_year(events)
    hist = _history_days(events)
    sharpe = annualized_sharpe(econ, n_per_year=npy)

    gate = check_promotion_eligibility(
        PromotionInputs(
            auc=auc if auc is not None else 0.5,
            path_ic=path_ic,
            returns=pd.Series(econ),
            post_cost_sharpe=sharpe,
            trial_count=trial_count,
            confluence_grade=confluence_grade,  # type: ignore[arg-type]
            history_days=hist,
        ),
        target_status="current_paper",
    )
    dsr = float(gate.metrics.get("dsr", float("nan")))
    minbtl = float(gate.metrics.get("minbtl_required_days", 0.0))

    n_taken = int(take.sum())
    r_taken = r[take]
    return HypothesisResult(
        name=name,
        n_events=int(valid.sum()),
        n_taken=n_taken,
        win_rate_all=float(np.mean(y[valid])) if valid.any() else float("nan"),
        win_rate_taken=float(np.mean(y[take])) if n_taken else float("nan"),
        mean_ret_on_debit=float(np.mean(r_taken)) if n_taken else 0.0,
        auc=auc,
        path_ic=path_ic,
        post_cost_sharpe=sharpe,
        dsr=dsr,
        minbtl_required_days=minbtl,
        history_days=hist,
        confluence_grade=confluence_grade,
        trial_count=trial_count,
        gate_eligible=gate.eligible,
        gate_failures=list(gate.failures),
        lock025_pass=_lock025_verdict(auc, dsr, sharpe, hist, minbtl),
        top_features=list(top_features) if top_features else [],
        skew=taken_subset_skew(r, take),
        mean_ret_taken=float(np.mean(r_taken)) if n_taken else float("nan"),
        median_ret_taken=float(np.median(r_taken)) if n_taken else float("nan"),
    )


def run_meta_hypothesis(
    name: str,
    features: pd.DataFrame,
    win: pd.Series,
    ret_on_debit: pd.Series,
    events: pd.DataFrame,
    *,
    trial_count: int = 2,
    confluence_grade: str = "double-stack",
    n_groups: int = 6,
    n_test_groups: int = 2,
    embargo: float = 0.01,
    threshold: float = TAKE_THRESHOLD,
    compute_importance: bool = True,
) -> HypothesisResult:
    """Run one meta-labeling hypothesis (H1/H2) through CPCV + the LOCK-025 gate.

    Thin composition of :func:`compute_oos_predictions` + MDA importance +
    :func:`score_hypothesis`. Inputs are assumed already aligned + sorted.
    """
    p_oos = compute_oos_predictions(
        features, win, ret_on_debit, n_groups=n_groups, n_test_groups=n_test_groups, embargo=embargo
    )
    top_features: list[tuple[str, float]] = []
    if compute_importance:
        x = features.to_numpy(dtype=float)
        y = win.to_numpy(dtype=int)
        w = np.abs(ret_on_debit.to_numpy(dtype=float)) + 1e-6
        top_features = _feature_importance(x, y, list(features.columns), w)
    return score_hypothesis(
        name,
        p_oos,
        win,
        ret_on_debit,
        events,
        trial_count=trial_count,
        confluence_grade=confluence_grade,
        threshold=threshold,
        top_features=top_features,
    )
