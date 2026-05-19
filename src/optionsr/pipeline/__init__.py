"""OptionsRR Phase 8 — training and ship-rule pipeline.

Public surface: the report models in ``models.py``.  Implementation
modules (``backfill``, ``labels``, ``stitch``, ``walk_forward``,
``ship_metrics``) are stubs in PR-G; real code lands in PR-H..PR-L
per ``docs/design/phase8.md`` §11.
"""

from optionsr.pipeline.labels import LabelsReport
from optionsr.pipeline.models import (
    BackfillFailure,
    BackfillReport,
    FoldResult,
    ShipMetricsReport,
    ShipRuleDecision,
    ShipRuleMetrics,
    StitchReport,
    TrainingMatrix,
    WalkForwardReport,
)

__all__ = [
    "BackfillFailure",
    "BackfillReport",
    "FoldResult",
    "LabelsReport",
    "ShipMetricsReport",
    "ShipRuleDecision",
    "ShipRuleMetrics",
    "StitchReport",
    "TrainingMatrix",
    "WalkForwardReport",
]
