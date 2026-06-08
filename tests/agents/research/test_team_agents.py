"""Hermetic tests for the team agents' deterministic helpers (no Claude/network).

Covers the Board verdict parser (Task 3) and the Hypothesis agent's candidate
selection + param build (Task 1). The Claude call paths are network-only
(pragma: no cover); these test the logic that decides what gets proposed and how
a free-text verdict maps to PASS/CONCERNS/FAIL.
"""

from __future__ import annotations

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
def test_next_candidate_skips_cemeteried_edges() -> None:
    backlog = ["EDGE-01", "EDGE-02", "EDGE-03"]
    assert next_candidate_edge(backlog, ["EDGE-01"]) == "EDGE-02"
    assert next_candidate_edge(backlog, ["EDGE-01", "EDGE-02"]) == "EDGE-03"


def test_next_candidate_deterministic_order() -> None:
    backlog = ["EDGE-03", "EDGE-01", "EDGE-02"]
    assert next_candidate_edge(backlog, []) == "EDGE-03"  # first non-dead, in order


def test_next_candidate_none_when_all_dead() -> None:
    backlog = ["EDGE-01", "EDGE-02"]
    assert next_candidate_edge(backlog, ["EDGE-01", "EDGE-02"]) is None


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
