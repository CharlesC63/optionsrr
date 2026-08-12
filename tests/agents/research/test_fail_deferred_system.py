"""P0-1(b) pre-commitment routing (SESSION-27 addendum 6, ruled 2026-08-12).

A SYSTEM-campaign gate FAIL (``params.dataset`` prefixed ``system:``) records
the verdict as falsifying the UNMANAGED VARIANT only and routes to the retest
queue conditioned on the managed-exit pricing capability (R1) landing — the
cemetery is NEVER written for it. Non-system FAILs bury exactly as before
(regression-pinned here). An unwired queue on a system FAIL raises — the one
thing this path may never do is fail open into a burial. Hermetic: stub
agents, tmp paths, injected gate outcomes — mirrors
``test_loop_coverage_routing.py`` fixture conventions.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pytest

from optionsr.agents.research.controls import SafetyControls
from optionsr.agents.research.loop import LoopConfig, run_cycle
from optionsr.agents.research.retest_queue import (
    append_retest_entry,
    load_retest_entries,
    pending_retest_edge_ids,
)
from optionsr.agents.research.types import (
    BoardVerdict,
    CampaignCell,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)
from optionsr.lib.activity_log import read_activity

_NOW = datetime(2026, 8, 12, 21, 0, tzinfo=UTC)
_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")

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
    metrics={"auc": 0.50, "dsr": 0.01},
)

_COVERED_COVERAGE: dict[str, object] = {
    "covered": True,
    "status": "covered",
    "dataset": "system:weekly_wires",
    "universe": ["SPY", "QQQ"],
    "discovery_window": ["2022-01-01", "2024-04-27"],
    "oos_window": ["2024-07-01", "2025-06-30"],
    "gaps": [],
    "blind_trading_days": {"discovery": 0, "oos": 0},
}

_GAPPED_COVERAGE: dict[str, object] = {
    "covered": False,
    "status": "gapped",
    "dataset": "system:weekly_wires",
    "universe": ["SPY", "QQQ"],
    "discovery_window": ["2022-01-01", "2024-04-27"],
    "oos_window": ["2024-07-01", "2025-06-30"],
    "gaps": [
        {
            "id": "ww-blind-tail",
            "dataset": "system:weekly_wires",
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


def _hypothesis(edge_id: str, dataset: str) -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id=edge_id,
        edge_id=edge_id,
        mechanism="operator-taught weekly system; composite score primary triggers",
        as_of=_NOW,
        params={"dataset": dataset},
    )


def _campaign(coverage: dict[str, object] | None, edge_id: str) -> CampaignResult:
    return CampaignResult(
        hypothesis_id="H1",
        sleeve_id=edge_id,
        correlation_id="CAMP-fixed",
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
    dataset: str,
    edge_id: str = "EDGE-15-weekly-wires-system",
    gate: GateOutcome = FAIL,
    wire_queue: bool = True,
) -> LoopConfig:
    return LoopConfig(
        hypothesis_agent=StubHypothesisAgent(_hypothesis(edge_id, dataset)),  # type: ignore[arg-type]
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
        retest_queue_path=(tmp_path / "retest_queue.md") if wire_queue else None,
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        activity_root=tmp_path / "activity",
        gate_fn=lambda c: gate,
        cid_factory=lambda: "CAMP-fixed",
        now_fn=lambda: _NOW,
    )


def _events(cfg: LoopConfig) -> list[str]:
    records = read_activity("research", _TODAY, activity_root=cfg.activity_root)
    return [r["event"] for r in records]


# --- the P0-1(b) branch: system FAIL -> deferred, capability-conditioned -----


def test_system_fail_covered_defers_never_buries(tmp_path: Path) -> None:
    cfg = _config(tmp_path, coverage=_COVERED_COVERAGE, dataset="system:weekly_wires")
    out = run_cycle(cfg)
    assert out.stage == "fail_deferred_system"
    assert out.gate is not None and out.gate.verdict == "FAIL"  # verdict STANDS as measured
    assert not cfg.cemetery_path.exists()  # burial deferred — the ruling's whole point
    entries = load_retest_entries(cfg.retest_queue_path)
    assert len(entries) == 1
    e = entries[0]
    assert e["edge_id"] == "EDGE-15-weekly-wires-system"
    assert e["correlation_id"] == "CAMP-fixed"
    assert "FAIL-DEFERRED" in str(e["stamped"])
    cond = e["retest_condition"]
    assert cond["capability"] == "managed-exit-pricing-r1"
    assert cond["datasets"] == []  # fully covered: no data condition, capability only
    events = _events(cfg)
    assert "research.fail_deferred_system" in events
    assert "research.cemetery_write" not in events


def test_system_fail_gapped_parks_once_with_both_conditions(tmp_path: Path) -> None:
    cfg = _config(tmp_path, coverage=_GAPPED_COVERAGE, dataset="system:weekly_wires")
    out = run_cycle(cfg)
    assert out.stage == "fail_deferred_system"
    assert not cfg.cemetery_path.exists()
    entries = load_retest_entries(cfg.retest_queue_path)
    assert len(entries) == 1  # ONE entry, not a second data-provisional park
    cond = entries[0]["retest_condition"]
    assert cond["capability"] == "managed-exit-pricing-r1"
    assert cond["datasets"] == ["system:weekly_wires"]  # the gap rides along
    events = _events(cfg)
    assert "research.fail_deferred_system" in events
    assert "research.fail_provisional_data" not in events
    assert "research.cemetery_write" not in events


def test_non_system_fail_still_buries_byte_identical(tmp_path: Path) -> None:
    coverage = dict(_COVERED_COVERAGE, dataset="monies_forecast")
    cfg = _config(tmp_path, coverage=coverage, dataset="monies_forecast", edge_id="EDGE-01-x")
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert cfg.cemetery_path.exists()  # pre-P0-1b behavior pinned
    assert load_retest_entries(cfg.retest_queue_path) == []
    assert "research.cemetery_write" in _events(cfg)


def test_system_underpowered_unchanged(tmp_path: Path) -> None:
    cfg = _config(
        tmp_path, coverage=_COVERED_COVERAGE, dataset="system:weekly_wires", gate=UNDERPOWERED
    )
    out = run_cycle(cfg)
    assert out.stage == "gate_underpowered"  # LOCK-027: no FAIL, no cemetery, no queue
    assert not cfg.cemetery_path.exists()
    assert load_retest_entries(cfg.retest_queue_path) == []


def test_system_fail_unwired_queue_raises_never_buries(tmp_path: Path) -> None:
    from optionsr.agents.research.loop import SystemFailRoutingError

    cfg = _config(
        tmp_path, coverage=_COVERED_COVERAGE, dataset="system:weekly_wires", wire_queue=False
    )
    with pytest.raises(SystemFailRoutingError):
        run_cycle(cfg)
    assert not cfg.cemetery_path.exists()  # fail LOUD, never open into a burial


# --- the capability re-arm predicate: fail-closed in every direction ---------


def _park_capability_entry(queue_path: Path, *, datasets: list[str] | None = None) -> None:
    append_retest_entry(
        queue_path,
        edge_id="EDGE-15-weekly-wires-system",
        sleeve_id="EDGE-15-weekly-wires-system",
        correlation_id="CAMP-fixed",
        verdict="FAIL",
        gaps=[],
        condition_datasets=datasets or [],
        universe=["SPY"],
        window=("2022-01-01", "2025-06-30"),
        human_condition="managed-exit pricing capability (R1) lands, then re-run",
        queued_by="test",
        now=_NOW,
        stamped="FAIL-DEFERRED (unmanaged variant; P0-1 pre-commitment)",
        condition_capability="managed-exit-pricing-r1",
    )


def test_capability_entry_pending_without_config(tmp_path: Path) -> None:
    q = tmp_path / "retest_queue.md"
    _park_capability_entry(q)
    pending = pending_retest_edge_ids(q, capabilities_path=tmp_path / "capabilities.yaml")
    assert pending == ["EDGE-15-weekly-wires-system"]  # absent registry -> parked


def test_capability_entry_pending_when_slug_absent_or_not_landed(tmp_path: Path) -> None:
    q = tmp_path / "retest_queue.md"
    _park_capability_entry(q)
    caps = tmp_path / "capabilities.yaml"
    caps.write_text("capabilities: {}\n", encoding="utf-8")
    assert pending_retest_edge_ids(q, capabilities_path=caps) == ["EDGE-15-weekly-wires-system"]
    caps.write_text(
        "capabilities:\n  managed-exit-pricing-r1:\n    landed: false\n", encoding="utf-8"
    )
    assert pending_retest_edge_ids(q, capabilities_path=caps) == ["EDGE-15-weekly-wires-system"]


def test_capability_entry_pending_on_malformed_registry(tmp_path: Path) -> None:
    q = tmp_path / "retest_queue.md"
    _park_capability_entry(q)
    caps = tmp_path / "capabilities.yaml"
    caps.write_text("capabilities: [not, a, mapping\n", encoding="utf-8")  # broken yaml
    assert pending_retest_edge_ids(q, capabilities_path=caps) == ["EDGE-15-weekly-wires-system"]


def test_capability_entry_arms_when_landed(tmp_path: Path) -> None:
    q = tmp_path / "retest_queue.md"
    _park_capability_entry(q)
    caps = tmp_path / "capabilities.yaml"
    caps.write_text(
        "capabilities:\n  managed-exit-pricing-r1:\n    landed: true\n", encoding="utf-8"
    )
    assert pending_retest_edge_ids(q, capabilities_path=caps) == []


def test_capability_plus_datasets_requires_both(tmp_path: Path) -> None:
    q = tmp_path / "retest_queue.md"
    _park_capability_entry(q, datasets=["system:weekly_wires"])
    caps = tmp_path / "capabilities.yaml"
    caps.write_text(
        "capabilities:\n  managed-exit-pricing-r1:\n    landed: true\n", encoding="utf-8"
    )
    # capability landed, but the dataset condition is unmet (empty registry ->
    # window_covered fail-closed) -> still pending
    registry = tmp_path / "data_coverage.yaml"
    registry.write_text("datasets: {}\ngaps: []\n", encoding="utf-8")
    assert pending_retest_edge_ids(q, registry_path=registry, capabilities_path=caps) == [
        "EDGE-15-weekly-wires-system"
    ]


def test_plain_datasets_entry_behavior_unchanged(tmp_path: Path) -> None:
    q = tmp_path / "retest_queue.md"
    append_retest_entry(
        q,
        edge_id="EDGE-01-x",
        sleeve_id="EDGE-01-x",
        correlation_id="CAMP-old",
        verdict="FAIL",
        gaps=[],
        condition_datasets=["monies_forecast"],
        universe=["SPY"],
        window=("2023-01-01", "2025-06-30"),
        human_condition="coverage_end >= oos_end",
        queued_by="test",
        now=_NOW,
    )
    # no capability key in the block; evaluator path is the pre-P0-1b one
    entries = load_retest_entries(q)
    assert "capability" not in entries[0]["retest_condition"]
    assert pending_retest_edge_ids(q, capabilities_path=tmp_path / "capabilities.yaml") == [
        "EDGE-01-x"
    ]


# --- review-adoption hardenings (dual review 2026-08-12) ---------------------


def test_explicit_null_capability_stays_parked(tmp_path: Path) -> None:
    """A hand-edited ``capability: null`` must NOT degrade to a plain data
    condition — the key's PRESENCE binds (review adoption)."""
    q = tmp_path / "retest_queue.md"
    q.write_text(
        "# header\n\n## EDGE-15-weekly-wires-system — CAMP-x — queued 2026-08-12\n\n"
        "```yaml\n"
        "edge_id: EDGE-15-weekly-wires-system\n"
        "retest_condition:\n"
        "  capability: null\n"
        "  datasets: [monies_forecast]\n"
        "  universe: [SPY]\n"
        "  window: ['2023-01-01', '2024-06-30']\n"
        "```\n",
        encoding="utf-8",
    )
    caps = tmp_path / "capabilities.yaml"
    caps.write_text(
        "capabilities:\n  managed-exit-pricing-r1:\n    landed: true\n", encoding="utf-8"
    )
    # even with a registry that would cover the datasets, the null capability parks
    registry = tmp_path / "data_coverage.yaml"
    registry.write_text(
        "datasets:\n  monies_forecast:\n    coverage_start: '2007-01-01'\n"
        "    coverage_end: '2026-06-24'\ngaps: []\n",
        encoding="utf-8",
    )
    assert pending_retest_edge_ids(
        q, registry_path=registry, capabilities_path=caps
    ) == ["EDGE-15-weekly-wires-system"]


def test_coverage_dataset_system_predicate_defers(tmp_path: Path) -> None:
    """Defense-in-depth (review adoption): system-ness also keys on the
    campaign's OWN coverage report, so a params/coverage divergence defers
    rather than buries — the invariant binds to what actually RAN."""
    cfg = _config(tmp_path, coverage=_COVERED_COVERAGE, dataset="")  # params blank
    out = run_cycle(cfg)
    assert out.stage == "fail_deferred_system"  # coverage says system:weekly_wires
    assert not cfg.cemetery_path.exists()
    entries = load_retest_entries(cfg.retest_queue_path)
    assert len(entries) == 1
    assert entries[0]["retest_condition"]["capability"] == "managed-exit-pricing-r1"
