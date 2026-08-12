"""Retest-queue mechanics (PR-DATA-TRUST-048): append, parse, pending, re-arm."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.retest_queue import (
    append_retest_entry,
    load_retest_entries,
    pending_retest_edge_ids,
)

_NOW = datetime(2026, 6, 12, 9, 0, tzinfo=UTC)

_GAPPED_REGISTRY = """
gaps:
  - id: fcst-blind-tail
    dataset: monies_forecast
    tickers: "*"
    gap_start: "2025-05-01"
    gap_end: "2025-06-30"
    status: open
"""


def _registry(tmp_path: Path, body: str = _GAPPED_REGISTRY) -> Path:
    p = tmp_path / "data_coverage.yaml"
    p.write_text(body, encoding="utf-8")
    return p


def _append(queue: Path, edge_id: str = "EDGE-01-x") -> None:
    append_retest_entry(
        queue,
        edge_id=edge_id,
        sleeve_id=edge_id,
        correlation_id="CAMP-test",
        verdict="FAIL",
        gaps=[{"id": "fcst-blind-tail", "dataset": "monies_forecast"}],
        condition_datasets=["monies_forecast"],
        universe=["SPY", "QQQ"],
        window=("2024-07-01", "2025-06-30"),
        human_condition="coverage_end >= oos_end",
        queued_by="research_loop",
        now=_NOW,
    )


def test_append_creates_header_and_parseable_entry(tmp_path: Path) -> None:
    queue = tmp_path / "retest_queue.md"
    _append(queue)
    text = queue.read_text(encoding="utf-8")
    assert text.startswith("# Retest queue — provisional/deferred FAIL parking")
    entries = load_retest_entries(queue)
    assert len(entries) == 1
    e = entries[0]
    assert e["edge_id"] == "EDGE-01-x"
    assert e["stamped"] == "FAIL-PROVISIONAL (data coverage)"
    assert e["retest_condition"]["datasets"] == ["monies_forecast"]
    assert e["retest_condition"]["window"] == ["2024-07-01", "2025-06-30"]


def test_stamped_label_is_parameterised_but_never_gates_rearm(tmp_path: Path) -> None:
    """P3.4: a BLOCKED-PROVISIONAL entry records a different disposition LABEL,
    but re-arm keys ONLY on retest_condition — the same fail-closed predicate as
    a FAIL-PROVISIONAL entry, so the label never changes the re-arm math."""
    queue = tmp_path / "retest_queue.md"
    append_retest_entry(
        queue,
        edge_id="EDGE-01-blocked",
        sleeve_id="EDGE-01-blocked",
        correlation_id="CAMP-blk",
        verdict="blocked_on_data",
        gaps=[{"id": "fcst-blind-tail", "dataset": "monies_forecast"}],
        condition_datasets=["monies_forecast"],
        universe=["SPY", "QQQ"],
        window=("2024-07-01", "2025-06-30"),
        human_condition="the absent column lands -> re-run",
        queued_by="research_loop",
        now=_NOW,
        stamped="BLOCKED-PROVISIONAL (data coverage)",
    )
    e = load_retest_entries(queue)[0]
    assert e["stamped"] == "BLOCKED-PROVISIONAL (data coverage)"
    assert e["verdict"] == "blocked_on_data"
    # pending while the gap is open; re-arms when closed — identical to FAIL path
    open_reg = _registry(tmp_path)
    assert pending_retest_edge_ids(queue, registry_path=open_reg) == ["EDGE-01-blocked"]
    closed_reg = _registry(tmp_path, _GAPPED_REGISTRY.replace("status: open", "status: closed"))
    assert pending_retest_edge_ids(queue, registry_path=closed_reg) == []


def test_append_is_append_only(tmp_path: Path) -> None:
    queue = tmp_path / "retest_queue.md"
    _append(queue, "EDGE-01-x")
    first = queue.read_text(encoding="utf-8")
    _append(queue, "EDGE-02-y")
    second = queue.read_text(encoding="utf-8")
    assert second.startswith(first)  # prior content untouched
    assert [e["edge_id"] for e in load_retest_entries(queue)] == ["EDGE-01-x", "EDGE-02-y"]


def test_pending_while_gap_open_then_rearms_when_closed(tmp_path: Path) -> None:
    queue = tmp_path / "retest_queue.md"
    _append(queue)
    open_reg = _registry(tmp_path)
    assert pending_retest_edge_ids(queue, registry_path=open_reg) == ["EDGE-01-x"]
    closed_reg = _registry(tmp_path, _GAPPED_REGISTRY.replace("status: open", "status: closed"))
    # the harvest PR closed the gap -> the condition is met -> re-armed
    assert pending_retest_edge_ids(queue, registry_path=closed_reg) == []


def test_missing_queue_means_nothing_pending(tmp_path: Path) -> None:
    assert pending_retest_edge_ids(tmp_path / "absent.md", registry_path=None) == []


def test_entry_with_broken_condition_stays_pending_forever(tmp_path: Path) -> None:
    queue = tmp_path / "retest_queue.md"
    queue.write_text(
        "# Retest queue\n\n## broken\n\n```yaml\nedge_id: EDGE-09-z\n"
        "retest_condition: {datasets: [], universe: [], window: [x]}\n```\n",
        encoding="utf-8",
    )
    # fail-safe: an unparseable/incomplete condition never re-arms on its own
    assert pending_retest_edge_ids(queue, registry_path=None) == ["EDGE-09-z"]


def test_unparseable_yaml_block_is_surfaced_not_crashed(tmp_path: Path) -> None:
    queue = tmp_path / "retest_queue.md"
    queue.write_text("```yaml\n[: not yaml :\n```\n", encoding="utf-8")
    entries = load_retest_entries(queue)
    assert len(entries) == 1
    assert entries[0]["edge_id"] is None  # headingless block: no id to recover
    assert "parse_error" in entries[0]
    assert pending_retest_edge_ids(queue, registry_path=None) == []


def test_corrupted_entry_with_heading_stays_pending_via_heading_id(tmp_path: Path) -> None:
    """Fail-safe: a corrupted block still pends its edge — the id is recovered
    from the entry's heading line, so corruption never un-skips an edge."""
    queue = tmp_path / "retest_queue.md"
    _append(queue, "EDGE-01-x")
    text = queue.read_text(encoding="utf-8")
    queue.write_text(text.replace("verdict: FAIL", "\tverdict: [broken"), encoding="utf-8")
    entries = load_retest_entries(queue)
    assert entries[0]["edge_id"] == "EDGE-01-x"
    assert "parse_error" in entries[0]
    # pending regardless of registry state: unknown coverage state stays parked
    assert pending_retest_edge_ids(queue, registry_path=None) == ["EDGE-01-x"]


