"""Unit tests for ``optionsr.sleeves._regime.lightgbm_twin``."""

from __future__ import annotations

import numpy as np
import pytest

from optionsr.sleeves._regime import lightgbm_twin


def test_build_lgb_features_dim_expansion() -> None:
    """Output dim = D_base * 3 (base + rolling mean + rolling std)."""
    X = np.arange(60).reshape(20, 3).astype("float64")
    names = ["a", "b", "c"]
    Y, new_names = lightgbm_twin.build_lgb_features(X, names)
    assert Y.shape == (20, 9)
    assert new_names == [
        "a",
        "b",
        "c",
        "a_roll_mean_5",
        "b_roll_mean_5",
        "c_roll_mean_5",
        "a_roll_std_5",
        "b_roll_std_5",
        "c_roll_std_5",
    ]


def test_regime_change_labels() -> None:
    """``y[t]=1`` iff at least one bar in ``[t+1, t+K]`` differs from ``viterbi[t]``."""
    v = np.array([0, 0, 0, 1, 1, 1, 1, 2, 2, 2])
    y = lightgbm_twin.build_regime_change_labels(v, k_ahead=3)
    # last k_ahead rows are labelled 0 by construction (no future).
    # t=3 sees future [1,1,1] (still in regime 1) → 0.
    # t=4 sees future [1,1,2] (regime 2 appears) → 1.
    expected = np.array([1, 1, 1, 0, 1, 1, 1, 0, 0, 0])
    np.testing.assert_array_equal(y, expected)


def test_roc_auc_perfect_separation() -> None:
    """AUC == 1.0 for monotonically separated probabilities."""
    y = np.array([0, 0, 0, 1, 1, 1])
    p = np.array([0.1, 0.2, 0.3, 0.7, 0.8, 0.9])
    assert lightgbm_twin._roc_auc(y, p) == pytest.approx(1.0)


def test_roc_auc_random() -> None:
    """AUC ~= 0.5 for random probabilities."""
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, size=500)
    p = rng.uniform(size=500)
    auc = lightgbm_twin._roc_auc(y, p)
    assert 0.4 <= auc <= 0.6


def test_fit_and_evaluate_known_pattern() -> None:
    """LightGBM should clear AUC>0.7 on a synthetic, learnable regime-change task."""
    rng = np.random.default_rng(0)
    n = 600
    # Feature: a "jumpy" signal that spikes 5 bars before a regime change.
    sig = rng.normal(size=n)
    y = np.zeros(n, dtype="int64")
    for t in range(0, n - 20, 30):
        sig[t : t + 5] += 4.0  # spike
        y[t + 5 : t + 10] = 1  # label window after the spike

    X = np.column_stack([sig, sig**2, np.abs(sig)])
    feature_names = ["sig", "sig2", "abs_sig"]
    X_lgb, _ = lightgbm_twin.build_lgb_features(X, feature_names)
    split = 400
    res = lightgbm_twin.fit_and_evaluate_fold(
        fold_id=0,
        X_train=X_lgb[:split],
        y_train=y[:split],
        X_test=X_lgb[split:],
        y_test=y[split:],
        hmm_states_test_change=y[split:],  # perfect proxy for unit test
    )
    assert res.auc > 0.7, f"LightGBM AUC {res.auc:.3f} below 0.7 on learnable task"
    # Agreement metric should also be sensible when hmm_states matches y exactly.
    assert res.agreement_with_hmm > 0.7
