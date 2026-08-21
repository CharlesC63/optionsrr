"""Preflight crash recovery for the standing research loop (P3.5).

The standing loop writes several kinds of durable local state before a cycle
reaches a clean terminal disposition.  A reboot / killed process can leave that
state half-owned by a dead tick.  This module performs the P3.5 preflight sweep
*before* a new armed tick starts:

- remove a stale cycle lock whose recorded PID is no longer alive;
- unstage preregistration markdown that was added to the git index but never
  committed;
- delete ``promo/*`` branches that have no GitHub PR at all.

Every cleanup is appended to ``optionsr_logs/research/CYCLES_LEDGER.md`` so the
operator can audit what the next tick repaired.  The full per-tick ledger is P3.2;
this module intentionally logs only crash-recovery / lock-skip events.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from optionsr.agents.research.cycle_ledger import CycleLedgerRow, append_cycle_ledger_row
from optionsr.lib.activity_log import log_activity

__all__ = [
    "CleanupEvent",
    "CrashRecoveryResult",
    "CycleLockLease",
    "preflight_crash_recovery",
]

RunGit = Callable[..., str]
RunGh = Callable[..., str]
PidAliveFn = Callable[[int], bool]

_TIMESTAMP_FMT = "%Y-%m-%dT%H:%M:%SZ"


@dataclass(frozen=True)
class CleanupEvent:
    """One P3.5 preflight cleanup / skip event."""

    event: str
    detail: str
    disposition: str = "CLEANED"


@dataclass
class CycleLockLease:
    """Owned cycle lock file, removed on normal cycle completion."""

    path: Path
    token: str
    released: bool = False

    def release(self) -> None:
        """Remove the lock only if it is still the lock this process wrote."""
        if self.released:
            return
        try:
            payload = _read_json_file(self.path)
            if payload.get("token") == self.token:
                self.path.unlink(missing_ok=True)
        except OSError:
            pass
        finally:
            self.released = True

    def __enter__(self) -> CycleLockLease:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.release()


@dataclass(frozen=True)
class CrashRecoveryResult:
    """Outcome of the preflight recovery sweep."""

    cid: str
    run_allowed: bool
    events: tuple[CleanupEvent, ...] = ()
    reason: str = ""
    lock: CycleLockLease | None = None


def _default_run_git(*args: str, cwd: Path) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def _default_run_gh(*args: str, cwd: Path) -> str:
    result = subprocess.run(
        ["gh", *args],
        cwd=str(cwd),
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def _pid_alive(pid: int) -> bool:
    """Return whether *pid* exists, without killing or interrupting it."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _utc_stamp() -> str:
    return datetime.now(UTC).strftime(_TIMESTAMP_FMT)


def _read_json_file(path: Path) -> dict[str, Any]:
    try:
        raw = path.read_text(encoding="utf-8").strip()
    except OSError:
        return {}
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # Legacy / manual lock shape: first token is often just a pid.
        token = raw.split()[0]
        try:
            return {"pid": int(token), "raw": raw}
        except ValueError:
            return {"raw": raw}
    return data if isinstance(data, dict) else {}


def _append_cycle_ledger(path: Path, *, cid: str, event: CleanupEvent) -> None:
    """Append one crash-recovery row to the shared P3.2 cycle ledger."""
    append_cycle_ledger_row(
        path,
        CycleLedgerRow(
            cid=cid,
            admits="",
            halts=1 if event.disposition == "SKIPPED_LOCKED" else 0,
            budget="",
            disposition=event.disposition,
            event=event.event,
            detail=event.detail,
        ),
    )


def _record_event(
    events: list[CleanupEvent],
    event: CleanupEvent,
    *,
    repo_root: Path,
    cycle_ledger_path: Path,
    activity_root: Path | None,
    cid: str,
    actor: str = "research_loop",
) -> None:
    events.append(event)
    _append_cycle_ledger(cycle_ledger_path, cid=cid, event=event)
    log_activity(
        "research.crash_recovery",
        domain="research",
        env="research",
        actor=actor,
        correlation_id=cid,
        activity_root=activity_root,
        cleanup_event=event.event,
        disposition=event.disposition,
        detail=event.detail,
        repo_root=str(repo_root),
    )


