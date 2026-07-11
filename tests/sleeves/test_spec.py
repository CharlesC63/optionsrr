"""Hermetic tests for the system spec.yaml loader/validator (PR-SYS-CORE-042).

Good/bad fixtures for every schema field, the structure-menu vs engine
allowlist rule (primary must be wired; secondaries may name future engines),
and the layering-imposed allowlist mirror pinned equal to the runner's
``_STRUCTURES_WITH_ENGINE`` (sleeves may not import agents; tests may import
both).
"""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import pytest
import yaml

from optionsr.sleeves._spec import (
    ENGINE_STRUCTURES,
    SystemSpec,
    load_system_spec,
    validate_system_spec,
)

_GOOD: dict[str, Any] = {
    "system_id": "toy_sys",
    "book": "H1",
    "expected_events_per_year": [10, 40],
    "universe": ["SPY", "QQQ"],
    "dataset": "system:toy_sys",
    "trigger_column": "system_score",
    "trigger_op": ">",
    "trigger_threshold": 0.5,
    "structures": ["iron_condor", "calendar"],
    "exit_policy": "documented deck exits; sims execute their own semantics",
    "mechanism_required": True,
}


def _spec(**overrides: Any) -> dict[str, Any]:
    raw = dict(_GOOD)
    raw.update(overrides)
    return raw


def test_good_spec_validates_to_frozen_dataclass() -> None:
    spec = validate_system_spec(_GOOD)
    assert isinstance(spec, SystemSpec)
    assert spec.system_id == "toy_sys"
    assert spec.book == "H1"
    assert spec.expected_events_per_year == (10.0, 40.0)
    assert spec.universe == ("SPY", "QQQ")
    assert spec.dataset == "system:toy_sys"
    assert spec.primary_structure == "iron_condor"
    assert spec.trigger_threshold == 0.5
    assert spec.mechanism_required is True
    with pytest.raises(AttributeError):
        spec.book = "H2"  # type: ignore[misc]


def test_load_system_spec_roundtrips_yaml(tmp_path: Path) -> None:
    path = tmp_path / "spec.yaml"
    path.write_text(yaml.safe_dump(_GOOD), encoding="utf-8")
    spec = load_system_spec(path)
    assert spec == validate_system_spec(_GOOD)


def test_load_system_spec_prefixes_path_in_errors(tmp_path: Path) -> None:
    path = tmp_path / "spec.yaml"
    path.write_text(yaml.safe_dump(_spec(book="H9")), encoding="utf-8")
    with pytest.raises(ValueError, match=r"spec\.yaml.*book"):
        load_system_spec(path)


def test_empty_spec_file_rejected(tmp_path: Path) -> None:
    path = tmp_path / "spec.yaml"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        load_system_spec(path)


@pytest.mark.parametrize("field", sorted(set(_GOOD) - {"trigger_threshold", "universe"}))
def test_every_field_is_required(field: str) -> None:
    # trigger_threshold and universe each left this parametrization when their
    # declared alternative landed (grid: PR-GATE-GRID-045; universe_policy:
    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10) — both have dedicated
    # exactly-one-of tests below.
    raw = dict(_GOOD)
    del raw[field]
    with pytest.raises(ValueError, match=f"missing required field '{field}'"):
        validate_system_spec(raw)


# --- universe policy (SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10) ------------
def test_universe_is_explicit_xor_policy() -> None:
    # Neither declared -> rejected.
    raw = dict(_GOOD)
    del raw["universe"]
    with pytest.raises(ValueError, match="exactly one of universe"):
        validate_system_spec(raw)
    # Both declared -> rejected.
    with pytest.raises(ValueError, match="exactly one of universe"):
        validate_system_spec(_spec(universe_policy="liquid_chain"))


def test_universe_policy_spec_validates() -> None:
    raw = dict(_GOOD)
    del raw["universe"]
    raw["universe_policy"] = "liquid_chain"
    spec = validate_system_spec(raw)
    assert spec.universe_policy == "liquid_chain"
    assert spec.universe == ()


def test_unknown_universe_policy_rejected() -> None:
    raw = dict(_GOOD)
    del raw["universe"]
    raw["universe_policy"] = "everything_everywhere"
    with pytest.raises(ValueError, match="unknown universe_policy"):
        validate_system_spec(raw)


# --- threshold grid (PR-GATE-GRID-045) ---------------------------------------
def test_threshold_is_scalar_xor_grid() -> None:
    # Neither declared -> rejected (trigger_threshold left the required-field
    # parametrization above when the grid alternative landed).
    raw = dict(_GOOD)
    del raw["trigger_threshold"]
    with pytest.raises(ValueError, match="exactly one of"):
        validate_system_spec(raw)
    # Both declared -> rejected.
    with pytest.raises(ValueError, match="exactly one of"):
        validate_system_spec(_spec(trigger_threshold_grid=[0.4, 0.6]))


