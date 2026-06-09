"""Hermetic tests for the dispatcher + autonomy-test merge gating (A1.3 / A1.5)."""

from __future__ import annotations

from pathlib import Path

from optionsr.agents.swarm.dispatch import (
    dispatch_once,
    is_test_only,
    label_violates_test_only,
    should_auto_merge,
)
from optionsr.agents.swarm.queue import WorkOrderQueue
from optionsr.agents.swarm.work_order import WorkOrder


def test_is_test_only() -> None:
    assert is_test_only(["tests/swarm/test_x.py"])
    assert is_test_only(["tests/a.py", "tests/b.py"])
    assert not is_test_only([])  # nothing changed is not "test-only"
    assert not is_test_only(["tests/a.py", "src/optionsr/x.py"])


def test_should_auto_merge_truth_table() -> None:
    # flag off -> never
    assert not should_auto_merge(["autonomy-test"], ["tests/a.py"], auto_merge_test=False)
    # flag on + label + test-only -> yes
    assert should_auto_merge(["autonomy-test"], ["tests/a.py"], auto_merge_test=True)
    # flag on + label + NON-test path -> no
    assert not should_auto_merge(["autonomy-test"], ["src/x.py"], auto_merge_test=True)
    # flag on, no label -> no
    assert not should_auto_merge([], ["tests/a.py"], auto_merge_test=True)


def test_label_violates_test_only() -> None:
    assert label_violates_test_only(["autonomy-test"], ["src/optionsr/x.py"])
    assert not label_violates_test_only(["autonomy-test"], ["tests/a.py"])
    assert not label_violates_test_only([], ["src/optionsr/x.py"])  # no label, no claim


def _enqueue(q: WorkOrderQueue, guild: str, created: str) -> WorkOrder:
    wo = WorkOrder(
        kind="bug_report", guild=guild, owner_lead=guild,  # type: ignore[arg-type]
        source_correlation_id="t", created_at=created,
    )
    q.enqueue(wo)
    return wo


def test_dispatch_once_fans_out_to_free_guilds(tmp_path: Path) -> None:
    # Use a dispatch that records (guild, id) and never really spawns.
    q = WorkOrderQueue(tmp_path / "q")
    a = _enqueue(q, "lead-a", "2026-06-09T01:00:00Z")
    p = _enqueue(q, "lead-platform", "2026-06-09T02:00:00Z")
    calls: list[tuple[str, str]] = []

    def fake_spawn(guild: str, wo_id: str, **kw: object) -> None:
        calls.append((guild, wo_id))
        return None

    ids = dispatch_once(
        q, worktree_root=tmp_path / "wt", dry_run=True,
        log_path=tmp_path / "dispatch.log", spawn=fake_spawn,
    )
    assert set(ids) == {a.id, p.id}
    assert ("lead-a", a.id) in calls and ("lead-platform", p.id) in calls
    assert (tmp_path / "dispatch.log").is_file()


def test_dispatch_skips_busy_guild(tmp_path: Path) -> None:
    from optionsr.agents.swarm.queue import DEFAULT_QUEUE_DIR

    q = WorkOrderQueue(tmp_path / "q")
    a = _enqueue(q, "lead-a", "2026-06-09T01:00:00Z")
    # Hold lead-a's guild lock -> it must be skipped.
    lock_dir = DEFAULT_QUEUE_DIR / "_locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    busy = lock_dir / "lead-a.lock"
    busy.write_text("held")
    try:
        ids = dispatch_once(
            q, worktree_root=tmp_path / "wt", dry_run=True,
            log_path=tmp_path / "d.log", spawn=lambda *a, **k: None,
        )
        assert a.id not in ids
    finally:
        busy.unlink()
