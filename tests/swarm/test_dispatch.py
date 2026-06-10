"""Hermetic tests for the dispatcher + autonomy-test merge gating (A1.3 / A1.5).

LOOP-HARDEN-039 additions: TTL staleness, dead-PID liveness, queue-scoped lock
dir, legacy empty-file age-only check.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest

from optionsr.agents.swarm.dispatch import (
    _guild_busy,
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
        kind="bug_report",
        guild=guild,
        owner_lead=guild,  # type: ignore[arg-type]
        source_correlation_id="t",
        created_at=created,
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
        q,
        worktree_root=tmp_path / "wt",
        dry_run=True,
        log_path=tmp_path / "dispatch.log",
        spawn=fake_spawn,
    )
    assert set(ids) == {a.id, p.id}
    assert ("lead-a", a.id) in calls and ("lead-platform", p.id) in calls
    assert (tmp_path / "dispatch.log").is_file()


def test_dispatch_skips_busy_guild(tmp_path: Path) -> None:
    """A fresh guild lock (live PID, recent mtime) must block dispatch."""
    q = WorkOrderQueue(tmp_path / "q")
    a = _enqueue(q, "lead-a", "2026-06-09T01:00:00Z")

    # Write a fresh JSON lock with the current process PID — guaranteed alive.
    lock_dir = q.root / "_locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    busy = lock_dir / "lead-a.lock"
    busy.write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "started_at": "2026-06-10T00:00:00+00:00",
                "work_order_id": "test",
            }
        ),
        encoding="utf-8",
    )

    ids = dispatch_once(
        q,
        worktree_root=tmp_path / "wt",
        dry_run=True,
        log_path=tmp_path / "d.log",
        spawn=lambda *a, **k: None,
    )
    assert a.id not in ids


# ---------------------------------------------------------------------------
# LOOP-HARDEN-039: TTL + liveness + queue-scoped lock dir tests
# ---------------------------------------------------------------------------


def test_stale_lock_by_age_is_reaped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A lock older than TTL must be reaped and the guild reported free."""
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "activity"))
    lock_dir = tmp_path / "_locks"
    lock_dir.mkdir()
    lock = lock_dir / "lead-a.lock"
    lock.write_text("", encoding="utf-8")

    # Age the lock beyond the TTL (0.01 hours = 36 seconds in the past suffices
    # when we set a TTL of 0.0001 hours = ~0.36 seconds).
    stale_mtime = time.time() - 3600  # 1 hour ago
    os.utime(lock, (stale_mtime, stale_mtime))

    busy = _guild_busy("lead-a", lock_dir, ttl_hours=0.5, log_path=tmp_path / "d.log")
    assert busy is False
    assert not lock.exists(), "stale lock should have been removed"


def test_stale_lock_by_dead_pid_is_reaped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A lock whose recorded PID is dead must be reaped (PID liveness check)."""
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "activity"))
    lock_dir = tmp_path / "_locks"
    lock_dir.mkdir()
    lock = lock_dir / "lead-b.lock"

    # Spawn a process, wait for it to exit, reuse its (now dead) PID.
    proc = __import__("subprocess").run([sys.executable, "-c", "pass"], capture_output=True)
    dead_pid = proc.returncode  # returncode is not the PID; use a known dead pid
    # Use a reliably dead PID: PID 1 is init (PermissionError=alive), so use
    # a large unlikely PID or spawn+wait pattern.
    import subprocess

    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    dead_pid = p.pid  # process is now dead

    lock.write_text(
        json.dumps(
            {
                "pid": dead_pid,
                "started_at": "2026-06-09T00:00:00+00:00",
                "work_order_id": "wo-test",
            }
        ),
        encoding="utf-8",
    )

    busy = _guild_busy("lead-b", lock_dir, ttl_hours=24.0, log_path=tmp_path / "d.log")
    assert busy is False
    assert not lock.exists(), "dead-PID lock should have been removed"


def test_fresh_lock_with_live_pid_is_busy(tmp_path: Path) -> None:
    """A fresh lock with a live PID must report the guild as busy."""
    lock_dir = tmp_path / "_locks"
    lock_dir.mkdir()
    lock = lock_dir / "lead-c.lock"
    lock.write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "started_at": "2026-06-10T00:00:00+00:00",
                "work_order_id": "wo-live",
            }
        ),
        encoding="utf-8",
    )

    busy = _guild_busy("lead-c", lock_dir, ttl_hours=12.0, log_path=tmp_path / "d.log")
    assert busy is True


def test_legacy_empty_lock_within_ttl_is_busy(tmp_path: Path) -> None:
    """A 0-byte legacy lock whose mtime is within TTL must still block dispatch."""
    lock_dir = tmp_path / "_locks"
    lock_dir.mkdir()
    lock = lock_dir / "lead-d.lock"
    lock.write_text("", encoding="utf-8")
    # mtime is effectively now — well within 12h TTL.

    busy = _guild_busy("lead-d", lock_dir, ttl_hours=12.0, log_path=tmp_path / "d.log")
    assert busy is True


def test_legacy_empty_lock_beyond_ttl_is_reaped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A 0-byte legacy lock older than TTL must be reaped (age-only path)."""
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "activity"))
    lock_dir = tmp_path / "_locks"
    lock_dir.mkdir()
    lock = lock_dir / "lead-e.lock"
    lock.write_text("", encoding="utf-8")
    stale_mtime = time.time() - 7200  # 2 hours ago
    os.utime(lock, (stale_mtime, stale_mtime))

    busy = _guild_busy("lead-e", lock_dir, ttl_hours=1.0, log_path=tmp_path / "d.log")
    assert busy is False
    assert not lock.exists()


def test_injected_queue_dir_scoping(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """dispatch_once must use the injected queue's lock_dir, not DEFAULT_QUEUE_DIR.

    We chdir to tmp_path so that the relative DEFAULT_QUEUE_DIR resolves under
    tmp_path rather than the real repo root — the test never touches real repo dirs.
    """
    monkeypatch.chdir(tmp_path)
    q = WorkOrderQueue(tmp_path / "q")
    a = _enqueue(q, "lead-a", "2026-06-09T01:00:00Z")

    # Write a fresh live-PID lock under the cwd-relative DEFAULT_QUEUE_DIR/_locks —
    # this simulates a leftover real lock.  If dispatch_once were to use that dir
    # instead of q.lock_dir, lead-a would be skipped.
    from optionsr.agents.swarm.queue import DEFAULT_QUEUE_DIR

    shadow_lock_dir = tmp_path / DEFAULT_QUEUE_DIR / "_locks"
    shadow_lock_dir.mkdir(parents=True, exist_ok=True)
    shadow_lock = shadow_lock_dir / "lead-a.lock"
    shadow_lock.write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "started_at": "2026-06-10T00:00:00+00:00",
                "work_order_id": "shadow",
            }
        ),
        encoding="utf-8",
    )

    calls: list[str] = []
    ids = dispatch_once(
        q,
        worktree_root=tmp_path / "wt",
        dry_run=True,
        log_path=tmp_path / "d.log",
        spawn=lambda guild, wo_id, **kw: calls.append(guild) or None,
    )
    # The injected queue's lock_dir (tmp_path/q/_locks) has no lock for lead-a,
    # so dispatch must proceed and include a.id.
    assert a.id in ids, "dispatch should use injected queue lock dir, not DEFAULT_QUEUE_DIR"
