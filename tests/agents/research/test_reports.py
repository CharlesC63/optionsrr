"""Hermetic tests for the edge calibration report writer (Task 4)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.reports import edge_report_path, write_edge_report
from optionsr.agents.research.types import (
    BoardOutcome,
    BoardVerdict,
    CampaignCell,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)

_NOW = datetime(2026, 6, 8, 12, 0, tzinfo=UTC)


def _hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id="EDGE-02-ivpctile-extreme-short",
        edge_id="EDGE-02-ivpctile-extreme-short",
        mechanism="short vol at a 1y IV-percentile extreme; crash-hedge demand overprices options",
        as_of=_NOW,
        params={"trigger": "cores.iv_pctile_1y > 95", "structure": "iron_condor"},
    )


def _campaign(status: str = "ok", blocked_reason: str = "") -> CampaignResult:
    return CampaignResult(
        hypothesis_id="H1",
        sleeve_id="EDGE-02-ivpctile-extreme-short",
        correlation_id="CAMP-x",
        artifact_uri="file:///tmp/art.json",
        n_study=1,
        net_pnls=[10.0, -5.0, 20.0, 3.0],
        edges=[1.0, 2.0, 3.0, 0.5],
        event_times=[_NOW],
        oos_net_stopfill=[8.0, -2.0],
        oos_event_times=[_NOW],
        binom_p=0.03,
        cells=[
            CampaignCell(
                cell_id="c",
                signal_id="EDGE-02-ivpctile-extreme-short",
                sleeve_id="EDGE-02",
                verdict="FAIL",
                p_value=0.03,
            )
        ],
        status=status,
        blocked_reason=blocked_reason,
    )


_ADVANCE = GateOutcome(
    verdict="ADVANCE",
    advanced=True,
    underpowered=False,
    stage_b_verdict="ADVANCE",
    delta1_verdict="SURVIVE",
    metrics={"auc": 0.61, "path_ic": 0.05, "dsr": 0.97, "net_sharpe": 1.4, "oos_dsr": 0.96},
)
_FAIL = GateOutcome(
    verdict="FAIL",
    advanced=False,
    underpowered=False,
    stage_b_verdict="FAIL",
    delta1_verdict="FAIL",
    metrics={"auc": 0.47, "dsr": 0.5},
)


def test_report_path_no_double_edge_prefix() -> None:
    p = edge_report_path(Path("/r"), "EDGE-02-ivpctile-extreme-short", now=_NOW)
    assert p.name == "EDGE-02-ivpctile-extreme-short_2026-06-08.md"


def test_promoted_report_has_spec_metrics_and_calibration_note(tmp_path: Path) -> None:
    board = BoardOutcome(
        verdicts=tuple(
            BoardVerdict(role=r, verdict="PASS", report_uri=f"file://{r}")
            for r in ("auditor", "tester", "risk")
        )
    )
    path = write_edge_report(
        tmp_path,
        hypothesis=_hyp(),
        campaign=_campaign(),
        gate=_ADVANCE,
        board=board,
        outcome="promoted",
        correlation_id="CAMP-x",
        now=_NOW,
    )
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "## Edge spec" in text
    assert "mechanism" in text
    assert "AUC" in text and "DSR" in text
    # R9(a) / LOCK-035 amendment 002 D2: every published DSR carries the
    # sigma_SR basis disclosure.
    assert "estimation-noise sigma_SR (lower-bound hurdle)" in text
    assert "disjoint OOS" in text.lower() or "OOS" in text
    assert "paper-trading phase" in text  # calibration note
    assert "PROMOTED" in text
    assert "auditor" in text  # board verdicts included


def test_fail_report_is_first_class(tmp_path: Path) -> None:
    path = write_edge_report(
        tmp_path,
        hypothesis=_hyp(),
        campaign=_campaign(),
        gate=_FAIL,
        board=None,
        outcome="gate_fail",
        correlation_id="CAMP-x",
        now=_NOW,
    )
    text = path.read_text(encoding="utf-8")
    assert "CEMETERIED" in text
    assert "FAIL" in text


def test_blocked_report_states_not_tested(tmp_path: Path) -> None:
    path = write_edge_report(
        tmp_path,
        hypothesis=_hyp(),
        campaign=_campaign(status="blocked_on_data", blocked_reason="UW GEX history not in store"),
        gate=None,
        board=None,
        outcome="blocked",
        correlation_id="CAMP-x",
        now=_NOW,
    )
    text = path.read_text(encoding="utf-8")
    assert "BLOCKED" in text
    assert "not** tested" in text or "not tested" in text
    assert "UW GEX history not in store" in text


def test_minbtl_renders_na_when_single_study(tmp_path: Path) -> None:
    # n_study=1 -> false_strategy_min_backtest_length returns 0 (no penalty); the
    # report must render N/A, never a bare 0.0 that reads as a real threshold.
    gate = GateOutcome(
        verdict="FAIL",
        advanced=False,
        underpowered=False,
        stage_b_verdict="FAIL",
        delta1_verdict="FAIL",
        metrics={"auc": 0.5, "min_btl_events": 0.0},
    )
    path = write_edge_report(
        tmp_path,
        hypothesis=_hyp(),
        campaign=_campaign(),  # n_study=1
        gate=gate,
        board=None,
        outcome="gate_fail",
        correlation_id="CAMP-x",
        now=_NOW,
    )
    text = path.read_text(encoding="utf-8")
    assert "minBTL events:** N/A (n_study=1)" in text
    assert "minBTL events:** 0.0" not in text


def test_minbtl_renders_numeric_when_multiple_study(tmp_path: Path) -> None:
    gate = GateOutcome(
        verdict="FAIL",
        advanced=False,
        underpowered=False,
        stage_b_verdict="FAIL",
        delta1_verdict="FAIL",
        metrics={"auc": 0.5, "min_btl_events": 12.0},
    )
    path = write_edge_report(
        tmp_path,
        hypothesis=_hyp(),
        campaign=replace(_campaign(), n_study=4),
        gate=gate,
        board=None,
        outcome="gate_fail",
        correlation_id="CAMP-x",
        now=_NOW,
    )
    text = path.read_text(encoding="utf-8")
    assert "minBTL events:** 12.0" in text
    assert "N/A (n_study=1)" not in text
