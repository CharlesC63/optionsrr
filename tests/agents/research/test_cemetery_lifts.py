"""Sanctioned moratorium-lift mechanics (PR-DATA-TRUST-048 scope 3).

A lift takes effect ONLY when: the operator-merged file entry exists, its retest
condition evaluates covered against the current registry, the signal has a
retest-queue entry (never straight to runnable), and the burial predates the
lift's date bound. The loop has NO write path to the lifts file — asserted both
functionally (content byte-identical through the routing path) and statically.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

from optionsr.agents.research.cemetery import dead_signal_ids
from optionsr.agents.research.retest_queue import append_retest_entry

_AS_OF = date(2026, 6, 12)
_SIG = "EDGE-01-x"

_COLS = [
    "trace_id",
    "schema_version",
    "emitted_at",
    "signal_id",
    "sleeve_id",
    "retirement_date",
    "retirement_reason",
    "moratorium_until_date",
    "triggering_detector",
    "s3_certificate_path",
    "final_sharpe_252d",
    "total_live_trades",
    "total_pnl",
    "final_kelly_tier",
]


def _cemetery(tmp_path: Path, *, retirement: str = "2026-06-09") -> Path:
    import pandas as pd

    p = tmp_path / "cemetery.parquet"
    df = pd.DataFrame(
        [
            {
                "trace_id": "t0",
                "schema_version": "1",
                "emitted_at": "2026-06-09T00:00:00+00:00",
                "signal_id": _SIG,
                "sleeve_id": _SIG,
                "retirement_date": retirement,
                "retirement_reason": "gate FAIL (research_loop)",
                "moratorium_until_date": "2027-05-27",
                "triggering_detector": "research_loop",
                "s3_certificate_path": "s3://x",
                "final_sharpe_252d": None,
                "total_live_trades": 0,
                "total_pnl": None,
                "final_kelly_tier": None,
            }
        ]
    )[_COLS]
    df["total_live_trades"] = df["total_live_trades"].astype("int64")
    df.to_parquet(p, index=False)
    return p


def _lifts(tmp_path: Path, *, bound: str = "2026-06-12") -> Path:
    p = tmp_path / "cemetery_lifts.yaml"
    p.write_text(
        f"""
lifts:
  - signal_id: {_SIG}
    lifted_by: DATA_SUFFICIENCY_DISPOSITION_2026-06-12.md
    burials_on_or_before: "{bound}"
    retest_condition:
      datasets: [monies_forecast]
      universe: [SPY]
      window: ["2024-07-01", "2025-06-30"]