def _acquire_cycle_lock(
    lock_path: Path,
    *,
    events: list[CleanupEvent],
    repo_root: Path,
    cycle_ledger_path: Path,
    activity_root: Path | None,
    cid: str,
    pid_alive_fn: PidAliveFn,
    actor: str = "research_loop",
) -> tuple[CycleLockLease | None, str | None]:
    """Acquire the cycle lock, cleaning dead-pid stale state if needed.

    Returns ``(lease, None)`` when this process owns the lock, or
    ``(None, reason)`` when another live process owns it.
    """
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if lock_path.exists():
        payload = _read_json_file(lock_path)
        pid_raw = payload.get("pid")
        pid = int(pid_raw) if isinstance(pid_raw, int | str) and str(pid_raw).isdigit() else None
        if pid is not None and pid_alive_fn(pid):
            reason = f"cycle lock held by live pid {pid}: {lock_path}"
            _record_event(
                events,
                CleanupEvent("cycle_lock_active", reason, disposition="SKIPPED_LOCKED"),
                repo_root=repo_root,
                cycle_ledger_path=cycle_ledger_path,
                activity_root=activity_root,
                cid=cid,
                actor=actor,
            )
            return None, reason
        detail = f"removed stale cycle lock {lock_path}" + (
            f" (dead pid {pid})" if pid is not None else " (no live pid recorded)"
        )
        # TOCTOU fix (review wf_94d97615 confirmed major): between our read
        # of the stale payload and the removal, ANOTHER acquirer may have
        # cleaned the stale lock and O_EXCL-created its own LIVE lock at
        # this path — a blind unlink would destroy it and BOTH callers
        # would hold leases (fail-open in the mutual-exclusion seam). The
        # steal is made atomic: rename the path to a unique quarantine name
        # (only one racer can win the rename of a given inode), then VERIFY
        # the stolen file still carries the exact stale payload we read. A
        # mismatch means we stole a concurrently-created fresh lock:
        # restore it and refuse — fail closed, never fail open.
        steal_path = lock_path.with_name(f"{lock_path.name}.stale-{uuid.uuid4().hex[:8]}")
        try:
            os.rename(lock_path, steal_path)
        except OSError as exc:
            return None, f"cycle lock state changed during stale cleanup: {exc}"
        if _read_json_file(steal_path) != payload:
            try:
                os.rename(steal_path, lock_path)
            except OSError:
                # The path was re-created in the interim; the quarantined
                # copy stays behind for forensics. Still refuse.
                pass
            return None, f"cycle lock was replaced concurrently during stale cleanup: {lock_path}"
        try:
            steal_path.unlink()
        except OSError as exc:
            return None, f"unable to remove stale cycle lock {steal_path}: {exc}"
        _record_event(
            events,
            CleanupEvent("stale_cycle_lock_removed", detail),
            repo_root=repo_root,
            cycle_ledger_path=cycle_ledger_path,
            activity_root=activity_root,
            cid=cid,
            actor=actor,
        )

    token = uuid.uuid4().hex
    payload = {
        "pid": os.getpid(),
        "token": token,
        "hostname": socket.gethostname(),
        "started_at": _utc_stamp(),
        "cid": cid,
    }
    try:
        fd = os.open(lock_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        reason = f"cycle lock appeared concurrently: {lock_path}"
        _record_event(
            events,
            CleanupEvent("cycle_lock_active", reason, disposition="SKIPPED_LOCKED"),
            repo_root=repo_root,
            cycle_ledger_path=cycle_ledger_path,
            activity_root=activity_root,
            cid=cid,
            actor=actor,
        )
        return None, reason
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, sort_keys=True)
        fh.write("\n")
    return CycleLockLease(lock_path, token), None


