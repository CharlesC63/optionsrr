"""Hermetic tests for the autonomous research loop (LOCK-030).

No network, no anthropic, no real campaign: deterministic stubs are injected. The
gate outcome is injected to exercise the loop's promotion/halt logic; the real
gate routing is tested separately in test_gate.py.
"""

from __future__ import annotations

import platform
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from optionsr.agents.research.controls import SafetyControls
from optionsr.agents.research.loop import LoopConfig, run_cycle, run_loop
from optionsr.agents.research.types import (
    BoardVerdict,
    CampaignCell,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)
from optionsr.lib.activity_log import read_activity
from optionsr.lib.afml.gates import DEFAULT_H_MAX_TRADING_DAYS

_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")
_NOW = datetime(2026, 6, 8, 12, 0, tzinfo=UTC)

ADVANCE = GateOutcome(
    verdict="ADVANCE",
    advanced=True,
    underpowered=False,
    stage_b_verdict="ADVANCE",
    delta1_verdict="SURVIVE",
    metrics={"auc": 0.61, "path_ic": 0.05, "dsr": 0.97, "net_sharpe": 1.4},
)
FAIL = GateOutcome(
    verdict="FAIL",
    advanced=False,
    underpowered=False,
    stage_b_verdict="FAIL",
    delta1_verdict="FAIL",
    metrics={"auc": 0.47, "dsr": 0.66},
)
UNDERPOWERED = GateOutcome(
    verdict="UNDERPOWERED",
    advanced=False,
    underpowered=True,
    stage_b_verdict="UNDERPOWERED",
    delta1_verdict="UNDERPOWERED",
    metrics={},
)


@dataclass
class StubHypothesisAgent:
    hypothesis: Hypothesis | None

    def propose(
        self, *, backlog: Sequence[str], cemetery_signal_ids: Sequence[str]
    ) -> Hypothesis | None:
        return self.hypothesis


@dataclass
class StubCampaignRunner:
    result: CampaignResult
    order: list[str] = field(default_factory=list)
    seen_regime: list[bool] = field(default_factory=list)
    seen_hypotheses: list[Hypothesis] = field(default_factory=list)

    def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult:
        self.order.append("campaign")
        self.seen_regime.append(regime_conditioning)
        self.seen_hypotheses.append(hypothesis)
        return self.result


@dataclass
class StubReviewer:
    verdict: str

    def review(self, *, role: str, context: str) -> BoardVerdict:
        return BoardVerdict(role=role, verdict=self.verdict, report_uri=f"stub://{role}")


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
        cells=[
            CampaignCell(
                cell_id="c1", signal_id="edge-2", sleeve_id="A", verdict="FAIL", p_value=0.4
            ),
        ],
    )


_DEFAULT_HYP = object()


def _config(
    tmp_path: Path,
    *,
    hypothesis: object = _DEFAULT_HYP,
    gate: GateOutcome = ADVANCE,
    board_verdict: str = "PASS",
    controls: SafetyControls | None = None,
    promote_fn: RecordingPromote | None = None,
    regime: str = "AMBER",
    campaign: StubCampaignRunner | None = None,
    prereg_commit_fn: Callable[[Path, str], None] | None = None,
) -> LoopConfig:
    if controls is None:
        controls = SafetyControls(
            enabled=True,
            kill_file=tmp_path / "KILL",
            promotion_cap=5,
            cap_state_file=tmp_path / "cap.json",
        )
    hyp = _hypothesis() if hypothesis is _DEFAULT_HYP else hypothesis
    return LoopConfig(
        hypothesis_agent=StubHypothesisAgent(hyp),  # type: ignore[arg-type]
        campaign_runner=campaign or StubCampaignRunner(_campaign()),
        reviewers={r: StubReviewer(board_verdict) for r in ("auditor", "tester", "risk")},
        promote_fn=promote_fn or RecordingPromote(),
        controls=controls,
        backlog=["edge-2", "edge-1"],
        prereg_dir=tmp_path / "prereg",
        cemetery_path=tmp_path / "cemetery.parquet",
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        activity_root=tmp_path / "activity",
        regime_verdict=regime,
        gate_fn=lambda c: gate,
        cid_factory=lambda: "CAMP-fixed",
        now_fn=lambda: _NOW,
        prereg_commit_fn=prereg_commit_fn,
    )