""",
        encoding="utf-8",
    )
    return p


def _registry(tmp_path: Path, *, status: str) -> Path:
    p = tmp_path / "data_coverage.yaml"
    p.write_text(
        "gaps:\n"
        "  - {id: g, dataset: monies_forecast, tickers: '*',\n"
        f"     gap_start: '2025-05-01', gap_end: '2025-06-30', status: {status}}}\n",
        encoding="utf-8",
    )
    return p


def _queue(tmp_path: Path) -> Path:
    q = tmp_path / "retest_queue.md"
    append_retest_entry(
        q,
        edge_id=_SIG,
        sleeve_id=_SIG,
        correlation_id="CAMP-x",
        verdict="FAIL",
        gaps=[],
        condition_datasets=["monies_forecast"],
        universe=["SPY"],
        window=("2024-07-01", "2025-06-30"),
        human_condition="coverage_end >= oos_end",
        queued_by="DATA_SUFFICIENCY_DISPOSITION_2026-06-12.md",
        now=datetime(2026, 6, 12, tzinfo=UTC),
    )
    return q


def test_default_behaviour_unchanged_without_lifts_path(tmp_path: Path) -> None:
    cem = _cemetery(tmp_path)
    assert dead_signal_ids(cem, as_of=_AS_OF) == [_SIG]


def test_lift_requires_the_file_entry(tmp_path: Path) -> None:
    cem = _cemetery(tmp_path)
    reg = _registry(tmp_path, status="closed")  # condition WOULD be met
    queue = _queue(tmp_path)
    # no lifts file -> still dead
    assert dead_signal_ids(
        cem,
        as_of=_AS_OF,
        lifts_path=tmp_path / "absent.yaml",
        coverage_registry_path=reg,
        retest_queue_path=queue,
    ) == [_SIG]


def test_lift_inert_while_condition_unmet(tmp_path: Path) -> None:
    cem = _cemetery(tmp_path)
    lifts = _lifts(tmp_path)
    reg = _registry(tmp_path, status="open")  # gap still open
    queue = _queue(tmp_path)
    assert dead_signal_ids(
        cem, as_of=_AS_OF, lifts_path=lifts, coverage_registry_path=reg, retest_queue_path=queue
    ) == [_SIG]


def test_lift_requires_a_retest_queue_entry_never_straight_to_runnable(tmp_path: Path) -> None:
    cem = _cemetery(tmp_path)
    lifts = _lifts(tmp_path)
    reg = _registry(tmp_path, status="closed")
    # entry exists + condition met, but NO queue entry -> still dead
    assert dead_signal_ids(
        cem,
        as_of=_AS_OF,
        lifts_path=lifts,
        coverage_registry_path=reg,
        retest_queue_path=tmp_path / "absent_queue.md",
    ) == [_SIG]


def test_lift_takes_effect_when_all_conditions_hold(tmp_path: Path) -> None:
    cem = _cemetery(tmp_path)
    lifts = _lifts(tmp_path)
    reg = _registry(tmp_path, status="closed")
    queue = _queue(tmp_path)
    assert (
        dead_signal_ids(
            cem,
            as_of=_AS_OF,
            lifts_path=lifts,
            coverage_registry_path=reg,
            retest_queue_path=queue,
        )
        == []
    )


def test_lift_never_covers_a_future_burial_on_completed_data(tmp_path: Path) -> None:
    # burial AFTER the date bound (a fresh covered-data FAIL) -> stands
    cem = _cemetery(tmp_path, retirement="2026-08-01")
    lifts = _lifts(tmp_path, bound="2026-06-12")
    reg = _registry(tmp_path, status="closed")
    queue = _queue(tmp_path)
    assert dead_signal_ids(
        cem, as_of=_AS_OF, lifts_path=lifts, coverage_registry_path=reg, retest_queue_path=queue
    ) == [_SIG]


def test_loop_routing_path_never_writes_the_lifts_or_registry_files(tmp_path: Path) -> None:
    """Functional no-write-path assert: run the FAIL-provisional routing with the
    operator files present; their bytes must be untouched."""
    from optionsr.agents.research.controls import SafetyControls
    from optionsr.agents.research.loop import LoopConfig, run_cycle
    from optionsr.agents.research.types import (
        BoardVerdict,
        CampaignCell,
        CampaignResult,
        GateOutcome,
        Hypothesis,
    )

    lifts = _lifts(tmp_path)
    reg = _registry(tmp_path, status="open")
    lifts_before = lifts.read_bytes()
    reg_before = reg.read_bytes()

    now = datetime(2026, 6, 12, tzinfo=UTC)
    hyp = Hypothesis(
        hypothesis_id="H1",
        sleeve_id="EDGE-09-q",
        edge_id="EDGE-09-q",
        mechanism="mechanism statement for the routing test",
        as_of=now,
    )

    class Runner:
        def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult:
            return CampaignResult(
                hypothesis_id="H1",
                sleeve_id="EDGE-09-q",
                correlation_id="CAMP-x",
                artifact_uri="file:///tmp/a.json",
                n_study=1,
                net_pnls=[0.01],
                edges=[0.5],
                event_times=[now],
                oos_net_stopfill=[-0.01],
                oos_event_times=[now],
                binom_p=0.5,
                cells=[
                    CampaignCell(
                        cell_id="c",
                        signal_id="EDGE-09-q",
                        sleeve_id="EDGE-09-q",
                        verdict="FAIL",
                        p_value=0.5,
                    )
                ],
                coverage={
                    "covered": False,
                    "status": "gapped",
                    "dataset": "monies_forecast",
                    "universe": ["SPY"],
                    "discovery_window": ["2023-01-01", "2024-06-30"],
                    "oos_window": ["2024-07-01", "2025-06-30"],
                    "gaps": [{"id": "g", "dataset": "monies_forecast"}],
                    "blind_trading_days": {"discovery": 0, "oos": 43},
                },
            )

    class Agent:
        def propose(self, *, backlog, cemetery_signal_ids):  # type: ignore[no-untyped-def]
            return hyp

    class Reviewer:
        def review(self, *, role: str, context: str) -> BoardVerdict:
            return BoardVerdict(role=role, verdict="PASS", report_uri="stub://r")

    cfg = LoopConfig(
        hypothesis_agent=Agent(),  # type: ignore[arg-type]
        campaign_runner=Runner(),
        reviewers={r: Reviewer() for r in ("auditor", "tester", "risk")},
        promote_fn=lambda **kwargs: None,
        controls=SafetyControls(
            enabled=True,
            kill_file=tmp_path / "KILL",
            promotion_cap=5,
            cap_state_file=tmp_path / "cap.json",
        ),
        backlog=["EDGE-09-q"],
        prereg_dir=tmp_path / "prereg",
        cemetery_path=tmp_path / "cemetery.parquet",
        cemetery_lifts_path=lifts,
        coverage_registry_path=reg,
        retest_queue_path=tmp_path / "retest_queue.md",
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        activity_root=tmp_path / "activity",
        gate_fn=lambda c: GateOutcome(
            verdict="FAIL",
            advanced=False,
            underpowered=False,
            stage_b_verdict="FAIL",
            delta1_verdict="FAIL",
        ),
        cid_factory=lambda: "CAMP-fixed",
        now_fn=lambda: now,
    )
    out = run_cycle(cfg)
    assert out.stage == "fail_provisional_data"
    assert lifts.read_bytes() == lifts_before
    assert reg.read_bytes() == reg_before


def test_no_static_write_path_to_the_lifts_file() -> None:
    """Static assert: no module in agents/research writes the lifts file.

    Every source line in the package that mentions ``cemetery_lifts`` must be
    free of write APIs; cemetery.py (the only reader) must contain no yaml dump
    at all.
    """
    import optionsr.agents.research as pkg

    pkg_dir = Path(pkg.__file__).resolve().parent
    write_markers = ("write_text", "yaml.dump", "safe_dump", "open(", "to_yaml")
    for py in sorted(pkg_dir.rglob("*.py")):
        for line in py.read_text(encoding="utf-8").splitlines():
            if "cemetery_lifts" not in line:
                continue
            assert not any(m in line for m in write_markers), f"{py.name}: {line.strip()}"
    cemetery_src = (pkg_dir / "cemetery.py").read_text(encoding="utf-8")
    assert "yaml.dump" not in cemetery_src and "safe_dump" not in cemetery_src


def test_undatable_burial_row_poisons_the_lift_date_bound(tmp_path: Path) -> None:
    """A second burial row with a blank retirement_date must NOT be masked by
    an older in-bound row: an undatable burial makes the signal unliftable."""
    import pandas as pd

    cem = _cemetery(tmp_path)  # dated 2026-06-09, in-bound
    df = pd.read_parquet(cem)
    blank = df.iloc[[0]].copy()
    blank["trace_id"] = "t1"
    blank["retirement_date"] = ""
    blank["moratorium_until_date"] = ""
    pd.concat([df, blank], ignore_index=True).to_parquet(cem, index=False)
    lifts = _lifts(tmp_path)
    reg = _registry(tmp_path, status="closed")
    queue = _queue(tmp_path)
    assert dead_signal_ids(
        cem, as_of=_AS_OF, lifts_path=lifts, coverage_registry_path=reg, retest_queue_path=queue
    ) == [_SIG]


def test_multiple_lift_entries_apply_independently(tmp_path: Path) -> None:
    import pandas as pd

    cem = _cemetery(tmp_path)
    df = pd.read_parquet(cem)
    other = df.iloc[[0]].copy()
    other["trace_id"] = "t2"
    other["signal_id"] = "EDGE-02-y"
    other["sleeve_id"] = "EDGE-02-y"
    pd.concat([df, other], ignore_index=True).to_parquet(cem, index=False)
    lifts = tmp_path / "cemetery_lifts.yaml"
    lifts.write_text(
        f"""
