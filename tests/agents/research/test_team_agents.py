"""Hermetic tests for the team agents' deterministic helpers (no Claude/network).

Covers the Board verdict parser (Task 3) and the Hypothesis agent's candidate
selection + param build (Task 1). The Claude call paths are network-only
(pragma: no cover); these test the logic that decides what gets proposed and how
a free-text verdict maps to PASS/CONCERNS/FAIL.
"""

from __future__ import annotations

import pytest

from optionsr.agents.research.board import parse_board_verdict
from optionsr.agents.research.edge_backlog import seed_edge_ids, spec_for
from optionsr.agents.research.hypothesis import next_candidate_edge, spec_to_params


# --- Board verdict parser (Task 3) ---------------------------------------
def test_parse_board_verdict_pass() -> None:
    assert parse_board_verdict("Looks clean.\nVERDICT: PASS") == "PASS"


def test_parse_board_verdict_fail() -> None:
    assert parse_board_verdict("Methodology broken.\nVERDICT: FAIL") == "FAIL"


def test_parse_board_verdict_default_is_concerns() -> None:
    # Silence never promotes (veto-only): no explicit PASS -> CONCERNS.
    assert parse_board_verdict("I have questions but no clear call.") == "CONCERNS"


def test_parse_board_verdict_fail_outranks_pass() -> None:
    # A reviewer that states both is treated as the stricter.
    assert parse_board_verdict("VERDICT: PASS ... actually VERDICT: FAIL") == "FAIL"


# --- Hypothesis candidate selection (Task 1) -----------------------------
# Selection filters on readiness: only a RUNNABLE, resolvable, non-cemeteried edge
# is proposed. EDGE-01 is RUNNABLE again (PR-EDGE-01-derived-columns materialised its
# iv_fcst_ratio trigger) and leads the backlog, so it is the first proposable edge;
# EDGE-03 (calendar) and EDGE-05 (dealer-flow) stay blocked.
_EDGE_01 = "EDGE-01-ivfcst-revert-short"
_EDGE_02 = "EDGE-02-ivpctile-extreme-short"
_EDGE_03 = "EDGE-03-termstructure-calendar"
_EDGE_04 = "EDGE-04-skew-credit-spread"
_EDGE_05 = "EDGE-05-netgamma-flip"
_EDGE_13 = "EDGE-13-squeeze-ultra-system"  # queued directly after EDGE-01 (SYS-043)
_EDGE_14 = "EDGE-14-raf-full-system"  # queued directly after EDGE-13 (SYS-RAF-047)
_EDGE_15 = "EDGE-15-weekly-wires-system"  # queued directly after EDGE-14 (SYS-046)


def test_next_candidate_is_first_runnable_over_real_backlog() -> None:
    # EDGE-01 leads the backlog and is RUNNABLE -> it is proposed first.
    assert next_candidate_edge(seed_edge_ids(), []) == _EDGE_01


def test_next_candidate_skips_cemeteried_runnable_edges() -> None:
    backlog = seed_edge_ids()
    # Cemetery the first RUNNABLE edge -> the next RUNNABLE one is proposed:
    # the system-campaign priority block is queued directly after EDGE-01 by
    # design — EDGE-13 (Squeeze-Ultra, PR-SYS-SQUEEZE-043), EDGE-14 (RAF-full,
    # PR-SYS-RAF-047), then EDGE-15 (Weekly Wires, PR-SYS-WIRES-046) — ahead
    # of the generic seeds.
    assert next_candidate_edge(backlog, [_EDGE_01]) == _EDGE_13
    assert next_candidate_edge(backlog, [_EDGE_01, _EDGE_13]) == _EDGE_14
    assert next_candidate_edge(backlog, [_EDGE_01, _EDGE_13, _EDGE_14]) == _EDGE_15
    assert next_candidate_edge(backlog, [_EDGE_01, _EDGE_13, _EDGE_14, _EDGE_15]) == _EDGE_02
    # Cemetery the leading RUNNABLE edges -> EDGE-03 is blocked, so EDGE-04 is next.
    assert (
        next_candidate_edge(backlog, [_EDGE_01, _EDGE_13, _EDGE_14, _EDGE_15, _EDGE_02]) == _EDGE_04
    )


