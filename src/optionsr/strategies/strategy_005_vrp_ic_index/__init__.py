"""Strategy 005 — VRP-IC-Index (sleeve D, triple-stack confluence).

See feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml.
"""

from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
    build_feature_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.meta_labeler import (
    build_meta_labeler,
)
from optionsr.strategies.strategy_005_vrp_ic_index.primary_rule import (
    apply_primary_rule,
)
from optionsr.strategies.strategy_005_vrp_ic_index.training_matrix import (
    build_training_matrix,
    synthesize_straddle_paths,
)

__all__ = [
    "apply_primary_rule",
    "build_feature_panel",
    "build_meta_labeler",
    "build_training_matrix",
    "synthesize_straddle_paths",
]