def test_grid_spec_validates() -> None:
    raw = dict(_GOOD)
    del raw["trigger_threshold"]
    raw["trigger_threshold_grid"] = [50, 55, 60, 65, 70]
    spec = validate_system_spec(raw)
    assert spec.trigger_threshold is None
    assert spec.trigger_threshold_grid == (50.0, 55.0, 60.0, 65.0, 70.0)


@pytest.mark.parametrize(
    ("grid", "match"),
    [
        ([], "non-empty list"),
        ("50,70", "non-empty list"),
        ([70, 60], "strictly ascending"),
        ([50, 50, 70], "strictly ascending"),
        ([50, float("nan")], "finite numbers"),
        ([50, float("inf")], "finite numbers"),
        ([50, True], "finite numbers"),
        (["50", "70"], "finite numbers"),
    ],
)
def test_bad_grids_rejected(grid: Any, match: str) -> None:
    raw = dict(_GOOD)
    del raw["trigger_threshold"]
    raw["trigger_threshold_grid"] = grid
    with pytest.raises(ValueError, match=match):
        validate_system_spec(raw)


def test_grid_requires_greater_than_op() -> None:
    # The pre-declared largest-survivor selection rule is conservative only
    # for greater-than triggers; a descending-direction grid needs its own
    # pre-declared rule via amendment.
    raw = dict(_GOOD)
    del raw["trigger_threshold"]
    raw["trigger_threshold_grid"] = [50, 70]
    raw["trigger_op"] = "<"
    with pytest.raises(ValueError, match="requires trigger_op"):
        validate_system_spec(raw)
    raw["trigger_op"] = ">="
    assert validate_system_spec(raw).trigger_op == ">="


@pytest.mark.parametrize(
    ("overrides", "match"),
    [
        ({"system_id": "Toy-Sys"}, "snake_case"),
        ({"system_id": ""}, "snake_case"),
        ({"book": "H4"}, "book must be one of"),
        ({"expected_events_per_year": [10]}, r"\[low, high\] band"),
        ({"expected_events_per_year": [40, 10]}, "low <= high"),
        ({"expected_events_per_year": [0, 10]}, "low <= high"),
        ({"expected_events_per_year": "many"}, r"\[low, high\] band"),
        ({"universe": []}, "non-empty list of tickers"),
        ({"universe": ["spy"]}, "not an upper-case ticker"),
        ({"dataset": "system:other_sys"}, "bound to\\s+system_id"),
        ({"dataset": "monies_forecast"}, "bound to\\s+system_id"),
        ({"trigger_column": "iv_pctile_1y"}, "must be 'system_score'"),
        ({"trigger_op": "=="}, "trigger_op must be one of"),
        ({"trigger_threshold": "0.5"}, "single pre-registered number"),
        ({"trigger_threshold": True}, "single pre-registered number"),
        ({"trigger_threshold": float("nan")}, "single pre-registered number"),
        ({"trigger_threshold": float("inf")}, "single pre-registered number"),
        ({"system_id": "toy_sys\n"}, "snake_case"),
        ({"universe": ["SPY\n"]}, "not an upper-case ticker"),
        ({"structures": []}, "non-empty menu"),
        ({"structures": ["calendar", "iron_condor"]}, "no wired campaign engine"),
        ({"structures": ["butterfly"]}, "no wired campaign engine"),
        ({"exit_policy": "   "}, "non-empty description"),
        ({"mechanism_required": False}, "must be literally true"),
        ({"mechanism_required": "yes"}, "must be literally true"),
    ],
)
def test_bad_fields_rejected(overrides: dict[str, Any], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        validate_system_spec(_spec(**overrides))


def test_secondary_structures_may_name_future_engines() -> None:
    # The menu documents the deck; only the PRIMARY must be priceable today.
    spec = validate_system_spec(_spec(structures=["debit_vertical", "calendar", "butterfly"]))
    assert spec.primary_structure == "debit_vertical"
    assert spec.structures == ("debit_vertical", "calendar", "butterfly")


def test_engine_structures_match_runner() -> None:
    # The sleeves layer cannot import optionsr.agents (layer chain), so
    # _spec.ENGINE_STRUCTURES mirrors campaign_runner._STRUCTURES_WITH_ENGINE.
    # This pin is the drift guard: a structure engine added to the runner must
    # be added to the mirror (and vice versa) in the same PR.
    runner_mod = importlib.import_module("optionsr.agents.research.campaign_runner")
    assert ENGINE_STRUCTURES == runner_mod._STRUCTURES_WITH_ENGINE


def test_h_book_packages_importable() -> None:
    for book in ("H0", "H1", "H2", "H3"):
        module = importlib.import_module(f"optionsr.sleeves.{book}")
        assert "LOCK-034" in (module.__doc__ or "")
