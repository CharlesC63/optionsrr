"""SFlowMetaModel — XGBoost wrapper for the S_FLOW meta-labeler (PR-M).

Wraps :class:`xgboost.XGBClassifier` with phase-8 frozen hyperparams
loaded from ``config.yaml``.  Per PR-M.md §13.2 supersession of
phase8.md §10:584, ``objective`` is ``multi:softprob`` with
``num_class=3`` (NOT ``binary:logistic``, which is incompatible with
PR-I's 3-class triple-barrier labels ``{-1, 0, +1}``).

Sklearn-compatible interface so PR-K's ``model_factory`` accepts an
``SFlowMetaModel`` instance directly:

  * ``fit(X, y, sample_weight=None) -> Self``
  * ``predict_proba(X) -> np.ndarray of shape (n, 3)``
  * ``classes_`` property → see §13.b ping-2 docstring below.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import yaml
from xgboost import XGBClassifier

__all__ = ["SFlowMetaModel"]

_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"
_REMAP_FROM = np.array([-1, 0, 1], dtype=np.int64)


def _load_default_config() -> dict[str, Any]:
    """Read and validate ``S_FLOW_meta/config.yaml``.

    Raises:
        ValueError: if ``model.objective != "multi:softprob"`` (PR-M
            §13.2 lock) or ``model.num_class != 3`` (consistency with
            the supersession).
    """
    with _CONFIG_PATH.open() as fh:
        cfg = yaml.safe_load(fh) or {}
    model_cfg = cfg.get("model", {}) or {}
    objective = model_cfg.get("objective")
    if objective != "multi:softprob":
        raise ValueError(
            f"config.yaml model.objective must be 'multi:softprob' "
            f"(got {objective!r}); see PR-M.md §13.2 — phase8.md §10:584's "
            f"'binary:logistic' is superseded because y is 3-class {{-1,0,+1}}"
        )
    num_class = model_cfg.get("num_class")
    if num_class != 3:
        raise ValueError(
            f"config.yaml model.num_class must be 3 "
            f"(got {num_class!r}); consistent with PR-M.md §13.2's "
            f"multi:softprob supersession"
        )
    return cfg


class SFlowMetaModel:
    """XGBoost 3-class classifier of PR-I's triple-barrier label.

    Constructed with either an explicit ``config`` dict (mirrors
    ``config.yaml``'s shape) or no argument (loads
    ``S_FLOW_meta/config.yaml`` via :func:`_load_default_config`).
    """

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        if config is None:
            config = _load_default_config()
        else:
            # Honor caller's config but enforce the §13.2 guards on it.
            model_cfg = config.get("model", {}) or {}
            if model_cfg.get("objective") != "multi:softprob":
                raise ValueError(
                    f"config['model']['objective'] must be 'multi:softprob' "
                    f"(got {model_cfg.get('objective')!r}); PR-M.md §13.2"
                )
            if model_cfg.get("num_class") != 3:
                raise ValueError(
                    f"config['model']['num_class'] must be 3 "
                    f"(got {model_cfg.get('num_class')!r}); PR-M.md §13.2"
                )
        model_cfg = config["model"]
        self._params: dict[str, Any] = {
            "objective": model_cfg["objective"],
            "num_class": model_cfg["num_class"],
            "learning_rate": model_cfg["learning_rate"],
            "max_depth": model_cfg["max_depth"],
            "n_estimators": model_cfg["n_estimators"],
            "reg_alpha": model_cfg["reg_alpha"],
            "reg_lambda": model_cfg["reg_lambda"],
            "random_state": model_cfg["seed"],
        }
        self._clf: XGBClassifier | None = None

    def fit(self, X, y, sample_weight=None) -> SFlowMetaModel:  # noqa: N803
        """Fit the wrapped XGBoost classifier.

        XGBoost requires non-negative integer labels for multiclass
        objectives.  PR-I produces labels in ``{-1, 0, +1}`` — remap to
        ``{0, 1, 2}`` via ``np.searchsorted(_REMAP_FROM, y)``.  The
        ``classes_`` property surfaces the ORIGINAL labels (see the
        property docstring for the non-canonical contract).
        """
        y_arr = np.asarray(y)
        valid = np.isin(y_arr, _REMAP_FROM)
        if not bool(np.all(valid)):
            bad = np.unique(y_arr[~valid])
            raise ValueError(
                f"SFlowMetaModel.fit: y contains values outside " f"{{-1, 0, +1}}: {bad.tolist()}"
            )
        y_remapped = np.searchsorted(_REMAP_FROM, y_arr)
        self._clf = XGBClassifier(**self._params)
        self._clf.fit(X, y_remapped, sample_weight=sample_weight)
        return self

    def predict_proba(self, X) -> np.ndarray:  # noqa: N803
        if self._clf is None:
            raise RuntimeError("call .fit() before .predict_proba()")
        return np.asarray(self._clf.predict_proba(X))

    @property
    def classes_(self) -> np.ndarray:
        """ORIGINAL class labels [-1, 0, +1], NOT sklearn-canonical.

        See PR-M.md §13.b ping 2 resolution + the docstring in §3.1.
        ``predict_proba[:, i]`` corresponds to original label
        ``classes_[i]`` via the searchsorted remapping in fit().
        Downstream code that assumes sklearn convention will silently
        break; the non-canonical-ness IS the trick that lets PR-K's
        ``_positive_class_proba`` find the +1 column without
        modification.  ``test_classes_is_non_canonical_documented``
        guards against an accidental "fix" to sklearn convention.
        """
        if self._clf is None:
            raise RuntimeError("call .fit() before accessing .classes_")
        return _REMAP_FROM
