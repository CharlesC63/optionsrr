"""Tests for :mod:`optionsr.lib.afml.cpcv`."""

from __future__ import annotations

from math import comb

import numpy as np
import pytest

from optionsr.lib.afml.cpcv import PurgedCPCV


class TestPurgedCPCV:
    def test_get_n_splits_is_combinatorial(self) -> None:
        cv = PurgedCPCV(n_splits=6, test_groups=2)
        assert cv.get_n_splits() == comb(6, 2) == 15

    def test_split_disjoint_and_covering(self) -> None:
        n = 100
        X = np.zeros((n, 3))
        cv = PurgedCPCV(n_splits=5, test_groups=1, embargo_pct=0.0)
        splits = list(cv.split(X))
        assert len(splits) == 5
        for train_idx, test_idx in splits:
            # No overlap between train and test.
            assert len(np.intersect1d(train_idx, test_idx)) == 0
            # Together they cover the whole dataset when embargo is zero.
            assert set(train_idx.tolist()) | set(test_idx.tolist()) == set(range(n))
            # Indexes are sorted ascending.
            assert np.all(np.diff(train_idx) >= 0)
            assert np.all(np.diff(test_idx) >= 0)

    def test_embargo_removes_rows_from_train(self) -> None:
        n = 100
        cv = PurgedCPCV(n_splits=5, test_groups=1, embargo_pct=0.05)
        for train_idx, test_idx in cv.split(np.zeros(n)):
            # Embargo of 5 rows on each side; train should never include rows
            # within 5 of a test row.
            for ti in test_idx:
                close = train_idx[(train_idx >= ti - 5) & (train_idx <= ti + 5)]
                assert len(close) == 0

    def test_test_groups_two_yields_combinations(self) -> None:
        cv = PurgedCPCV(n_splits=4, test_groups=2, embargo_pct=0.0)
        splits = list(cv.split(np.zeros(40)))
        assert len(splits) == comb(4, 2) == 6
        # Every test set should be roughly 2/4 of n = 20 rows.
        for _, test_idx in splits:
            assert 18 <= len(test_idx) <= 22

    def test_invalid_construction_raises(self) -> None:
        with pytest.raises(ValueError, match="n_splits"):
            PurgedCPCV(n_splits=1)
        with pytest.raises(ValueError, match="test_groups"):
            PurgedCPCV(n_splits=4, test_groups=4)
        with pytest.raises(ValueError, match="embargo_pct"):
            PurgedCPCV(n_splits=4, embargo_pct=1.0)

    def test_too_few_samples_raises(self) -> None:
        cv = PurgedCPCV(n_splits=10)
        with pytest.raises(ValueError, match="n_samples"):
            list(cv.split(np.zeros(5)))

    def test_accepts_sequence_without_shape(self) -> None:
        cv = PurgedCPCV(n_splits=3, test_groups=1, embargo_pct=0.0)
        splits = list(cv.split(list(range(30))))
        assert len(splits) == 3
