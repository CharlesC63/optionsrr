"""Hermetic tests for the Board-critique wrapper (PR-REPORT-UPGRADE-036).

Stub reviewers record the context they receive so we can assert run_critique
frames each outcome bucket correctly and reuses board.run_board verbatim.
"""

from __future__ import annotations

from datetime import UTC, datetime

from optionsr.agents.research.memo.critique import CritiqueBundle, framing_for, run_critique
from optionsr.agents.research.types import BoardVerdict, CampaignResult, GateOutcome, Hypothesis

_NOW = datetime(2026, 6, 9, tzinfo=UTC)


def _hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-crit",
        sleeve_id="EDGE-01",
        edge_id="EDGE-01",
        mechanism="short vol VRP harvest",
        as_of=_NOW,
    )


def _campaign(status: str = "ok") -> CampaignResult:
    return CampaignResult(
        hypothesis_id="H-crit",
        sleeve_id="EDGE-01",
        correlation_id="CAMP-crit",
        artifact_uri="x",
        n_study=1,
        net_pnls=[1.0, -1.0, 2.0],
        edges=[1.0, 1.0, 1.0],
        event_times=[_NOW, _NOW, _NOW],
        oos_net_stopfill=[1.0],
        oos_event_times=[_NOW],
        binom_p=0.1,
        status=status,
        blocked_reason="UW GEX history not in store" if status != "ok" else "",
    )


def _gate(verdict: str) -> GateOutcome:
    return GateOutcome(
        verdict=verdict,
        advanced=(verdict == "ADVANCE"),
        underpowered=(verdict == "UNDERPOWERED"),
        stage_b_verdict=verdict,
        delta1_verdict="SURVIVE" if verdict == "ADVANCE" else "FAIL",
        metrics={"auc": 0.6, "dsr": 0.9},
    )


class _RecordingReviewer:
    def __init__(self, role: str, sink: dict[str, str]) -> None:
        self._role = role
        self._sink = sink

    def review(self, *, role: str, context: str) -> BoardVerdict:
        self._sink[role] = context
        return BoardVerdict(role=role, verdict="PASS", report_uri=f"mem://{role}")


def _reviewers(sink: dict[str, str]) -> dict[str, _RecordingReviewer]:
    return {r: _RecordingReviewer(r, sink) for r in ("auditor", "tester", "risk")}


def test_framing_for_each_bucket() -> None:
    assert framing_for(_campaign(), _gate("ADVANCE")) == "gate-advance"
    assert framing_for(_campaign(), _gate("FAIL")) == "gate-fail"
    assert framing_for(_campaign(), _gate("UNDERPOWERED")) == "underpowered"
    assert framing_for(_campaign(status="blocked_on_data"), None) == "blocked"
    assert framing_for(None, None) == "blocked"


def test_run_critique_passes_framing_into_context() -> None:
    for verdict, expected in (
        ("ADVANCE", "gate-advance"),
        ("FAIL", "gate-fail"),
        ("UNDERPOWERED", "underpowered"),
    ):
        sink: dict[str, str] = {}
        bundle = run_critique(
            hypothesis=_hyp(),
            campaign=_campaign(),
            gate=_gate(verdict),
            empirics=None,
            reviewers=_reviewers(sink),
        )
        assert isinstance(bundle, CritiqueBundle)
        assert bundle.framing == expected
        assert bundle.board is not None and bundle.board.unanimous_pass
        # every reviewer saw the framing token in its context (run_board was reused).
        for role in ("auditor", "tester", "risk"):
            assert f"Framing: {expected}" in sink[role]


def test_run_critique_blocked_bucket() -> None:
    sink: dict[str, str] = {}
    bundle = run_critique(
        hypothesis=_hyp(),
        campaign=_campaign(status="blocked_on_data"),
        gate=None,
        empirics=None,
        reviewers=_reviewers(sink),
    )
    assert bundle.framing == "blocked"
    assert "Framing: blocked" in sink["auditor"]
    assert "UW GEX history not in store" in sink["auditor"]


def test_run_critique_no_reviewers_returns_board_none() -> None:
    bundle = run_critique(
        hypothesis=_hyp(),
        campaign=_campaign(),
        gate=_gate("FAIL"),
        empirics=None,
        reviewers={},
    )
    assert bundle.board is None
    assert bundle.framing == "gate-fail"
