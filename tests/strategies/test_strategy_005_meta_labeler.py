"""Unit tests for the Strategy 005 meta-labeler factory."""

from __future__ import annotations

import numpy as np

from optionsr.sleeves.S_FLOW_meta import SFlowMetaModel
from optionsr.strategies.strategy_005_vrp_ic_index import build_meta_labeler


def test_factory_returns_sflow_meta_instance() -> None:
    """build_meta_labeler returns an SFlowMetaModel (template lock)."""
    model = build_meta_labeler()
    assert isinstance(model, SFlowMetaModel), (
        "Strategy 005 must mirror the S_FLOW_meta XGBoost template; "
        "per-strategy hyperparameter divergence is a separate PR/LOCK."
    )


def test_factory_returns_independent_instances() -> None:
    """Each call returns a fresh estimator (walk_forward fits per-fold)."""
    a = build_meta_labeler()
    b = build_meta_labeler()
    assert a is not b


def test_factory_classes_non_canonical_per_pr_m() -> None:
    """classes_ surfaces [-1, 0, +1] BEFORE searchsorted remap (PR-M §13.b)."""
    X = np.random.default_rng(0).standard_normal((90, 10))
    y = np.array([-1] * 30 + [0] * 30 + [1] * 30, dtype=np.int64)
    model = build_meta_labeler().fit(X, y)
    assert list(model.classes_) == [-1, 0, 1]


def test_factory_predict_proba_shape() -> None:
    """predict_proba returns (n, 3) for the 3-class wrapper."""
    rng = np.random.default_rng(42)
    X = rng.standard_normal((60, 10))
    y = rng.choice([-1, 0, 1], size=60)
    # Ensure all 3 classes are present so XGBoost multi:softprob can fit.
    y[:3] = [-1, 0, 1]
    proba = build_meta_labeler().fit(X, y).predict_proba(X)
    assert proba.shape == (60, 3)
    assert np.allclose(proba.sum(axis=1), 1.0, atol=1e-6)


def test_factory_rejects_y_outside_minus_one_zero_plus_one() -> None:
    """Re-asserts the SFlowMetaModel guard surfaces through the factory."""
    import pytest

    model = build_meta_labeler()
    X = np.zeros((10, 10))
    y_bad = np.array([0, 1, 2, 3, -1, -1, -1, -1, -1, -1])
    with pytest.raises(ValueError, match=r"y contains values outside"):
        model.fit(X, y_bad)
