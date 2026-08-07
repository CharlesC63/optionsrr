"""Hermetic tests for the edge backlog (PR-Autonomous-Team-Wiring)."""

from __future__ import annotations

from pathlib import Path

import pytest

from optionsr.agents.research.edge_backlog import (
    BLOCKED_DATA,
    BLOCKED_ENGINE,
    BLOCKED_OPERATOR,
    EDGE_SPECS,
    RUNNABLE,
    SYSTEM_PRIMARY,
    EdgeSpec,
    effective_readiness,
    load_edge_ids,
    seed_edge_ids,
    spec_for,
)
from optionsr.data.orats_lake import DATASETS

_FAMILIES = {"vol_pricing", "dealer_flow", "confluence", SYSTEM_PRIMARY}
_READINESS = {RUNNABLE, BLOCKED_DATA, BLOCKED_ENGINE, BLOCKED_OPERATOR}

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


def test_eighteen_seed_edges_unique_and_well_formed() -> None:
    ids = seed_edge_ids()
    assert len(ids) == 18
    assert len(set(ids)) == 18  # no duplicates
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

    for spec in EDGE_SPECS.values():
        assert effective_readiness(spec) == spec.readiness


def test_registered_system_is_runnable(monkeypatch) -> None:
    from optionsr.sleeves.registry import SYSTEM_SCORES

    monkeypatch.setitem(SYSTEM_SCORES, "toy_sys", lambda t, *, start, end: None)
    assert effective_readiness(_system_spec("system:toy_sys")) == RUNNABLE


def test_unregistered_system_is_blocked_on_engine_even_if_marked_runnable() -> None:
    # Fail-safe: a stale static readiness cannot run an unregistered system.

    assert effective_readiness(_system_spec("system:no_such_system")) == BLOCKED_ENGINE
    assert effective_readiness(_system_spec("system:")) == BLOCKED_ENGINE


def test_registered_system_overrides_stale_blocked_readiness(monkeypatch) -> None:
    # The registry is the truth in BOTH directions: a registered system marked
    # blocked in static params still resolves RUNNABLE.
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


def test_edge15_carries_the_ruled_delta_dte_policy() -> None:
    """P0 fix (b) — EDGE-15's seed carries the OPERATOR-RULED deck template.

    Rulings (PROGRESS SESSION-26 addenda 10/11, 2026-08-02): the deck's s71
    credit-spread template is SELL the Δ50 put / BUY the Δ30 put in the
    deck-printed 15-30 DTE band (s124/s127), point target CONFIRMED at 21 DTE
    ("Ill confirm your proposal"). The prior 0.30/0.15 @ 7-14 spec's "deck
    intent" attribution was proven FALSE by the 2026-08-01 deck audit.
    Commit 53417b6 (LOCK-023 channel) claimed to update this seed but touched
    only the etching — the D2 audit (C2d) caught the gap: dispatching the
    stale seed would charge a permanent trial on a falsified variant. Pin the
    ruled values against any drift back.
    """
    spec = spec_for("EDGE-15-weekly-wires-system")
    assert spec is not None
    assert spec.long_delta == 0.30
    assert spec.short_delta == 0.50
    assert spec.target_dte == 21
    assert spec.target_dte_low == 15
    assert spec.target_dte_high == 30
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


# --- P0 fix package (D2 audit C2c/C2d/C6): EDGE-16/17/18 seeds, the
# --- BLOCKED_OPERATOR readiness, the system trigger-column guard, and the
# --- entry_timing (R9 same-close) declaration channel.


def test_edge16_true_momentum_seed_transcribes_the_rulings() -> None:
    """EDGE-16 seed = the 2026-08-06 sitting's ruled values, nothing more.

    Ruled (addendum 29 round 3 + etching re-pin 22441f93): grid = the study's
    own band bounds [75, 95]; structure long_call at the deck-pinned D70
    (slide 123). The ruled [45, 21] DTE grid has NO seed numbers here — the
    grid MECHANISM (separate preregistered cells vs an engine DTE axis) is an
    open operator decision (D2 audit P0-5), so the DTE fields stay None and
    the blank is named in blocked_detail.
    """
    spec = spec_for("EDGE-16-true-momentum-system")
    assert spec is not None
    assert spec.family == SYSTEM_PRIMARY
    assert spec.dataset == "system:true_momentum"
    assert spec.trigger_column == "system_score"
    assert spec.trigger_op == ">="
    assert spec.trigger_threshold is None
    assert spec.trigger_threshold_grid == (75.0, 95.0)
    assert spec.structure == "long_call"
    assert spec.long_delta == 0.70
    assert spec.short_delta is None
    assert spec.target_dte is None
    assert spec.target_dte_low is None and spec.target_dte_high is None
    assert spec.universe == ()
    assert spec.universe_policy == "liquid_chain"
    assert spec.readiness == BLOCKED_OPERATOR


