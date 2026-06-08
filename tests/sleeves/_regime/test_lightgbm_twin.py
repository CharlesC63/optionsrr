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


def test_f1_threshold_floor_rejects_degenerate_low() -> None:
    """PR-P.1 floor: a threshold producing pos-rate << class prior is rejected."""
    # Class prior 30% — picking a 0.99-threshold (predicts almost nothing)
    # would naively maximise precision but produce a tiny F1 floor; the
    # PR-P.1 floor rejects it because pred_pos_rate (~0) is outside the
    # absolute [0.03, 0.60] band AND outside the relative [0.5p, 1.5p]
    # band around 0.30.
    rng = np.random.default_rng(0)
    n = 1000
    y_true = rng.choice([0, 1], size=n, p=[0.7, 0.3])
    # A perverse "informative-but-extreme" probability vector: 99% of
    # rows have proba below 0.1, but a single positive at 0.99 yields
    # the F1-argmax in the un-floored sweep.
    proba = np.full(n, 0.05)
    proba[0] = 0.99
    y_true[0] = 1

    th = lightgbm_twin._best_f1_threshold(y_true, proba)
    pred_rate = float((proba >= th).mean())
    # Without the floor the sweep returns 0.99 → pred_rate=0.001 (way
    # below absolute floor 0.03).  With the floor, the fallback kicks
    # in and produces pred_rate close to the empirical positive rate
    # (~0.30).  Either way pred_rate must clear the absolute floor.
    assert pred_rate >= lightgbm_twin.F1_FLOOR_POS_RATE_MIN, (
        f"threshold {th:.3f} gave pred_rate {pred_rate:.3f} below absolute floor "
        f"{lightgbm_twin.F1_FLOOR_POS_RATE_MIN}"
    )


def test_f1_threshold_floor_rejects_degenerate_high() -> None:
    """PR-P.1 floor: a threshold predicting almost-everything-positive is rejected."""
    rng = np.random.default_rng(1)
    n = 1000
    y_true = rng.choice([0, 1], size=n, p=[0.7, 0.3])
    # Build a proba distribution where threshold-at-the-low-end would
    # predict ~95% positive (well above the 0.60 absolute ceiling).
    # Distribution: 95% of rows have proba ~0.55, 5% have proba ~0.05.
    proba = np.where(
        rng.uniform(size=n) < 0.05,
        rng.uniform(0.0, 0.10, n),
        rng.uniform(0.50, 0.60, n),
    )
    th = lightgbm_twin._best_f1_threshold(y_true, proba)
    pred_rate = float((proba >= th).mean())
    # With this proba and class prior 0.30, the floor forces the
    # threshold somewhere inside the 0.50..0.60 bulk so pred_rate
    # collapses into the [0.15, 0.45] relative band.  It must at least
    # clear the absolute ceiling.
    assert pred_rate <= lightgbm_twin.F1_FLOOR_POS_RATE_MAX, (
        f"threshold {th:.3f} gave pred_rate {pred_rate:.3f} above absolute ceiling "
        f"{lightgbm_twin.F1_FLOOR_POS_RATE_MAX}"
    )


def test_f1_threshold_floor_keeps_sensible_threshold() -> None:
    """A well-behaved probability vector should give a near-class-prior threshold."""
    rng = np.random.default_rng(2)
    n = 1000
    # Class prior 30%.  Build proba s.t. y=1 rows have mean 0.7, y=0
    # rows have mean 0.3 (separable but noisy).
    y_true = rng.choice([0, 1], size=n, p=[0.7, 0.3])
    proba = np.where(y_true == 1, rng.normal(0.7, 0.1, n), rng.normal(0.3, 0.1, n)).clip(
        0.001, 0.999
    )
    th = lightgbm_twin._best_f1_threshold(y_true, proba)
    pred_rate = float((proba >= th).mean())
    # Predicted positive rate should be within the relative band of the
    # empirical class prior (0.5 * 0.30 .. 1.5 * 0.30 = 0.15 .. 0.45).
    assert (
        0.15 <= pred_rate <= 0.45
    ), f"threshold {th:.3f} gave pred_rate {pred_rate:.3f} outside relative band"


def test_f1_threshold_fallback_class_prior_match() -> None:
    """If NO candidate clears the floors, the function returns the class-prior quantile."""
    n = 100
    # All probas identical → no candidate produces a meaningful pred-rate
    # split.  The sweep will produce no valid threshold and fall back.
    y_true = np.array([1] * 30 + [0] * 70)
    proba = np.full(n, 0.5)
    th = lightgbm_twin._best_f1_threshold(y_true, proba)
    # With constant proba and p_emp=0.3 the quantile fallback returns
    # np.quantile(proba, 0.70) == 0.5.
    assert th == pytest.approx(0.5)