# --- the binding-safety tests ---------------------------------------------


def test_promotes_to_paper_on_passing_gate_and_unanimous_board(tmp_path: Path) -> None:
    promote = RecordingPromote()
    cfg = _config(tmp_path, gate=ADVANCE, board_verdict="PASS", promote_fn=promote)
    out = run_cycle(cfg)
    assert out.stage == "promoted"
    assert out.promoted is True
    assert len(promote.calls) == 1
    call = promote.calls[0]
    assert call["slot"] == "current_paper"  # paper ONLY
    assert call["initiated_by"] == "research_loop"
    assert call["promoted_by"].startswith("AUTO-PROMO-")
    # auto-promotion record written with all three signatures
    assert out.auto_promotion_record is not None
    assert Path(out.auto_promotion_record).is_file()
    assert out.campaign is not None
    assert out.campaign.artifact_uri == "s3://optionsrr/art"
    assert out.prereg_path is not None
    assert Path(out.prereg_path).is_file()


def test_loop_cid_reaches_the_campaign_runner(tmp_path: Path) -> None:
    """B3 (scope-agent finding, verified): the loop minted its cycle cid for
    the prereg/memo/charts but never handed it to the runner, which minted a
    SECOND uuid to name the artifact file — memo CAMP-x and artifact
    CAMPAIGN-CAMP-y were linked only by hypothesis_id (true of both live
    EDGE-13/15 records). The loop must write its cid into
    ``hypothesis.params["correlation_id"]`` (the seam the runner already
    honors) so one cycle carries ONE id end-to-end."""
    runner = StubCampaignRunner(_campaign())
    cfg = _config(tmp_path, gate=FAIL, campaign=runner)
    run_cycle(cfg)
    assert len(runner.seen_hypotheses) == 1
    assert runner.seen_hypotheses[0].params.get("correlation_id") == "CAMP-fixed"


def test_cycle_outcome_carries_campaign_and_prereg_for_terminal_reports(tmp_path: Path) -> None:
    for gate, expected_stage in ((FAIL, "gate_fail"), (UNDERPOWERED, "gate_underpowered")):
        out = run_cycle(_config(tmp_path / expected_stage, gate=gate))
        assert out.stage == expected_stage
        assert out.campaign is not None
        assert out.prereg_path is not None
        assert Path(out.prereg_path).is_file()


def test_no_promotion_when_any_board_member_blocks(tmp_path: Path) -> None:
    for blocking in ("CONCERNS", "FAIL"):
        promote = RecordingPromote()
        reviewers = {
            "auditor": StubReviewer("PASS"),
            "tester": StubReviewer(blocking),
            "risk": StubReviewer("PASS"),
        }
        cfg = _config(tmp_path, gate=ADVANCE, promote_fn=promote)
        cfg.reviewers = reviewers  # type: ignore[misc]
        out = run_cycle(cfg)
        assert out.stage == "board_blocked"
        assert out.promoted is False
        assert promote.calls == []  # never promoted


def test_llm_verdict_can_never_override_deterministic_fail(tmp_path: Path) -> None:
    # Even with all-PASS reviewers, a deterministic FAIL never promotes and the
    # Board is never consulted.
    promote = RecordingPromote()
    cfg = _config(tmp_path, gate=FAIL, board_verdict="PASS", promote_fn=promote)
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert out.promoted is False
    assert promote.calls == []
    assert out.board is None  # Board never even ran on a FAIL


def test_underpowered_does_not_promote_and_does_not_cemetery(tmp_path: Path) -> None:
    promote = RecordingPromote()
    cfg = _config(tmp_path, gate=UNDERPOWERED, promote_fn=promote)
    out = run_cycle(cfg)
    assert out.stage == "gate_underpowered"
    assert promote.calls == []
    assert not (tmp_path / "cemetery.parquet").exists()  # no cemetery row (LOCK-027)


def test_gate_fail_writes_cemetery(tmp_path: Path) -> None:
    cfg = _config(tmp_path, gate=FAIL)
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert (tmp_path / "cemetery.parquet").is_file()  # FAIL cell buried


