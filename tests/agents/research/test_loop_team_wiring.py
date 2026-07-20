"""Hermetic tests for the team-wiring loop extensions (PR-Autonomous-Team-Wiring).

Adds to the LOCK-030 loop tests (test_loop.py): EVERY campaign writes a report;
a blocked-on-data campaign routes to discovery_inbox and is NOT cemeteried; no
report is written when no campaign ran (skip / halt). Re-asserts the binding
safety invariants from the team-wiring seam.
"""

from __future__ import annotations

import functools
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.controls import SafetyControls
from optionsr.agents.research.loop import LoopConfig, run_cycle
from optionsr.agents.research.reports import write_edge_report
from optionsr.agents.research.types import (
    BoardVerdict,
    CampaignCell,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)

_NOW = datetime(2026, 6, 8, 12, 0, tzinfo=UTC)

_ADVANCE = GateOutcome(
    verdict="ADVANCE",
    advanced=True,
    underpowered=False,
    stage_b_verdict="ADVANCE",
    delta1_verdict="SURVIVE",
    metrics={"auc": 0.61, "path_ic": 0.05, "dsr": 0.97, "net_sharpe": 1.4},
)
_FAIL = GateOutcome(
    verdict="FAIL",
    advanced=False,
    underpowered=False,
    stage_b_verdict="FAIL",
    delta1_verdict="FAIL",
    metrics={"auc": 0.4, "dsr": 0.5},
)
_UNDER = GateOutcome(
    verdict="UNDERPOWERED",
    advanced=False,
    underpowered=True,
    stage_b_verdict="UNDERPOWERED",
    delta1_verdict="UNDERPOWERED",
    metrics={},
)


@dataclass
class _StubAgent:
    hypothesis: Hypothesis | None

    def propose(self, *, backlog: Sequence[str], cemetery_signal_ids: Sequence[str]):
        return self.hypothesis


@dataclass
class _StubRunner:
    result: CampaignResult
    ran: list[bool] = field(default_factory=list)

    def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult:
        self.ran.append(True)
        return self.result


@dataclass
class _StubReviewer:
    verdict: str

    def review(self, *, role: str, context: str) -> BoardVerdict:
        return BoardVerdict(role=role, verdict=self.verdict, report_uri=f"stub://{role}")


@dataclass
class _RecordingReport:
    calls: list[dict] = field(default_factory=list)

    def __call__(self, **kwargs: object) -> Path:
        self.calls.append(kwargs)
        return Path("/tmp/report.md")


@dataclass
class _RecordingPromote:
    calls: list[dict] = field(default_factory=list)

    def __call__(self, **kwargs: object) -> None:
        self.calls.append(kwargs)


def _hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id="EDGE-02-ivpctile-extreme-short",
        edge_id="EDGE-02-ivpctile-extreme-short",
        mechanism="short vol at an iv-percentile extreme",
        as_of=_NOW,
    )


def _campaign(status: str = "ok", blocked_reason: str = "") -> CampaignResult:
    return CampaignResult(
        hypothesis_id="H1",
        sleeve_id="EDGE-02-ivpctile-extreme-short",
        correlation_id="CAMP-x",
        artifact_uri="file:///tmp/a.json",
        n_study=1,
        net_pnls=[1.0, -0.5, 2.0],
        edges=[0.6, 0.4, 0.7],
        event_times=[_NOW],
        oos_net_stopfill=[1.0],
        oos_event_times=[_NOW],
        binom_p=0.02,
        cells=[
            CampaignCell(
                cell_id="c1",
                signal_id="EDGE-02-ivpctile-extreme-short",
                sleeve_id="EDGE-02-ivpctile-extreme-short",
                verdict="FAIL",
                p_value=0.4,
            )
        ],
        status=status,
        blocked_reason=blocked_reason,
    )


def _config(
    tmp_path: Path,
    *,
    gate: GateOutcome = _ADVANCE,
    board_verdict: str = "PASS",
    campaign: CampaignResult | None = None,
    hypothesis: Hypothesis | None = None,
    report_fn: object | None = None,
    promote_fn: object | None = None,
    runner: object | None = None,
    prereg_commit_fn: object | None = None,
) -> LoopConfig:
    controls = SafetyControls(
        enabled=True,
        kill_file=tmp_path / "KILL",
        promotion_cap=5,
        cap_state_file=tmp_path / "cap.json",
    )
    return LoopConfig(
        hypothesis_agent=_StubAgent(hypothesis if hypothesis is not None else _hyp()),  # type: ignore[arg-type]
        campaign_runner=runner or _StubRunner(campaign or _campaign()),  # type: ignore[arg-type]
        reviewers={r: _StubReviewer(board_verdict) for r in ("auditor", "tester", "risk")},
        promote_fn=promote_fn or _RecordingPromote(),
        controls=controls,
        backlog=["EDGE-02-ivpctile-extreme-short"],
        prereg_dir=tmp_path / "prereg",
        cemetery_path=tmp_path / "cemetery.parquet",
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        activity_root=tmp_path / "activity",
        report_fn=report_fn,  # type: ignore[arg-type]
        discovery_inbox_path=tmp_path / "discovery_inbox.md",
        prereg_commit_fn=prereg_commit_fn,  # type: ignore[arg-type]
        gate_fn=lambda c: gate,
        cid_factory=lambda: "CAMP-fixed",
        now_fn=lambda: _NOW,
    )


