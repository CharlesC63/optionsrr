"""Hermetic tests for the edge backlog (PR-Autonomous-Team-Wiring)."""

from __future__ import annotations

from pathlib import Path

from optionsr.agents.research.edge_backlog import (
    BLOCKED_DATA,
    BLOCKED_ENGINE,
    EDGE_SPECS,
    RUNNABLE,
    load_edge_ids,
    seed_edge_ids,
    spec_for,
)

_FAMILIES = {"vol_pricing", "dealer_flow", "confluence"}
_READINESS = {RUNNABLE, BLOCKED_DATA, BLOCKED_ENGINE}


def test_twelve_seed_edges_unique_and_well_formed() -> None:
    ids = seed_edge_ids()
    assert len(ids) == 12
    assert len(set(ids)) == 12  # no duplicates
    for edge_id in ids:
        spec = EDGE_SPECS[edge_id]
        assert spec.edge_id == edge_id
        assert spec.family in _FAMILIES
        assert spec.readiness in _READINESS
        assert spec.mechanism.strip()
        assert spec.structure in {"iron_condor", "debit_vertical", "calendar"}
        assert spec.sample_target >= 25


def test_at_least_one_runnable_and_one_blocked() -> None:
    readiness = {EDGE_SPECS[e].readiness for e in seed_edge_ids()}
    assert RUNNABLE in readiness
    assert BLOCKED_DATA in readiness  # dealer-flow edges are blocked-on-data


def test_dealer_flow_edges_are_blocked_on_data() -> None:
    for spec in EDGE_SPECS.values():
        if spec.family == "dealer_flow":
            assert spec.blocked
            assert "blocked-on-data" in spec.blocked_reason


def test_calendar_structure_is_blocked_on_engine() -> None:
    cal = [s for s in EDGE_SPECS.values() if s.structure == "calendar"]
    assert cal, "expected at least one calendar edge in the seed backlog"
    for spec in cal:
        assert spec.readiness == BLOCKED_ENGINE


def test_spec_for_unknown_returns_none() -> None:
    assert spec_for("EDGE-99-not-real") is None


def test_load_edge_ids_parses_the_committed_backlog() -> None:
    backlog_md = (
        Path(__file__).resolve().parents[3] / "optionsr_logs" / "research" / "EDGE_BACKLOG.md"
    )
    ids = load_edge_ids(backlog_md)
    # The committed doc headers must match the in-code seed table exactly.
    assert ids == seed_edge_ids()


def test_load_edge_ids_falls_back_when_file_missing(tmp_path: Path) -> None:
    missing = tmp_path / "nope.md"
    assert load_edge_ids(missing) == seed_edge_ids()
    assert load_edge_ids(missing, fallback=["EDGE-X"]) == ["EDGE-X"]