def test_edge17_monster_momo_seed_transcribes_the_rulings() -> None:
    """EDGE-17 seed = the 2026-08-06 round-2 rulings; deltas stay blank.

    Ruled: PRIMARY = SCAN BOOLEAN ALONE (indicator function's own value 1,
    n_study=1; ema8 stays D2 confirmation); entry = CLOSE-OF-TRIGGER-DAY
    honored explicitly (no silent t+1 remap); deck DTE bands verbatim are a
    HOLD band in trading days, so the numeric DTE seed is OPERATOR-SETS;
    deltas are never printed in the deck — OPERATOR-SETS at prereg.
    """
    spec = spec_for("EDGE-17-monster-momo-system")
    assert spec is not None
    assert spec.family == SYSTEM_PRIMARY
    assert spec.dataset == "system:monster_momo"
    assert spec.trigger_column == "system_score"
    assert spec.trigger_op == ">="
    assert spec.trigger_threshold == 1.0
    assert spec.trigger_threshold_grid is None
    assert spec.structure == "debit_vertical"
    assert spec.long_delta is None and spec.short_delta is None
    assert spec.target_dte is None
    assert spec.universe == ()
    assert spec.universe_policy == "liquid_chain"
    assert spec.readiness == BLOCKED_OPERATOR
    # The ruled same-close fill convention is DECLARED on the seed with its
    # ruling citation — the engine honors it explicitly (P0 fix (d)).
    assert spec.entry_timing == "same_close"
    assert "addendum 29" in spec.entry_timing_ruling


def test_edge18_tenx_seed_transcribes_the_rulings() -> None:
    """EDGE-18 seed = the pinned third-bar trigger contract; numbers blank.

    The 2026-08-06 sitting confirmed conventions 11/12 (streak reset;
    one-shot at exactly bar #3) but ruled NO seed numbers: delta ("near 70"
    is a proposal the operator confirms), DTE (the deck pins DTE by the
    expected-move rule, not a number), events band, book H2-vs-H3, and the
    roster row are all pending. LONG side only in v1 (short side is its own
    operator prereg).
    """
    spec = spec_for("EDGE-18-tenx-system")
    assert spec is not None
    assert spec.family == SYSTEM_PRIMARY
    assert spec.dataset == "system:tenx"
    assert spec.trigger_column == "system_score"
    assert spec.trigger_op == ">="
    assert spec.trigger_threshold == 1.0
    assert spec.structure == "long_call"
    assert spec.long_delta is None and spec.short_delta is None
    assert spec.target_dte is None
    assert spec.universe == ()
    assert spec.universe_policy == "liquid_chain"
    assert spec.readiness == BLOCKED_OPERATOR
    assert "book" in spec.blocked_detail  # H2-vs-H3 pending is named


def test_system_priority_block_order_extends_through_edge18() -> None:
    ids = seed_edge_ids()
    assert ids.index("EDGE-16-true-momentum-system") == ids.index("EDGE-15-weekly-wires-system") + 1
    assert ids.index("EDGE-17-monster-momo-system") == ids.index("EDGE-16-true-momentum-system") + 1
    assert ids.index("EDGE-18-tenx-system") == ids.index("EDGE-17-monster-momo-system") + 1


def test_blocked_operator_seeds_stay_blocked_despite_registry_presence() -> None:
    """The P0 fail-closed mechanism: a registered system CANNOT make an
    operator-pending seed dispatchable. ``effective_readiness`` may only
    resolve RUNNABLE for a system edge whose STATIC readiness is also
    RUNNABLE — BLOCKED_OPERATOR is a hard static block until the operator
    sets the named blanks (D6.1: the numbers are theirs to set)."""
    for edge_id in (
        "EDGE-16-true-momentum-system",
        "EDGE-17-monster-momo-system",
        "EDGE-18-tenx-system",
    ):
        spec = spec_for(edge_id)
        assert spec is not None
        assert spec.readiness == BLOCKED_OPERATOR
        assert effective_readiness(spec) == BLOCKED_OPERATOR
        assert spec.blocked
        # The refusal is actionable: it names OPERATOR-SETS blanks verbatim.
        assert "OPERATOR-SETS" in spec.blocked_reason