lifts:
  - signal_id: {_SIG}
    burials_on_or_before: "2026-06-12"
    retest_condition:
      datasets: [monies_forecast]
      universe: [SPY]
      window: ["2024-07-01", "2025-06-30"]
  - signal_id: EDGE-02-y
    burials_on_or_before: "2026-06-12"
    retest_condition:
      datasets: [an_unknown_dataset]
      universe: [SPY]
      window: ["2024-07-01", "2025-06-30"]
""",
        encoding="utf-8",
    )
    reg = _registry(tmp_path, status="closed")
    queue = _queue(tmp_path)  # only _SIG has a queue entry
    # _SIG lifts (condition met + queued); EDGE-02-y stays dead twice over
    # (no queue entry AND its condition dataset is registry-unknown -> fail-closed).
    assert dead_signal_ids(
        cem, as_of=_AS_OF, lifts_path=lifts, coverage_registry_path=reg, retest_queue_path=queue
    ) == ["EDGE-02-y"]


def test_malformed_lifts_file_is_inert_never_a_crash(tmp_path: Path) -> None:
    cem = _cemetery(tmp_path)
    lifts = tmp_path / "cemetery_lifts.yaml"
    lifts.write_text("lifts: [: nope", encoding="utf-8")
    reg = _registry(tmp_path, status="closed")
    queue = _queue(tmp_path)
    assert dead_signal_ids(
        cem, as_of=_AS_OF, lifts_path=lifts, coverage_registry_path=reg, retest_queue_path=queue
    ) == [_SIG]


def test_committed_operator_files_integration_pin() -> None:
    """The committed lifts + registry + queue + cemetery are mutually
    consistent: EDGE-01's lift entry exists and is queued, but both seeded
    gaps are open today, so the moratorium HOLDS until the harvest closes
    them in the registry."""
    repo = Path(__file__).resolve().parents[3]
    dead = dead_signal_ids(
        repo / "data" / "cemetery.parquet",
        as_of=_AS_OF,
        lifts_path=repo / "data" / "cemetery_lifts.yaml",
        coverage_registry_path=repo / "config" / "data_coverage.yaml",
        retest_queue_path=repo / "optionsr_logs" / "research" / "retest_queue.md",
    )
    assert "EDGE-01-ivfcst-revert-short" in dead
