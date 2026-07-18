"""R4 pre-2007 mechanism-citation field + validator (hermetic).

Asserts: parse round-trips are byte-identical when mechanism_citation is absent
(optional field, default ""); the validator FLAGS-ONLY (returns None, no
rejection) when require=False regardless of citation; and REJECTS absent /
no-year / post-2007 citations when require=True while a pre-2007 citation passes
in both modes.
"""

from __future__ import annotations

import json

from optionsr.agents.research import generated_hypothesis as gh


def _proposal(**over: object) -> gh.GeneratedEdgeProposal:
    base: dict = {
        "edge_id": "GEN-a-b-c",
        "title": "t",
        "family": "vol_pricing",
        "mechanism": "m" * 130,
        "dataset": "cores",
        "trigger_column": "c",
        "trigger_op": ">",
        "trigger_threshold_grid": [1.0, 2.0],
        "structure": "iron_condor",
        "universe": ["SPY"],
        "sample_target": 25,
        "expected_events_per_year": [1, 2],
    }
    base.update(over)
    return gh.parse_generated_proposal(json.dumps(base))


# --- parse round-trip ---------------------------------------------------------
def test_absent_citation_defaults_empty() -> None:
    p = _proposal()
    assert p.mechanism_citation == ""


def test_present_citation_round_trips() -> None:
    p = _proposal(mechanism_citation="Black & Scholes 1973")
    assert p.mechanism_citation == "Black & Scholes 1973"


def test_absent_citation_asdict_field_present_but_empty() -> None:
    # asdict is used by the rejection audit; the new field must serialize.
    from dataclasses import asdict

    assert asdict(_proposal())["mechanism_citation"] == ""


# --- citation_rejection: flag-only when require=False -------------------------
def test_require_false_never_rejects_absent() -> None:
    assert gh.citation_rejection(_proposal(), require=False) is None


def test_require_false_never_rejects_post2007() -> None:
    assert gh.citation_rejection(_proposal(mechanism_citation="Foo 2019"), require=False) is None


# --- citation_rejection: binding when require=True ----------------------------
def test_require_true_rejects_absent() -> None:
    rej = gh.citation_rejection(_proposal(), require=True)
    assert rej is not None
    assert rej.kind == "substantive"
    assert rej.code == "citation_missing"


def test_require_true_rejects_no_year() -> None:
    rej = gh.citation_rejection(_proposal(mechanism_citation="an untitled note"), require=True)
    assert rej is not None
    assert rej.code == "citation_no_year"


def test_require_true_rejects_post2007() -> None:
    rej = gh.citation_rejection(_proposal(mechanism_citation="Author 2015"), require=True)
    assert rej is not None
    assert rej.code == "citation_not_pre2007"


def test_require_true_rejects_latest_year_when_mixed() -> None:
    # A citation naming both a pre- and a post-2007 year is judged by its latest.
    rej = gh.citation_rejection(
        _proposal(mechanism_citation="orig 1994, reprinted 2020"), require=True
    )
    assert rej is not None
    assert rej.code == "citation_not_pre2007"


def test_pre2007_citation_passes_both_modes() -> None:
    p = _proposal(mechanism_citation="Black, Scholes & Merton (1973)")
    assert gh.citation_rejection(p, require=False) is None
    assert gh.citation_rejection(p, require=True) is None


# --- config plumbing ----------------------------------------------------------
def test_config_default_require_false() -> None:
    assert gh.GeneratedHypothesisConfig().require_pre2007_citation is False