def test_prereg_committed_before_campaign_runs(tmp_path: Path) -> None:
    order: list[str] = []
    campaign = StubCampaignRunner(_campaign(), order=order)

    def _commit(_p: Path, _m: str) -> bool:
        order.append("prereg")
        return True

    cfg = _config(tmp_path, campaign=campaign, prereg_commit_fn=_commit)
    run_cycle(cfg)
    assert order[0] == "prereg"  # prereg committed FIRST, before the campaign
    assert "campaign" in order
    assert order.index("prereg") < order.index("campaign")


def test_prereg_attestation_requires_a_real_commit(tmp_path: Path) -> None:
    """``research.prereg_committed`` may be emitted ONLY when a commit landed.

    Regression: the loop emitted it unconditionally — even when
    ``prereg_commit_fn`` was None, and even when the fn swallowed a failed
    ``git add`` (``optionsr_logs/research/`` is excluded via .git/info/exclude,
    so every prereg commit failed). 13 preregs are unreachable from any ref while
    the ledger attests each was committed, including one behind a moratorium
    binding research until 2027-07-06. scripts/verify_evidence_chain.py resolves
    this event to a reachable commit, so a false attestation is an unfalsifiable
    audit trail — exactly what the anti-HARKing rail exists to prevent.
    """
    # (a) no commit fn configured -> must NOT attest
    run_cycle(_config(tmp_path / "a", gate=ADVANCE, prereg_commit_fn=None))
    events_a = {
        r["event"]
        for r in read_activity("research", _TODAY, activity_root=tmp_path / "a" / "activity")
    }
    assert "research.prereg_committed" not in events_a
    assert "research.prereg_commit_failed" in events_a

    # (b) commit fn reports FAILURE (the live .git/info/exclude case) -> must NOT attest
    run_cycle(_config(tmp_path / "b", gate=ADVANCE, prereg_commit_fn=lambda _p, _m: False))
    events_b = {
        r["event"]
        for r in read_activity("research", _TODAY, activity_root=tmp_path / "b" / "activity")
    }
    assert "research.prereg_committed" not in events_b
    assert "research.prereg_commit_failed" in events_b

    # (c) commit fn reports a landed commit -> attests
    run_cycle(_config(tmp_path / "c", gate=ADVANCE, prereg_commit_fn=lambda _p, _m: True))
    events_c = {
        r["event"]
        for r in read_activity("research", _TODAY, activity_root=tmp_path / "c" / "activity")
    }
    assert "research.prereg_committed" in events_c
    assert "research.prereg_commit_failed" not in events_c


def test_prereg_pins_repo_head_and_costs_sha(tmp_path: Path) -> None:
    # P-3 pin completion: the prereg committed FIRST (at campaign start) pins the
    # repo HEAD and the config/costs.yaml digest, so a reader can reconstruct the
    # exact code + cost model the campaign priced against.
    run_cycle(_config(tmp_path))
    preregs = sorted((tmp_path / "prereg").glob("PREREG-*.md"))
    assert preregs, "a prereg record must have been written"
    body = preregs[0].read_text(encoding="utf-8")
    assert "**Repo HEAD (campaign start):**" in body
    assert "**config/costs.yaml sha256 (LOCK-005):**" in body


def _prereg_field(body: str, label: str) -> str:
    """The value on the ``**<label>:** <value>`` prereg line (raises if absent)."""
    match = re.search(rf"^\*\*{re.escape(label)}:\*\*\s*(.+)$", body, flags=re.MULTILINE)
    assert match is not None, f"prereg missing field {label!r}"
    return match.group(1).strip()


def test_prereg_declares_h_max_before_the_campaign_runs(tmp_path: Path) -> None:
    """D1.3 (STAGED LOCK-027 amendment 001): the HAC bandwidth is PRE-registered.

    ``H_max`` sets ``L = 2 * H_max``, the Newey-West bandwidth both gate legs use
    to annualize the calendar-day-aggregated P&L. A bandwidth chosen after seeing
    the returns is a fitted parameter; this block is what makes it a declaration.
    The prereg is written and committed BEFORE the campaign runs
    (``test_prereg_committed_before_campaign_runs``), so the block inherits that
    ordering.

    A hypothesis that declares nothing must still SAY so and must name the value
    the gate will actually use -- silence is not an acceptable record.
    """
    run_cycle(_config(tmp_path))
    preregs = sorted((tmp_path / "prereg").glob("PREREG-*.md"))
    assert preregs, "a prereg record must have been written"
    body = preregs[0].read_text(encoding="utf-8")

    assert "## Pre-registered gate parameters (D1.3 — STAGED LOCK-027 amendment 001)" in body
    declared = _prereg_field(body, "H_max (max holding horizon, TRADING DAYS)")
    assert declared.startswith(str(DEFAULT_H_MAX_TRADING_DAYS))
    assert "DEFAULT" in declared  # the fixture hypothesis declares none
    assert _prereg_field(body, "Newey-West bandwidth L = 2 * H_max") == str(
        2 * DEFAULT_H_MAX_TRADING_DAYS
    )


