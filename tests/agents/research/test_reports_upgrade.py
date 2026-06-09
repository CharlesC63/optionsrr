"""End-to-end memo-path test for write_edge_report (PR-REPORT-UPGRADE-036).

Drives the rich quant-memo branch with all new kwargs set: a stub literature
agent (no network), stub Board reviewers, a tiny cemetery parquet, and a real
chart_dir. Asserts the report file exists, carries all nine H2 sections, and that
the five chart PNGs were written. The legacy thin path stays covered by
test_reports.py (back-compat).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

# The memo path renders charts via matplotlib, which is already a load-time import
# of optionsr.agents (the regime model pulls it transitively), so no guard here.
from optionsr.agents.research.memo.literature import LiteratureNote
from optionsr.agents.research.reports import write_edge_report
from optionsr.agents.research.types import (
    BoardVerdict,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)

_NOW = datetime(2026, 6, 9, 12, 0, tzinfo=UTC)
_CID = "CAMP-upg-0001"
_N = 24

_SECTIONS = (
    "## Executive summary",
    "## 1. Hypothesis & mechanism",
    "## 2. Literature & prior",
    "## 3. Edge spec",
    "## 4. Deterministic gate",
    "## 5. Empirical analysis",
    "## 6. Sharpe bootstrap CI",
    "## 7. Nearest cemetery analog",
    "## 8. Board critique",
    "## 9. Calibration & next step",
)


def _hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-upg",
        sleeve_id="EDGE-01-ivfcst-revert-short",
        edge_id="EDGE-01-ivfcst-revert-short",
        mechanism="Short the variance risk premium via iron condors when implied runs rich.",
        as_of=_NOW,
        params={
            "trigger": "monies_forecast.iv_fcst_ratio > 1.15",
            "structure": "iron_condor",
            "stops": "STOP -200% credit",
            "sample_target": "25",
        },
    )


def _campaign() -> CampaignResult:
    times = [datetime(2025, 1, 1, tzinfo=UTC) + timedelta(days=i) for i in range(_N)]
    return CampaignResult(
        hypothesis_id="H-upg",
        sleeve_id="EDGE-01-ivfcst-revert-short",
        correlation_id=_CID,
        artifact_uri="file:///tmp/upg.json",
        n_study=1,
        net_pnls=[(-1.0) ** i * (i % 6) + 1.0 for i in range(_N)],
        edges=[1.0] * _N,
        event_times=times,
        oos_net_stopfill=[2.0, -1.0, 3.0, 0.5, -0.5, 1.5, 2.0, -1.0],
        oos_event_times=[times[0]] * 8,
        binom_p=0.05,
    )


def _gate() -> GateOutcome:
    return GateOutcome(
        verdict="FAIL",
        advanced=False,
        underpowered=False,
        stage_b_verdict="FAIL",
        delta1_verdict="FAIL",
        metrics={"auc": 0.69, "path_ic": 0.49, "dsr": float("nan"), "net_sharpe": 0.21},
        reason="discovery DSR nan",
    )


class _StubLiterature:
    """Duck-typed LiteratureAgent: returns a fixed note, never touches the network."""

    def __init__(self) -> None:
        self.calls = 0

    def summarize(self, hypothesis: Hypothesis) -> LiteratureNote:
        self.calls += 1
        return LiteratureNote(
            prior_strength="moderate",
            supporting_refs=["Bakshi & Kapadia 2003 — VRP is negative"],
            ex_ante_summary="The variance risk premium is documented.",
        )


class _StubReviewer:
    def review(self, *, role: str, context: str) -> BoardVerdict:
        return BoardVerdict(role=role, verdict="PASS", report_uri=f"mem://{role}", rationale="ok")


def _reviewers() -> dict[str, _StubReviewer]:
    return {r: _StubReviewer() for r in ("auditor", "tester", "risk")}


def _write_cemetery(path: Path) -> None:
    import pandas as pd

    pd.DataFrame(
        [
            {
                "signal_id": "EDGE-01-ivfcst-revert-short",
                "sleeve_id": "EDGE-01-ivfcst-revert-short",
                "retirement_reason": "gate FAIL (research_loop)",
                "final_sharpe_252d": -0.5,
                "moratorium_until_date": "2027-05-27",
            }
        ]
    ).to_parquet(path, index=False)


def test_memo_path_writes_full_memo_with_charts(tmp_path: Path) -> None:
    cemetery = tmp_path / "cemetery.parquet"
    _write_cemetery(cemetery)
    lit = _StubLiterature()

    path = write_edge_report(
        tmp_path,
        hypothesis=_hyp(),
        campaign=_campaign(),
        gate=_gate(),
        board=None,
        outcome="gate_fail",
        correlation_id=_CID,
        now=_NOW,
        cemetery_path=cemetery,
        literature_agent=lit,
        board_reviewers=_reviewers(),
        chart_dir=tmp_path,
        cost_grid=(0.5, 1.0, 1.5, 2.0),
    )

    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    for section in _SECTIONS:
        assert section in text, f"missing section: {section}"

    # the five PNGs were written under <reports_dir>/<cid>/.
    chart_dir = tmp_path / _CID
    for name in (
        "equity_curve",
        "return_histogram",
        "drawdown",
        "per_ticker_bar",
        "cost_sensitivity",
    ):
        png = chart_dir / f"{name}.png"
        assert png.is_file() and png.stat().st_size > 1024, f"{name} missing/small"

    # layers wired through: literature (stub, no network), Board critique, cemetery, minBTL fix.
    assert lit.calls == 1
    assert "moderate" in text  # literature prior
    assert "### 8.1 Auditor — PASS" in text
    assert "EDGE-01-ivfcst-revert-short" in text  # nearest cemetery analog
    assert "N/A (n_study=1)" in text


def test_memo_path_without_charts_still_has_tables(tmp_path: Path) -> None:
    # board_reviewers set but chart_dir None -> memo path, no chart embeds, tables remain.
    path = write_edge_report(
        tmp_path,
        hypothesis=_hyp(),
        campaign=_campaign(),
        gate=_gate(),
        board=None,
        outcome="gate_fail",
        correlation_id=_CID,
        now=_NOW,
        board_reviewers=_reviewers(),
    )
    text = path.read_text(encoding="utf-8")
    assert "## 5. Empirical analysis" in text
    assert "### 5.1 PnL distribution" in text
    assert "![Return histogram]" not in text  # no chart embeds without chart_dir
    assert "Prior: not requested." in text  # no literature agent supplied


# --- loop board_on_every_cycle (report-only; default off = zero change) --------


class _CountingReviewer:
    def __init__(self) -> None:
        self.calls = 0

    def review(self, *, role: str, context: str) -> BoardVerdict:
        self.calls += 1
        return BoardVerdict(role=role, verdict="PASS", report_uri=f"mem://{role}", rationale="ok")


class _StubHyp:
    def propose(self, *, backlog: object, cemetery_signal_ids: object) -> Hypothesis:
        return _hyp()


class _StubRunner:
    def __init__(self, result: CampaignResult) -> None:
        self._result = result

    def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult:
        return self._result


class _RecordingPromote:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def __call__(self, **kwargs: object) -> None:
        self.calls.append(kwargs)


def _loop_config(
    tmp_path: Path,
    *,
    board_on_every_cycle: bool,
    campaign: CampaignResult,
    reviewers: dict[str, _CountingReviewer],
    promote: _RecordingPromote,
    reports: list[dict],
):
    from optionsr.agents.research.controls import SafetyControls
    from optionsr.agents.research.loop import LoopConfig

    def _report_fn(**kwargs: object) -> Path:
        reports.append(kwargs)
        return tmp_path / "report.md"

    return LoopConfig(
        hypothesis_agent=_StubHyp(),
        campaign_runner=_StubRunner(campaign),
        reviewers=reviewers,
        promote_fn=promote,
        controls=SafetyControls(
            enabled=True,
            kill_file=tmp_path / "KILL",
            promotion_cap=5,
            cap_state_file=tmp_path / "cap.json",
        ),
        backlog=["EDGE-01-ivfcst-revert-short"],
        prereg_dir=tmp_path / "prereg",
        cemetery_path=tmp_path / "cemetery.parquet",
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        activity_root=tmp_path / "activity",
        gate_fn=lambda c: _gate(),  # binding FAIL
        report_fn=_report_fn,
        cid_factory=lambda: "CAMP-loop",
        now_fn=lambda: _NOW,
        board_on_every_cycle=board_on_every_cycle,
    )


def test_board_on_every_cycle_default_off_is_zero_change(tmp_path: Path) -> None:
    from optionsr.agents.research.loop import run_cycle

    reviewers = {r: _CountingReviewer() for r in ("auditor", "tester", "risk")}
    promote = _RecordingPromote()
    reports: list[dict] = []
    cfg = _loop_config(
        tmp_path,
        board_on_every_cycle=False,
        campaign=_campaign(),
        reviewers=reviewers,
        promote=promote,
        reports=reports,
    )
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert out.board is None  # Board NOT consulted on a FAIL by default
    assert all(r.calls == 0 for r in reviewers.values())
    assert promote.calls == []


def test_board_on_every_cycle_attaches_report_only_board_on_fail(tmp_path: Path) -> None:
    from optionsr.agents.research.loop import run_cycle

    reviewers = {r: _CountingReviewer() for r in ("auditor", "tester", "risk")}
    promote = _RecordingPromote()
    reports: list[dict] = []
    cfg = _loop_config(
        tmp_path,
        board_on_every_cycle=True,
        campaign=_campaign(),
        reviewers=reviewers,
        promote=promote,
        reports=reports,
    )
    out = run_cycle(cfg)
    # the gate FAIL still disposes: cemeteried stage, NO advancement even though
    # the Board unanimously PASSed (an LLM can never override a deterministic FAIL).
    assert out.stage == "gate_fail"
    assert promote.calls == []
    assert out.board is not None and len(out.board.verdicts) == 3
    assert all(r.calls == 1 for r in reviewers.values())
    # the report writer received the every-cycle Board.
    assert len(reports) == 1 and reports[0]["board"] is out.board


def test_board_on_every_cycle_runs_on_blocked_campaign(tmp_path: Path) -> None:
    from dataclasses import replace

    from optionsr.agents.research.loop import run_cycle

    blocked = replace(
        _campaign(), status="blocked_on_data", blocked_reason="UW GEX history not in store"
    )
    reviewers = {r: _CountingReviewer() for r in ("auditor", "tester", "risk")}
    promote = _RecordingPromote()
    reports: list[dict] = []
    cfg = _loop_config(
        tmp_path,
        board_on_every_cycle=True,
        campaign=blocked,
        reviewers=reviewers,
        promote=promote,
        reports=reports,
    )
    out = run_cycle(cfg)
    assert out.stage == "blocked"
    assert out.board is not None and len(out.board.verdicts) == 3
    assert promote.calls == []
