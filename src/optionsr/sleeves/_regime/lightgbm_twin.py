"""LightGBM binary twin: "regime change in next K=5 bars" classifier.

The twin is a cross-check on the HMM, not an override.  LOCK-006 gate 2
requires out-of-fold AUC >= 0.60 on this binary task; gate 3 requires
agreement between HMM Viterbi state and LightGBM-argmax >= 70% on each
held-out fold (with the LightGBM threshold tuned to maximise F1 against
the empirical change-or-not series, then the resulting binary prediction
is compared to "did the HMM state change at bar t").
"""

from __future__ import annotations

from dataclasses import dataclass

import lightgbm as lgb
import numpy as np
import pandas as pd

# Default LightGBM hyperparameters (LOCK-006-pinned in spec.yaml).
LGB_PARAMS = {
    "objective": "binary",
    "metric": "auc",
    "learning_rate": 0.05,
    "num_leaves": 31,
    "min_data_in_leaf": 50,
    "feature_fraction": 1.0,
    "bagging_fraction": 1.0,
    "verbose": -1,
    "seed": 42,
    "deterministic": True,
}
N_ESTIMATORS = 500
EARLY_STOPPING_ROUNDS = 25
ROLLING_WINDOW = 5
K_AHEAD = 5  # binary horizon


@dataclass(frozen=True)
class LGBFoldResult:
    """Per-fold LightGBM eval bundle."""

    fold_id: int
    n_test_bars: int
    auc: float
    proba: np.ndarray
    y_true: np.ndarray
    best_threshold: float
    agreement_with_hmm: float
    pred_binary: np.ndarray


def build_lgb_features(
    X_base: np.ndarray, feature_names: list[str]
) -> tuple[np.ndarray, list[str]]:
    """Expand the base feature matrix with 5-bar rolling mean + std per col.

    LightGBM input dim = D_base * 3 (base + rolling mean + rolling std).
    The leading ROLLING_WINDOW-1 rows are NaN-padded with the column mean
    so the LightGBM model can still score them; in practice the CPCV
    train indices start after row 0 so this only matters for the very
    first observations of each fold.
    """
    df = pd.DataFrame(X_base, columns=feature_names)
    rolling = df.rolling(window=ROLLING_WINDOW, min_periods=1)
    means = rolling.mean().add_suffix("_roll_mean_5")
    stds = rolling.std(ddof=0).fillna(0.0).add_suffix("_roll_std_5")
    expanded = pd.concat([df, means, stds], axis=1)
    return expanded.to_numpy(dtype="float64"), expanded.columns.tolist()


def build_regime_change_labels(viterbi_full: np.ndarray, k_ahead: int = K_AHEAD) -> np.ndarray:
    """Label y[t] = 1 if the HMM state changes anywhere in [t+1, t+k_ahead].

    The last ``k_ahead`` rows are labelled 0 (no future to inspect); the
    caller is expected to drop / mask them rather than letting that
    artefact contaminate the AUC.  ``train.py`` does the masking explicitly.
    """
    n = len(viterbi_full)
    y = np.zeros(n, dtype="int64")
    for t in range(n - k_ahead):
        future = viterbi_full[t + 1 : t + 1 + k_ahead]
        if (future != viterbi_full[t]).any():
            y[t] = 1
    return y


def _best_f1_threshold(y_true: np.ndarray, proba: np.ndarray) -> float:
    """Sweep candidate thresholds, return the one that maximises F1."""
    if len(y_true) == 0:
        return 0.5
    candidates = np.unique(np.clip(proba, 1e-6, 1.0 - 1e-6))
    if len(candidates) > 200:
        candidates = np.quantile(candidates, np.linspace(0.01, 0.99, 200))
    best_f1 = -1.0
    best_th = 0.5
    for th in candidates:
        pred = (proba >= th).astype("int64")
        tp = int(((pred == 1) & (y_true == 1)).sum())
        fp = int(((pred == 1) & (y_true == 0)).sum())
        fn = int(((pred == 0) & (y_true == 1)).sum())
        if tp + fp == 0 or tp + fn == 0:
            continue
        precision = tp / (tp + fp)
        recall = tp / (tp + fn)
        if precision + recall == 0:
            continue
        f1 = 2 * precision * recall / (precision + recall)
        if f1 > best_f1:
            best_f1 = f1
            best_th = float(th)
    return best_th


def _roc_auc(y_true: np.ndarray, proba: np.ndarray) -> float:
    """Compact ROC-AUC.  Handles the degenerate single-class case."""
    pos = y_true == 1
    neg = ~pos
    n_pos = int(pos.sum())
    n_neg = int(neg.sum())
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    # Mann-Whitney U formulation.
    order = np.argsort(proba)
    ranks = np.empty(len(proba), dtype="float64")
    ranks[order] = np.arange(1, len(proba) + 1)
    rank_sum_pos = float(ranks[pos].sum())
    auc = (rank_sum_pos - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)
    return auc


def fit_and_evaluate_fold(
    *,
    fold_id: int,
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_test: np.ndarray,
    y_test: np.ndarray,
    hmm_states_test_change: np.ndarray,
    params: dict | None = None,
    n_estimators: int = N_ESTIMATORS,
) -> LGBFoldResult:
    """Train LightGBM on the fold's train slice, score on the test slice.

    Parameters
    ----------
    hmm_states_test_change:
        Binary array of length ``len(X_test)`` — did the HMM Viterbi state
        change at this test bar? Used for the LOCK-006 gate 3 agreement
        metric (compared against the LightGBM binary prediction).
    """
    params = dict(params or LGB_PARAMS)

    train_set = lgb.Dataset(X_train, label=y_train)
    # Use a tail of train as the val set for early stopping (no time-axis
    # leakage: CPCV already purged the embargo).
    n_train = X_train.shape[0]
    val_size = max(50, n_train // 10)
    train_inner = lgb.Dataset(X_train[:-val_size], label=y_train[:-val_size])
    val_inner = lgb.Dataset(X_train[-val_size:], label=y_train[-val_size:], reference=train_inner)

    booster = lgb.train(
        params,
        train_inner,
        num_boost_round=n_estimators,
        valid_sets=[val_inner],
        callbacks=[
            lgb.early_stopping(stopping_rounds=EARLY_STOPPING_ROUNDS, verbose=False),
            lgb.log_evaluation(period=0),
        ],
    )

    proba = booster.predict(X_test, num_iteration=booster.best_iteration)
    auc = _roc_auc(y_test, np.asarray(proba))
    best_th = _best_f1_threshold(y_test, np.asarray(proba))
    pred_binary = (np.asarray(proba) >= best_th).astype("int64")

    if len(pred_binary) == 0:
        agreement = float("nan")
    else:
        agreement = float((pred_binary == hmm_states_test_change).mean())

    # Keep train_set alive long enough for Booster to be valid (lgb quirk).
    del train_set
    return LGBFoldResult(
        fold_id=fold_id,
        n_test_bars=len(y_test),
        auc=float(auc),
        proba=np.asarray(proba, dtype="float64"),
        y_true=np.asarray(y_test, dtype="int64"),
        best_threshold=float(best_th),
        agreement_with_hmm=agreement,
        pred_binary=pred_binary,
    )
