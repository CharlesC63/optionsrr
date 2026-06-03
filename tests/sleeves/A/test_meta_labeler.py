"""Unit tests for SleeveAMetaLabeler (binary take/pass, inf-safe)."""

from __future__ import annotations

import numpy as np
import pytest

from optionsr.sleeves.A.meta_labeler import SleeveAMetaLabeler


def _toy(n: int = 200, seed: int = 0):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(n, 4))
    # y depends on x[:,0] so the model has something learnable.
    y = (x[:, 0] + 0.3 * rng.normal(size=n) > 0).astype(int)
    return x, y


def test_fit_predict_binary_shape() -> None:
    x, y = _toy()
    m = SleeveAMetaLabeler().fit(x, y)
    proba = m.predict_proba(x)
    assert proba.shape == (len(x), 2)
    win = m.predict_win_proba(x)
    assert win.shape == (len(x),)
    assert ((win >= 0) & (win <= 1)).all()
    assert set(m.classes_.tolist()) == {0, 1}


def test_learns_signal_auc_above_half() -> None:
    from sklearn.metrics import roc_auc_score

    x, y = _toy(400, seed=3)
    m = SleeveAMetaLabeler().fit(x, y)
    auc = roc_auc_score(y, m.predict_win_proba(x))
    assert auc > 0.7  # in-sample; just confirms it fits the planted signal


def test_inf_and_overflow_treated_as_missing() -> None:
    x, y = _toy()
    x = x.copy()
    x[0, 1] = np.inf
    x[1, 2] = -np.inf
    x[2, 3] = 1e300  # float32 overflow
    m = SleeveAMetaLabeler().fit(x, y)  # must not raise
    assert np.isfinite(m.predict_win_proba(x)).all()


def test_rejects_non_binary_labels() -> None:
    x, _ = _toy()
    with pytest.raises(ValueError, match="binary"):
        SleeveAMetaLabeler().fit(x, np.full(len(x), 2))


def test_predict_before_fit_raises() -> None:
    with pytest.raises(RuntimeError):
        SleeveAMetaLabeler().predict_proba(np.zeros((3, 4)))
