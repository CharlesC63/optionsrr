"""Strategy 005 — VRP-IC-Index (sleeve D, triple-stack confluence).

See feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml.
"""

from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
    build_feature_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.primary_rule import (
    apply_primary_rule,
)

__all__ = ["build_feature_panel", "apply_primary_rule"]
