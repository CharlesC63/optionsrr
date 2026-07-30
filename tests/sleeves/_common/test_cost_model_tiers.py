"""Cost-tier assignment rule (Phase-0 hygiene item 2) — hermetic from_yaml tests.

Synthetic costs.yaml files via ``tmp_path`` pin the resolution contract:

* legacy YAML (no ``tickers`` lists beyond mega_cap, no ``default_tier``) is
  byte-identical in behavior to the pre-rule model — mega_cap membership, else
  the large-cap tier for EVERYTHING else;
* optional per-tier ``tickers`` lists and the slippage-level ``default_tier``
  are honored when present;
* a ticker in two tiers fails AT LOAD (deterministic membership, never
  order-dependent);
* against the real config/costs.yaml, XSP — a canary underlying
  (``scripts/promote.py`` CANARY_ALLOWED_UNDERLYINGS) — resolves to the
  large-cap default: the gap the operator is being asked to close in
  optionsr_logs/memos/COSTS_TIER_PROPOSAL_2026-07-30.md.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from optionsr.sleeves._common.sim_helpers import SLIPPAGE_TIERS, CostModel

# Tier cents chosen distinct so a wrong-tier resolution cannot pass by accident.
_MEGA_C, _LARGE_C, _MID_C, _SMALL_C = 1.0, 2.5, 5.0, 10.0


def _base_yaml() -> dict[str, Any]:
    """A minimal costs.yaml mirroring the real file's structure (legacy shape:
    only mega_cap declares a ``tickers`` list, no ``default_tier`` key)."""
    return {
        "broker": {
            "commission_per_contract_usd": 0.65,
            "exchange_fee_per_contract_usd": 0.30,
            "clearing_fee_per_contract_usd": 0.04,
            "min_commission_per_order_usd": 1.00,
            "max_commission_pct_of_premium": 1.00,
        },
        "slippage": {
            "model": "half_spread_crossed",
            "tiers": {
                "mega_cap": {
                    "half_spread_cents_per_contract": _MEGA_C,
                    "tickers": ["SPY", "QQQ"],
                },
                "large_cap": {"half_spread_cents_per_contract": _LARGE_C},
                "mid_cap": {"half_spread_cents_per_contract": _MID_C},
                "small_cap": {"half_spread_cents_per_contract": _SMALL_C},
            },
        },
        "regulatory": {
            "sec_section_31_per_dollar_notional": 0.0000278,
            "orf_per_contract_usd": 0.0494,
            "taf_per_contract_usd": 0.00279,
        },
    }


def _write(tmp_path: Path, raw: dict[str, Any]) -> Path:
    path = tmp_path / "costs.yaml"
    path.write_text(yaml.safe_dump(raw))
    return path


# --- legacy YAML: behavior-neutral with today's costs.yaml -------------------
def test_legacy_yaml_mega_membership_else_large_cap(tmp_path: Path) -> None:
    cm = CostModel.from_yaml(_write(tmp_path, _base_yaml()))
    # small_cap is now LOADED (it was dead config before this rule) ...
    assert cm.small_cap_half_spread_cents == pytest.approx(_SMALL_C)
    # ... but with no membership list and no default_tier it is unreachable:
    # the historical rule (mega membership, else large_cap) is reproduced.
    assert cm.default_tier == "large_cap"
    assert cm.tier_for("SPY") == "mega_cap"
    assert cm.tier_for("qqq") == "mega_cap"  # case-insensitive
    for ticker in ("XLF", "XSP", "ZZZQ", "IWM"):
        assert cm.tier_for(ticker) == "large_cap"
    assert cm.half_spread_dollars("SPY") == pytest.approx(_MEGA_C)
    assert cm.half_spread_dollars("ZZZQ") == pytest.approx(_LARGE_C)


def test_legacy_yaml_membership_sets_empty(tmp_path: Path) -> None:
    cm = CostModel.from_yaml(_write(tmp_path, _base_yaml()))
    assert cm.mega_cap_tickers == frozenset({"SPY", "QQQ"})
    assert cm.large_cap_tickers == frozenset()
    assert cm.mid_cap_tickers == frozenset()
    assert cm.small_cap_tickers == frozenset()


# --- optional membership lists + default_tier --------------------------------
def test_membership_lists_honored_on_every_tier(tmp_path: Path) -> None:
    raw = _base_yaml()
    raw["slippage"]["tiers"]["large_cap"]["tickers"] = ["XLF"]
    raw["slippage"]["tiers"]["mid_cap"]["tickers"] = ["xsp"]  # normalized upper
    raw["slippage"]["tiers"]["small_cap"]["tickers"] = ["TINY"]
    cm = CostModel.from_yaml(_write(tmp_path, raw))
    assert cm.tier_for("XLF") == "large_cap"
    assert cm.tier_for("XSP") == "mid_cap"
    assert cm.tier_for("TINY") == "small_cap"
    assert cm.half_spread_dollars("XSP") == pytest.approx(_MID_C)
    assert cm.half_spread_dollars("TINY") == pytest.approx(_SMALL_C)
    # unknown names still fall to the implicit large_cap default
    assert cm.tier_for("ZZZQ") == "large_cap"


def test_default_tier_honored_for_unknown_tickers(tmp_path: Path) -> None:
    raw = _base_yaml()
    raw["slippage"]["default_tier"] = "small_cap"
    cm = CostModel.from_yaml(_write(tmp_path, raw))
    assert cm.default_tier == "small_cap"
    assert cm.tier_for("ZZZQ") == "small_cap"
    assert cm.half_spread_dollars("ZZZQ") == pytest.approx(_SMALL_C)
    # declared membership still wins over the default
    assert cm.tier_for("SPY") == "mega_cap"
    assert cm.half_spread_dollars("SPY") == pytest.approx(_MEGA_C)


def test_iv_rank_multiplier_applies_to_resolved_tier(tmp_path: Path) -> None:
    raw = _base_yaml()
    raw["slippage"]["tiers"]["mid_cap"]["tickers"] = ["XSP"]
    cm = CostModel.from_yaml(_write(tmp_path, raw))
    assert cm.half_spread_dollars("XSP", iv_rank_multiplier=1.5) == pytest.approx(1.5 * _MID_C)


# --- load-time validation ----------------------------------------------------
def test_duplicate_membership_raises_at_load(tmp_path: Path) -> None:
    raw = _base_yaml()
    raw["slippage"]["tiers"]["mid_cap"]["tickers"] = ["SPY"]  # already mega_cap
    with pytest.raises(ValueError, match="appears in both"):
        CostModel.from_yaml(_write(tmp_path, raw))


def test_unknown_default_tier_raises_at_load(tmp_path: Path) -> None:
    raw = _base_yaml()
    raw["slippage"]["default_tier"] = "nano_cap"
    with pytest.raises(ValueError, match="default_tier"):
        CostModel.from_yaml(_write(tmp_path, raw))


def test_slippage_tiers_constant_matches_costs_yaml_schema() -> None:
    assert SLIPPAGE_TIERS == ("mega_cap", "large_cap", "mid_cap", "small_cap")


# --- the real costs.yaml: pin the ratified assignment ------------------------
def test_real_costs_yaml_ratified_tier_assignment() -> None:
    """Pins the 2026-07-30 operator ratification (COSTS_TIER_PROPOSAL memo:
    Option B for XSP, option ii for the default): XSP is mid_cap (mid of the
    observed 2.5c-7.5c width band), the flat default for undeclared names is
    mid_cap (the file's own "universe baseline" tier), and the pilot ETF
    roster (LOCK-009 v2 tier_1 broad ETFs + 11 SPDR sectors) keeps its
    large_cap pricing via explicit membership."""
    cm = CostModel.from_yaml()
    assert cm.default_tier == "mid_cap"
    assert cm.tier_for("XSP") == "mid_cap"
    assert cm.half_spread_dollars("XSP") == pytest.approx(cm.mid_cap_half_spread_cents)
    # Pilot roster keeps today's pricing (behavior-preserving membership).
    for etf in (
        "DIA",
        "IWM",
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ):
        assert cm.tier_for(etf) == "large_cap"
    # Mega-caps unchanged; undeclared single names re-price to the default.
    assert cm.tier_for("SPY") == "mega_cap"
    assert cm.tier_for("BAC") == "mid_cap"
