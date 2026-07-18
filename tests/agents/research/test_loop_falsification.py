"""Loop-integration tests for the R1 falsification-audit seams (report-only).

Proves: (1) the DEFAULT (fn=None) ADVANCE path is byte-identical to today;
(2) a FALSIFIED verdict with binding OFF still reaches the Board and PROMOTES
(report-only), with CycleOutcome.falsification populated and a record + log line
written; (3) the same verdict with binding ON stops at stage 'falsified_blocked'
WITHOUT consulting the Board, writing a NEEDS-REVIEW file and a non-critical
anomaly; (4) an fn that raises is logged and the cycle proceeds unchanged.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.controls import SafetyControls
from optionsr.agents.research.loop import LoopConfig, run_cycle
from optionsr.agents.research.types import (
    BoardVerdict,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)
from optionsr.lib.activity_log import read_activity

_NOW = datetime(2026, 6, 8, 12, 0, tzinfo=UTC)
_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")

ADVANCE = GateOutcome(
    verdict="ADVANCE",
    advanced=True,
    underpowered=False,
    stage_b_verdict="ADVANCE",
    delta1_verdict="SURVIVE",
    metrics={"auc": 0.61, "path_ic": 0.05, "dsr": 0.97, "net_sharpe": 1.4},
)

_FALSIFIED = {
    "falsified": True,
    "offending_environments": ["white_noise", "garch11"],
    "k_family": 5,
    "nominal_alpha": 0.05,
    "alpha_fw": 0.01,
    "n_replications": 40,
    "n_family": 8,
    "seed": 1,
    "elapsed_seconds": 0.4,
    "timed_out": False,
    "environments": [
        {
            "name": "white_noise",
            "clears": 9,
            "n_replications": 40,
            "fpr": 0.225,
            "exceed_p_value": 0.0,
            "falsified": True,
        }
    ],
}


@dataclass
class StubHypothesisAgent:
    hypothesis: Hypothesis | None

    def propose(
        self, *, backlog: Sequence[str], cemetery_signal_ids: Sequence[str]
    ) -> Hypothesis | None:
        return self.hypothesis


@dataclass
class RecordingReviewer:
    verdict: str
    calls: list[str] = field(default_factory=list)

    def review(self, *, role: str, context: str) -> BoardVerdict:
        self.calls.append(role)
        return BoardVerdict(role=role, verdict=self.verdict, report_uri=f"stub://{role}")


@dataclass
class StubCampaignRunner:
    result: CampaignResult

    def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult:
        return self.result


@dataclass
class RecordingPromote:
    calls: list[dict] = field(default_factory=list)

    def __call__(self, **kwargs: object) -> None:
        self.calls.append(kwargs)


def _hypothesis() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id="A",
        edge_id="edge-2",
        mechanism="short vol when ivPctile1y>95; dealers hedge, vol risk premium persists",
        as_of=_NOW,
    )


def _campaign() -> CampaignResult:
    return CampaignResult(
        hypothesis_id="H1",
        sleeve_id="A",
        correlation_id="CAMP-stub",
        artifact_uri="s3://optionsrr/art",
        n_study=1,
        net_pnls=[0.01, -0.005, 0.02],
        edges=[0.6, 0.4, 0.7],
        event_times=[_NOW],
        oos_net_stopfill=[0.01],
        oos_event_times=[_NOW],
        binom_p=0.01,
    )


def _config(
    tmp_path: Path,
    *,
    reviewer: RecordingReviewer,
    promote_fn: RecordingPromote,
    falsification_audit_fn=None,
    falsification_binding: bool = False,
) -> LoopConfig:
    controls = SafetyControls(
        enabled=True,
        kill_file=tmp_path / "KILL",
        promotion_cap=5,
        cap_state_file=tmp_path / "cap.json",
    )
    return LoopConfig(
        hypothesis_agent=StubHypothesisAgent(_hypothesis()),  # type: ignore[arg-type]
        campaign_runner=StubCampaignRunner(_campaign()),
        reviewers={r: reviewer for r in ("auditor", "tester", "risk")},
        promote_fn=promote_fn,
        controls=controls,
        backlog=["edge-2", "edge-1"],
        prereg_dir=tmp_path / "prereg",
        cemetery_path=tmp_path / "cemetery.parquet",
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        activity_root=tmp_path / "activity",
        gate_fn=lambda c: ADVANCE,
        cid_factory=lambda: "CAMP-fixed",
        now_fn=lambda: _NOW,
        falsification_audit_fn=falsification_audit_fn,
        falsification_binding=falsification_binding,
    )


def test_default_none_advance_path_promotes_and_leaves_no_falsification(tmp_path: Path) -> None:
    # fn=None -> byte-identical to today: promotes, no falsification field/record.
    promote = RecordingPromote()
    reviewer = RecordingReviewer("PASS")
    cfg = _config(tmp_path, reviewer=reviewer, promote_fn=promote)
    out = run_cycle(cfg)
    assert out.stage == "promoted"
    assert out.promoted is True
    assert out.falsification is None
    assert len(promote.calls) == 1
    assert reviewer.calls  # board consulted
    assert not (tmp_path / "auto_promo" / "FALSIFICATION-CAMP-fixed.md").exists()


def test_falsified_non_binding_still_promotes_and_records(tmp_path: Path) -> None:
    promote = RecordingPromote()
    reviewer = RecordingReviewer("PASS")
    cfg = _config(
        tmp_path,
        reviewer=reviewer,
        promote_fn=promote,
        falsification_audit_fn=lambda c: dict(_FALSIFIED),
        falsification_binding=False,
    )
    out = run_cycle(cfg)
    assert out.stage == "promoted"  # report-only: falsified does NOT block
    assert out.promoted is True
    assert out.falsification is not None
    assert out.falsification["falsified"] is True
    assert len(promote.calls) == 1
    assert reviewer.calls  # board WAS consulted
    # a hash-logged record was written on the ADVANCE path.
    rec = tmp_path / "auto_promo" / "FALSIFICATION-CAMP-fixed.md"
    assert rec.exists()
    assert (tmp_path / "auto_promo" / "HASHLOG.txt").exists()
    events = {e["event"] for e in read_activity("research", _TODAY, activity_root=tmp_path / "activity")}
    assert "research.falsification_verdict" in events


def test_falsified_binding_blocks_before_board(tmp_path: Path) -> None:
    promote = RecordingPromote()
    reviewer = RecordingReviewer("PASS")
    cfg = _config(
        tmp_path,
        reviewer=reviewer,
        promote_fn=promote,
        falsification_audit_fn=lambda c: dict(_FALSIFIED),
        falsification_binding=True,
    )
    out = run_cycle(cfg)
    assert out.stage == "falsified_blocked"
    assert out.promoted is False
    assert out.falsification is not None
    assert promote.calls == []  # never promoted
    assert reviewer.calls == []  # Board NOT consulted
    assert (tmp_path / "needs_review" / "NEEDS-REVIEW-CAMP-fixed.md").exists()
    # a non-critical anomaly was recorded (does not halt the loop).
    assert cfg.controls.preflight_halt_reason() is None


def test_falsification_fn_that_raises_is_logged_and_cycle_unchanged(tmp_path: Path) -> None:
    promote = RecordingPromote()
    reviewer = RecordingReviewer("PASS")

    def _boom(campaign: CampaignResult) -> dict:
        raise RuntimeError("audit blew up")

    cfg = _config(
        tmp_path,
        reviewer=reviewer,
        promote_fn=promote,
        falsification_audit_fn=_boom,
        falsification_binding=True,  # even binding: a raising fn must not block
    )
    out = run_cycle(cfg)
    assert out.stage == "promoted"  # report-only robustness
    assert out.promoted is True
    assert out.falsification is None
    events = {e["event"] for e in read_activity("research", _TODAY, activity_root=tmp_path / "activity")}
    assert "research.falsification_error" in events
