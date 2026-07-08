"""Strategy 005 meta-labeler — XGBoost wrapper mirroring S_FLOW_meta.

The Strategy 005 meta-labeler is *not* a new model family. It is the
:class:`optionsr.sleeves.S_FLOW_meta.SFlowMetaModel` template, reused
verbatim so cross-strategy comparison is apples-to-apples. The card's
``meta_label_features`` (10 columns) define the X matrix; the rest of
the pipeline — hyperparameters, label-remap, ``classes_`` semantics —
is whatever ``sleeves/S_FLOW_meta/config.yaml`` says it is.

The single public entry point is :func:`build_meta_labeler`, the
``model_factory`` callable that
:func:`optionsr.pipeline.walk_forward.walk_forward` calls once per
CPCV fold to fit a fresh estimator (see PR-K §13.1).
"""

from __future__ import annotations

from optionsr.sleeves.S_FLOW_meta import SFlowMetaModel

__all__ = ["build_meta_labeler"]


def build_meta_labeler() -> SFlowMetaModel:
    """Return a fresh ``SFlowMetaModel`` for the AFML walk-forward driver.

    Strategy 005 deliberately mirrors the S_FLOW_meta template: same
    XGBoost ``multi:softprob`` 3-class wrapper, same hyperparameters,
    same ``classes_`` ``[-1, 0, +1]`` non-canonical contract that lets
    :func:`optionsr.pipeline.walk_forward._positive_class_proba` pin
    the ``+1`` column via ``classes_`` lookup.

    The handoff explicitly forbids per-strategy hyperparameter tuning
    on this PR: consistency across strategies is more valuable than
    per-strategy optimisation at the LOCK-018 baseline run. If the
    gate fails, the verdict IS the deliverable — re-tuning is a
    follow-up PR (and a different LOCK).
    """
    return SFlowMetaModel()
