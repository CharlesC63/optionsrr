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
from optionsr.data.orats_lake import DATASETS

_FAMILIES = {"vol_pricing", "dealer_flow", "confluence"}
_READINESS = {RUNNABLE, BLOCKED_DATA, BLOCKED_ENGINE}

# The audit outcome (PR-Edge-Readiness-Audit): exactly these edges are RUNNABLE
# after EDGE-01 is reclassified blocked-on-engine for its derived-ratio trigger.
_RUNNABLE_AFTER_AUDIT = {
    "EDGE-02-ivpctile-extreme-short",
    "EDGE-04-skew-credit-spread",
    "EDGE-09-triple-cheap-long",
    "EDGE-10-triple-rich-ic",
}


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


# --- audit outcome (PR-Edge-Readiness-Audit) -----------------------------
def test_runnable_set_is_pinned_after_audit() -> None:
    runnable = {e for e, s in EDGE_SPECS.items() if s.readiness == RUNNABLE}
    assert runnable == _RUNNABLE_AFTER_AUDIT


def test_edge01_reclassified_blocked_on_engine_for_derived_ratio() -> None:
    spec = spec_for("EDGE-01-ivfcst-revert-short")
    assert spec is not None
    assert spec.readiness == BLOCKED_ENGINE
    assert spec.blocked
    reason = spec.blocked_reason
    # The reason names the derived-ratio gap precisely -- NOT the generic
    # "no simulator for iron_condor" text (the structure is wired; the trigger is not).
    assert "iv_fcst_ratio" in reason
    assert "iv_forecast" in reason
    assert "cross-dataset ratio" in reason
    assert "PR-Edge-Ratio-Triggers" in reason
    assert "iron_condor" not in reason  # not a structure-simulator gap


def test_edge01_mechanism_kept_intact() -> None:
    # The edge is sound, just not yet runnable -- mechanism text must survive.
    spec = spec_for("EDGE-01-ivfcst-revert-short")
    assert spec is not None
    assert "vol risk" in spec.mechanism
    assert "mean reversion" in spec.mechanism


def test_runnable_specs_target_datasets_in_the_lake() -> None:
    for spec in EDGE_SPECS.values():
        if spec.readiness == RUNNABLE:
            assert spec.dataset in DATASETS, f"{spec.edge_id} dataset {spec.dataset!r} not in lake"


def test_blocked_detail_only_overrides_when_blocked() -> None:
    # RUNNABLE specs never expose a blocked_reason even if a detail were set.
    for spec in EDGE_SPECS.values():
        if spec.readiness == RUNNABLE:
            assert spec.blocked_reason == ""
