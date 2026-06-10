#!/usr/bin/env python
"""Operator utility: list and remove stale guild locks.

Stale locks are guild concurrency locks
(``optionsr_logs/work_orders/_locks/<guild>.lock``) that are either:

- older than the TTL (default 12 hours, env ``SWARM_LOCK_TTL_HOURS``), OR
- contain a recorded PID that is no longer alive on this host.

Usage
-----
Dry-run (default — safe to inspect):

    python scripts/swarm/clear_stale_locks.py

Apply (delete stale locks):

    python scripts/swarm/clear_stale_locks.py --apply

Custom lock directory and TTL:

    python scripts/swarm/clear_stale_locks.py --lock-dir path/to/_locks --ttl-hours 6 --apply

The five 0-byte Jun-9 locks left in the main checkout's
``optionsr_logs/work_orders/_locks/`` by a prior swarm run are the expected
input for this utility — run it with ``--apply`` once to clear them.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_LOCK_DIR = _REPO_ROOT / "optionsr_logs" / "work_orders" / "_locks"
_DEFAULT_TTL_HOURS = float(os.environ.get("SWARM_LOCK_TTL_HOURS", "12"))


def _check_stale(lock: Path, ttl_hours: float) -> tuple[bool, str]:
    """Return (is_stale, reason) for a guild lock file."""
    import json
    import time

    try:
        st = lock.stat()
    except FileNotFoundError:
        return False, "not found"

    age_hours = (time.time() - st.st_mtime) / 3600.0
    if age_hours > ttl_hours:
        return True, f"age {age_hours:.1f}h > TTL {ttl_hours}h"

    try:
        raw = lock.read_text(encoding="utf-8").strip()
        if raw:
            data = json.loads(raw)
            if isinstance(data, dict):
                pid_val = data.get("pid")
                pid = int(pid_val) if pid_val is not None else 0
                if pid > 0:
                    try:
                        os.kill(pid, 0)
                        return False, f"PID {pid} alive, age {age_hours:.2f}h"
                    except ProcessLookupError:
                        return True, f"PID {pid} dead"
                    except PermissionError:
                        return False, f"PID {pid} alive (permission denied), age {age_hours:.2f}h"
            # Non-dict valid JSON — fall through to age-only result below.
    except (ValueError, KeyError, OSError, json.JSONDecodeError):
        pass  # legacy empty / non-JSON — age-only already checked above

    return False, f"age {age_hours:.2f}h within TTL {ttl_hours}h"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="clear_stale_locks",
        description="List and optionally remove stale swarm guild locks.",
    )
    p.add_argument(
        "--lock-dir",
        type=Path,
        default=_DEFAULT_LOCK_DIR,
        help=f"Directory containing guild .lock files (default: {_DEFAULT_LOCK_DIR})",
    )
    p.add_argument(
        "--ttl-hours",
        type=float,
        default=_DEFAULT_TTL_HOURS,
        help=f"Locks older than this many hours are stale (default: {_DEFAULT_TTL_HOURS})",
    )
    p.add_argument(
        "--apply",
        action="store_true",
        default=False,
        help="Delete stale locks (default is dry-run; nothing is deleted without --apply)",
    )
    args = p.parse_args(argv)

    lock_dir: Path = args.lock_dir
    ttl_hours: float = args.ttl_hours
    apply: bool = args.apply

    if not lock_dir.is_dir():
        print(f"lock dir does not exist: {lock_dir}")
        return 0

    locks = sorted(lock_dir.glob("*.lock"))
    if not locks:
        print(f"no .lock files in {lock_dir}")
        return 0

    stale_count = 0
    for lock in locks:
        # Only inspect guild locks (e.g. lead-a.lock), not wo-<id>.lock claim locks.
        if lock.name.startswith("wo-"):
            continue
        is_stale, reason = _check_stale(lock, ttl_hours)
        status = "STALE" if is_stale else "OK   "
        print(f"  {status}  {lock.name}  ({reason})")
        if is_stale:
            stale_count += 1
            if apply:
                try:
                    lock.unlink(missing_ok=True)
                    print(f"         -> deleted {lock.name}")
                except OSError as exc:
                    print(f"         -> ERROR deleting {lock.name}: {exc}", file=sys.stderr)

    if stale_count == 0:
        print("no stale guild locks found")
    elif not apply:
        print(f"\n{stale_count} stale lock(s) found — re-run with --apply to delete")
    else:
        print(f"\n{stale_count} stale lock(s) deleted")

    return 0


if __name__ == "__main__":
    sys.exit(main())
