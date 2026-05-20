"""4-state Gaussian HMM (hmmlearn) + 1-state Gaussian baseline.

LOCK-006 gate 1 compares the 4-state HMM's out-of-fold per-bar
log-likelihood against the 1-state Gaussian baseline trained on the same
fold splits.  Improvement must be >= 0.10 nats/bar.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from hmmlearn.hmm import GaussianHMM


@dataclass
class StandardScaler:
    """Tiny train-fold-only standardiser (mean / std).

    Reimplemented locally to avoid pulling sklearn into the regime sleeve's
    runtime surface; ``optionsr.lib`` is the strict-typed AFML layer and we
    don't want to widen its dependencies for one fit/transform pair.
    """

    mean_: np.ndarray = None  # type: ignore[assignment]
    scale_: np.ndarray = None  # type: ignore[assignment]

    def fit(self, X: np.ndarray) -> StandardScaler:
        self.mean_ = X.mean(axis=0)
        # Floor std at 1e-9 so degenerate columns don't divide-by-zero.
        self.scale_ = np.maximum(X.std(axis=0, ddof=0), 1e-9)
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return (X - self.mean_) / self.scale_

    def fit_transform(self, X: np.ndarray) -> np.ndarray:
        return self.fit(X).transform(X)


@dataclass(frozen=True)
class HMMFoldResult:
    """Per-fold HMM eval bundle used by ``train.py`` for gate aggregation."""

    fold_id: int
    n_test_bars: int
    n_train_bars: int
    test_loglik_4state: float  # total log-likelihood over the test fold
    test_loglik_baseline: float
    per_bar_improvement_nats: float
    viterbi_states: np.ndarray  # most-likely state per test bar


def fit_4state_hmm(
    X_train: np.ndarray,
    *,
    n_components: int = 4,
    random_state: int = 42,
    n_iter: int = 100,
) -> GaussianHMM:
    """Fit a ``n_components``-state full-covariance Gaussian HMM.

    Parameters
    ----------
    X_train:
        Standardised train-fold feature matrix, shape (T, D).
    n_components:
        Default 4 per LOCK-006.  Reduced to 2 inside the synthetic unit
        test to keep convergence fast and reliable.
    random_state:
        Pinned at 42 to make CPCV reproducible.
    n_iter:
        EM iteration cap (hmmlearn default is 10, which often does not
        converge on full-covariance fits).
    """
    model = GaussianHMM(
        n_components=n_components,
        covariance_type="full",
        random_state=random_state,
        n_iter=n_iter,
        tol=1e-3,
    )
    model.fit(X_train)
    return model


def fit_baseline(X_train: np.ndarray, *, random_state: int = 42) -> GaussianHMM:
    """1-state Gaussian baseline for the LOCK-006 nats/bar improvement gate."""
    return fit_4state_hmm(X_train, n_components=1, random_state=random_state)


def evaluate_fold(
    *,
    fold_id: int,
    X_train_std: np.ndarray,
    X_test_std: np.ndarray,
    random_state: int = 42,
) -> HMMFoldResult:
    """Fit 4-state + baseline on the train fold, score on the test fold."""
    model = fit_4state_hmm(X_train_std, random_state=random_state)
    baseline = fit_baseline(X_train_std, random_state=random_state)

    ll_4state = float(model.score(X_test_std))
    ll_baseline = float(baseline.score(X_test_std))
    n_test = X_test_std.shape[0]
    per_bar = (ll_4state - ll_baseline) / max(n_test, 1)
    viterbi = model.predict(X_test_std)

    return HMMFoldResult(
        fold_id=fold_id,
        n_test_bars=n_test,
        n_train_bars=X_train_std.shape[0],
        test_loglik_4state=ll_4state,
        test_loglik_baseline=ll_baseline,
        per_bar_improvement_nats=per_bar,
        viterbi_states=viterbi,
    )
