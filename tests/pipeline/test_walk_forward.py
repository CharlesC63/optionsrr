"""Walk-forward CPCV tests — phase8.md §7.5 anchors + 3 bonus (PR-K).

Five required anchors:
1. CPCV partitions: train ∩ test == ∅ for every fold.
2. Embargo: train rows fall outside the [test_start - emb, test_end + emb)
   window for every fold.  Note: this verifies the **index-window**
   embargo PurgedCPCV actually does, not t1-based purging (PR-K §13.3).
3. Path coverage: each path's test indices union to range(n), no row
   appears twice in a path.
4. OOS predictions exist for every row.
5. Naive `events.t1` is rejected with `ValueError("tz-aware")`.

Three bonus (adapter-seam guards):
6. n_groups < 4 → `ValueError("n_groups must be >= 4")`.
7. embargo_pct ≥ 0.1 → `ValueError("embargo_pct must satisfy")`.
8. `fold_sharpes` length matches `paths` length; all entries finite.

The fixture matrix is 120 rows, 2 features, 3-class y with ~40/40
balance after dropping the y==0 rows.  Model factory is
LogisticRegression with a fixed random_state.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable

import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression

from optionsr.lib.afml.cpcv import PurgedCPCV
from optionsr.pipeline.models import StitchReport, TrainingMatrix
from optionsr.pipeline.walk_forward import walk_forward

UTC = dt.UTC


# --- Fixtures ----------------------------------------------------------------


def _make_training_matrix(n: int = 120, seed: int = 20260519) -> TrainingMatrix:
    rng = np.random.default_rng(seed)
    x_df = pd.DataFrame(rng.standard_normal((n, 2)), columns=["f8", "f9"])
    y = pd.Series(
        rng.choice([-1, 0, 1], size=n, p=[0.4, 0.2, 0.4]).astype("int8"),
        name="label",
    )
    w = pd.Series(np.ones(n, dtype=np.float64), name="w")
    as_of = pd.date_range("2025-01-01T14:30:00Z", periods=n, freq="1min", tz=UTC)
    events = pd.DataFrame(
        {
            "ticker": ["AAPL"] * n,
            "as_of": as_of,
            "t1": as_of + pd.Timedelta(minutes=30),
            "h_seconds": [1800] * n,
            "sigma_t": [0.01] * n,
        }
    )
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


@pytest.fixture
def training_matrix() -> TrainingMatrix:
    return _make_training_matrix()


@pytest.fixture
def model_factory() -> Callable[[], LogisticRegression]:
    def _factory() -> LogisticRegression:
        return LogisticRegression(random_state=42, max_iter=200)

    return _factory


# --- §7.5 #1 -----------------------------------------------------------------


def test_cpcv_partitions_have_no_overlap(training_matrix: TrainingMatrix, model_factory: Callable):
    report = walk_forward(matrix=training_matrix, model_factory=model_factory)
    # Re-run the splitter to compare against (train, test) directly — the
    # lib is deterministic.
    splitter = PurgedCPCV(n_splits=6, test_groups=2, embargo_pct=0.01)
    for fold_idx, (train_idx, test_idx) in enumerate(splitter.split(training_matrix.X.to_numpy())):
        assert set(train_idx.tolist()).isdisjoint(
            test_idx.tolist()
        ), f"fold {fold_idx}: train/test overlap"
    assert len(report.fold_results) == 15


# --- §7.5 #2 -----------------------------------------------------------------


def test_cpcv_embargo_excludes_t1_overlap(training_matrix: TrainingMatrix):
    # PurgedCPCV does *index-window* percentage embargo. With n=120 and
    # embargo_pct=0.05 (5% of 120 = 6 rows) embargo bands are wide enough
    # to be unambiguous in assertions.
    n = len(training_matrix.X)
    embargo_pct = 0.05
    splitter = PurgedCPCV(n_splits=6, test_groups=2, embargo_pct=embargo_pct)
    embargo_rows = int(np.floor(embargo_pct * n))
    # Group boundaries match `np.array_split(np.arange(n), 6)`.
    group_bounds = [(int(g[0]), int(g[-1]) + 1) for g in np.array_split(np.arange(n), 6)]
    for train_idx, test_idx in splitter.split(training_matrix.X.to_numpy()):
        train_set = set(int(i) for i in train_idx.tolist())
        for g_start, g_end in group_bounds:
            if not any(g_start <= int(t) < g_end for t in test_idx.tolist()):
                continue
            band_start = max(0, g_start - embargo_rows)
            band_end = min(n, g_end + embargo_rows)
            overlap = train_set.intersection(range(band_start, band_end))
            assert not overlap, (
                f"train rows {sorted(overlap)} sit inside the embargo band "
                f"[{band_start}, {band_end}) around test group "
                f"[{g_start}, {g_end})"
            )


# --- §7.5 #3 -----------------------------------------------------------------


def test_cpcv_paths_cover_every_test_row_exactly_once(
    training_matrix: TrainingMatrix, model_factory: Callable
):
    report = walk_forward(matrix=training_matrix, model_factory=model_factory)
    n = len(training_matrix.X)

    # Recover (test_idx) per fold by re-running the splitter deterministically.
    splitter = PurgedCPCV(n_splits=6, test_groups=2, embargo_pct=0.01)
    test_indices_per_fold = [
        test_idx for _, test_idx in splitter.split(training_matrix.X.to_numpy())
    ]

    assert len(report.paths) == 5  # C(6-1, 2-1) = 5
    for path_idx, path in enumerate(report.paths):
        covered: list[int] = []
        for fold_idx in path:
            covered.extend(int(i) for i in test_indices_per_fold[fold_idx])
        assert sorted(covered) == list(range(n)), (
            f"path {path_idx} test-coverage mismatch: "
            f"len={len(covered)}, unique={len(set(covered))}"
        )
        assert len(set(covered)) == n, f"path {path_idx}: row repeated within path"


# --- §7.5 #4 -----------------------------------------------------------------


def test_walk_forward_returns_oos_for_every_row(
    training_matrix: TrainingMatrix, model_factory: Callable
):
    report = walk_forward(matrix=training_matrix, model_factory=model_factory)
    assert len(report.oos_predictions) == 120
    assert report.oos_predictions.notna().all()
    assert (report.oos_predictions >= 0.0).all()
    assert (report.oos_predictions <= 1.0).all()


# --- §7.5 #5 -----------------------------------------------------------------


def test_walk_forward_rejects_naive_t1(model_factory: Callable):
    naive_matrix = _make_training_matrix()
    naive_matrix.events["t1"] = naive_matrix.events["t1"].dt.tz_localize(None)
    with pytest.raises(ValueError, match="tz-aware"):
        walk_forward(matrix=naive_matrix, model_factory=model_factory)


# --- Bonus #6 ----------------------------------------------------------------


def test_walk_forward_rejects_n_groups_lt_4(
    training_matrix: TrainingMatrix, model_factory: Callable
):
    with pytest.raises(ValueError, match="n_groups must be >= 4"):
        walk_forward(
            matrix=training_matrix,
            model_factory=model_factory,
            n_groups=3,
            n_test_groups=1,
        )


# --- Bonus #7 ----------------------------------------------------------------


def test_walk_forward_rejects_embargo_ge_0_1(
    training_matrix: TrainingMatrix, model_factory: Callable
):
    with pytest.raises(ValueError, match="embargo_pct must satisfy"):
        walk_forward(
            matrix=training_matrix,
            model_factory=model_factory,
            embargo_pct=0.15,
        )


# --- Bonus #8 ----------------------------------------------------------------


def test_walk_forward_fold_sharpes_length_matches_paths(
    training_matrix: TrainingMatrix, model_factory: Callable
):
    report = walk_forward(matrix=training_matrix, model_factory=model_factory)
    # Field is named `fold_sharpes` but semantics is per-path (PR-K §13.6).
    assert len(report.fold_sharpes) == len(report.paths)
    assert all(np.isfinite(s) for s in report.fold_sharpes)
