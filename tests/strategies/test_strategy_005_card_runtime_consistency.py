"""Strategy 005 — no-drift gate between card YAML and runtime constants."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CARD_PATH = _REPO_ROOT / "feature_registry" / "feature_cards" / "strategy_005_vrp_ic_index.yaml"


@pytest.fixture(scope="module")
def card() -> dict:
    with _CARD_PATH.open() as f:
        return yaml.safe_load(f)


def test_card_loads(card):
    assert card["strategy_id"] == "strategy_005_vrp_ic_index"
    assert card["status"] == "paper"


def test_primary_features_at_cap(card):
    """LOCK-017 §4: ≤5-feature primary-model cap. Card is at_cap=True."""
    pf = card["primary_features"]
    assert isinstance(pf, list)
    assert len(pf) == 5
    assert card["slot_count"] == 5
    assert card["at_cap"] is True


def test_meta_label_features_present_in_extractor(card):
    """All 10 meta-label feature names must appear in the extractor output."""
    from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
        META_LABEL_FEATURE_NAMES,
    )

    mlf = card["meta_label_features"]
    assert isinstance(mlf, list)
    assert len(mlf) == 10
    for name in mlf:
        assert name in META_LABEL_FEATURE_NAMES, f"meta-label {name!r} missing from extractor"


def test_primary_features_present_in_extractor(card):
    from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
        PRIMARY_FEATURE_NAMES,
    )

    for name in card["primary_features"]:
        assert name in PRIMARY_FEATURE_NAMES, f"primary {name!r} missing from extractor"


def test_iv30d_ratio_min_matches_card(card):
    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule

    expected = card["signal_formula"]["entry_filters"]["iv30d_ratio_min"]
    assert primary_rule.IV30D_RATIO_MIN == expected
    # Patch 3 / Board D5: was 1.10 → 1.05 (LOCK-023 amendment 003) → 1.00
    # (LOCK-023 amendment 004 multi-knob, PR #86 B1_vrp_dominant).
    assert primary_rule.IV30D_RATIO_MIN == 1.00


def test_iv_rank_band_matches_card(card):
    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule

    expected = card["signal_formula"]["entry_filters"]["ivRank1y_band"]
    assert [primary_rule.IV_RANK_MIN, primary_rule.IV_RANK_MAX] == list(expected)
    # Patch 2: was [0.30, 0.80] → [0.20, 0.90] under LOCK-023 amendment 004
    # (PR #86 B1_vrp_dominant; multi-knob loosening).
    assert primary_rule.IV_RANK_MIN == 0.20
    assert primary_rule.IV_RANK_MAX == 0.90


def test_ts_vrp_ratio_band_matches_card(card):
    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule

    expected = card["signal_formula"]["entry_filters"]["ts_vrp_ratio_band"]
    assert [primary_rule.TS_VRP_RATIO_MIN, primary_rule.TS_VRP_RATIO_MAX] == list(expected)
    # Was [0.95, 1.10] → [0.90, 1.15] under LOCK-023 amendment 004.
    assert primary_rule.TS_VRP_RATIO_MIN == 0.90
    assert primary_rule.TS_VRP_RATIO_MAX == 1.15


def test_gex_net_sign_matches_card(card):
    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule

    expected = card["signal_formula"]["entry_filters"]["gex_net_sign"]
    assert primary_rule.GEX_NET_SIGN_REQUIRED == expected
    assert primary_rule.GEX_NET_SIGN_REQUIRED == 1


def test_oscillator_state_token_matches_card(card):
    """The card encodes the gate as the human-readable token NEUTRAL.
    The runtime constant for the token must agree; the integer encoding
    is supplied by the caller via the neutral_value kwarg (handoff §3)."""
    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule

    expected = card["signal_formula"]["entry_filters"]["oscillator_state"]
    assert primary_rule.OSCILLATOR_STATE_TOKEN == expected
    assert primary_rule.OSCILLATOR_STATE_TOKEN == "NEUTRAL"


def test_universe_pilot_matches_card(card):
    """Pilot universe = SPY/QQQ/IWM per card."""
    assert tuple(card["universe"]) == ("SPY", "QQQ", "IWM")