def test_next_candidate_skips_unknown_and_non_runnable_ids() -> None:
    # Unknown ids (no spec) and BLOCKED edges are both skipped, in order.
    backlog = ["EDGE-99-not-real", _EDGE_03, _EDGE_05, _EDGE_04]
    assert next_candidate_edge(backlog, []) == _EDGE_04


def test_next_candidate_respects_backlog_order_not_table_order() -> None:
    # Selection follows the given backlog order among RUNNABLE edges.
    assert next_candidate_edge([_EDGE_04, _EDGE_02], []) == _EDGE_04


def test_next_candidate_none_when_no_runnable() -> None:
    # A backlog of only non-RUNNABLE ids (blocked / unknown) yields no candidate.
    assert next_candidate_edge([_EDGE_03, _EDGE_05, "EDGE-99-not-real"], []) is None


def test_spec_to_params_carries_the_engine_fields() -> None:
    spec = spec_for(seed_edge_ids()[1])  # a runnable vol-pricing edge
    assert spec is not None
    params = spec_to_params(spec)
    for key in (
        "edge_id",
        "family",
        "readiness",
        "dataset",
        "trigger_column",
        "trigger_op",
        "trigger_threshold",
        "structure",
        "sample_target",
        "universe",
    ):
        assert key in params
    assert params["edge_id"] == spec.edge_id
    assert params["trigger_threshold"] == spec.trigger_threshold
    assert isinstance(params["universe"], list)


def test_spec_to_params_carries_the_grid_and_never_renders_none() -> None:
    # PR-GATE-GRID-045: the prereg document is written from these params
    # verbatim, so a grid spec must carry its pre-registered family and the
    # display trigger must render the grid -- never "> None".
    spec = spec_for("EDGE-13-squeeze-ultra-system")
    assert spec is not None
    assert spec.trigger_threshold_grid is not None
    params = spec_to_params(spec)
    assert params["trigger_threshold"] is None
    assert params["trigger_threshold_grid"] == [50.0, 55.0, 60.0, 65.0, 70.0]
    assert "None" not in str(params["trigger"])
    assert "grid[50.0, 55.0, 60.0, 65.0, 70.0]" in str(params["trigger"])

    # Bare-threshold specs stay byte-identical: no grid key appears.
    bare = spec_for("EDGE-02-ivpctile-extreme-short")
    assert bare is not None
    assert "trigger_threshold_grid" not in spec_to_params(bare)


def test_spec_to_params_carries_a_declared_h_max_and_omits_an_undeclared_one() -> None:
    """D1.3 (STAGED LOCK-027 amendment 001): the HAC bandwidth is prereg DATA.

    The prereg document is written from these params verbatim, so a spec that
    declares a maximum holding horizon must carry it into ``params`` -- that is
    what makes it a PRE-registration rather than a post-hoc bandwidth choice.
    Specs that declare none stay byte-identical (no key appears), and the loop
    renders the gate's own published default in its dedicated prereg block.
    """
    from dataclasses import replace as _replace

    bare = spec_for("EDGE-02-ivpctile-extreme-short")
    assert bare is not None
    assert bare.h_max is None
    assert "h_max" not in spec_to_params(bare)

    declared = _replace(bare, h_max=7)
    assert spec_to_params(declared)["h_max"] == 7


def test_edge_spec_rejects_a_nonsense_h_max() -> None:
    """A declared horizon that is not a positive number of trading days fails
    CLOSED at construction, rather than silently inheriting the gate default."""
    from dataclasses import replace as _replace

    bare = spec_for("EDGE-02-ivpctile-extreme-short")
    assert bare is not None
    for bad in (0, -1):
        with pytest.raises(ValueError, match="h_max must be a positive integer"):
            _replace(bare, h_max=bad)