def test_prereg_records_a_declared_h_max_as_declared(tmp_path: Path) -> None:
    """And when the hypothesis DOES declare one, the prereg says so and uses it."""
    hypothesis = replace(_hypothesis(), params={"h_max": 7})
    run_cycle(_config(tmp_path, hypothesis=hypothesis))
    body = sorted((tmp_path / "prereg").glob("PREREG-*.md"))[0].read_text(encoding="utf-8")
    declared = _prereg_field(body, "H_max (max holding horizon, TRADING DAYS)")
    assert declared.startswith("7")
    assert "DECLARED" in declared
    assert _prereg_field(body, "Newey-West bandwidth L = 2 * H_max") == "14"


def test_prereg_pins_reproducibility_manifest(tmp_path: Path) -> None:
    # institutional #34/#71: the prereg (committed FIRST, at campaign start) pins a
    # reproducibility manifest — seed policy, environment library versions, and the
    # data-coverage snapshot — so the campaign record meets a third-party-recreation
    # standard. Additive + report-only: no field enters the deterministic gate.
    run_cycle(_config(tmp_path))
    preregs = sorted((tmp_path / "prereg").glob("PREREG-*.md"))
    assert preregs, "a prereg record must have been written"
    body = preregs[0].read_text(encoding="utf-8")

    assert "## Reproducibility manifest (institutional #34/#71 — additive, report-only)" in body
    # seed policy: PYTHONHASHSEED value present + non-empty; global-seed note documented.
    assert _prereg_field(body, "PYTHONHASHSEED")
    seed_note = _prereg_field(body, "Process-global RNG seeding")
    assert "no process-global numpy/random seed" in seed_note
    assert "default_rng" in seed_note
    # environment: python matches this interpreter; numpy/pandas/scipy are well-formed
    # (dotted version or an honest unavailable note), never the bare label.
    assert _prereg_field(body, "Python") == platform.python_version()
    for dist in ("numpy", "pandas", "scipy"):
        value = _prereg_field(body, dist)
        assert re.fullmatch(r"\d+\.\d+.*|unavailable \(.*\)", value), f"{dist}={value!r}"
    # data snapshot field present; absent a wired registry it is an honest note.
    coverage = _prereg_field(body, "Coverage snapshot (registry as-of token)")
    assert coverage == "unavailable (coverage_registry_path not configured)"
    # report-only scope stated (BINDING RAIL: changes no gate verdict).
    assert "does NOT enter the deterministic four-metric gate and changes no verdict" in body


def test_prereg_manifest_pins_coverage_snapshot_token(tmp_path: Path) -> None:
    # With a coverage registry wired (as production does), the manifest pins the
    # SAME as-of fingerprint token the dry-guard reasons about — a well-formed
    # data-snapshot identifier the reader can reconcile the campaign against.
    registry = tmp_path / "data_coverage.yaml"
    registry.write_text(
        "datasets:\n"
        '  iv_surface:\n    coverage_start: "2007-01-03"\n    coverage_end: "2026-06-24"\n'
        '  strikes:\n    coverage_start: "2007-01-03"\n    coverage_end: "2026-06-24"\n'
        '  bars:\n    coverage_start: "2004-01-02"\n    coverage_end: "2026-07-10"\n',
        encoding="utf-8",
    )
    cfg = _config(tmp_path)
    cfg.coverage_registry_path = registry  # type: ignore[misc]
    run_cycle(cfg)
    preregs = sorted((tmp_path / "prereg").glob("PREREG-*.md"))
    assert preregs, "a prereg record must have been written"
    body = preregs[0].read_text(encoding="utf-8")

    token = _prereg_field(body, "Coverage snapshot (registry as-of token)")
    assert not token.startswith("unavailable"), token
    parts = token.split(",")
    assert {p.split(":", 1)[0] for p in parts} == {"iv_surface", "strikes", "bars"}
    for part in parts:
        assert re.fullmatch(r"[a-z_]+:\d{4}-\d{2}-\d{2}\.\.\d{4}-\d{2}-\d{2}", part), part


