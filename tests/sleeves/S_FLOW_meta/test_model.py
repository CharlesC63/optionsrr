"""SFlowMetaModel unit tests (PR-M step 4, PR-M.md §7).

Exercises ``fit/predict_proba/classes_`` on a tiny in-memory matrix
(50 rows x 2 features, random ternary y).  Independent of the pipeline
chain (PR-M.md §13.7 lock — failure localization).

Five tests per §7's table:
  1. test_fit_predict_proba_shape
  2. test_classes_is_non_canonical_documented (§13b ping 2 resolution)
  3. test_positive_class_proba_column_is_index_2 (PR-K compat lock)
  4. test_predict_proba_before_fit_raises
  5. test_config_rejects_binary_logistic (§13.2 supersession guard)
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.sleeves.S_FLOW_meta.model import SFlowMetaModel


def _make_tiny_matrix(seed: int = 20260519) -> tuple[pd.DataFrame, pd.Series]:
    rng = np.random.default_rng(seed)
    n = 50
    X = pd.DataFrame(rng.standard_normal((n, 2)), columns=["f8", "f9"])  # noqa: N806
    y = pd.Series(rng.choice([-1, 0, 1], size=n).astype("int8"), name="label")
    # Force the tiny y to span all three classes so XGBoost has work to do.
    y.iloc[0] = -1
    y.iloc[1] = 0
    y.iloc[2] = 1
    return X, y


def _valid_config() -> dict:
    return {
        "model": {
            "library": "xgboost",
            "objective": "multi:softprob",
            "num_class": 3,
            "learning_rate": 0.05,
            "max_depth": 4,
            "n_estimators": 50,  # smaller for test speed; still fits
            "reg_alpha": 0.1,
            "reg_lambda": 1.0,
            "seed": 42,
        }
    }


# --- §7 #1 ------------------------------------------------------------------


def test_fit_predict_proba_shape():
    X, y = _make_tiny_matrix()  # noqa: N806
    model = SFlowMetaModel(config=_valid_config()).fit(X, y)
    proba = model.predict_proba(X)
    assert proba.shape == (50, 3)
    # Each row is a probability distribution.
    row_sums = proba.sum(axis=1)
    assert np.allclose(row_sums, 1.0, atol=1e-5)


# --- §7 #2 ------------------------------------------------------------------


def test_classes_is_non_canonical_documented():
    """PR-M.md §13.b ping-2 lock: classes_ returns ORIGINAL [-1, 0, +1].

    Future regression to sklearn-canonical `classes_` (i.e. returning
    the remapped `[0, 1, 2]` order that predict_proba columns follow)
    will trip this test — re-read PR-M.md §13.b ping 2 before
    "fixing." The non-canonical-ness is intentional and is the
    mechanism that lets PR-K's `_positive_class_proba` find the +1
    column without modification.
    """
    X, y = _make_tiny_matrix()  # noqa: N806
    model = SFlowMetaModel(config=_valid_config()).fit(X, y)
    assert np.array_equal(model.classes_, np.array([-1, 0, 1]))
    proba = model.predict_proba(X)
    assert proba.shape[1] == 3
    # The +1 proba is at column index 2.  This `list.index(1) == 2`
    # equality is what PR-K's _positive_class_proba relies on; if
    # classes_ becomes sklearn-canonical [0, 1, 2], `index(1)` returns
    # 1 and the +1-class proba lookup silently picks the wrong column.
    assert list(model.classes_).index(1) == 2


# --- §7 #3 ------------------------------------------------------------------


def test_positive_class_proba_column_is_index_2():
    """PR-K's `_positive_class_proba(model, X)` returns column 2.

    This is the structural contract that lets PR-K consume
    SFlowMetaModel unchanged.  If you find yourself wanting to update
    PR-K's helper, re-read PR-M.md §13.b ping 2 first.
    """
    from optionsr.pipeline.walk_forward import _positive_class_proba

    X, y = _make_tiny_matrix()  # noqa: N806
    model = SFlowMetaModel(config=_valid_config()).fit(X, y)
    proba_full = model.predict_proba(X)
    proba_pos = _positive_class_proba(model, X.to_numpy())
    np.testing.assert_array_equal(proba_pos, proba_full[:, 2])


# --- §7 #4 ------------------------------------------------------------------


def test_predict_proba_before_fit_raises():
    model = SFlowMetaModel(config=_valid_config())
    with pytest.raises(RuntimeError, match=r"call \.fit\(\)"):
        model.predict_proba(np.zeros((1, 2)))


def test_classes_before_fit_raises():
    model = SFlowMetaModel(config=_valid_config())
    with pytest.raises(RuntimeError, match=r"call \.fit\(\)"):
        _ = model.classes_


# --- §7 #5 ------------------------------------------------------------------


def test_config_rejects_binary_logistic():
    """PR-M.md §13.2 lock: config.yaml must NOT use binary:logistic.

    Catches an accidental regression of the supersession.
    """
    bad_cfg = _valid_config()
    bad_cfg["model"]["objective"] = "binary:logistic"
    with pytest.raises(ValueError, match="multi:softprob"):
        SFlowMetaModel(config=bad_cfg)


def test_config_rejects_wrong_num_class():
    bad_cfg = _valid_config()
    bad_cfg["model"]["num_class"] = 2
    with pytest.raises(ValueError, match=r"num_class.*must be 3"):
        SFlowMetaModel(config=bad_cfg)


# --- Bonus: fit rejects out-of-range y --------------------------------------


def test_fit_rejects_y_outside_minus1_zero_plus1():
    """Guard #3 in PR-M.md §6: y values outside {-1, 0, +1} → ValueError."""
    X, y = _make_tiny_matrix()  # noqa: N806
    y_bad = y.copy()
    y_bad.iloc[0] = 2  # invalid
    model = SFlowMetaModel(config=_valid_config())
    with pytest.raises(ValueError, match="outside.*-1, 0, \\+1"):
        model.fit(X, y_bad)
