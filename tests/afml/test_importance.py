"""Tests for :mod:`optionsr.lib.afml.importance`."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
from sklearn.tree import DecisionTreeClassifier

from optionsr.lib.afml.importance import mda, mdi, sfi


class _ShallowStump(DecisionTreeClassifier):
    """Depth-1 stump — capacity too small to memorise noise columns.

    Used in SFI tests so that informative features genuinely outscore noise.
    """

    def __init__(self) -> None:
        super().__init__(max_depth=1, random_state=0)


def _synth_dataset(seed: int = 0) -> tuple[pd.DataFrame, pd.Series]:
    X_arr, y_arr = make_classification(
        n_samples=200,
        n_features=4,
        n_informative=2,
        n_redundant=0,
        n_repeated=0,
        random_state=seed,
        shuffle=False,
    )
    columns = ["info_a", "info_b", "noise_a", "noise_b"]
    X = pd.DataFrame(X_arr, columns=columns)
    y = pd.Series(y_arr, name="y")
    return X, y


def _fitted_rf(X: pd.DataFrame, y: pd.Series, seed: int = 0) -> RandomForestClassifier:
    rf = RandomForestClassifier(n_estimators=5, random_state=seed)
    rf.fit(X, y)
    return rf


class TestMDI:
    def test_returns_series_indexed_by_features(self) -> None:
        X, y = _synth_dataset()
        rf = _fitted_rf(X, y)
        s = mdi(rf)
        assert isinstance(s, pd.Series)
        assert list(s.index) == list(X.columns)
        assert s.notna().all()
        assert float(s.sum()) == pytest.approx(1.0, abs=1e-9)

    def test_informative_features_outscore_noise(self) -> None:
        X, y = _synth_dataset(seed=1)
        rf = _fitted_rf(X, y, seed=1)
        s = mdi(rf)
        info_mean = float((s["info_a"] + s["info_b"]) / 2.0)
        noise_mean = float((s["noise_a"] + s["noise_b"]) / 2.0)
        assert info_mean > noise_mean

    def test_raises_on_estimator_without_importances(self) -> None:
        class _Bare:
            pass

        with pytest.raises(AttributeError, match="feature_importances_"):
            mdi(_Bare())  # type: ignore[arg-type]


class TestMDA:
    def test_returns_series_indexed_by_features(self) -> None:
        X, y = _synth_dataset(seed=2)
        rf = _fitted_rf(X, y, seed=2)
        s = mda(rf, X, y, scorer=accuracy_score)
        assert isinstance(s, pd.Series)
        assert list(s.index) == list(X.columns)
        assert s.notna().all()
        # Sum of drops should be strictly positive for a model with any skill.
        assert float(s.sum()) > 0.0

    def test_informative_drop_exceeds_noise_drop(self) -> None:
        X, y = _synth_dataset(seed=3)
        rf = _fitted_rf(X, y, seed=3)
        s = mda(rf, X, y, scorer=accuracy_score)
        info_drop = float((s["info_a"] + s["info_b"]) / 2.0)
        noise_drop = float((s["noise_a"] + s["noise_b"]) / 2.0)
        assert info_drop > noise_drop

    def test_scorer_is_invoked(self) -> None:
        X, y = _synth_dataset(seed=4)
        rf = _fitted_rf(X, y, seed=4)

        call_count = {"n": 0}

        def counting_scorer(y_true: np.ndarray, y_pred: np.ndarray) -> float:
            call_count["n"] += 1
            return float(accuracy_score(y_true, y_pred))

        mda(rf, X, y, scorer=counting_scorer)
        # 1 baseline + len(columns) permutations.
        assert call_count["n"] == 1 + len(X.columns)

    def test_length_mismatch_raises(self) -> None:
        X, y = _synth_dataset(seed=5)
        rf = _fitted_rf(X, y, seed=5)
        with pytest.raises(ValueError, match="length mismatch"):
            mda(rf, X, y.iloc[:-1], scorer=accuracy_score)


class TestSFI:
    def test_returns_series_indexed_by_features(self) -> None:
        X, y = _synth_dataset(seed=6)
        s = sfi(_ShallowStump, X, y, scorer=accuracy_score)
        assert isinstance(s, pd.Series)
        assert list(s.index) == list(X.columns)
        assert s.notna().all()
        assert float(s.sum()) > 0.0

    def test_informative_features_outscore_noise(self) -> None:
        # Use a depth-1 stump so noise features cannot memorise the labels.
        X, y = _synth_dataset(seed=7)
        s = sfi(_ShallowStump, X, y, scorer=accuracy_score)
        info_mean = float((s["info_a"] + s["info_b"]) / 2.0)
        noise_mean = float((s["noise_a"] + s["noise_b"]) / 2.0)
        assert info_mean > noise_mean

    def test_length_mismatch_raises(self) -> None:
        X, y = _synth_dataset(seed=8)
        with pytest.raises(ValueError, match="length mismatch"):
            sfi(_ShallowStump, X, y.iloc[:-1], scorer=accuracy_score)
