"""Hermetic tests for the WorkOrder file queue (Phase A1.1)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from optionsr.agents.swarm.queue import (
    AlreadyClaimedError,
    GuildMismatchError,
    InvalidTransitionError,
    WorkOrderNotFoundError,
    WorkOrderQueue,
)
from optionsr.agents.swarm.work_order import WorkOrder


def _wo(guild: str = "lead-platform", **kw: object) -> WorkOrder:
    return WorkOrder(
        kind="spec_amend", guild=guild, owner_lead=guild, source_correlation_id="t", **kw  # type: ignore[arg-type]
    )


def test_enqueue_writes_record_and_hashlog(tmp_path: Path) -> None:
    q = WorkOrderQueue(tmp_path)
    wo = _wo()
    path = q.enqueue(wo)
    assert path == tmp_path / f"{wo.id}.json"
    assert path.is_file()
    line = (tmp_path / "HASHLOG.txt").read_text().strip()
    digest, name = line.split("  ")
    assert name == f"{wo.id}.json"
    assert digest == hashlib.sha256(path.read_text().encode()).hexdigest()


def test_enqueue_is_idempotent(tmp_path: Path) -> None:
    q = WorkOrderQueue(tmp_path)
    wo = _wo()
    q.enqueue(wo)
    q.enqueue(wo)  # second call is a no-op
    assert len((tmp_path / "HASHLOG.txt").read_text().strip().splitlines()) == 1


def test_peek_orders_by_created_at_and_filters_by_guild(tmp_path: Path) -> None:
    q = WorkOrderQueue(tmp_path)
    early = _wo(guild="lead-a", created_at="2026-06-09T01:00:00Z")
    late = _wo(guild="lead-a", created_at="2026-06-09T09:00:00Z")
    other = _wo(guild="lead-platform", created_at="2026-06-09T00:00:00Z")
    for w in (late, other, early):
        q.enqueue(w)
    assert q.peek("lead-a").id == early.id  # oldest of the lead-a orders
    assert q.peek("lead-infra") is None
    assert q.peek().id == other.id  # global oldest


def test_claim_complete_lifecycle_and_hashlog_grows(tmp_path: Path) -> None:
    q = WorkOrderQueue(tmp_path)
    wo = _wo()
    q.enqueue(wo)
    claimed = q.claim(wo.id, "lead-platform")
    assert claimed.status == "in_progress"
    done = q.complete(wo.id, {"pr": "#42"})
    assert done.status == "completed" and done.result == {"pr": "#42"}
    # enqueue + claim + complete = 3 hashlog lines
    assert len((tmp_path / "HASHLOG.txt").read_text().strip().splitlines()) == 3


def test_claim_rejects_wrong_guild(tmp_path: Path) -> None:
    q = WorkOrderQueue(tmp_path)
    wo = _wo(guild="lead-a")
    q.enqueue(wo)
    with pytest.raises(GuildMismatchError):
        q.claim(wo.id, "lead-b")


def test_claim_twice_is_invalid_transition(tmp_path: Path) -> None:
    q = WorkOrderQueue(tmp_path)
    wo = _wo()
    q.enqueue(wo)
    q.claim(wo.id, "lead-platform")
    with pytest.raises(InvalidTransitionError):
        q.claim(wo.id, "lead-platform")


def test_lock_breaks_a_true_race(tmp_path: Path) -> None:
    # Simulate two claimers that both passed the status check: the second
    # O_EXCL lock create must lose.
    q = WorkOrderQueue(tmp_path)
    wo = _wo()
    q.enqueue(wo)
    q._locks.mkdir(parents=True, exist_ok=True)
    q._lock_path(wo.id).write_text("lead-platform")  # pre-existing lock
    with pytest.raises(AlreadyClaimedError):
        q.claim(wo.id, "lead-platform")


def test_fail_records_reason(tmp_path: Path) -> None:
    q = WorkOrderQueue(tmp_path)
    wo = _wo()
    q.enqueue(wo)
    failed = q.fail(wo.id, "requires_other_guild: infra/x.tf -> lead-infra")
    assert failed.status == "failed"
    assert "requires_other_guild" in (failed.failure_reason or "")


def test_complete_requires_in_progress(tmp_path: Path) -> None:
    q = WorkOrderQueue(tmp_path)
    wo = _wo()
    q.enqueue(wo)
    with pytest.raises(InvalidTransitionError):
        q.complete(wo.id, {})  # still queued


def test_get_missing_raises(tmp_path: Path) -> None:
    q = WorkOrderQueue(tmp_path)
    with pytest.raises(WorkOrderNotFoundError):
        q.get("does-not-exist")