def test_report_written_on_promote_fail_underpowered_and_block(tmp_path: Path) -> None:
    cases = [
        (_ADVANCE, "PASS", "promoted"),
        (_FAIL, "PASS", "gate_fail"),
        (_UNDER, "PASS", "gate_underpowered"),
        (_ADVANCE, "CONCERNS", "board_blocked"),
    ]
    for gate, verdict, expected_outcome in cases:
        report = _RecordingReport()
        cfg = _config(
            tmp_path / expected_outcome, gate=gate, board_verdict=verdict, report_fn=report
        )
        run_cycle(cfg)
        assert len(report.calls) == 1, expected_outcome
        assert report.calls[0]["outcome"] == expected_outcome


def test_blocked_on_data_routes_to_discovery_inbox_no_cemetery(tmp_path: Path) -> None:
    report = _RecordingReport()
    promote = _RecordingPromote()
    cfg = _config(
        tmp_path,
        campaign=_campaign(status="blocked_on_data", blocked_reason="UW GEX history not in store"),
        report_fn=report,
        promote_fn=promote,
    )
    out = run_cycle(cfg)
    assert out.stage == "blocked"
    assert out.promoted is False
    assert promote.calls == []  # never promoted
    assert not (tmp_path / "cemetery.parquet").exists()  # NOT cemeteried
    inbox = tmp_path / "discovery_inbox.md"
    assert inbox.is_file()
    body = inbox.read_text(encoding="utf-8")
    assert "EDGE-02-ivpctile-extreme-short" in body
    assert "UW GEX history not in store" in body
    assert len(report.calls) == 1
    assert report.calls[0]["outcome"] == "blocked"


def test_no_report_when_no_campaign_ran(tmp_path: Path) -> None:
    # skipped_no_mechanism (agent returns None) -> no campaign -> no report.
    report = _RecordingReport()
    cfg = _config(tmp_path, hypothesis=None, report_fn=report)
    # _config uses _hyp() when hypothesis is None; override the agent explicitly:
    cfg.hypothesis_agent = _StubAgent(None)  # type: ignore[assignment]
    out = run_cycle(cfg)
    assert out.stage == "skipped_no_mechanism"
    assert report.calls == []


def test_disabled_loop_writes_no_report(tmp_path: Path) -> None:
    report = _RecordingReport()
    cfg = _config(tmp_path, report_fn=report)
    cfg.controls = SafetyControls(  # type: ignore[misc]
        enabled=False,
        kill_file=tmp_path / "KILL",
        promotion_cap=5,
        cap_state_file=tmp_path / "cap.json",
    )
    out = run_cycle(cfg)
    assert out.stage == "halted"
    assert report.calls == []


def test_real_edge_report_written_for_promoted_cycle(tmp_path: Path) -> None:
    reports_dir = tmp_path / "reports"
    cfg = _config(
        tmp_path,
        gate=_ADVANCE,
        board_verdict="PASS",
        report_fn=functools.partial(write_edge_report, reports_dir),
    )
    out = run_cycle(cfg)
    assert out.stage == "promoted"
    written = list(reports_dir.glob("EDGE-02-*_*.md"))
    assert len(written) == 1
    assert "PROMOTED" in written[0].read_text(encoding="utf-8")


def test_promotion_is_paper_only_via_team_wiring(tmp_path: Path) -> None:
    promote = _RecordingPromote()
    cfg = _config(tmp_path, gate=_ADVANCE, board_verdict="PASS", promote_fn=promote)
    run_cycle(cfg)
    assert len(promote.calls) == 1
    assert promote.calls[0]["slot"] == "current_paper"
    assert promote.calls[0]["initiated_by"] == "research_loop"


