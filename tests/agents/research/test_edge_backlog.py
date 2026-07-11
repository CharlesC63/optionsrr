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

_FAMILIES = {"vol_pricing", "dealer_flow", "confluence", SYSTEM_PRIMARY}
_READINESS = {RUNNABLE, BLOCKED_DATA, BLOCKED_ENGINE}

# The current RUNNABLE set. PR-Edge-Readiness-Audit blocked EDGE-01 (derived-ratio
# trigger); PR-EDGE-01-derived-columns then re-enabled it by materialising
# iv_fcst_ratio as a read-time derived column, so EDGE-01 is RUNNABLE again.
# PR-SYS-SQUEEZE-043 added EDGE-13 (the first system_primary entry),
# PR-SYS-RAF-047 added EDGE-14, and PR-SYS-WIRES-046 added EDGE-15 — the
# system_primary entries; their registry-resolved readiness is pinned
# separately below.
_RUNNABLE_EDGES = {
    "EDGE-01-ivfcst-revert-short",
    "EDGE-02-ivpctile-extreme-short",
    "EDGE-04-skew-credit-spread",
    "EDGE-09-triple-cheap-long",
    "EDGE-10-triple-rich-ic",
    "EDGE-13-squeeze-ultra-system",
    "EDGE-14-raf-full-system",
    "EDGE-15-weekly-wires-system",
}


def test_fifteen_seed_edges_unique_and_well_formed() -> None:
    ids = seed_edge_ids()
    assert len(ids) == 15
    assert len(set(ids)) == 15  # no duplicates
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
    # system: datasets resolve via the sleeves registry, not the ORATS lake;
    # their RUNNABLE claim is held to the registry by effective_readiness
    # (pinned in test_edge13_system_entry below).
    for spec in EDGE_SPECS.values():
        if spec.readiness == RUNNABLE and not spec.dataset.startswith("system:"):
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


# --- EDGE-13 system entry (PR-SYS-SQUEEZE-043) ------------------------------
def test_edge13_system_entry() -> None:
    """The first system_primary backlog entry mirrors its pre-registered spec.

    The production registration (no monkeypatch) must resolve EDGE-13 to
    RUNNABLE through effective_readiness, and the entry's trigger contract
    must match sleeves/H3/squeeze_ultra/spec.yaml (the amended grid
    [50, 55, 60, 65, 70] per SQUEEZE_ULTRA_GRID_AMENDMENT_2026-06-12, op '>',
    system_score, primary debit_vertical, the policy-declared universe per
    SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10).
    """
    from optionsr.agents.research.edge_backlog import effective_readiness
    from optionsr.sleeves._spec import UNIVERSE_POLICY_LIQUID_CHAIN

    spec = spec_for("EDGE-13-squeeze-ultra-system")
    assert spec is not None
    assert spec.family == SYSTEM_PRIMARY
    assert spec.dataset == "system:squeeze_ultra"
    assert spec.trigger_column == "system_score"
    assert spec.trigger_op == ">"
    # SQUEEZE_ULTRA_GRID_AMENDMENT_2026-06-12 (PR-GATE-GRID-045): scalar
    # threshold replaced by the pre-registered BH-FDR grid (XOR enforced).
    assert spec.trigger_threshold is None
    assert spec.trigger_threshold_grid == (50.0, 55.0, 60.0, 65.0, 70.0)
    assert spec.structure == "debit_vertical"
    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: the seed entry mirrors the
    # re-etched charter — policy-declared, resolved by the campaign runner.
    assert spec.universe == ()
    assert spec.universe_policy == UNIVERSE_POLICY_LIQUID_CHAIN
    # registry-resolved readiness: the literal SYSTEM_SCORES entry is live.
    assert effective_readiness(spec) == RUNNABLE


def test_edge13_carries_the_etched_delta_dte_policy() -> None:
    """PR-SIM-DV-FIX: EDGE-13's seed entry activates the etched deck intent.

    sleeves/H3/squeeze_ultra/spec.yaml pre-registers buy ~Δ40 / sell ~Δ20 at
    ~30 DTE for the primary debit vertical. The runner now forwards these
    fields to the sim, so the campaign prices what was registered — pin them
    against silent drift back to the engine's frozen Δ50/Δ30 18-28 defaults.
    """
    spec = spec_for("EDGE-13-squeeze-ultra-system")
    assert spec is not None
    assert spec.long_delta == 0.40
    assert spec.short_delta == 0.20
    assert spec.target_dte == 30
    assert spec.target_dte_low == 25
    assert spec.target_dte_high == 35


def test_edge13_queued_directly_after_edge01() -> None:
    # The proposal order is the priority queue: the first system campaign runs
    # next (EDGE-01 itself is under cemetery moratorium until 2027-05-27).
    ids = seed_edge_ids()
    assert ids.index("EDGE-13-squeeze-ultra-system") == ids.index("EDGE-01-ivfcst-revert-short") + 1


