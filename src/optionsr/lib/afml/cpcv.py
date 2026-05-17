"""AFML Ch 7 — Purged Combinatorial Cross-Validation.

Exports :class:`PurgedCPCV`, a scikit-learn-compatible splitter.

Semantics (AFML §7.4):

* The dataset is divided into ``n_splits`` contiguous, equally-sized
  groups along its row order.
* Every C(``n_splits``, ``test_groups``) combination of ``test_groups``
  groups becomes one test set; the remaining ``n_splits - test_groups``
  groups form the training set.
* A symmetric **embargo** of ``embargo_pct`` of the dataset length is
  removed from the training set on **both** sides of each test group to
  guard against information leakage from serially-correlated labels.

# ---- DIVERGENCE FROM mlfinpy ----
``mlfinpy`` does not currently ship a CPCV splitter. The reference
implementation in the AFML companion repo by Hudson & Thames is GPL'd; we
re-implement here under MIT with the same mathematical contract.
"""

from __future__ import annotations

from collections.abc import Iterator
from itertools import combinations
from math import comb
from typing import Any

import numpy as np
import numpy.typing as npt

__all__ = ["PurgedCPCV"]


class PurgedCPCV:
    """Purged Combinatorial Cross-Validation splitter.

    Args:
        n_splits: Number of contiguous groups to partition the dataset into.
            Must be ``>= 2``.
        test_groups: Number of groups assigned to the test fold per split.
            Must satisfy ``1 <= test_groups < n_splits``.
        embargo_pct: Symmetric embargo as a fraction of the total dataset
            length, removed from the training set on both sides of each test
            group. Must be in ``[0, 1)``.

    Yields (from :meth:`split`):
        ``(train_idx, test_idx)`` tuples of ``np.int64`` arrays.

    The class is sklearn-compatible: it exposes ``split(X, y=None,
    groups=None)`` and ``get_n_splits(X=None, y=None, groups=None)``.
    """

    def __init__(
        self,
        n_splits: int = 6,
        test_groups: int = 2,
        embargo_pct: float = 0.01,
    ) -> None:
        if n_splits < 2:
            raise ValueError(f"n_splits must be >= 2, got {n_splits!r}")
        if not 1 <= test_groups < n_splits:
            raise ValueError(
                f"test_groups must satisfy 1 <= test_groups < n_splits; "
                f"got test_groups={test_groups!r}, n_splits={n_splits!r}"
            )
        if not 0.0 <= embargo_pct < 1.0:
            raise ValueError(f"embargo_pct must be in [0, 1), got {embargo_pct!r}")
        self.n_splits = n_splits
        self.test_groups = test_groups
        self.embargo_pct = embargo_pct

    def get_n_splits(
        self,
        X: Any = None,
        y: Any = None,
        groups: Any = None,
    ) -> int:
        """Return the number of splitting iterations.

        Equal to ``C(n_splits, test_groups)`` regardless of inputs.
        """
        return comb(self.n_splits, self.test_groups)

    def split(
        self,
        X: Any,
        y: Any = None,
        groups: Any = None,
    ) -> Iterator[tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]]:
        """Yield train / test index arrays for every group combination.

        Args:
            X: Any object with a length (``len(X)`` or ``X.shape[0]``).
            y: Ignored (sklearn-compat signature).
            groups: Ignored (sklearn-compat signature).

        Yields:
            ``(train_idx, test_idx)`` tuples of int64 numpy arrays.
        """
        n_samples = _infer_length(X)
        if n_samples < self.n_splits:
            raise ValueError(f"n_samples ({n_samples}) must be >= n_splits ({self.n_splits})")

        # Contiguous group boundaries: np.array_split gives near-equal
        # partitions. We need the [start, end) bounds of each group, so we
        # convert the resulting index arrays to (start, end) pairs.
        group_index = np.array_split(np.arange(n_samples, dtype=np.int64), self.n_splits)
        bounds: list[tuple[int, int]] = [(int(g[0]), int(g[-1]) + 1) for g in group_index]
        embargo = int(np.floor(self.embargo_pct * n_samples))

        for combo in combinations(range(self.n_splits), self.test_groups):
            test_mask = np.zeros(n_samples, dtype=bool)
            train_mask = np.ones(n_samples, dtype=bool)
            for g in combo:
                start, end = bounds[g]
                test_mask[start:end] = True
                # Drop the test slice from train.
                train_mask[start:end] = False
                # Symmetric embargo: drop ``embargo`` rows before and after
                # each test group from the training set.
                emb_start = max(0, start - embargo)
                emb_end = min(n_samples, end + embargo)
                train_mask[emb_start:emb_end] = False
            # Re-add test rows we may have zeroed in embargo (shouldn't
            # happen since test_mask is disjoint and we never set test=False),
            # then split.
            yield (
                np.flatnonzero(train_mask).astype(np.int64),
                np.flatnonzero(test_mask).astype(np.int64),
            )


def _infer_length(X: Any) -> int:
    """Best-effort length inference for sklearn-style inputs."""
    if hasattr(X, "shape"):
        shape = X.shape
        if isinstance(shape, tuple) and len(shape) > 0:
            return int(shape[0])
    return len(X)