def _cleanup_staged_preregs(
    *,
    repo_root: Path,
    cycle_ledger_path: Path,
    activity_root: Path | None,
    cid: str,
    events: list[CleanupEvent],
    run_git: RunGit,
) -> None:
    try:
        out = run_git(
            "diff",
            "--cached",
            "--name-only",
            "--",
            "optionsr_logs/research/prereg",
            cwd=repo_root,
        )
    except Exception as exc:
        _record_event(
            events,
            CleanupEvent(
                "staged_prereg_probe_failed",
                f"could not inspect staged prereg entries: {type(exc).__name__}: {exc}",
                disposition="WARN",
            ),
            repo_root=repo_root,
            cycle_ledger_path=cycle_ledger_path,
            activity_root=activity_root,
            cid=cid,
        )
        return
    paths = [
        line.strip()
        for line in out.splitlines()
        if line.strip().startswith("optionsr_logs/research/prereg/")
        and Path(line.strip()).name.startswith("PREREG-")
        and line.strip().endswith(".md")
    ]
    if not paths:
        return
    run_git("restore", "--staged", "--", *paths, cwd=repo_root)
    _record_event(
        events,
        CleanupEvent(
            "staged_prereg_unstaged",
            f"unstaged {len(paths)} prereg file(s): {', '.join(paths)}",
        ),
        repo_root=repo_root,
        cycle_ledger_path=cycle_ledger_path,
        activity_root=activity_root,
        cid=cid,
    )


def _parse_json_list(raw: str) -> list[Any]:
    data = json.loads(raw or "[]")
    return data if isinstance(data, list) else []


def _promo_branches(repo_root: Path, *, run_git: RunGit) -> tuple[set[str], set[str], str]:
    local_out = run_git(
        "for-each-ref", "--format=%(refname:short)", "refs/heads/promo", cwd=repo_root
    )
    remote_out = run_git(
        "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/promo", cwd=repo_root
    )
    current = run_git("branch", "--show-current", cwd=repo_root).strip()
    local = {line.strip() for line in local_out.splitlines() if line.strip().startswith("promo/")}
    remote = {
        line.strip().removeprefix("origin/")
        for line in remote_out.splitlines()
        if line.strip().startswith("origin/promo/")
    }
    return local, remote, current


def _branch_has_any_pr(repo_root: Path, branch: str, *, run_gh: RunGh) -> bool | None:
    try:
        out = run_gh(
            "pr",
            "list",
            "--head",
            branch,
            "--state",
            "all",
            "--json",
            "number,state,url",
            cwd=repo_root,
        )
        return bool(_parse_json_list(out))
    except Exception:
        return None


def _cleanup_orphan_promo_branches(
    *,
    repo_root: Path,
    cycle_ledger_path: Path,
    activity_root: Path | None,
    cid: str,
    events: list[CleanupEvent],
    run_git: RunGit,
    run_gh: RunGh,
) -> None:
    try:
        local, remote, current = _promo_branches(repo_root, run_git=run_git)
    except Exception as exc:
        _record_event(
            events,
            CleanupEvent(
                "promo_branch_probe_failed",
                f"could not inspect promo branches: {type(exc).__name__}: {exc}",
                disposition="WARN",
            ),
            repo_root=repo_root,
            cycle_ledger_path=cycle_ledger_path,
            activity_root=activity_root,
            cid=cid,
        )
        return

    for branch in sorted(local | remote):
        has_pr = _branch_has_any_pr(repo_root, branch, run_gh=run_gh)
        if has_pr is None:
            _record_event(
                events,
                CleanupEvent(
                    "promo_pr_probe_failed",
                    f"could not verify PR status for {branch}; branch left untouched",
                    disposition="WARN",
                ),
                repo_root=repo_root,
                cycle_ledger_path=cycle_ledger_path,
                activity_root=activity_root,
                cid=cid,
            )
            continue
        if has_pr:
            continue
        deleted: list[str] = []
        if branch in local:
            if branch == current:
                _record_event(
                    events,
                    CleanupEvent(
                        "promo_branch_current_skipped",
                        f"{branch} has no PR but is the current branch; left untouched",
                        disposition="WARN",
                    ),
                    repo_root=repo_root,
                    cycle_ledger_path=cycle_ledger_path,
                    activity_root=activity_root,
                    cid=cid,
                )
            else:
                run_git("branch", "-D", branch, cwd=repo_root)
                deleted.append("local")
        if branch in remote:
            run_git("push", "origin", "--delete", branch, cwd=repo_root)
            deleted.append("origin")
        if deleted:
            _record_event(
                events,
                CleanupEvent(
                    "orphan_promo_branch_deleted",
                    f"deleted {'+'.join(deleted)} branch {branch} (no GitHub PR found)",
                ),
                repo_root=repo_root,
                cycle_ledger_path=cycle_ledger_path,
                activity_root=activity_root,
                cid=cid,
            )


