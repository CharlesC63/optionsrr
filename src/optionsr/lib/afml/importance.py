"""AFML Ch 8.5 — Feature importance.

Three importance measures, each returning a ``pd.Series`` indexed by feature
name:

* :func:`mdi` — Mean Decrease Impurity. Reads the trained tree ensemble's
  ``feature_importances_`` attribute and normalises it. Fast, but biased
  toward high-cardinality features and toward features used earlier in the
  tree-building process.
* :func:`mda` — Mean Decrease Accuracy via permutation. Permutes one
  feature's column at a time, re-scores the already-trained model, and
  records the drop in ``scorer(y, model.predict(X_permuted))``.
* :func:`sfi` — Single Feature Importance. Trains a fresh ``model_class()``
  on each column in isolation, scores it, and returns the per-feature score.
  Most expensive but free of substitution / masking effects.

SHAP via :class:`shap.TreeExplainer` is auxiliary only and is gated behind a
local ``try: import shap`` inside :func:`shap_importance` — ``shap`` is NOT a
project dependency. Callers who need SHAP must install it themselves.

# ---- DIVERGENCE FROM mlfinpy ----
``mlfinpy`` does not currently expose MDI / MDA / SFI as first-class helpers
(the older ``mlfinlab`` package did under its proprietary licence). We
re-implement here under MIT with the AFML §8.5 reference algorithm. Inputs
and outputs match scikit-learn / pandas conventions so this module composes
cleanly with :class:`optionsr.lib.afml.cpcv.PurgedCPCV` in downstream Phase
7+ research pipelines.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, clone

__all__ = ["mda", "mdi", "sfi", "shap_importance"]


def mdi(model: BaseEstimator) -> pd.Series:
    """Mean Decrease Impurity from a fitted tree ensemble.

    Args:
        model: A fitted scikit-learn tree-based estimator exposing both
            ``feature_importances_`` and either ``feature_names_in_`` (sklearn
            >= 1.0) or the underlying feature count.

    Returns:
        Series indexed by feature name, summing to 1.0. If the model lacks
        ``feature_names_in_`` the index falls back to ``"f0", "f1", ...``.

    Raises:
        AttributeError: if ``model`` does not expose ``feature_importances_``.
    """
    importances = getattr(model, "feature_importances_", None)
    if importances is None:
        raise AttributeError(
            f"model {type(model).__name__!r} has no 'feature_importances_'; "
            "MDI requires a fitted tree-based estimator"
        )
    arr = np.asarray(importances, dtype=np.float64)
    total = float(arr.sum())
    if total > 0.0:
        arr = arr / total
    names = getattr(model, "feature_names_in_", None)
    if names is None:
        index: pd.Index = pd.Index([f"f{i}" for i in range(arr.size)])
    else:
        index = pd.Index(list(names))
    return pd.Series(arr, index=index, name="mdi")


def mda(
    model: BaseEstimator,
    X: pd.DataFrame,
    y: pd.Series,
    scorer: Callable[..., float],
) -> pd.Series:
    """Mean Decrease Accuracy via permutation (AFML §8.5.2).

    For each feature column ``c`` in ``X``, ``c`` is randomly permuted
    (seeded for determinism) and the model is re-scored on the permuted
    matrix. The MDA score for ``c`` is ``baseline_score - permuted_score``;
    informative features yield larger drops.

    Args:
        model: A fitted estimator with ``predict`` (and ``predict_proba``
            where the scorer requires it). The model is NOT re-fit; only
            ``predict``-style calls are made.
        X: Feature matrix.
        y: Target vector aligned with ``X``.
        scorer: Callable ``scorer(y_true, y_pred) -> float``. Typically a
            sklearn metric such as ``accuracy_score`` or
            ``neg_log_loss``-shape.

    Returns:
        Series indexed by ``X.columns`` of per-feature accuracy drops. Sum
        is positive on average for an informative model; individual entries
        may be slightly negative for noise features.

    Raises:
        ValueError: if ``X`` and ``y`` differ in length.
    """
    if len(X) != len(y):
        raise ValueError(f"X and y length mismatch: {len(X)} vs {len(y)}")

    predict = cast(Callable[[Any], Any], model.predict)
    y_arr = y.to_numpy()
    baseline_pred = predict(X)
    baseline = float(scorer(y_arr, baseline_pred))

    rng = np.random.default_rng(0)
    drops: dict[str, float] = {}
    for col in X.columns:
        X_perm = X.copy()
        perm = rng.permutation(len(X_perm))
        X_perm[col] = X_perm[col].to_numpy()[perm]
        permuted_pred = predict(X_perm)
        permuted_score = float(scorer(y_arr, permuted_pred))
        drops[str(col)] = baseline - permuted_score
    return pd.Series(drops, name="mda")


def sfi(
    model_class: type[BaseEstimator],
    X: pd.DataFrame,
    y: pd.Series,
    scorer: Callable[..., float],
) -> pd.Series:
    """Single Feature Importance (AFML §8.5.3).

    Trains a freshly-instantiated ``model_class()`` on each feature column
    in isolation and returns the in-sample ``scorer(y, model.predict(col))``
    per column. Unlike MDI / MDA, SFI is immune to substitution effects
    because each model sees only one feature at a time.

    Args:
        model_class: An sklearn estimator class. Called with no arguments to
            obtain a fresh instance for each feature; if you need
            hyperparameters, supply a partial / configured class.
        X: Feature matrix.
        y: Target vector aligned with ``X``.
        scorer: Callable ``scorer(y_true, y_pred) -> float``.

    Returns:
        Series indexed by ``X.columns`` of per-feature single-feature
        scores.

    Raises:
        ValueError: if ``X`` and ``y`` differ in length.
    """
    if len(X) != len(y):
        raise ValueError(f"X and y length mismatch: {len(X)} vs {len(y)}")

    template = model_class()
    scores: dict[str, float] = {}
    for col in X.columns:
        est = clone(template)
        col_arr = X[[col]].to_numpy()
        est.fit(col_arr, y.to_numpy())
        pred = cast(Callable[[Any], Any], est.predict)(col_arr)
        scores[str(col)] = float(scorer(y.to_numpy(), pred))
    return pd.Series(scores, name="sfi")


def shap_importance(model: BaseEstimator, X: pd.DataFrame) -> pd.Series:
    """SHAP TreeExplainer importance (auxiliary; ``shap`` is NOT a dep).

    Tries ``import shap`` lazily; if unavailable raises ``ImportError`` with
    install hint. Returns mean ``|SHAP value|`` per feature.

    Args:
        model: Fitted tree-based estimator compatible with
            :class:`shap.TreeExplainer`.
        X: Feature matrix to explain.

    Returns:
        Series indexed by ``X.columns`` of mean absolute SHAP values.

    Raises:
        ImportError: if ``shap`` is not installed.
    """
    try:
        import shap
    except ImportError as exc:  # pragma: no cover -- exercised only when shap absent
        raise ImportError(
            "shap is an optional auxiliary dependency for shap_importance; "
            "install it manually via `pip install shap` — it is NOT pinned "
            "in optionsr's pyproject.toml on purpose"
        ) from exc

    explainer = shap.TreeExplainer(model)
    sv = explainer.shap_values(X.to_numpy())
    arr = np.asarray(sv)
    # shap returns either (n, p) for regression / binary or (n_classes, n, p)
    # for multiclass. Collapse class axis if present.
    if arr.ndim == 3:
        arr = np.abs(arr).mean(axis=0)
    else:
        arr = np.abs(arr)
    mean_abs = arr.mean(axis=0)
    return pd.Series(mean_abs, index=X.columns, name="shap")
