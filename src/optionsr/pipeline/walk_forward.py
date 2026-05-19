"""Phase-8 walk-forward CPCV driver (PR-K).

Consumes PR-J's :class:`~optionsr.pipeline.models.TrainingMatrix`, runs
:class:`optionsr.lib.afml.cpcv.PurgedCPCV` with
``(n_groups=6, n_test_groups=2)`` defaults (15 fold combinations,
5 paths), fits a fresh ``model_factory()`` estimator per fold with
``matrix.w`` sample weights, predicts proba on the test rows,
aggregates OOS predictions across folds, computes per-path Sharpe
(``sqrt(n)`` annualisation), and returns a
:class:`~optionsr.pipeline.models.WalkForwardReport`.

See ``docs/design/phase8.md`` §7 and ``docs/handoffs/PR-K.md`` §13
for the seven locked design decisions:

* §13.1: model trained on full 3-class ``y``; positive-class proba
  pinned via ``model.classes_`` lookup.
* §13.2: AUC computed on binarised ``{-1, +1}`` rows; degenerate
  folds get the sentinel ``auc=0.5`` + ``logger.warning``.
* §13.3: no ``t1``-based purging in PR-K; ``t1`` is validated
  (tz-aware UTC) so a future PR-9 t1-purging implementation can gate
  on the same precondition.
* §13.4: signed returns use ``sign(pred) x sign(label)``;
  ``meta_ret`` is not in :attr:`TrainingMatrix.events`.
* §13.5: ``n_trials = 1`` hard-coded for the Phase-8 PoC.
* §13.6: ``fold_sharpes`` is per-path despite the field name
  (PR-G frozen).
* §13.7: ``sqrt(n)`` Sharpe annualisation (AFML §14.4 rule of thumb).
"""

from __future__ import annotations

import datetime as dt
import logging
from collections import defaultdict
from collections.abc import Callable
from itertools import combinations
from math import comb
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from optionsr.lib.afml.cpcv import PurgedCPCV
from optionsr.pipeline.models import FoldResult, TrainingMatrix, WalkForwardReport

if TYPE_CHECKING:
    from sklearn.base import BaseEstimator

__all__ = ["walk_forward"]

logger = logging.getLogger(__name__)


# --- Helpers -----------------------------------------------------------------


def _positive_class_proba(model: BaseEstimator, x_test: np.ndarray) -> np.ndarray:
    """Return the ``+1``-class column from ``predict_proba`` (PR-K §13.1).

    Look up the column via ``model.classes_`` so we never rely on a
    hard-coded position (sklearn sorts classes ascending — for
    3-class ``{-1, 0, +1}`` the ``+1`` column is index 2, but we pin
    it programmatically).
    """
    proba = model.predict_proba(x_test)
    pos_col = list(model.classes_).index(1)
    return proba[:, pos_col]