def test_kill_file_halts_mid_cycle_after_prereg(tmp_path: Path) -> None:
    # Tester F1: a KILL planted AFTER the prereg (mid-cycle) must halt BEFORE the
    # expensive campaign runs. This pins the mid-cycle kill check, which otherwise
    # passes vacuously (top-of-cycle kill is covered elsewhere).
    runner = _StubRunner(_campaign())
    kill = tmp_path / "KILL"
    cfg = _config(
        tmp_path,
        runner=runner,
        prereg_commit_fn=lambda _p, _m: kill.write_text("halt", encoding="utf-8"),
    )
    out = run_cycle(cfg)
    assert out.stage == "halted"
    assert "mid-cycle" in out.halt_reason
    assert runner.ran == []  # the campaign never ran


def test_blocked_with_no_inbox_path_does_not_crash(tmp_path: Path) -> None:
    # Tester F4: a blocked campaign with discovery_inbox_path unset must not crash;
    # it still writes the edge report and never cemeteries.
    report = _RecordingReport()
    cfg = _config(
        tmp_path,
        campaign=_campaign(status="blocked_on_data", blocked_reason="UW GEX history not in store"),
        report_fn=report,
    )
    cfg.discovery_inbox_path = None  # type: ignore[misc]
    out = run_cycle(cfg)
    assert out.stage == "blocked"
    assert len(report.calls) == 1  # report still written
    assert not (tmp_path / "cemetery.parquet").exists()



def test_build_loop_config_wires_replication_fn(monkeypatch, tmp_path: Path) -> None:
    import importlib.util

    script = Path(__file__).resolve().parents[3] / "scripts" / "research" / "run_loop_cycle.py"
    spec = importlib.util.spec_from_file_location("run_loop_cycle_a2_test", script)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    monkeypatch.setattr(mod, "_loop_windows", lambda: type("W", (), {"discovery": (_NOW.date(), _NOW.date()), "oos": (_NOW.date(), _NOW.date())})())
    monkeypatch.setattr(mod, "_make_generated_family_seams", lambda: (lambda n: n, lambda **kwargs: 1))
    monkeypatch.setattr(mod, "_make_inventory_fn", lambda: None)
    monkeypatch.setattr(mod, "_generative_armed", lambda: False)
    monkeypatch.setattr(mod, "_read_global_trial_count", lambda: 1)
    monkeypatch.setattr(mod, "_llm_monthly_ceiling_usd", lambda: 300.0)
    monkeypatch.setattr(mod, "_make_prereg_commit_fn", lambda: None)
    monkeypatch.setattr(mod, "_make_memo_fn", lambda: None)
    monkeypatch.setattr(mod, "_make_trial_increment_fn", lambda holder: None)
    monkeypatch.setattr(mod, "_make_replication_fn", lambda: (lambda **kwargs: {"verdict": "REPRODUCED"}))

    import optionsr.agents.research.board as board_mod
    import optionsr.agents.research.campaign_runner as runner_mod
    import optionsr.agents.research.edge_backlog as backlog_mod
    import optionsr.agents.research.hypothesis as hypothesis_mod
    import optionsr.agents.research.reports as reports_mod
    import optionsr.sleeves._common.sim_helpers as sim_helpers_mod

    class DummyCostModel:
        @classmethod
        def from_yaml(cls):
            return cls()

    monkeypatch.setattr(board_mod, "ClaudeBoardReviewer", lambda **kwargs: _StubReviewer("PASS"))
    monkeypatch.setattr(runner_mod, "EdgeCampaignRunner", lambda **kwargs: _StubRunner(_campaign()))
    monkeypatch.setattr(hypothesis_mod, "ClaudeHypothesisAgent", lambda **kwargs: _StubAgent(_hyp()))
    monkeypatch.setattr(backlog_mod, "load_edge_ids", lambda path: ["EDGE-02-ivpctile-extreme-short"])
    monkeypatch.setattr(reports_mod, "write_edge_report", lambda *args, **kwargs: tmp_path / "report.md")
    monkeypatch.setattr(sim_helpers_mod, "CostModel", DummyCostModel)

    cfg = mod.build_loop_config(enabled=True)
    assert cfg.replication_fn is not None
    assert cfg.replication_fn(campaign=_campaign(), prereg_path=tmp_path / "p.md", output_dir=tmp_path, repo_root=tmp_path)["verdict"] == "REPRODUCED"


