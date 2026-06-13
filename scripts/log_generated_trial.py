"""scripts/log_generated_trial.py — sole legal writer for
``optionsr_logs/generated_trial_manifest.json`` (LOCK-036, amends LOCK-035).

Generated-family counter context
--------------------------------
PR-GATE-GLOBAL-MULTIPLICITY (LOCK-035) introduced the generated-family trial
counter that floors a GENERATED edge's effective ``n_study`` (the DSR / minBTL
deflation). PR-GEN-MANIFEST-DURABILITY (LOCK-036) makes that counter durable on
the same footing as the global trial manifest (LOCK-011 / ``log_trial.py``):

* **sole writer** — this script is the only sanctioned writer; CI workflow
  ``generated_trial_manifest_guard.yml`` rejects any commit mutating the manifest
  without an ``X-Generated-Trial-Logged-By: log_generated_trial.py`` git trailer;
* **git-durable** — every increment is committed (with the trailer) and the local
  ``refs/heads/research-evidence`` ref is advanced and pushed, so the committed
  file travels with every clone and the Mac-mini redeploy;
* **monotonic, fail-closed** — the count is a non-decreasing high-water mark. A
  ``git reset --hard`` / fresh clone / drift that lowers the working-tree count
  below the committed high-water mark is REFUSED (this script) and HALTS the loop
  (read-before-gate, :func:`generated_manifest.check_not_regressed`), never a
  silent under-deflation.

The counting math (atomic write, aggregation rule, family-count-including) lives
in :mod:`optionsr.agents.research.generated_manifest`; this script adds the
durability (lock + high-water belt + commit + ref + push) and the CLI. It is the
SEPARATE counter from the global ``trial_manifest.json`` (LOCK-011) so curated
human trials never inflate the generated family.

Usage
-----
    python scripts/log_generated_trial.py --read
    python scripts/log_generated_trial.py --increment --grid-size 5 --edge-id EDGE-GEN-049-001 --cid CAMP-abc
    python scripts/log_generated_trial.py --history

Paths default to the repo's canonical locations; the ``OPTIONSRR_GENERATED_*``
environment overrides exist for hermetic tests (point them at a throwaway git
repo) and are resolved at call time.

LOCK reference
--------------
LOCK-036 (generated counter is git-durable, monotonic, fail-closed) — amends
LOCK-035 (the generated-family multiplicity deflation) — under LOCK-011's
sole-writer + evidence-ref durability pattern.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research import generated_manifest as gm

_DEFAULT_REPO_ROOT = Path(__file__).resolve().parent.parent
_TRAILER = "X-Generated-Trial-Logged-By: log_generated_trial.py"


# ---------------------------------------------------------------------------
# Path resolution (call-time, so OPTIONSRR_GENERATED_* test overrides apply)
# ---------------------------------------------------------------------------
def _repo_root() -> Path:
    return Path(os.environ.get("OPTIONSRR_GENERATED_REPO_ROOT", "").strip() or _DEFAULT_REPO_ROOT)


def _manifest_path() -> Path:
    override = os.environ.get("OPTIONSRR_GENERATED_MANIFEST", "").strip()
    if override:
        return Path(override)
    return _repo_root() / "optionsr_logs" / "generated_trial_manifest.json"


def _config_path() -> Path:
    override = os.environ.get("OPTIONSRR_GENERATED_CONFIG", "").strip()
    if override:
        return Path(override)
    return _repo_root() / "config" / "generated_multiplicity.yaml"


def _lock_path() -> Path:
    return Path(str(_manifest_path()) + ".lock")


# ---------------------------------------------------------------------------
# Locking (mirrors log_trial.py: threading lock for intra-process, fcntl flock
# for inter-process; degrades gracefully when fcntl is unavailable).
# ---------------------------------------------------------------------------
try:
    import fcntl as _fcntl

    _FLOCK_AVAILABLE = True
except ImportError:  # Windows
    _fcntl = None  # type: ignore[assignment]
    _FLOCK_AVAILABLE = False

_THREAD_LOCK = threading.Lock()


class _AdvisoryLock:
    """Serialise manifest writes across threads (threading.Lock) and processes
    (fcntl.flock on ``<manifest>.lock``); no-op flock layer when fcntl absent."""

    def __init__(self, lock_path: Path) -> None:
        self._lock_path = lock_path
        self._fh = None

    def __enter__(self) -> _AdvisoryLock:
        _THREAD_LOCK.acquire()
        if _FLOCK_AVAILABLE:
            self._lock_path.parent.mkdir(parents=True, exist_ok=True)
            self._fh = self._lock_path.open("w")
            _fcntl.flock(self._fh.fileno(), _fcntl.LOCK_EX)
        else:
            print(
                "warning: fcntl unavailable; skipping inter-process advisory lock "
                "(non-POSIX host).",
                file=sys.stderr,
            )
        return self

    def __exit__(self, *_: object) -> None:
        try:
            if self._fh is not None:
                _fcntl.flock(self._fh.fileno(), _fcntl.LOCK_UN)
                self._fh.close()
                self._fh = None
                try:
                    self._lock_path.unlink()
                except OSError:
                    pass
        finally:
            _THREAD_LOCK.release()


# ---------------------------------------------------------------------------
# Git helpers (durability: commit + evidence ref + push)
# ---------------------------------------------------------------------------
def _current_git_commit() -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(_repo_root()), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return ""


def _update_local_evidence_ref() -> None:
    """Advance the local ``refs/heads/research-evidence`` ref to HEAD.

    This LOCAL-ONLY ref survives a subsequent ``git reset --hard`` (reset only
    moves HEAD/its branch), so it is the primary witness for the high-water
    regression belt in :func:`generated_manifest.committed_high_water`.
    Best-effort — failure is swallowed (the remote push is belt-and-suspenders).
    """
    try:
        subprocess.run(
            ["git", "-C", str(_repo_root()), "update-ref", "refs/heads/research-evidence", "HEAD"],
            check=True,
            capture_output=True,
            timeout=10,
        )
    except (subprocess.CalledProcessError, OSError, subprocess.TimeoutExpired):
        pass


def _commit_manifest(new_count: int, cid: str) -> bool:
    """Commit just the manifest path with the sole-writer trailer. Best-effort.

    The blank line before the trailer is required for git to recognise it as a
    trailer (and for ``generated_trial_manifest_guard.yml`` to match it)."""
    root = _repo_root()
    try:
        manifest_relpath = str(_manifest_path().resolve().relative_to(root.resolve()))
    except ValueError:
        return False  # manifest is not under the repo root -> nothing to commit
    commit_msg = f"generated-trial: n={new_count} ({cid})\n\n{_TRAILER}"
    try:
        subprocess.run(
            ["git", "-C", str(root), "add", manifest_relpath],
            check=True,
            capture_output=True,
            timeout=15,
        )
        subprocess.run(
            ["git", "-C", str(root), "commit", "-m", commit_msg, "--", manifest_relpath],
            check=True,
            capture_output=True,
            timeout=15,
        )
        _update_local_evidence_ref()
        return True
    except (subprocess.CalledProcessError, OSError, subprocess.TimeoutExpired):
        return False


def _push_after_commit(cid: str) -> None:
    """Best-effort push to refs/heads/research-evidence (swallows all errors)."""
    try:
        from optionsr.lib.activity_log import _resolve_activity_root  # lazy import
        from optionsr.lib.persist import push_evidence_ref  # lazy import

        push_evidence_ref(
            repo_root=_repo_root(),
            activity_root=_resolve_activity_root(),
            correlation_id=cid,
        )
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
def _refuse_if_regressed() -> None:
    """Run the fail-closed high-water belt; exit 1 on a detected regression."""
    try:
        gm.check_not_regressed(_manifest_path(), repo_root=_repo_root())
    except gm.GeneratedManifestResetError as exc:
        print(f"REFUSE: {exc}", file=sys.stderr)
        sys.exit(1)


def cmd_read() -> int:
    with _AdvisoryLock(_lock_path()):
        _refuse_if_regressed()
        rule = gm.load_aggregation_rule(_config_path())
        count = gm.aggregate(gm.read_manifest(_manifest_path()), rule)
    print(count)
    return 0


def cmd_increment(*, grid_size: int, edge_id: str, cid: str) -> int:
    with _AdvisoryLock(_lock_path()):
        # Fail-closed belt BEFORE the write: a regressed working tree must not be
        # silently incremented forward from a stale (under-deflated) base.
        _refuse_if_regressed()
        new_count = gm.increment_manifest(
            _manifest_path(),
            grid_size=grid_size,
            now=datetime.now(UTC),
            edge_id=edge_id,
            correlation_id=cid,
            git_commit=_current_git_commit(),
            config_path=_config_path(),
        )
    print(new_count)
    print(_TRAILER, file=sys.stderr)  # trailer hint (mirrors log_trial.py)
    if _commit_manifest(new_count, cid):
        _push_after_commit(cid)
    return 0


def cmd_history() -> int:
    with _AdvisoryLock(_lock_path()):
        _refuse_if_regressed()
        history = gm.read_manifest(_manifest_path()).get("history", [])
    print(json.dumps(history, indent=2))
    return 0


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Sole legal writer for optionsr_logs/generated_trial_manifest.json "
            "(LOCK-036, amends LOCK-035). Git-durable, monotonic, fail-closed."
        )
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--read", action="store_true", help="Print the cumulative family count.")
    group.add_argument(
        "--increment",
        action="store_true",
        help=(
            "Atomically record an adjudicated generated campaign's configuration count, "
            "commit it with the sole-writer trailer, advance/push the evidence ref, and "
            "print the new cumulative family count. Refuses on a high-water regression."
        ),
    )
    group.add_argument("--history", action="store_true", help="Print the history array as JSON.")
    parser.add_argument(
        "--grid-size",
        type=int,
        default=1,
        help="The current generated campaign's configuration count (grid size; 1 single-threshold).",
    )
    parser.add_argument("--edge-id", default="", help="The generated edge id (provenance).")
    parser.add_argument(
        "--cid",
        default="manual",
        help="Correlation id (embedded in the commit message). The loop passes the cycle's CAMP- id.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.read:
        return cmd_read()
    if args.increment:
        if args.grid_size < 1:
            print("ABORT: --grid-size must be >= 1.", file=sys.stderr)
            return 2
        return cmd_increment(grid_size=args.grid_size, edge_id=args.edge_id, cid=args.cid)
    if args.history:
        return cmd_history()
    return 1  # pragma: no cover


if __name__ == "__main__":
    raise SystemExit(main())
