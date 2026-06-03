"""SleeveAMetaLabeler — XGBoost binary take/pass meta-labeler (Strategy 006).

Mirrors ``sleeves/S_FLOW_meta/model.py`` (same frozen hyperparameters loaded
from ``config.yaml``) but with ``objective: binary:logistic`` because the
Sleeve-A meta-label is a **binary** option-PnL win/loss of the v2
``bull_aligned``-onset side-model — not S_FLOW_meta's 3-class triple-barrier
label. Sklearn-compatible (``fit`` / ``predict_proba`` / ``classes_``) so it
drops into a CPCV walk-forward driver. XGBoost handles NaN features natively
(no imputation), which matters because pre-2021-12 events have NaN S-IV
features.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import yaml
from xgboost import XGBClassifier

__all__ = ["SleeveAMetaLabeler"]

_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


_F32_MAX = float(np.finfo(np.float32).max)


def _sanitize(X) -> np.ndarray:  # noqa: N803
    """Coerce to float; map ±inf and float32-overflow magnitudes → NaN.

    XGBoost ingests features as float32 and treats only NaN (not inf or
    out-of-float32-range) as missing. A handful of ORATS GEX days carry
    garbage open-interest that blows ``gamma·OI`` up to ~1e222; nulling those
    (rather than failing) is the right call — the meta-labeler sees them as a
    missing GEX reading for that event.
    """
    arr = np.asarray(X, dtype=float).copy()
    bad = ~np.isfinite(arr) | (np.abs(arr) > _F32_MAX)
    arr[bad] = np.nan
    return arr


def _load_default_config() -> dict[str, Any]:
    with _CONFIG_PATH.open() as fh:
        cfg = yaml.safe_load(fh) or {}
    model_cfg = cfg.get("model", {}) or {}
    if model_cfg.get("objective") != "binary:logistic":
        raise ValueError(
            f"config.yaml model.objective must be 'binary:logistic' "
            f"(got {model_cfg.get('objective')!r}); the Sleeve-A meta-label is "
            f"a binary option-PnL win/loss"
        )
    return cfg


class SleeveAMetaLabeler:
    """Binary XGBoost classifier of the option-PnL win label ``{0, 1}``."""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        if config is None:
            config = _load_default_config()
        model_cfg = config["model"]
        if model_cfg.get("objective") != "binary:logistic":
            raise ValueError(
                f"config['model']['objective'] must be 'binary:logistic' "
                f"(got {model_cfg.get('objective')!r})"
            )
        self._params: dict[str, Any] = {
            "objective": "binary:logistic",
            "learning_rate": model_cfg["learning_rate"],
            "max_depth": model_cfg["max_depth"],
            "n_estimators": model_cfg["n_estimators"],
            "reg_alpha": model_cfg["reg_alpha"],
            "reg_lambda": model_cfg["reg_lambda"],
            "random_state": model_cfg["seed"],
            "eval_metric": "logloss",
        }
        self._clf: XGBClassifier | None = None

    def fit(self, X, y, sample_weight=None) -> SleeveAMetaLabeler:  # noqa: N803
        y_arr = np.asarray(y).astype(int)
        uniq = set(np.unique(y_arr).tolist())
        if not uniq <= {0, 1}:
            raise ValueError(f"y must be binary {{0,1}}; got values {sorted(uniq)}")
        self._clf = XGBClassifier(**self._params)
        self._clf.fit(_sanitize(X), y_arr, sample_weight=sample_weight)
        return self

    def predict_proba(self, X) -> np.ndarray:  # noqa: N803
        if self._clf is None:
            raise RuntimeError("call .fit() before .predict_proba()")
        return np.asarray(self._clf.predict_proba(_sanitize(X)))

    def predict_win_proba(self, X) -> np.ndarray:  # noqa: N803
        """Return ``P(win == 1)`` as a 1-D array."""
        proba = self.predict_proba(X)
        pos = list(self.classes_).index(1)
        return proba[:, pos]

    @property
    def classes_(self) -> np.ndarray:
        if self._clf is None:
            raise RuntimeError("call .fit() before accessing .classes_")
        return np.asarray(self._clf.classes_)

    @property
    def feature_importances_(self) -> np.ndarray:
        if self._clf is None:
            raise RuntimeError("call .fit() before accessing feature_importances_")
        return np.asarray(self._clf.feature_importances_)
