"""Hermetic tests for the edge backlog (PR-Autonomous-Team-Wiring)."""

from __future__ import annotations

from pathlib import Path

from optionsr.agents.research.edge_backlog import (
    BLOCKED_DATA,
    BLOCKED_ENGINE,
    EDGE_SPECS,
    RUNNABLE,
    SYSTEM_PRIMARY,
    EdgeSpec,
    load_edge_ids,
    seed_edge_ids,
    spec_for,
)
from optionsr.data.orats_lake import DATASETS

_FAMILIES = {"vol_pricing", "dealer_flow", "confluence"}
_READINESS = {RUNNABLE, BLOCKED_DATA, BLOCKED_ENGINE}

# The current RUNNABLE set. PR-Edge-Readiness-Audit blocked EDGE-01 (derived-ratio
# trigger); PR-EDGE-01-derived-columns then re-enabled it by materialising
# iv_fcst_ratio as a read-time derived column, so EDGE-01 is RUNNABLE again.
_RUNNABLE_EDGES = {
    "EDGE-01-ivfcst-revert-short",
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
        assert spec.structure in {
            # PR-SIM-01: the seven wired structures + the blocked-on-engine calendar.
            "iron_condor",
            "debit_vertical",
            "long_call",
            "long_put",
            "put_debit_vertical",
            "call_credit_vertical",
            "put_credit_vertical",
            "calendar",
        }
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


# --- readiness set (PR-Edge-Readiness-Audit + PR-EDGE-01-derived-columns) -
def test_runnable_set_is_pinned() -> None:
    runnable = {e for e, s in EDGE_SPECS.items() if s.readiness == RUNNABLE}
    assert runnable == _RUNNABLE_EDGES


def test_edge01_runnable_now_that_derived_ratio_resolves() -> None:
    # PR-EDGE-01-derived-columns materialised iv_fcst_ratio as a read-time derived
    # column, so EDGE-01 is RUNNABLE again and carries no blocked_reason. Its trigger
    # still names the (now-resolvable) derived column; mechanism/structure unchanged.
    spec = spec_for("EDGE-01-ivfcst-revert-short")
    assert spec is not None
    assert spec.readiness == RUNNABLE
    assert not spec.blocked
    assert spec.blocked_reason == ""
    assert spec.dataset == "monies_forecast"
    assert spec.trigger_column == "iv_fcst_ratio"
    assert spec.structure == "iron_condor"


def test_edge01_mechanism_kept_intact() -> None:
    # Mechanism text must survive the readiness round-trip (block then unblock).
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


# --- system_primary readiness (PR-SYS-CORE-042) ----------------------------
def _system_spec(dataset: str, readiness: str = RUNNABLE) -> EdgeSpec:
    return EdgeSpec(
        edge_id="SYS-TOY-01",
        title="toy system primary",
        family=SYSTEM_PRIMARY,
        readiness=readiness,
        mechanism="deck-derived composite score thresholded as the side model",
        dataset=dataset,
        trigger_column="system_score",
        trigger_op=">",
        trigger_threshold=0.5,
        structure="iron_condor",
        confirmation="",
        stops="",
        universe=("SPY",),
    )


def test_effective_readiness_is_identity_for_every_seed_edge() -> None:
    # Regression pin: the lake-dataset backlog is untouched by the system seam.
    from optionsr.agents.research.edge_backlog import effective_readiness

    for spec in EDGE_SPECS.values():
        assert effective_readiness(spec) == spec.readiness


def test_registered_system_is_runnable(monkeypatch) -> None:
    from optionsr.agents.research.edge_backlog import effective_readiness
    from optionsr.sleeves.registry import SYSTEM_SCORES

    monkeypatch.setitem(SYSTEM_SCORES, "toy_sys", lambda t, *, start, end: None)
    assert effective_readiness(_system_spec("system:toy_sys")) == RUNNABLE


def test_unregistered_system_is_blocked_on_engine_even_if_marked_runnable() -> None:
    # Fail-safe: a stale static readiness cannot run an unregistered system.
    from optionsr.agents.research.edge_backlog import effective_readiness

    assert effective_readiness(_system_spec("system:no_such_system")) == BLOCKED_ENGINE
    assert effective_readiness(_system_spec("system:")) == BLOCKED_ENGINE


def test_registered_system_overrides_stale_blocked_readiness(monkeypatch) -> None:
    # The registry is the truth in BOTH directions: a registered system marked
    # blocked in static params still resolves RUNNABLE.
    from optionsr.agents.research.edge_backlog import effective_readiness
    from optionsr.sleeves.registry import SYSTEM_SCORES

    monkeypatch.setitem(SYSTEM_SCORES, "toy_sys", lambda t, *, start, end: None)
    assert effective_readiness(_system_spec("system:toy_sys", readiness=BLOCKED_DATA)) == RUNNABLE


def test_registry_fault_blocks_never_crashes(monkeypatch) -> None:
    from optionsr.agents.research import edge_backlog
    from optionsr.sleeves import registry

    def _boom(_dataset: str) -> str:
        raise RuntimeError("synthetic registry fault")

    monkeypatch.setattr(registry, "system_id_for", _boom)
    assert edge_backlog.effective_readiness(_system_spec("system:toy_sys")) == BLOCKED_ENGINE


def test_edge01_threshold_is_orats_canonical() -> None:
    """EDGE-01's iv_fcst_ratio threshold must match the ORATS-canon rich signal
    (1.15) documented in docs/architecture/data_dictionary.md. Regression guard
    against re-tightening to a value that produces n_events=0 (smoke #4 at 1.30:
    the discovery window's max iv_fcst_ratio was 1.230, so it never crossed)."""
    spec = EDGE_SPECS["EDGE-01-ivfcst-revert-short"]
    assert spec.trigger_column == "iv_fcst_ratio"
    assert spec.trigger_op == ">"
    assert spec.trigger_threshold == 1.15, (
        f"EDGE-01 threshold drifted to {spec.trigger_threshold}; canonical is 1.15 "
        f"(see ORATS methodology + data_dictionary.md). Smoke #4 produced n_events=0 "
        f"at 1.30 because the discovery window never crossed it."
    )