def acquire_dispatch_cycle_lock(
    *,
    lock_path: Path,
    repo_root: Path,
    cycle_ledger_path: Path,
    activity_root: Path | None = None,
    cid: str,
    pid_alive_fn: PidAliveFn = _pid_alive,
    actor: str = "backlog_dispatch_operator",
) -> tuple[CycleLockLease | None, str | None]:
    """Acquire the tick's cycle lock for an OPERATOR DISPATCH (audit
    wf_5fba81c9 follow-up: run_backlog_campaign held no lock, so the
    2026-08-20 transactional window needed an ad-hoc watcher to keep the
    22:00Z tick from racing a live dispatch).

    A thin public seam over the tick's own :func:`_acquire_cycle_lock` —
    identical semantics in both directions: a lock held by a live pid
    refuses THIS dispatch (``(None, reason)``, SKIPPED_LOCKED disclosed on
    the cycle ledger exactly as a tick's refusal is); a stale dead-pid lock
    is cleaned and acquired; release is token-checked (never clobbers a
    lock some other process re-wrote). No cleanup sweeps run here — those
    are tick preflight territory (:func:`preflight_crash_recovery`).
    """
    events: list[CleanupEvent] = []
    return _acquire_cycle_lock(
        Path(lock_path),
        events=events,
        repo_root=Path(repo_root),
        cycle_ledger_path=Path(cycle_ledger_path),
        activity_root=activity_root,
        cid=cid,
        pid_alive_fn=pid_alive_fn,
        actor=actor,
    )


def preflight_crash_recovery(
    *,
    repo_root: Path,
    research_dir: Path,
    cycle_lock_path: Path | None = None,
    cycle_ledger_path: Path | None = None,
    activity_root: Path | None = None,
    run_git: RunGit = _default_run_git,
    run_gh: RunGh = _default_run_gh,
    pid_alive_fn: PidAliveFn = _pid_alive,
    cid: str | None = None,
) -> CrashRecoveryResult:
    """Run P3.5 preflight recovery and acquire the cycle lock.

    The function is conservative: inability to query GitHub leaves promo branches
    untouched, while a live cycle lock prevents this tick from running.  It does
    not stage or commit anything.
    """
    repo = Path(repo_root)
    research = Path(research_dir)
    recovery_cid = cid or f"RECOVERY-{uuid.uuid4().hex[:12]}"
    ledger = cycle_ledger_path or research / "CYCLES_LEDGER.md"
    lock_path = cycle_lock_path or research / "CYCLE.lock"
    events: list[CleanupEvent] = []

    lease, reason = _acquire_cycle_lock(
        lock_path,
        events=events,
        repo_root=repo,
        cycle_ledger_path=ledger,
        activity_root=activity_root,
        cid=recovery_cid,
        pid_alive_fn=pid_alive_fn,
    )
    if lease is None:
        return CrashRecoveryResult(
            cid=recovery_cid,
            run_allowed=False,
            events=tuple(events),
            reason=reason or "cycle lock unavailable",
            lock=None,
        )

    try:
        _cleanup_staged_preregs(
            repo_root=repo,
            cycle_ledger_path=ledger,
            activity_root=activity_root,
            cid=recovery_cid,
            events=events,
            run_git=run_git,
        )
        _cleanup_orphan_promo_branches(
            repo_root=repo,
            cycle_ledger_path=ledger,
            activity_root=activity_root,
            cid=recovery_cid,
            events=events,
            run_git=run_git,
            run_gh=run_gh,
        )
    except Exception:
        # A partially acquired lock must not strand the next run if recovery
        # itself crashes before the actual cycle starts.
        lease.release()
        raise

    return CrashRecoveryResult(
        cid=recovery_cid,
        run_allowed=True,
        events=tuple(events),
        lock=lease,
    )