def test_regime_agnostic_until_green(tmp_path: Path) -> None:
    amber = StubCampaignRunner(_campaign())
    run_cycle(_config(tmp_path, campaign=amber, regime="AMBER"))
    assert amber.seen_regime == [False]  # regime conditioning OFF
    green = StubCampaignRunner(_campaign())
    run_cycle(_config(tmp_path, campaign=green, regime="GREEN"))
    assert green.seen_regime == [True]


def test_skips_when_no_mechanism_hypothesis(tmp_path: Path) -> None:
    promote = RecordingPromote()
    cfg = _config(tmp_path, hypothesis=None, promote_fn=promote)  # agent returns None
    out = run_cycle(cfg)
    assert out.stage == "skipped_no_mechanism"
    assert promote.calls == []


def test_kill_file_halts_before_cycle(tmp_path: Path) -> None:
    kill = tmp_path / "KILL"
    kill.write_text("halt", encoding="utf-8")
    controls = SafetyControls(
        enabled=True, kill_file=kill, promotion_cap=5, cap_state_file=tmp_path / "cap.json"
    )
    out = run_cycle(_config(tmp_path, controls=controls))
    assert out.stage == "halted"
    assert "kill file" in out.halt_reason


def test_disabled_loop_halts(tmp_path: Path) -> None:
    controls = SafetyControls(
        enabled=False,
        kill_file=tmp_path / "KILL",
        promotion_cap=5,
        cap_state_file=tmp_path / "cap.json",
    )
    out = run_cycle(_config(tmp_path, controls=controls))
    assert out.stage == "halted"
    assert "disabled" in out.halt_reason


def test_promotion_cap_halts_loop(tmp_path: Path) -> None:
    controls = SafetyControls(
        enabled=True,
        kill_file=tmp_path / "KILL",
        promotion_cap=1,
        cap_state_file=tmp_path / "cap.json",
    )
    cfg = _config(tmp_path, gate=ADVANCE, controls=controls)
    # First cycle promotes (cap=1), second must halt on the cap.
    outs = run_loop(cfg, max_cycles=5)
    promoted = [o for o in outs if o.stage == "promoted"]
    halted = [o for o in outs if o.stage == "halted"]
    assert len(promoted) == 1
    assert halted and "cap" in halted[-1].halt_reason


def test_repeated_board_dissent_triggers_halt_on_anomaly(tmp_path: Path) -> None:
    controls = SafetyControls(
        enabled=True,
        kill_file=tmp_path / "KILL",
        promotion_cap=5,
        cap_state_file=tmp_path / "cap.json",
    )
    cfg = _config(tmp_path, gate=ADVANCE, board_verdict="CONCERNS", controls=controls)
    outs = run_loop(cfg, max_cycles=5)
    # 2 consecutive dissents -> halt-on-anomaly (default threshold 2)
    assert any(o.stage == "halted" and "dissent" in o.halt_reason for o in outs)


class _RaisingReviewer:
    def review(self, *, role: str, context: str) -> BoardVerdict:
        raise RuntimeError("reviewer crashed")


class _RaisingPromote:
    def __call__(self, **kwargs: object) -> None:
        raise RuntimeError("registry write failed")


def test_board_agent_error_triggers_critical_halt(tmp_path: Path) -> None:
    controls = SafetyControls(
        enabled=True,
        kill_file=tmp_path / "KILL",
        promotion_cap=5,
        cap_state_file=tmp_path / "cap.json",
    )
    cfg = _config(tmp_path, gate=ADVANCE, controls=controls)
    cfg.reviewers = {  # type: ignore[misc]
        "auditor": StubReviewer("PASS"),
        "tester": _RaisingReviewer(),
        "risk": StubReviewer("PASS"),
    }
    outs = run_loop(cfg, max_cycles=5)
    # a Board-agent error is a CRITICAL anomaly -> immediate halt, never promotes
    assert any(o.stage == "halted" and "critical" in o.halt_reason for o in outs)
    assert not any(o.stage == "promoted" for o in outs)


