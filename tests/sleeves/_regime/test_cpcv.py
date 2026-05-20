"""Unit tests for ``optionsr.sleeves._regime.cpcv``."""

from __future__ import annotations

import numpy as np
import pytest

from optionsr.sleeves._regime import cpcv


def test_block_boundaries_partition() -> None:
    """Blocks partition ``[0, n_rows)`` with no gaps and no overlaps."""
    n = 100
    b = cpcv._block_boundaries(n, 8)
    assert b[0][0] == 0
    assert b[-1][1] == n
    for prev, nxt in zip(b, b[1:], strict=False):
        assert prev[1] == nxt[0]
    # Lengths differ by at most 1.
    lengths = [stop - start for start, stop in b]
    assert max(lengths) - min(lengths) <= 1


def test_block_boundaries_validates() -> None:
    with pytest.raises(ValueError):
        cpcv._block_boundaries(5, 8)
    with pytest.raises(ValueError):
        cpcv._block_boundaries(100, 0)


def test_fold_count_matches_combinations() -> None:
    folds = cpcv.make_cpcv_folds(1000, n_blocks=8, n_test_blocks=2, embargo_bars=10)
    assert len(folds) == cpcv.expected_fold_count(8, 2) == 28


def test_fold_count_alternative_K() -> None:
    folds = cpcv.make_cpcv_folds(1000, n_blocks=6, n_test_blocks=3, embargo_bars=5)
    assert len(folds) == cpcv.expected_fold_count(6, 3) == 20


def test_no_train_test_overlap() -> None:
    folds = cpcv.make_cpcv_folds(1000, n_blocks=8, n_test_blocks=2, embargo_bars=10)
    for f in folds:
        train_set = set(f.train_idx.tolist())
        test_set = set(f.test_idx.tolist())
        assert train_set.isdisjoint(test_set), f"fold {f.fold_id} has overlap"


def test_embargo_gap() -> None:
    """No train index falls within ``embargo_bars`` of any test index."""
    embargo = 10
    folds = cpcv.make_cpcv_folds(1000, n_blocks=8, n_test_blocks=2, embargo_bars=embargo)
    for f in folds:
        test_arr = np.sort(f.test_idx)
        train_arr = np.sort(f.train_idx)
        # For each train index, distance to nearest test index must be > embargo
        # if the test block sits between two train regions.
        for t in train_arr:
            distances = np.abs(test_arr - t)
            assert distances.min() > embargo, (
                f"fold {f.fold_id}: train idx {t} within embargo of nearest test idx "
                f"(dist={int(distances.min())} ≤ {embargo})"
            )


def test_test_indices_inside_block_ranges() -> None:
    """Each test index lies inside one of the selected test blocks."""
    n_rows = 800
    n_blocks = 8
    folds = cpcv.make_cpcv_folds(n_rows, n_blocks=n_blocks, n_test_blocks=2, embargo_bars=10)
    boundaries = cpcv._block_boundaries(n_rows, n_blocks)
    for f in folds:
        for t in f.test_idx.tolist():
            assert any(
                start <= t < stop for start, stop in [boundaries[b] for b in f.test_block_ids]
            )
