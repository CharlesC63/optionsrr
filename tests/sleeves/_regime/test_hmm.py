"""Unit tests for ``optionsr.sleeves._regime.hmm``.

Synthetic 2-regime time series.  Use a 2-state HMM (not 4) to keep the
unit test fast + reliable; the 4-state model is exercised end-to-end in
``train.py`` against real S3 parquets.
"""

from __future__ import annotations

import numpy as np
import pytest

from optionsr.sleeves._regime import hmm


@pytest.fixture
def synthetic_2regime() -> tuple[np.ndarray, np.ndarray]:
    """200 bars from two well-separated Gaussian regimes.

    Regime A: mean=[0, 0], cov=I; Regime B: mean=[3, 3], cov=I.
    Switch every 50 bars to give the HMM something obvious to recover.
    """
    rng = np.random.default_rng(0)
    n_per = 50
    a = rng.multivariate_normal([0, 0], np.eye(2), size=n_per)
    b = rng.multivariate_normal([3, 3], np.eye(2), size=n_per)
    X = np.vstack([a, b, a, b])
    y = np.array([0] * n_per + [1] * n_per + [0] * n_per + [1] * n_per)
    return X, y


def test_standard_scaler_roundtrip() -> None:
    rng = np.random.default_rng(1)
    X = rng.normal(loc=5.0, scale=2.0, size=(100, 3))
    s = hmm.StandardScaler().fit(X)
    Y = s.transform(X)
    np.testing.assert_allclose(Y.mean(axis=0), 0.0, atol=1e-8)
    np.testing.assert_allclose(Y.std(axis=0), 1.0, atol=1e-8)


def test_2state_hmm_recovers_synthetic_regimes(
    synthetic_2regime: tuple[np.ndarray, np.ndarray],
) -> None:
    """Fitting a 2-state HMM should recover the synthetic labels >= 90%."""
    X, y_true = synthetic_2regime
    model = hmm.fit_4state_hmm(X, n_components=2)
    pred = model.predict(X)
    # State labels are arbitrary — try both polarities and take the best.
    direct = (pred == y_true).mean()
    flipped = (pred == (1 - y_true)).mean()
    accuracy = max(direct, flipped)
    assert accuracy > 0.9, f"2-state HMM only recovered {accuracy:.2%} of synthetic labels"


def test_baseline_loglik_lower_than_4state(
    synthetic_2regime: tuple[np.ndarray, np.ndarray],
) -> None:
    """1-state baseline should not outperform the 2-state HMM on a 2-regime series."""
    X, _ = synthetic_2regime
    model_2 = hmm.fit_4state_hmm(X, n_components=2)
    baseline = hmm.fit_baseline(X)
    ll_2 = model_2.score(X)
    ll_1 = baseline.score(X)
    assert ll_2 > ll_1


def test_evaluate_fold_per_bar_improvement(
    synthetic_2regime: tuple[np.ndarray, np.ndarray],
) -> None:
    """Per-bar improvement is positive on a clearly multi-regime series."""
    X, _ = synthetic_2regime
    scaler = hmm.StandardScaler().fit(X[:150])
    X_train = scaler.transform(X[:150])
    X_test = scaler.transform(X[150:])
    res = hmm.evaluate_fold(fold_id=0, X_train_std=X_train, X_test_std=X_test)
    # On a clear 2-regime series the 4-state HMM should still beat the
    # 1-state baseline (any extra components collapse harmlessly).
    assert res.per_bar_improvement_nats > 0
    assert res.viterbi_states.shape == (50,)
