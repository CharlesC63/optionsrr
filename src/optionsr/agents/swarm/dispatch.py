"""CLI: the swarm dispatcher.

Polls the WorkOrder queue and spawns a Lead for each unclaimed order whose guild
is free (≤ 1 Lead per guild). Everything is logged to
``optionsr_logs/swarm/dispatch.log``.

    python -m optionsr.agents.swarm.dispatch [--once] [--dry-run] [--auto-merge-test]

A1.5 — autonomy-test merge fast path: with ``--auto-merge-test``, a PR labelled
``autonomy-test`` (and touching test paths ONLY) may be squash-merged after CI
passes. The label is gate-only; :func:`label_violates_test_only` powers a CI
check that rejects it on any PR touching non-test paths. Default (no flag):
operator merges everything.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from collections.abc import Callable
from pathlib import Path

from optionsr.agents.swarm.launcher import GuildBusyError, LeadInvocation, spawn_lead
from optionsr.agents.swarm.queue import WorkOrderQueue
from optionsr.agents.swarm.work_order import GUILDS

__all__ = [
    "AUTONOMY_TEST_LABEL",
    "dispatch_once",
    "is_test_only",
    "label_violates_test_only",
    "should_auto_merge",
]

AUTONOMY_TEST_LABEL = "autonomy-test"
_DISPATCH_LOG = Path("optionsr_logs/swarm/dispatch.log")

# Paths a PR may touch while still counting as "test-only" for the autonomy-test
# label. Deliberately narrow — orchestration/test scaffolding, never product code.
_TEST_PREFIXES = ("tests/",)

# Guild lock TTL: a lock older than this (in hours) is considered stale regardless
# of PID liveness. Overridable via SWARM_LOCK_TTL_HOURS env var.
_DEFAULT_LOCK_TTL_HOURS = 12
_LOCK_TTL_HOURS = float(os.environ.get("SWARM_LOCK_TTL_HOURS", str(_DEFAULT_LOCK_TTL_HOURS)))


def is_test_only(paths: list[str]) -> bool:
    """True iff every changed path is under a test prefix (and there is ≥1)."""
    cleaned = [p.strip() for p in paths if p.strip()]
    return bool(cleaned) and all(p.startswith(_TEST_PREFIXES) for p in cleaned)


def label_violates_test_only(labels: list[str], changed_paths: list[str]) -> bool:
    """True iff the autonomy-test label is present BUT the PR touches non-test
    paths — the abuse the CI guard rejects."""
    return AUTONOMY_TEST_LABEL in labels and not is_test_only(changed_paths)


def should_auto_merge(
    labels: list[str], changed_paths: list[str], *, auto_merge_test: bool
) -> bool:
    """Auto-merge a PR only when the flag is on, it carries the autonomy-test
    label, and it touches test paths ONLY. Conservative by construction."""
    return auto_merge_test and AUTONOMY_TEST_LABEL in labels and is_test_only(changed_paths)


def _log(line: str, log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(line.rstrip("\n") + "\n")


def _is_stale_lock(lock: Path, ttl_hours: float) -> bool:
    """Return True if the guild lock at *lock* is stale.

    A lock is stale when EITHER:
    - Its mtime is older than *ttl_hours*, OR
    - It contains JSON with a ``pid`` key whose process is dead on this host
      (``os.kill(pid, 0)`` raises ``ProcessLookupError``).

    Legacy 0-byte / non-JSON locks fall back to mtime-only staleness check.
    """
    try:
        st = lock.stat()
    except FileNotFoundError:
        return False  # already gone

    age_hours = (time.time() - st.st_mtime) / 3600.0
    if age_hours > ttl_hours:
        return True

    # Try PID liveness check from lock content.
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
                        # Process exists — not stale by PID.
                        return False
                    except ProcessLookupError:
                        # PID is dead: stale.
                        return True
                    except PermissionError:
                        # Process alive but owned by another user.
                        return False
            # Non-dict valid JSON (bare number, list, etc.) — fall through to
            # age-only result below (legacy / foreign lock format).
    except (ValueError, KeyError, OSError, json.JSONDecodeError):
        # Empty file, non-JSON content, or read error — age-only check already done.
        pass

    return False


def _guild_busy(
    guild: str,
    lock_dir: Path,
    *,
    ttl_hours: float = _LOCK_TTL_HOURS,
    log_path: Path = _DISPATCH_LOG,
) -> bool:
    """Return True iff a live guild lock exists for *guild*.

    Stale locks (TTL-expired or dead PID) are removed and reported free.
    Emits ``swarm.stale_lock_cleared`` to the activity ledger when reaping.
    """
    lock = lock_dir / f"{guild}.lock"
    if not lock.exists():
        return False

    if _is_stale_lock(lock, ttl_hours):
        try:
            lock.unlink(missing_ok=True)
        except OSError:
            pass
        _log(f"swarm.stale_lock_cleared: reaped stale lock {lock}", log_path)
        try:
            from optionsr.lib.activity_log import log_activity

            log_activity(
                "swarm.stale_lock_cleared",
                domain="swarm",
                env="swarm",
                actor="dispatcher",
                correlation_id=guild,
                guild=guild,
                lock_path=str(lock),
            )
        except Exception:  # pragma: no cover — activity_log never raises but guard import
            pass
        return False

    return True


def dispatch_once(
    queue: WorkOrderQueue | None = None,
    *,
    worktree_root: Path = Path("worktrees"),
    dry_run: bool = False,
    log_path: Path = _DISPATCH_LOG,
    now: str = "",
    spawn: Callable[..., object] = spawn_lead,
) -> list[str]:
    """One dispatch pass: for each free guild, claim+spawn its oldest queued order.

    Returns the list of work-order ids dispatched (or, in ``dry_run``, planned).
    """
    q = queue if queue is not None else WorkOrderQueue()
    # Scope lock_dir to the injected queue's root so tests using tmp_path queues
    # never collide with real repo locks and the real dispatcher never checks a
    # stale cwd-relative path.  Access via q.root / '_locks' so dispatch.py
    # has no dependency on a public lock_dir property outside its allowed surface.
    lock_dir = q.root / "_locks"
    dispatched: list[str] = []
    for guild in GUILDS:
        if _guild_busy(guild, lock_dir, log_path=log_path):
            continue
        wo = q.peek(guild)
        if wo is None:
            continue
        try:
            result = spawn(guild, wo.id, worktree_root=worktree_root, queue=q, dry_run=dry_run)
        except GuildBusyError:
            continue
        dispatched.append(wo.id)
        if dry_run and isinstance(result, LeadInvocation):
            _log(f"{now} DRY dispatch {guild} {wo.id}: {result.command_preview()}", log_path)
        else:
            _log(f"{now} dispatch {guild} {wo.id}", log_path)
    return dispatched


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="optionsr.agents.swarm.dispatch")
    p.add_argument("--once", action="store_true", help="run a single pass and exit")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument(
        "--auto-merge-test",
        action="store_true",
        help="A1.5: squash-merge autonomy-test-labelled, test-only PRs after CI",
    )
    p.add_argument("--interval", type=float, default=30.0, help="poll seconds (continuous mode)")
    p.add_argument("--worktree-root", default="worktrees", type=Path)
    args = p.parse_args(argv)

    if args.auto_merge_test:
        _log("auto-merge-test ENABLED (autonomy-test, test-only PRs only)", _DISPATCH_LOG)

    if args.once:
        ids = dispatch_once(worktree_root=args.worktree_root, dry_run=args.dry_run)
        print(f"dispatched {len(ids)} work order(s): {ids}")
        return 0

    while True:  # pragma: no cover - continuous loop
        dispatch_once(worktree_root=args.worktree_root, dry_run=args.dry_run)
        time.sleep(args.interval)


if __name__ == "__main__":  # pragma: no cover - CLI entrypoint
    raise SystemExit(main())