# --- EDGE-14 system entry (PR-SYS-RAF-047) ----------------------------------
def test_edge14_system_entry() -> None:
    """The H2 RAF-full system_primary backlog entry mirrors its pre-registered spec.

    The production registration (no monkeypatch) must resolve EDGE-14 to
    RUNNABLE through effective_readiness, and the entry's trigger contract
    must match sleeves/H2/raf_full/spec.yaml (grid [50, 55, 60, 65, 70] from
    day one — the #155/#156 lessons; op '>', system_score, primary
    debit_vertical, the policy-declared universe per
    SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10).
    """
    from optionsr.agents.research.edge_backlog import effective_readiness
    from optionsr.sleeves._spec import UNIVERSE_POLICY_LIQUID_CHAIN

    spec = spec_for("EDGE-14-raf-full-system")
    assert spec is not None
    assert spec.family == SYSTEM_PRIMARY
    assert spec.dataset == "system:raf_full"
    assert spec.trigger_column == "system_score"
    assert spec.trigger_op == ">"
    # Grid from day one — never a bare threshold (XOR enforced by EdgeSpec).
    assert spec.trigger_threshold is None
    assert spec.trigger_threshold_grid == (50.0, 55.0, 60.0, 65.0, 70.0)
    assert spec.structure == "debit_vertical"
    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: policy-declared universe.
    assert spec.universe == ()
    assert spec.universe_policy == UNIVERSE_POLICY_LIQUID_CHAIN
    # registry-resolved readiness: the literal SYSTEM_SCORES entry is live.
    assert effective_readiness(spec) == RUNNABLE


def test_edge14_carries_the_deck_delta_dte_policy() -> None:
    """EDGE-14's seed entry activates the RAF deck intent via #155 params.

    sleeves/H2/raf_full/spec.yaml pre-registers an OTM call debit spread,
    buy ~Δ30 / sell ~Δ10, in a 10-20 DTE band. The runner forwards these
    fields to the sim, so the campaign prices what was registered — pin them
    against silent drift back to the engine's frozen Δ50/Δ30 18-28 defaults.
    """
    spec = spec_for("EDGE-14-raf-full-system")
    assert spec is not None
    assert spec.long_delta == 0.30
    assert spec.short_delta == 0.10
    assert spec.target_dte == 15
    assert spec.target_dte_low == 10
    assert spec.target_dte_high == 20


def test_edge14_queued_directly_after_edge13() -> None:
    # The proposal order is the priority queue: system campaigns run ahead of
    # the generic seeds, in system-PR order (EDGE-13 then EDGE-14).
    ids = seed_edge_ids()
    assert ids.index("EDGE-14-raf-full-system") == ids.index("EDGE-13-squeeze-ultra-system") + 1


def test_edge15_carries_the_etched_delta_dte_policy() -> None:
    """PR-SYS-WIRES-046: EDGE-15's seed entry activates the etched deck intent.

    sleeves/H2/weekly_wires/spec.yaml pre-registers short ~|Δ|0.30 /
    long ~|Δ|0.15 in a 7-14 DTE band around a 10-DTE target for the primary
    put credit vertical. The runner forwards these fields to the sim (which
    joined the None-defaulting expiry-policy convention in the same PR), so
    the campaign prices what was registered — pin them against silent drift
    back to the engine's frozen 0.30/0.15 @ 25-45/35 defaults (the deltas
    coincide with the defaults; the WEEKLY band is the substantive part).
    """
    spec = spec_for("EDGE-15-weekly-wires-system")
    assert spec is not None
    assert spec.long_delta == 0.15
    assert spec.short_delta == 0.30
    assert spec.target_dte == 10
    assert spec.target_dte_low == 7
    assert spec.target_dte_high == 14
    assert spec.structure == "put_credit_vertical"
    assert spec.trigger_threshold is None
    assert spec.trigger_threshold_grid == (50.0, 55.0, 60.0, 65.0, 70.0)


def test_edge15_queued_directly_after_edge14() -> None:
    # The system-campaign priority block runs ahead of the generic seeds in
    # system-PR order: EDGE-01 (moratorium), EDGE-13 (H3 squeeze), EDGE-14
    # (H2 RAF-full), EDGE-15 (H2 weekly wires), then the generic seeds.
    ids = seed_edge_ids()
    assert ids.index("EDGE-15-weekly-wires-system") == ids.index("EDGE-14-raf-full-system") + 1


def test_edge15_is_registry_resolved_runnable() -> None:
    # readiness for system: datasets is registry truth, not the static field:
    # weekly_wires must be a live SYSTEM_SCORES entry (LOCK-034 D1 roster).
    from optionsr.agents.research.edge_backlog import effective_readiness

    spec = spec_for("EDGE-15-weekly-wires-system")
    assert spec is not None
    assert spec.dataset == "system:weekly_wires"
    assert effective_readiness(spec) == RUNNABLE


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


def test_spec_to_params_registers_the_universe_policy_verbatim() -> None:
    """SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: the prereg document is
    written from these params verbatim, so a policy spec MUST carry its policy
    (universe [] + the named policy IS the registration) — and every
    explicit-universe spec's params must stay byte-identical (no policy key)."""
    from optionsr.agents.research.edge_backlog import EDGE_SPECS
    from optionsr.agents.research.hypothesis import spec_to_params

    policy = spec_to_params(spec_for("EDGE-13-squeeze-ultra-system"))
    assert policy["universe"] == []
    assert policy["universe_policy"] == "liquid_chain"

    explicit = next(s for s in EDGE_SPECS.values() if s.universe_policy is None)
    params = spec_to_params(explicit)
    assert "universe_policy" not in params
    assert params["universe"]
