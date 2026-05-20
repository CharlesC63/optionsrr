"""Purged combinatorial cross-validation (López de Prado AFML §7.4).

The Regime model uses N=8 outer time-blocks, K=2 test blocks per fold →
C(8, 2) = 28 folds.  Embargo of 10 trading days separates the last bar of
any train block from the first bar of any adjacent test block (and vice
versa), purging contamination from rolling-window features that look back
< 10 bars.

This module is intentionally small and self-contained because the Phase 8
__regime__ work is a model-level training script, not a sleeve under the
strategy four-metric ship rule.  The full ``optionsr.lib.afml`` CPCV
machinery is overkill for a 4-state HMM + LightGBM twin.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np


@dataclass(frozen=True)
class CPCVFold:
    """One purged combinatorial CV fold (train+test indices into the matrix)."""

    fold_id: int
    train_idx: np.ndarray
    test_idx: np.ndarray
    test_block_ids: tuple[int, ...]


def _block_boundaries(n_rows: int, n_blocks: int) -> list[tuple[int, int]]:
    """Split ``[0, n_rows)`` into ``n_blocks`` near-equal contiguous slices.

    Returns
    -------
    List of ``(start, stop)`` tuples with ``stop`` exclusive.  Together they
    partition ``[0, n_rows)`` with no gaps or overlaps.
    """
    if n_blocks <= 0:
        raise ValueError(f"n_blocks must be positive, got {n_blocks}")
    if n_rows < n_blocks:
        raise ValueError(f"n_rows ({n_rows}) must be >= n_blocks ({n_blocks})")

    # numpy.array_split-style: distribute the remainder across the first
    # few blocks so block lengths differ by at most 1.
    base = n_rows // n_blocks
    extra = n_rows % n_blocks
    boundaries: list[tuple[int, int]] = []
    start = 0
    for i in range(n_blocks):
        length = base + (1 if i < extra else 0)
        boundaries.append((start, start + length))
        start += length
    return boundaries


def make_cpcv_folds(
    n_rows: int,
    *,
    n_blocks: int = 8,
    n_test_blocks: int = 2,
    embargo_bars: int = 10,
) -> list[CPCVFold]:
    """Build all C(``n_blocks``, ``n_test_blocks``) purged combinatorial folds.

    Each fold designates ``n_test_blocks`` of the ``n_blocks`` time blocks
    as held-out test; the remaining ``n_blocks - n_test_blocks`` are
    training.  An embargo of ``embargo_bars`` rows is purged from the
    training side around every test block on both ends — AFML §7.4.

    Parameters
    ----------
    n_rows:
        Total number of rows in the feature matrix (caller has already
        chronologically sorted).
    n_blocks:
        N outer time blocks (default 8).
    n_test_blocks:
        K test blocks per fold (default 2 → 28 folds).
    embargo_bars:
        Trading-day embargo on both sides of every test block (default 10).

    Returns
    -------
    List of ``CPCVFold`` objects, one per combinatorial selection.  Folds
    are returned in the order returned by ``itertools.combinations``,
    which is lexicographic on test-block id tuples.

    Notes
    -----
    The embargo is enforced by *purging* the embargo zone from the train
    indices, not from the test indices.  Test indices are exactly the rows
    inside the selected test blocks.  ``test_features.py::test_cpcv_embargo``
    asserts the gap.
    """
    boundaries = _block_boundaries(n_rows, n_blocks)
    folds: list[CPCVFold] = []
    for fold_id, test_blocks in enumerate(combinations(range(n_blocks), n_test_blocks)):
        # Test indices: union of the selected test-block index ranges.
        test_idx_list: list[np.ndarray] = []
        purged_zones: list[tuple[int, int]] = []  # (start, stop) inclusive of embargo
        for b in test_blocks:
            start, stop = boundaries[b]
            test_idx_list.append(np.arange(start, stop))
            # Embargo zone around the test block (clipped to [0, n_rows)).
            zone_start = max(0, start - embargo_bars)
            zone_stop = min(n_rows, stop + embargo_bars)
            purged_zones.append((zone_start, zone_stop))
        test_idx = np.sort(np.concatenate(test_idx_list))

        # Train indices: complement of the purged zones.
        purged_mask = np.zeros(n_rows, dtype=bool)
        for zone_start, zone_stop in purged_zones:
            purged_mask[zone_start:zone_stop] = True
        train_idx = np.flatnonzero(~purged_mask)

        folds.append(
            CPCVFold(
                fold_id=fold_id,
                train_idx=train_idx,
                test_idx=test_idx,
                test_block_ids=tuple(test_blocks),
            )
        )
    return folds


def expected_fold_count(n_blocks: int = 8, n_test_blocks: int = 2) -> int:
    """C(n_blocks, n_test_blocks) — used for assertions in tests."""
    from math import comb

    return comb(n_blocks, n_test_blocks)