def test_blocked_operator_without_detail_still_carries_a_reason() -> None:
    spec = EdgeSpec(
        edge_id="EDGE-90-test-operator-blocked",
        title="t",
        family=SYSTEM_PRIMARY,
        readiness=BLOCKED_OPERATOR,
        mechanism="m",
        dataset="system:tenx",
        trigger_column="system_score",
        trigger_op=">=",
        trigger_threshold=1.0,
        structure="long_call",
        confirmation="c",
        stops="s",
    )
    assert spec.blocked
    assert "operator" in spec.blocked_reason.lower()


def test_registered_system_with_runnable_static_readiness_stays_runnable() -> None:
    # The pre-P0 behavior is preserved where it was correct: a RUNNABLE
    # static readiness on a registered system resolves RUNNABLE.
    spec = spec_for("EDGE-13-squeeze-ultra-system")
    assert spec is not None
    assert spec.readiness == RUNNABLE
    assert effective_readiness(spec) == RUNNABLE


def test_system_dataset_refuses_a_non_system_score_trigger_column() -> None:
    """P0 fix (e) — the sub-parts-never-trigger boundary becomes MECHANISM on
    the EdgeSpec path (D2 audit C6): a ``system:`` dataset whose trigger
    column is anything but ``system_score`` must refuse at construction —
    confirmation sub-parts never originate triggers outside a ratified
    composition (LOCK-034 D2 doctrine)."""
    with pytest.raises(ValueError, match="system_score"):
        EdgeSpec(
            edge_id="EDGE-91-subpart-trigger",
            title="t",
            family=SYSTEM_PRIMARY,
            readiness=RUNNABLE,
            mechanism="m",
            dataset="system:monster_momo",
            trigger_column="ema8_above_rising",
            trigger_op=">=",
            trigger_threshold=1.0,
            structure="debit_vertical",
            confirmation="c",
            stops="s",
        )


def _entry_timing_spec(**overrides: object) -> EdgeSpec:
    fields: dict[str, object] = {
        "edge_id": "EDGE-92-entry-timing",
        "title": "t",
        "family": "vol_pricing",
        "readiness": RUNNABLE,
        "mechanism": "m",
        "dataset": "cores",
        "trigger_column": "iv_pctile_1y",
        "trigger_op": ">",
        "trigger_threshold": 95.0,
        "structure": "iron_condor",
        "confirmation": "c",
        "stops": "s",
    }
    fields.update(overrides)
    return EdgeSpec(**fields)  # type: ignore[arg-type]


def test_entry_timing_defaults_to_t_plus_1_and_validates() -> None:
    # Default: the R9-conservative t+1 convention, no ruling required.
    assert _entry_timing_spec().entry_timing == "t+1"
    # An unknown timing literal fails loud (never silently remapped).
    with pytest.raises(ValueError, match="entry_timing"):
        _entry_timing_spec(entry_timing="t+2")


def test_same_close_requires_an_operator_ruling_citation() -> None:
    """R9 is ratified doctrine; overriding it to a same-close fill is an
    operator act, so the declaration REQUIRES the ruling citation — a bare
    same_close fails closed."""
    with pytest.raises(ValueError, match="ruling"):
        _entry_timing_spec(entry_timing="same_close")
    ok = _entry_timing_spec(
        entry_timing="same_close",
        entry_timing_ruling="PROGRESS SESSION-26 addendum 29 round 2 (2026-08-06)",
    )
    assert ok.entry_timing == "same_close"


def test_same_close_is_forbidden_on_generated_edges() -> None:
    # A generated (LLM-proposed) edge may NEVER claim a same-close fill —
    # the look-ahead surface is operator-ruled territory only.
    with pytest.raises(ValueError, match="generated"):
        _entry_timing_spec(
            entry_timing="same_close",
            entry_timing_ruling="PROGRESS SESSION-26 addendum 29 round 2 (2026-08-06)",
            generated=True,
        )


def test_spec_to_params_carries_entry_timing_only_when_declared() -> None:
    """The prereg document renders from params verbatim, so a declared
    same-close fill MUST reach it (the 'dispatcher verifies fill timing'
    check) — and every default-timing spec's params stay byte-identical."""
    from optionsr.agents.research.hypothesis import spec_to_params

    default_params = spec_to_params(_entry_timing_spec())
    assert "entry_timing" not in default_params
    assert "entry_timing_ruling" not in default_params

    declared = spec_to_params(
        _entry_timing_spec(
            entry_timing="same_close",
            entry_timing_ruling="PROGRESS SESSION-26 addendum 29 round 2 (2026-08-06)",
        )
    )
    assert declared["entry_timing"] == "same_close"
    assert "addendum 29" in str(declared["entry_timing_ruling"])
