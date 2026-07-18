"""R4 generator diversification + ensemble-dedup (hermetic, no IO/network).

Asserts: the non-Anthropic slot is defined-but-inactive (excluded unless active
AND keyed); the default config resolves exactly the two Anthropic slots; the
three policy flags default OFF with an env override; and dedup_across_generators
folds an alias-twin cross-model pair to one via canonical_column_key.
"""

from __future__ import annotations

import json
from pathlib import Path

from optionsr.agents.research import generated_hypothesis as gh
from optionsr.agents.research import generator_diversification as gd

_REPO_CONFIG = Path(__file__).resolve().parents[3] / "config" / "generator_diversification.yaml"


def _slot(**over: object) -> gd.GeneratorSlot:
    base: dict = {"id": "s", "provider": "anthropic", "model": "m", "active": True, "key_env": ""}
    base.update(over)
    return gd.GeneratorSlot(**base)  # type: ignore[arg-type]


# --- resolve_active_generators -----------------------------------------------
def test_nonanthropic_excluded_when_inactive_even_if_keyed() -> None:
    slots = [
        _slot(id="fable-5"),
        _slot(id="x", provider="nonanthropic", active=False, key_env="OPENAI_API_KEY"),
    ]
    got = gd.resolve_active_generators(slots, {"OPENAI_API_KEY": "sk-xxx"})
    assert [s.id for s in got] == ["fable-5"]


def test_nonanthropic_excluded_when_active_but_key_unset() -> None:
    slots = [
        _slot(id="fable-5"),
        _slot(id="x", provider="nonanthropic", active=True, key_env="OPENAI_API_KEY"),
    ]
    assert [s.id for s in gd.resolve_active_generators(slots, {})] == ["fable-5"]


def test_nonanthropic_included_only_when_active_and_keyed() -> None:
    slots = [
        _slot(id="fable-5"),
        _slot(id="x", provider="nonanthropic", active=True, key_env="OPENAI_API_KEY"),
    ]
    got = gd.resolve_active_generators(slots, {"OPENAI_API_KEY": "sk-xxx"})
    assert [s.id for s in got] == ["fable-5", "x"]


def test_inactive_anthropic_slot_excluded() -> None:
    slots = [_slot(id="fable-5"), _slot(id="opus", active=False)]
    assert [s.id for s in gd.resolve_active_generators(slots, {})] == ["fable-5"]


def test_key_resolver_override_used_when_supplied() -> None:
    slots = [_slot(id="x", provider="nonanthropic", active=True, key_env="SOME_KEY")]
    got = gd.resolve_active_generators(slots, {}, key_resolver=lambda name: "present")
    assert [s.id for s in got] == ["x"]


# --- config defaults ----------------------------------------------------------
def test_missing_config_yields_two_active_anthropic_slots_all_flags_off() -> None:
    cfg = gd.load_generator_diversification_config(None)
    assert [s.id for s in cfg.slots] == ["fable-5", "opus"]
    assert all(s.provider == "anthropic" for s in cfg.slots)
    assert cfg.fincad_contract_enabled is False
    assert cfg.ensemble_diversify is False
    assert cfg.require_pre2007_citation is False


def test_repo_config_default_resolves_exactly_two_anthropic_slots() -> None:
    cfg = gd.load_generator_diversification_config(_REPO_CONFIG)
    # The shipped config carries a THIRD (non-Anthropic, inactive) slot, but the
    # active-set resolves to exactly the two Anthropic models by default.
    active = gd.resolve_active_generators(cfg.slots, {})
    assert [s.id for s in active] == ["fable-5", "opus"]
    # And every shipped policy flag is off (report-only default).
    assert not cfg.fincad_contract_enabled
    assert not cfg.ensemble_diversify
    assert not cfg.require_pre2007_citation


def test_corrupt_config_falls_back_to_defaults(tmp_path: Path) -> None:
    p = tmp_path / "bad.yaml"
    p.write_text(":\n  - [broken", encoding="utf-8")
    cfg = gd.load_generator_diversification_config(p)
    assert [s.id for s in cfg.slots] == ["fable-5", "opus"]


# --- flag resolution (env override > config > False) --------------------------
def test_flags_default_off_and_env_overrides() -> None:
    cfg = gd.GeneratorDiversificationConfig()
    assert gd.fincad_contract_enabled(cfg, {}) is False
    assert gd.ensemble_diversify_enabled(cfg, {}) is False
    assert gd.require_pre2007_citation_enabled(cfg, {}) is False
    assert gd.fincad_contract_enabled(cfg, {"R4_FINCAD_CONTRACT": "1"}) is True
    assert gd.ensemble_diversify_enabled(cfg, {"R4_ENSEMBLE_DIVERSIFY": "true"}) is True
    assert gd.require_pre2007_citation_enabled(cfg, {"R4_REQUIRE_PRE2007_CITATION": "yes"}) is True


def test_config_true_honored_when_env_unset() -> None:
    cfg = gd.GeneratorDiversificationConfig(fincad_contract_enabled=True)
    assert gd.fincad_contract_enabled(cfg, {}) is True
    # env override can force it back off.
    assert gd.fincad_contract_enabled(cfg, {"R4_FINCAD_CONTRACT": "0"}) is False


# --- dedup_across_generators --------------------------------------------------
def _proposal(**over: object) -> gh.GeneratedEdgeProposal:
    base: dict = {
        "edge_id": "GEN-a-b-c",
        "title": "t",
        "family": "vol_pricing",
        "mechanism": "m" * 130,
        "dataset": "cores",
        "trigger_column": "atm_iv_30d",
        "trigger_op": ">",
        "trigger_threshold_grid": [1.0, 2.0],
        "structure": "iron_condor",
        "universe": ["SPY"],
        "sample_target": 25,
        "expected_events_per_year": [1, 2],
    }
    base.update(over)
    return gh.parse_generated_proposal(json.dumps(base))


def test_dedup_folds_alias_twin_cross_model_pair_to_one() -> None:
    # cores.atm_iv_30d (>) and iv_surface.atm_iv_30d (>=) fold to ONE canonical
    # key -> the two-model ensemble admits a single trigger, first wins.
    a = _proposal(edge_id="GEN-a-a-a", dataset="cores", trigger_column="atm_iv_30d", trigger_op=">")
    b = _proposal(
        edge_id="GEN-b-b-b", dataset="iv_surface", trigger_column="atm_iv_30d", trigger_op=">="
    )
    got = gd.dedup_across_generators([a, b])
    assert len(got) == 1
    assert got[0].edge_id == "GEN-a-a-a"  # first-admitted wins


def test_dedup_keeps_distinct_triggers() -> None:
    a = _proposal(edge_id="GEN-a-a-a", trigger_column="atm_iv_30d")
    b = _proposal(edge_id="GEN-b-b-b", trigger_column="atm_iv_60d")
    got = gd.dedup_across_generators([a, b])
    assert {p.edge_id for p in got} == {"GEN-a-a-a", "GEN-b-b-b"}


def test_dedup_empty_input() -> None:
    assert gd.dedup_across_generators([]) == []