def _binarize_for_auc(
    y_arr: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Drop ``y == 0`` rows and binarise ``{-1, +1}`` to ``{0, 1}``.

    Per PR-K.md §13.2 the AUC computation excludes the ``y == 0``
    rows but the training pipeline keeps all three classes intact.
    """
    mask = y_arr != 0
    return mask, (y_arr[mask] > 0).astype(int)


def _build_paths(
    *,
    n_groups: int,
    n_test_groups: int,
    fold_test_groups: list[tuple[int, ...]],
) -> list[list[int]]:
    """Construct CPCV paths: each path's folds partition the row space.

    A "path" is a set of ``n_groups // n_test_groups`` folds whose test
    groups are pairwise disjoint and together cover all
    ``n_groups`` groups.  There are
    ``n_paths = C(n_groups - 1, n_test_groups - 1)`` such paths;
    together they use every fold exactly
    ``n_paths * (n_groups // n_test_groups) / n_folds = 1`` time —
    a 1-factorisation of the design (AFML §12.2).

    The algorithm is depth-first backtracking: for each path, repeatedly
    pick the smallest uncovered group, try pairing it with each
    n_test_groups-1 combination of still-uncovered groups; recurse.  For
    n_groups=6, n_test_groups=2 (Phase-8 default) this finds the 5
    paths in microseconds.

    Raises:
        ValueError: if ``n_groups`` is not divisible by ``n_test_groups``.
        RuntimeError: if no 1-factorisation exists for the requested
            parameters.
    """
    if n_groups % n_test_groups != 0:
        raise ValueError(
            f"path construction requires n_groups divisible by "
            f"n_test_groups (got n_groups={n_groups}, "
            f"n_test_groups={n_test_groups})"
        )

    n_paths = comb(n_groups - 1, n_test_groups - 1)
    folds_per_path = n_groups // n_test_groups

    fold_idx_by_groups: dict[tuple[int, ...], int] = {
        tuple(sorted(combo)): idx for idx, combo in enumerate(fold_test_groups)
    }

    def _build_one(remaining: frozenset[int], used: frozenset[int]) -> list[int] | None:
        if not remaining:
            return []
        groups_sorted = sorted(remaining)
        first_g = groups_sorted[0]
        for other_combo in combinations(groups_sorted[1:], n_test_groups - 1):
            combo = tuple(sorted((first_g, *other_combo)))
            fold_idx = fold_idx_by_groups[combo]
            if fold_idx in used:
                continue
            rest = _build_one(remaining - set(combo), used | {fold_idx})
            if rest is not None:
                return [fold_idx, *rest]
        return None

    paths: list[list[int]] = []
    used_folds: frozenset[int] = frozenset()
    full_set: frozenset[int] = frozenset(range(n_groups))
    while len(paths) < n_paths:
        path = _build_one(full_set, used_folds)
        if path is None:
            raise RuntimeError(
                f"could not build path #{len(paths) + 1} of {n_paths} — "
                f"no 1-factorisation found for n_groups={n_groups}, "
                f"n_test_groups={n_test_groups}"
            )
        if len(path) != folds_per_path:
            raise RuntimeError(
                f"internal error: built path of length {len(path)} != "
                f"folds_per_path={folds_per_path}"
            )
        paths.append(path)
        used_folds = used_folds | frozenset(path)
    return paths


def _annualised_sharpe(returns: np.ndarray) -> float:
    """AFML §14.4 rule-of-thumb Sharpe for irregular cadence (§13.7)."""
    if returns.size == 0:
        return 0.0
    std = float(returns.std(ddof=0))
    if std == 0.0:
        return 0.0
    return float(returns.mean() / std * np.sqrt(returns.size))


def _require_utc_series(series: pd.Series, name: str) -> None:
    if not pd.api.types.is_datetime64_any_dtype(series):
        raise ValueError(f"{name} must be a tz-aware datetime series; got dtype={series.dtype}")
    tz = getattr(series.dt, "tz", None)
    if tz is None:
        raise ValueError(f"{name} must be tz-aware UTC; got naive series")
    offset = pd.Timestamp("2024-01-01", tz=tz).utcoffset()
    if offset != dt.timedelta(0):
        raise ValueError(f"{name} must be UTC; got tz={tz!r}")


# --- Public API --------------------------------------------------------------


def walk_forward(
    *,
    matrix: TrainingMatrix,
    model_factory: Callable[[], BaseEstimator],
    n_groups: int = 6,
    n_test_groups: int = 2,
    embargo_pct: float = 0.01,
) -> WalkForwardReport:
    """Run CPCV walk-forward training and return the §7.3 report."""
    # --- Hard guards (phase8.md §7.4, PR-K.md §6 in implementation order) --
    if n_groups < 4:
        raise ValueError(f"n_groups must be >= 4 (got {n_groups})")
    if not 1 <= n_test_groups < n_groups:
        raise ValueError(
            f"n_test_groups must satisfy 1 <= n_test_groups < n_groups "
            f"(got n_test_groups={n_test_groups}, n_groups={n_groups})"
        )
    if not 0.0 < embargo_pct < 0.1:
        raise ValueError(f"embargo_pct must satisfy 0 < embargo_pct < 0.1 (got {embargo_pct})")
    if "t1" not in matrix.events.columns:
        raise ValueError("matrix.events must have a 't1' column")
    # TODO(phase-9): t1-based purging (AFML §7.4.2). PurgedCPCV currently
    #                uses index-window percentage embargo; this guard
    #                exists so future t1-purging gates on the same
    #                tz-aware precondition.
    _require_utc_series(matrix.events["t1"], "matrix.events['t1']")

    n = len(matrix.X)
    if n < n_groups:
        raise ValueError(f"len(matrix.X) ({n}) must be >= n_groups ({n_groups})")

    # --- Splitter setup -----------------------------------------------------
    splitter = PurgedCPCV(
        n_splits=n_groups,
        test_groups=n_test_groups,
        embargo_pct=embargo_pct,
    )
    # Reconstruct the deterministic fold-test-groups ordering the lib uses.
    fold_test_groups = list(combinations(range(n_groups), n_test_groups))
    paths = _build_paths(
        n_groups=n_groups,
        n_test_groups=n_test_groups,
        fold_test_groups=fold_test_groups,
    )

    # --- Per-fold training loop --------------------------------------------
    x_arr = np.ascontiguousarray(matrix.X.to_numpy(dtype=np.float64))
    y_arr = matrix.y.to_numpy()
    w_arr = matrix.w.to_numpy(dtype=np.float64)

    fold_results: list[FoldResult] = []
    oos_pred_accum: dict[int, list[float]] = defaultdict(list)
    fold_oos_returns: list[np.ndarray] = []

    for fold_idx, (train_idx, test_idx) in enumerate(splitter.split(x_arr)):
        model = model_factory()
        model.fit(x_arr[train_idx], y_arr[train_idx], sample_weight=w_arr[train_idx])
        proba_test = _positive_class_proba(model, x_arr[test_idx])

        # AUC on binarised {-1, +1} rows (§13.2). Degenerate folds
        # (fewer than 2 non-zero labels) get the 0.5 sentinel + warning.
        mask, y_bin = _binarize_for_auc(y_arr[test_idx])
        if mask.sum() < 2 or len(np.unique(y_bin)) < 2:
            logger.warning(
                "walk_forward: degenerate AUC fold %d "
                "(non-zero rows=%d, unique classes=%d) — recording auc=0.5",
                fold_idx,
                int(mask.sum()),
                len(np.unique(y_bin)) if mask.sum() else 0,
            )
            auc = 0.5
        else:
            auc = float(roc_auc_score(y_bin, proba_test[mask]))

        fold_results.append(
            FoldResult(
                fold_idx=fold_idx,
                n_train=len(train_idx),
                n_test=len(test_idx),
                auc=auc,
            )
        )

        # Accumulate OOS proba per row index.
        for row_idx, p in zip(test_idx.tolist(), proba_test, strict=True):
            oos_pred_accum[int(row_idx)].append(float(p))

        # Per-fold signed returns under the sign(pred) x sign(label)
        # convention (§13.4). 0.5 threshold splits +1/-1 direction.
        direction = np.where(proba_test > 0.5, 1, -1)
        fold_oos_returns.append(direction.astype(np.float64) * y_arr[test_idx].astype(np.float64))

    # --- OOS predictions aggregation (phase8.md §7.3) ----------------------
    oos_predictions = pd.Series(
        {row_idx: float(np.mean(preds)) for row_idx, preds in oos_pred_accum.items()},
        name="oos_pred",
        dtype=np.float64,
    )
    oos_predictions = oos_predictions.reindex(np.arange(n)).sort_index()

    if not oos_predictions.notna().all():
        missing = int(oos_predictions.isna().sum())
        raise ValueError(
            f"walk_forward left {missing} training rows OOS-unpredicted "
            "(should be 0 — every row is tested in n_paths folds)"
        )

    # --- Per-path Sharpe (§7.3 / §13.6) ------------------------------------
    fold_sharpes: list[float] = []
    for path in paths:
        path_returns = np.concatenate([fold_oos_returns[f] for f in path])
        fold_sharpes.append(_annualised_sharpe(path_returns))

    return WalkForwardReport(
        n_groups=n_groups,
        n_test_groups=n_test_groups,
        embargo_pct=embargo_pct,
        fold_results=fold_results,
        paths=paths,
        oos_predictions=oos_predictions,
        fold_sharpes=fold_sharpes,
        n_trials=1,  # PR-K §13.5 lock
    )
