"""Loop disposition routing under the coverage predicate (PR-DATA-TRUST-048).

The ONE behavioral change: a gate FAIL whose campaign coverage says
``covered=False`` routes to the retest queue (no cemetery row); everything else
buries exactly as pre-048 (regression-pinned here). Hermetic: stub agents, tmp
paths, injected gate outcomes — mirrors test_loop.py's fixture conventions.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.controls import SafetyControls
from optionsr.agents.research.loop import LoopConfig, run_cycle
from optionsr.agents.research.retest_queue import load_retest_entries
from optionsr.agents.research.types import (
    BoardVerdict,
    CampaignCell,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)
from optionsr.lib.activity_log import read_activity

_NOW = datetime(2026, 6, 12, 9, 0, tzinfo=UTC)
_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")

FAIL = GateOutcome(
    verdict="FAIL",
    advanced=False,
    underpowered=False,
    stage_b_verdict="FAIL",
    delta1_verdict="FAIL",
    metrics={"auc": 0.47, "dsr": 0.66},
)

_GAPPED_COVERAGE: dict[str, object] = {
    "covered": False,
    "status": "gapped",
    "dataset": "monies_forecast",
    "universe": ["SPY", "QQQ", "IWM", "DIA"],
    "discovery_window": ["2023-01-01", "2024-06-30"],
    "oos_window": ["2024-07-01", "2025-06-30"],
    "gaps": [
        {
            "id": "fcst-blind-tail",
            "dataset": "monies_forecast",
            "gap_start": "2025-05-01",
            "gap_end": "2025-06-30",
            "overlap": {"oos": ["2025-05-01", "2025-06-30"]},
        }
    ],
    "blind_trading_days": {"discovery": 0, "oos": 43},
}

_COVERED_COVERAGE: dict[str, object] = {
    "covered": True,
    "status": "covered",
    "dataset": "monies_forecast",
    "universe": ["SPY"],
    "discovery_window": ["2023-01-01", "2024-06-30"],
    "oos_window": ["2024-07-01", "2025-04-30"],
    "gaps": [],
    "blind_trading_days": {"discovery": 0, "oos": 0},
}


@dataclass
class StubHypothesisAgent:
    hypothesis: Hypothesis | None
    seen_skip: list[Sequence[str]] = field(default_factory=list)

    def propose(
        self, *, backlog: Sequence[str], cemetery_signal_ids: Sequence[str]
    ) -> Hypothesis | None:
        self.seen_skip.append(list(cemetery_signal_ids))
        return self.hypothesis


@dataclass
class StubCampaignRunner:
    result: CampaignResult

    def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult:
        return self.result


@dataclass
class StubReviewer:
    verdict: str = "PASS"

    def review(self, *, role: str, context: str) -> BoardVerdict:
        return BoardVerdict(role=role, verdict=self.verdict, report_uri=f"stub://{role}")


def _hypothesis(edge_id: str = "EDGE-01-x") -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id=edge_id,
        edge_id=edge_id,
        mechanism="implied rich vs forecast; hedgers overpay; premium seller is paid",
        as_of=_NOW,
    )


def _campaign(coverage: dict[str, object] | None, edge_id: str = "EDGE-01-x") -> CampaignResult:
    return CampaignResult(
        hypothesis_id="H1",
        sleeve_id=edge_id,
        correlation_id="CAMP-stub",
        artifact_uri="file:///tmp/CAMPAIGN-stub.json",
        n_study=1,
        net_pnls=[0.01, -0.005, 0.02],
        edges=[0.6, 0.4, 0.7],
        event_times=[_NOW],
        oos_net_stopfill=[-0.01],
        oos_event_times=[_NOW],
        binom_p=0.4,
        cells=[
            CampaignCell(
                cell_id="c1", signal_id=edge_id, sleeve_id=edge_id, verdict="FAIL", p_value=0.4
            )
        ],
        coverage=coverage,
    )


def _config(
    tmp_path: Path,
    *,
    coverage: dict[str, object] | None,
    edge_id: str = "EDGE-01-x",
    hypothesis_agent: StubHypothesisAgent | None = None,
) -> LoopConfig:
    return LoopConfig(
        hypothesis_agent=hypothesis_agent or StubHypothesisAgent(_hypothesis(edge_id)),  # type: ignore[arg-type]
        campaign_runner=StubCampaignRunner(_campaign(coverage, edge_id)),
        reviewers={r: StubReviewer() for r in ("auditor", "tester", "risk")},
        promote_fn=lambda **kwargs: None,
        controls=SafetyControls(
            enabled=True,
            kill_file=tmp_path / "KILL",
            promotion_cap=5,
            cap_state_file=tmp_path / "cap.json",
        ),
        backlog=[edge_id],
        prereg_dir=tmp_path / "prereg",
        cemetery_path=tmp_path / "cemetery.parquet",
        cemetery_lifts_path=tmp_path / "cemetery_lifts.yaml",
        coverage_registry_path=tmp_path / "data_coverage.yaml",
        retest_queue_path=tmp_path / "retest_queue.md",
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        activity_root=tmp_path / "activity",
        gate_fn=lambda c: FAIL,
        cid_factory=lambda: "CAMP-fixed",
        now_fn=lambda: _NOW,
    )


def _events(cfg: LoopConfig) -> list[str]:
    records = read_activity("research", _TODAY, activity_root=cfg.activity_root)
    return [r["event"] for r in records]


# --- the new branch: gapped coverage -> retest queue, NOT cemetery -----------


def test_gapped_fail_routes_to_retest_queue_not_cemetery(tmp_path: Path) -> None:
    cfg = _config(tmp_path, coverage=_GAPPED_COVERAGE)
    out = run_cycle(cfg)
    assert out.stage == "fail_provisional_data"
    assert out.gate is not None and out.gate.verdict == "FAIL"  # verdict STANDS
    assert not cfg.cemetery_path.exists()  # no burial
    entries = load_retest_entries(cfg.retest_queue_path)
    assert len(entries) == 1
    e = entries[0]
    assert e["edge_id"] == "EDGE-01-x"
    assert e["correlation_id"] == "CAMP-fixed"
    assert e["stamped"] == "FAIL-PROVISIONAL (data coverage)"
    assert e["retest_condition"]["datasets"] == ["monies_forecast"]
    assert e["retest_condition"]["window"] == ["2023-01-01", "2025-06-30"]
    events = _events(cfg)
    assert "research.fail_provisional_data" in events
    assert "research.cemetery_write" not in events


def test_gapped_fail_report_is_stamped_provisional(tmp_path: Path) -> None:
    seen: list[str] = []

    def report_fn(**kwargs: object) -> Path:
        seen.append(str(kwargs["outcome"]))
        return tmp_path / "report.md"

    cfg = _config(tmp_path, coverage=_GAPPED_COVERAGE)
    cfg.report_fn = report_fn  # type: ignore[assignment]
    run_cycle(cfg)
    assert seen == ["fail_provisional_data"]


# --- regression pins: everything else buries exactly as pre-048 --------------


def test_covered_fail_buries_exactly_as_before(tmp_path: Path) -> None:
    import pandas as pd

    cfg = _config(tmp_path, coverage=_COVERED_COVERAGE)
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    df = pd.read_parquet(cfg.cemetery_path)
    assert list(df["signal_id"]) == ["EDGE-01-x"]
    assert not cfg.retest_queue_path.exists()
    events = _events(cfg)
    assert "research.cemetery_write" in events
    assert "research.fail_provisional_data" not in events


def test_absent_coverage_fails_safe_to_burial(tmp_path: Path) -> None:
    """Hermetic stubs / UNKNOWN coverage (None) -> the pre-048 path, untouched."""
    import pandas as pd

    cfg = _config(tmp_path, coverage=None)
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert pd.read_parquet(cfg.cemetery_path)["signal_id"].tolist() == ["EDGE-01-x"]
    assert not cfg.retest_queue_path.exists()


# --- the skip: a queued edge is not re-proposable on the same blind data -----


def test_queued_edge_is_skipped_until_condition_met(tmp_path: Path) -> None:
    # cycle 1: gapped FAIL -> queued
    cfg = _config(tmp_path, coverage=_GAPPED_COVERAGE)
    (tmp_path / "data_coverage.yaml").write_text(
        "gaps:\n"
        "  - {id: fcst-blind-tail, dataset: monies_forecast, tickers: '*',\n"
        "     gap_start: '2025-05-01', gap_end: '2025-06-30', status: open}\n",
        encoding="utf-8",
    )
    assert run_cycle(cfg).stage == "fail_provisional_data"

    # cycle 2: the SAME edge is proposed again -> skipped via the retest queue
    agent = StubHypothesisAgent(_hypothesis("EDGE-01-x"))
    cfg2 = _config(tmp_path, coverage=_GAPPED_COVERAGE, hypothesis_agent=agent)
    out2 = run_cycle(cfg2)
    assert out2.stage == "skipped_retest_queue"
    assert "EDGE-01-x" in agent.seen_skip[0]  # folded into the agent's skip set
    assert "research.retest_queue_skip" in _events(cfg2)
    assert len(load_retest_entries(cfg2.retest_queue_path)) == 1  # no duplicate entry

    # the harvest closes the gap -> the edge re-arms and the cycle runs again
    (tmp_path / "data_coverage.yaml").write_text(
        "gaps:\n"
        "  - {id: fcst-blind-tail, dataset: monies_forecast, tickers: '*',\n"
        "     gap_start: '2025-05-01', gap_end: '2025-06-30', status: closed}\n",
        encoding="utf-8",
    )
    agent3 = StubHypothesisAgent(_hypothesis("EDGE-01-x"))
    cfg3 = _config(tmp_path, coverage=_COVERED_COVERAGE, hypothesis_agent=agent3)
    out3 = run_cycle(cfg3)
    assert out3.stage == "gate_fail"  # full campaign re-ran; covered FAIL now buries
    assert "EDGE-01-x" not in agent3.seen_skip[0]


def test_runtime_only_park_is_still_skipped_with_an_empty_registry(tmp_path: Path) -> None:
    """The review-confirmed churn case, end-to-end: an edge parked on a
    runtime-tripwire-only gap (dataset unknown to the registry) must stay
    skipped — fail-closed re-arm; no re-run on the same blind data, no
    duplicate queue entries."""
    runtime_cov = dict(_GAPPED_COVERAGE)
    runtime_cov["gaps"] = [
        {
            "id": "runtime:iv_fcst_ratio_coverage_end",
            "dataset": "monies_forecast",
            "gap_start": "2025-05-01",
            "gap_end": None,
            "overlap": {"oos": ["2025-05-01", "2025-06-30"]},
        }
    ]
    # cycle 1: gapped FAIL on the runtime-only gap -> queued (NO registry file)
    cfg = _config(tmp_path, coverage=runtime_cov)
    assert run_cycle(cfg).stage == "fail_provisional_data"
    # cycle 2: the SAME edge stays skipped even though the registry is absent
    agent = StubHypothesisAgent(_hypothesis("EDGE-01-x"))
    cfg2 = _config(tmp_path, coverage=runtime_cov, hypothesis_agent=agent)
    out2 = run_cycle(cfg2)
    assert out2.stage == "skipped_retest_queue"
    assert len(load_retest_entries(cfg2.retest_queue_path)) == 1  # no churn


def test_unwired_queue_buries_but_logs_loudly(tmp_path: Path) -> None:
    """covered=False with retest_queue_path=None takes the pre-048 burial path
    but emits research.coverage_route_unwired (never a silent burial)."""
    import pandas as pd

    cfg = _config(tmp_path, coverage=_GAPPED_COVERAGE)
    cfg.retest_queue_path = None  # type: ignore[assignment]
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert pd.read_parquet(cfg.cemetery_path)["signal_id"].tolist() == ["EDGE-01-x"]
    events = _events(cfg)
    assert "research.coverage_route_unwired" in events
    assert "research.cemetery_write" in events