def test_runtime_only_park_stays_pending_until_registry_records_the_dataset(
    tmp_path: Path,
) -> None:
    """The review-confirmed churn case: an entry parked solely on a runtime
    tripwire gap (dataset unknown to the registry) must NOT be born re-armed."""
    queue = tmp_path / "retest_queue.md"
    _append(queue, "EDGE-07-runtime")  # condition datasets: [monies_forecast]
    # empty/missing registry -> dataset unknown -> fail-closed -> pending
    assert pending_retest_edge_ids(queue, registry_path=tmp_path / "absent.yaml") == [
        "EDGE-07-runtime"
    ]
    # the harvest PR RECORDS the dataset (closed) -> condition met -> re-armed
    reg = _registry(tmp_path, _GAPPED_REGISTRY.replace("status: open", "status: closed"))
    assert pending_retest_edge_ids(queue, registry_path=reg) == []


def test_committed_seed_queue_parses_and_is_pending_today() -> None:
    """The committed entries (EDGE-01 / EDGE-13 seeds, plus the LOCK-052
    GEN-ivstress re-disposition) parse; EDGE-01/EDGE-13 remain pending (their
    gaps stay open) while GEN-ivstress-pcs-01 RE-ARMED out of the pending set
    when the 2026-08-06 C-4 evidence PR closed orats-iv-surface-v2-underived
    (the LOCK-052 D2.1 lift condition — the narrow iv-surface-spx-dv3 gap
    does not overlap its 20-equity universe)."""
    repo = Path(__file__).resolve().parents[3]
    queue = repo / "optionsr_logs" / "research" / "retest_queue.md"
    registry = repo / "config" / "data_coverage.yaml"
    entries = load_retest_entries(queue)
    ids = [e.get("edge_id") for e in entries]
    assert ids == [
        "EDGE-01-ivfcst-revert-short",
        "EDGE-13-squeeze-ultra-system",
        "GEN-ivstress-pcs-01",
    ]
    pending = pending_retest_edge_ids(queue, registry_path=registry)
    assert pending == ["EDGE-01-ivfcst-revert-short"]
    # GEN-ivstress-pcs-01 re-armed by the 2026-08-06 iv_surface closure;
    # EDGE-13-squeeze-ultra-system re-armed by the 2026-08-07 strikes heal
    # (orats-strikes-pause-tail closed). EDGE-01 stays pending on its
    # monies_forecast/summaries gaps (no backfill path, LOCK-052 D1).
    assert "GEN-ivstress-pcs-01" not in pending
    assert "EDGE-13-squeeze-ultra-system" not in pending
