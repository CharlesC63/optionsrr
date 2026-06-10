"""Tests for scripts/swarm/clear_stale_locks.py (LOOP-HARDEN-039 Item 2)."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

# Make the script importable by inserting its parent on sys.path.
_SCRIPTS_SWARM = Path(__file__).resolve().parents[2] / "scripts" / "swarm"


def _import_clear_stale_locks():
    if str(_SCRIPTS_SWARM) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS_SWARM))
    import importlib

    return importlib.import_module("clear_stale_locks")


def _write_fresh_lock(lock_dir: Path, name: str) -> Path:
    lock = lock_dir / name
    lock.write_text(
        json.dumps(
            {"pid": os.getpid(), "started_at": "2026-06-10T00:00:00+00:00", "work_order_id": "t"}
        ),
        encoding="utf-8",
    )
    return lock


def _write_stale_lock(lock_dir: Path, name: str, age_seconds: int = 7200) -> Path:
    lock = lock_dir / name
    lock.write_text("", encoding="utf-8")
    stale_mtime = time.time() - age_seconds
    os.utime(lock, (stale_mtime, stale_mtime))
    return lock


# ---------------------------------------------------------------------------
# dry-run (default): reports stale locks but does NOT delete them
# ---------------------------------------------------------------------------


def test_dry_run_reports_stale_but_does_not_delete(tmp_path: Path) -> None:
    mod = _import_clear_stale_locks()
    lock_dir = tmp_path / "_locks"
    lock_dir.mkdir()
    stale = _write_stale_lock(lock_dir, "lead-a.lock", age_seconds=7200)

    # default: --apply not passed -> dry-run
    rc = mod.main(["--lock-dir", str(lock_dir), "--ttl-hours", "1"])
    assert rc == 0
    assert stale.exists(), "dry-run must not delete the stale lock"


def test_dry_run_does_not_delete_fresh_lock(tmp_path: Path) -> None:
    mod = _import_clear_stale_locks()
    lock_dir = tmp_path / "_locks"
    lock_dir.mkdir()
    fresh = _write_fresh_lock(lock_dir, "lead-b.lock")

    rc = mod.main(["--lock-dir", str(lock_dir), "--ttl-hours", "12"])
    assert rc == 0
    assert fresh.exists(), "dry-run must not delete a fresh lock"


# ---------------------------------------------------------------------------
# --apply: actually removes stale locks
# ---------------------------------------------------------------------------


def test_apply_removes_stale_lock(tmp_path: Path) -> None:
    mod = _import_clear_stale_locks()
    lock_dir = tmp_path / "_locks"
    lock_dir.mkdir()
    stale = _write_stale_lock(lock_dir, "lead-c.lock", age_seconds=7200)

    rc = mod.main(["--lock-dir", str(lock_dir), "--ttl-hours", "1", "--apply"])
    assert rc == 0
    assert not stale.exists(), "--apply must delete the stale lock"


def test_apply_leaves_fresh_lock(tmp_path: Path) -> None:
    mod = _import_clear_stale_locks()
    lock_dir = tmp_path / "_locks"
    lock_dir.mkdir()
    stale = _write_stale_lock(lock_dir, "lead-d.lock", age_seconds=7200)
    fresh = _write_fresh_lock(lock_dir, "lead-e.lock")

    rc = mod.main(["--lock-dir", str(lock_dir), "--ttl-hours", "1", "--apply"])
    assert rc == 0
    assert not stale.exists(), "--apply must delete the stale lock"
    assert fresh.exists(), "--apply must not delete the fresh lock"


def test_apply_skips_wo_claim_locks(tmp_path: Path) -> None:
    """work-order claim locks (wo-*.lock) must not be touched."""
    mod = _import_clear_stale_locks()
    lock_dir = tmp_path / "_locks"
    lock_dir.mkdir()
    claim = _write_stale_lock(lock_dir, "wo-abc123.lock", age_seconds=7200)

    rc = mod.main(["--lock-dir", str(lock_dir), "--ttl-hours", "1", "--apply"])
    assert rc == 0
    assert claim.exists(), "wo-*.lock claim locks must never be touched by clear_stale_locks"


def test_empty_lock_dir_exits_cleanly(tmp_path: Path) -> None:
    mod = _import_clear_stale_locks()
    lock_dir = tmp_path / "_locks"
    lock_dir.mkdir()

    rc = mod.main(["--lock-dir", str(lock_dir)])
    assert rc == 0


def test_missing_lock_dir_exits_cleanly(tmp_path: Path) -> None:
    mod = _import_clear_stale_locks()
    rc = mod.main(["--lock-dir", str(tmp_path / "nonexistent")])
    assert rc == 0
