"""P3.4 blocked-on-data re-entry: a blocked edge whose absent trigger column is
a KNOWN gap parks in the retest queue (BLOCKED-PROVISIONAL) and re-arms when the
recorded coverage lands — the same fail-closed rule as FAIL-PROVISIONAL.

The invariants pinned here:
  1. covered=False blocked campaign -> retest queue (NOT discovery inbox), folded
     into the skip set until the gap closes, no re-block churn, no duplicate entry;
  2. UNKNOWN coverage (no known gap / unwired queue / frozen vocabulary) keeps the
     pre-P3.4 discovery-inbox path exactly (regression-pinned);
  3. an un-adjudicated blocked edge never touches the LOCK-035 family manifest.

Hermetic: stub agents, tmp paths, injected campaign coverage — mirrors
test_loop_coverage_routing.py's fixture conventions.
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
    CampaignResult,
    GateOutcome,
    Hypothesis,
)
from optionsr.lib.activity_log import read_activity

_NOW = datetime(2026, 6, 12, 9, 0, tzinfo=UTC)
_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")

# A gate that would FAIL if it ever ran — it must NOT run on a blocked campaign.
_UNUSED_FAIL = GateOutcome(
    verdict="FAIL",
    advanced=False,
    underpowered=False,
    stage_b_verdict="FAIL",
    delta1_verdict="FAIL",
    metrics={"auc": 0.47},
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


def _blocked_campaign(
    coverage: dict[str, object] | None, edge_id: str = "EDGE-01-x"
) -> CampaignResult:
    """A blocked-on-data campaign (no series ran); optional coverage attached."""
    return CampaignResult(
        hypothesis_id="H1",
        sleeve_id=edge_id,
        correlation_id="CAMP-blk",
        artifact_uri=f"blocked://{edge_id}",
        n_study=0,
        net_pnls=[],
        edges=[],
        event_times=[],
        oos_net_stopfill=[],
        oos_event_times=[],
        binom_p=1.0,
        cells=[],
        status="blocked_on_data",
        blocked_reason=(
            "trigger column monies_forecast.iv_fcst_ratio not in the lake "
            "for any ticker in ['SPY']: blocked-on-data"
        ),
        coverage=coverage,
    )


def _config(
    tmp_path: Path,
    *,
    coverage: dict[str, object] | None,
    edge_id: str = "EDGE-01-x",
    hypothesis_agent: StubHypothesisAgent | None = None,
    wire_queue: bool = True,
) -> LoopConfig:
    return LoopConfig(
        hypothesis_agent=hypothesis_agent or StubHypothesisAgent(_hypothesis(edge_id)),  # type: ignore[arg-type]
        campaign_runner=StubCampaignRunner(_blocked_campaign(coverage, edge_id)),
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
        retest_queue_path=(tmp_path / "retest_queue.md") if wire_queue else None,
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        discovery_inbox_path=tmp_path / "discovery_inbox.md",
        activity_root=tmp_path / "activity",
        gate_fn=lambda c: _UNUSED_FAIL,
        cid_factory=lambda: "CAMP-fixed",
        now_fn=lambda: _NOW,
    )


def _events(cfg: LoopConfig) -> list[str]:
    records = read_activity("research", _TODAY, activity_root=cfg.activity_root)
    return [r["event"] for r in records]


# --- the new branch: known-gapped block -> retest queue, NOT discovery inbox --


def test_gapped_block_routes_to_retest_queue_not_inbox(tmp_path: Path) -> None:
    cfg = _config(tmp_path, coverage=_GAPPED_COVERAGE)
    out = run_cycle(cfg)
    assert out.stage == "blocked_provisional_data"
    assert out.gate is None  # the gate never ran on a blocked campaign
    assert not cfg.cemetery_path.exists()  # never cemeteried
    assert not (tmp_path / "discovery_inbox.md").exists()  # NOT the inbox path
    entries = load_retest_entries(cfg.retest_queue_path)
    assert len(entries) == 1
    e = entries[0]
    assert e["edge_id"] == "EDGE-01-x"
    assert e["verdict"] == "blocked_on_data"
    assert e["stamped"] == "BLOCKED-PROVISIONAL (data coverage)"
    assert e["retest_condition"]["datasets"] == ["monies_forecast"]
    assert e["retest_condition"]["window"] == ["2023-01-01", "2025-06-30"]
    events = _events(cfg)
    assert "research.blocked_provisional_data" in events
    assert "research.cemetery_write" not in events


def test_gapped_block_report_is_stamped_blocked_provisional(tmp_path: Path) -> None:
    seen: list[str] = []

    def report_fn(**kwargs: object) -> Path:
        seen.append(str(kwargs["outcome"]))
        return tmp_path / "report.md"

    cfg = _config(tmp_path, coverage=_GAPPED_COVERAGE)
    cfg.report_fn = report_fn  # type: ignore[assignment]
    run_cycle(cfg)
    assert seen == ["blocked_provisional_data"]


# --- regression pins: everything else takes the pre-P3.4 discovery-inbox path -


def test_unknown_coverage_block_takes_inbox_path(tmp_path: Path) -> None:
    """A block with no coverage report (UNKNOWN — hermetic/blocked-on-engine or a
    frozen-vocabulary dataset the registry cannot re-arm) keeps the inbox path."""
    cfg = _config(tmp_path, coverage=None)
    out = run_cycle(cfg)
    assert out.stage == "blocked"
    assert (tmp_path / "discovery_inbox.md").is_file()
    assert not cfg.retest_queue_path.exists()  # nothing parked
    events = _events(cfg)
    assert "research.blocked" in events
    assert "research.blocked_provisional_data" not in events


def test_covered_true_block_takes_inbox_path(tmp_path: Path) -> None:
    """covered=True (a positively covered dataset — the block was some other
    reason) is not re-armable via a gap; it takes the inbox path unchanged."""
    covered = dict(_GAPPED_COVERAGE)
    covered["covered"] = True
    covered["status"] = "covered"
    covered["gaps"] = []
    cfg = _config(tmp_path, coverage=covered)
    out = run_cycle(cfg)
    assert out.stage == "blocked"
    assert (tmp_path / "discovery_inbox.md").is_file()
    assert not cfg.retest_queue_path.exists()


def test_gapped_block_with_unwired_queue_takes_inbox_path(tmp_path: Path) -> None:
    """covered=False but no queue wired (retest_queue_path=None) falls back to
    the discovery inbox — never a crash, never a silent drop."""
    cfg = _config(tmp_path, coverage=_GAPPED_COVERAGE, wire_queue=False)
    out = run_cycle(cfg)
    assert out.stage == "blocked"
    assert (tmp_path / "discovery_inbox.md").is_file()


# --- the skip: a parked blocked edge is not re-proposable on the same gap ------


def test_blocked_provisional_edge_is_skipped_until_condition_met(tmp_path: Path) -> None:
    # cycle 1: known-gapped block -> parked BLOCKED-PROVISIONAL
    cfg = _config(tmp_path, coverage=_GAPPED_COVERAGE)
    (tmp_path / "data_coverage.yaml").write_text(
        "gaps:\n"
        "  - {id: fcst-blind-tail, dataset: monies_forecast, tickers: '*',\n"
        "     gap_start: '2025-05-01', gap_end: '2025-06-30', status: open}\n",
        encoding="utf-8",
    )
    assert run_cycle(cfg).stage == "blocked_provisional_data"

    # cycle 2: the SAME edge is proposed again -> skipped via the retest queue,
    # no re-block churn, no duplicate entry.
    agent = StubHypothesisAgent(_hypothesis("EDGE-01-x"))
    cfg2 = _config(tmp_path, coverage=_GAPPED_COVERAGE, hypothesis_agent=agent)
    out2 = run_cycle(cfg2)
    assert out2.stage == "skipped_retest_queue"
    assert "EDGE-01-x" in agent.seen_skip[0]  # folded into the skip set
    assert "research.retest_queue_skip" in _events(cfg2)
    assert len(load_retest_entries(cfg2.retest_queue_path)) == 1  # no duplicate

    # the harvest closes the gap -> the edge re-arms (no longer pending)
    (tmp_path / "data_coverage.yaml").write_text(
        "gaps:\n"
        "  - {id: fcst-blind-tail, dataset: monies_forecast, tickers: '*',\n"
        "     gap_start: '2025-05-01', gap_end: '2025-06-30', status: closed}\n",
        encoding="utf-8",
    )
    agent3 = StubHypothesisAgent(_hypothesis("EDGE-01-x"))
    cfg3 = _config(tmp_path, coverage=_GAPPED_COVERAGE, hypothesis_agent=agent3)
    run_cycle(cfg3)
    assert "EDGE-01-x" not in agent3.seen_skip[0]  # re-armed: no longer skipped


def test_blocked_provisional_returns_before_family_count_read(tmp_path: Path) -> None:
    """Multiplicity honesty: an un-adjudicated blocked edge must NOT touch the
    LOCK-035 generated-family manifest (it never ran the gate). The seams raise
    if called; the blocked-provisional return must precede them."""

    def _boom_count(_n: int) -> int:
        raise AssertionError("family_count read on an un-adjudicated blocked edge")

    def _boom_incr(**_kw: object) -> int:
        raise AssertionError("family manifest incremented on a blocked edge")

    cfg = _config(tmp_path, coverage=_GAPPED_COVERAGE)
    cfg.generated_family_count_fn = _boom_count  # type: ignore[assignment]
    cfg.generated_trial_increment_fn = _boom_incr  # type: ignore[assignment]
    out = run_cycle(cfg)
    assert out.stage == "blocked_provisional_data"  # no exception raised
