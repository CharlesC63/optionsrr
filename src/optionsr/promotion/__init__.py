"""Promotion-gate module — wires LOCK-018 ship-rule on top of AFML primitives.

Public API:

- ``load_ship_rule(path=None) -> ShipRule``  — read ``config/ship_rule.yaml``
- ``check_promotion_eligibility(inputs, target_status, ship_rule=None) -> PromotionResult``

This module is *thin*: all heavy lifting (DSR computation) lives in
``optionsr.lib.afml.dsr.deflated_sharpe``. This module's job is policy
enforcement and configuration loading.
"""

from __future__ import annotations

from optionsr.promotion.gate import (
    PromotionInputs,
    PromotionResult,
    ShipRule,
    check_promotion_eligibility,
    load_ship_rule,
)

__all__ = [
    "PromotionInputs",
    "PromotionResult",
    "ShipRule",
    "check_promotion_eligibility",
    "load_ship_rule",
]