def test_cap_slot_consumed_before_promote_write(tmp_path: Path) -> None:
    controls = SafetyControls(
        enabled=True,
        kill_file=tmp_path / "KILL",
        promotion_cap=5,
        cap_state_file=tmp_path / "cap.json",
    )
    cfg = _config(tmp_path, gate=ADVANCE, controls=controls, promote_fn=_RaisingPromote())  # type: ignore[arg-type]
    with pytest.raises(RuntimeError):
        run_cycle(cfg)
    # the cap slot was consumed BEFORE the failing registry write (fail-safe)
    assert controls.promotions_this_period() == 1


def test_activity_log_threads_correlation_id(tmp_path: Path) -> None:
    # A commit fn that reports a LANDED commit — research.prereg_committed is
    # emitted on that signal alone (see test_prereg_attestation_requires_a_real_commit).
    run_cycle(_config(tmp_path, gate=ADVANCE, prereg_commit_fn=lambda _p, _m: True))
    records = read_activity("research", _TODAY, activity_root=tmp_path / "activity")
    events = {r["event"] for r in records}
    assert "research.prereg_committed" in events
    assert "research.gate_result" in events
    assert "research.promotion" in events
    assert all(r["correlation_id"] == "CAMP-fixed" for r in records)


def test_replication_runs_before_board_and_promote(tmp_path: Path) -> None:
    order: list[str] = []

    class OrderedReviewer:
        def review(self, *, role: str, context: str) -> BoardVerdict:
            order.append(f"board:{role}")
            return BoardVerdict(role=role, verdict="PASS", report_uri=f"stub://{role}")

    class OrderedPromote(RecordingPromote):
        def __call__(self, **kwargs: object) -> None:
            order.append("promote")
            super().__call__(**kwargs)

    def replication_fn(**kwargs: object) -> dict[str, object]:
        order.append("replication")
        assert Path(kwargs["prereg_path"]).is_file()
        return {"verdict": "REPRODUCED", "correlation_id": "CAMP-fixed"}

    promote = OrderedPromote()
    cfg = _config(tmp_path, gate=ADVANCE, board_verdict="PASS", promote_fn=promote)
    cfg.reviewers = {r: OrderedReviewer() for r in ("auditor", "tester", "risk")}  # type: ignore[misc]
    cfg.replication_fn = replication_fn  # type: ignore[assignment]

    out = run_cycle(cfg)

    assert out.stage == "promoted"
    assert out.replication is not None
    assert out.replication["verdict"] == "REPRODUCED"
    assert order[0] == "replication"
    assert any(x.startswith("board:") for x in order[1:])
    assert order[-1] == "promote"


def test_replication_failure_blocks_before_board_and_promotion(tmp_path: Path) -> None:
    promote = RecordingPromote()

    class RecordingReviewer(StubReviewer):
        def __init__(self, verdict: str) -> None:
            self.verdict = verdict
            self.calls: list[str] = []

        def review(self, *, role: str, context: str) -> BoardVerdict:
            self.calls.append(role)
            return BoardVerdict(role=role, verdict=self.verdict, report_uri=f"stub://{role}")

    reviewer = RecordingReviewer("PASS")
    cfg = _config(tmp_path, gate=ADVANCE, board_verdict="PASS", promote_fn=promote)
    cfg.reviewers = {r: reviewer for r in ("auditor", "tester", "risk")}  # type: ignore[misc]
    cfg.replication_fn = lambda **kwargs: {  # type: ignore[assignment]
        "verdict": "NOT_REPRODUCED",
        "correlation_id": "CAMP-fixed",
        "detail": "planted mismatch",
    }

    out = run_cycle(cfg)

    assert out.stage == "replication_blocked"
    assert out.promoted is False
    assert promote.calls == []
    assert reviewer.calls == []
    assert out.board is None
    assert out.replication is not None
    assert out.replication["verdict"] == "NOT_REPRODUCED"
    review = tmp_path / "needs_review" / "NEEDS-REVIEW-CAMP-fixed.md"
    assert review.exists()
    assert "NOT_REPRODUCED" in review.read_text(encoding="utf-8")