def test_make_replication_fn_reproduces_against_pinned_commit(tmp_path: Path) -> None:
    """A2 regression (2026-07-20): the REAL production seam must return REPRODUCED
    for a legitimate survivor even though the loop's prereg-first commit advances
    HEAD past the pinned "campaign start" commit. Guards the
    provenance-MISMATCH-parks-EVERY-survivor defect that would make GATE 5
    permanently unreachable (the stub-only tests never drove the real seam).
    """
    import hashlib
    import importlib.util
    import json
    import subprocess

    from optionsr.agents.research.campaign_runner import _per_event_sharpe

    def _git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(repo), "-c", "user.email=a2@test", "-c", "user.name=a2", *args],
            check=True,
            capture_output=True,
            text=True,
        )

    # 1. real git repo pinned at campaign-start commit X (carries config/costs.yaml)
    repo = tmp_path / "repo"
    (repo / "config").mkdir(parents=True)
    costs = repo / "config" / "costs.yaml"
    costs.write_text("commission_per_contract: 0.65\n", encoding="utf-8")
    _git("init", "-q")
    _git("add", "-A")
    _git("commit", "-q", "-m", "campaign start")
    x = _git("rev-parse", "HEAD").stdout.strip()
    costs_sha = hashlib.sha256(costs.read_bytes()).hexdigest()

    # 2. a consistent per-trial artifact (passes the per-trial crosscheck)
    net_disc = [0.5, -1.0, 0.5, 0.5, -1.0, 0.5, 0.5, 0.5, -1.0, 0.5, 0.5, 0.5, 0.5]
    net_oos = [0.5, 0.5, -1.0, 0.5, 0.5, 0.5, -1.0, 0.5, 0.5, 0.5]
    artifact = {
        "correlation_id": "CAMP-A2PROV01",
        "edge_id": "EDGE-A2",
        "hypothesis_id": "H-A2",
        "sleeve_id": "SIM-a2",
        "structure": "iron_condor",
        "trigger": "cores.x > 1.0",
        "discovery_window": ["2023-01-01", "2023-06-30"],
        "oos_window": ["2023-07-01", "2023-12-31"],
        "n_events_discovery": len(net_disc),
        "n_events_oos": len(net_oos),
        "per_trial": {
            "discovery": {
                "net_pnls": net_disc,
                "event_times": ["2023-02-01T00:00:00+00:00"] * len(net_disc),
                "exit_times": [None] * len(net_disc),
                "sharpe_per_event": _per_event_sharpe(net_disc),
            },
            "oos": {
                "net_pnls": net_oos,
                "event_times": ["2023-08-01T00:00:00+00:00"] * len(net_oos),
                "exit_times": [None] * len(net_oos),
                "sharpe_per_event": _per_event_sharpe(net_oos),
            },
        },
    }
    artifact_path = tmp_path / "artifact.json"
    artifact_path.write_text(json.dumps(artifact), encoding="utf-8")

    # 3. prereg pinning X, in the loop's real _write_prereg format
    prereg_path = tmp_path / "PREREG-CAMP-A2PROV01.md"
    prereg_path.write_text(
        "# PREREG CAMP-A2PROV01\n\n"
        "**Hypothesis:** H-A2\n**Sleeve:** SIM-a2\n**Edge:** EDGE-A2\n"
        f"**Repo HEAD (campaign start):** {x}\n"
        f"**config/costs.yaml sha256 (LOCK-005):** {costs_sha}\n\n"
        "## Mechanism (required)\ntest mechanism\n\n"
        "## Params\n{}\n",
        encoding="utf-8",
    )

    # 4. advance HEAD past X, exactly as the loop's prereg-first + manifest commits do
    (repo / "optionsr_logs").mkdir(parents=True, exist_ok=True)
    (repo / "optionsr_logs" / "doc.md").write_text("ledger\n", encoding="utf-8")
    _git("add", "-A")
    _git("commit", "-q", "-m", "prereg + manifest (advances HEAD)")
    y = _git("rev-parse", "HEAD").stdout.strip()
    assert x != y  # HEAD genuinely moved -- the exact condition that parked every survivor

    # 5. drive the REAL production seam
    script = Path(__file__).resolve().parents[3] / "scripts" / "research" / "run_loop_cycle.py"
    spec = importlib.util.spec_from_file_location("run_loop_cycle_a2prov_test", script)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fn = mod._make_replication_fn()

    campaign = type(
        "C",
        (),
        {"artifact_uri": f"file://{artifact_path}", "correlation_id": "CAMP-A2PROV01", "sleeve_id": "SIM-a2"},
    )()
    result = fn(campaign=campaign, prereg_path=prereg_path, output_dir=tmp_path / "out", repo_root=repo)

    # 6. a legitimate survivor REPRODUCES despite the advanced HEAD (the fix);
    #    provenance MATCHes because it is evaluated at the pinned commit X.
    assert result["verdict"] == "REPRODUCED", result
    assert result["provenance"]["status"] == "MATCH", result["provenance"]
