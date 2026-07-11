"""scripts/log_trial.py — sole legal writer for ``optionsr_logs/trial_manifest.json``.

Trial-counter context
---------------------
OptionsRR assigns each sleeve backtest a globally-unique trial number ``N``.
``N`` is used in the DSR (Deflated Sharpe Ratio) formula in
``src/optionsr/lib/afml/dsr.py`` to penalise multi-testing; without an honest
``N`` any DSR computation is invalid.

This script is the **only** allowed writer.  No sleeve, no notebook, no human
may increment or rewrite the manifest directly.  CI workflow
``trial_manifest_guard.yml`` rejects any commit mutating the manifest file
without an ``X-Trial-Logged-By: log_trial.py`` git trailer.

Canonical manifest path
-----------------------
``optionsr_logs/trial_manifest.json`` (Manual §5 line 906).

Schema
------
    {
      "n": <int>,                                    # current trial count
      "history": [                                   # append-only audit log
        {
          "n": <int>,                                # N after this increment
          "ts": "<ISO-8601 UTC>",                    # timestamp
          "git_commit": "<SHA or 'unknown'>",        # HEAD at increment time
          "caller": "<argv[0] or 'unknown'>"         # calling process name
        },
        ...
      ]
    }

Usage
-----
    # Read current N (initialises manifest to n=0 if absent):
    python scripts/log_trial.py --read

    # Atomically increment N and print the new value:
    python scripts/log_trial.py --increment

    # Atomically increment N with a correlation id (for cycle traceability):
    python scripts/log_trial.py --increment --cid CAMP-abc123

    # Print the full history array as JSON:
    python scripts/log_trial.py --history

Atomic-increment guarantee
--------------------------
``--increment`` uses a two-layer locking strategy:

1. ``threading.Lock`` — serialises concurrent callers within the same Python
   process.  ``fcntl.flock`` is per-process on POSIX (threads within one
   process share the lock owner), so the threading lock fills that gap.
2. ``fcntl.flock(LOCK_EX)`` on ``<manifest>.lock`` — serialises independent
   processes (e.g. two CLI invocations from separate shells).  Advisory only;
   not available on Windows (skipped with a warning if ``fcntl`` is absent).

The write itself uses: tempfile (``os.mkstemp``) → ``os.replace`` (atomic on
POSIX) so the manifest file is never partially written.

HEAD-ancestry guard
-------------------
Before any increment write, ``--increment`` checks that the last history
entry's ``git_commit`` is an ancestor of the current HEAD.  If HEAD has been
rewound past a counted trial, the script refuses with a clear reconciliation
message and exits non-zero without writing.  This check is performed inside
the advisory lock.

A regression belt is also applied: the maximum ``n`` seen across all durable
refs (``HEAD``, local ``refs/heads/research-evidence``,
``origin/research-evidence``) must not exceed the working-tree manifest's
``n``.  After a ``git reset --hard``, HEAD is rewound but the local
``refs/heads/research-evidence`` ref (updated by every successful commit) still
points at the most-recent trial commit — so the belt correctly catches the
canonical S2-V6 attack (reset rewinds HEAD + working-tree file together).

Graceful tolerances: empty history, ``git_commit == 'unknown'``, and git
unavailability all allow the increment to proceed.

Durability: increment commits
------------------------------
After a successful manifest write, ``--increment`` attempts to:

1. Commit just the manifest path into git (message ``'trial: n=<N> (<cid>)'``
   + the required ``X-Trial-Logged-By: log_trial.py`` trailer).
2. Update the local ``refs/heads/research-evidence`` ref to point at the new
   HEAD via ``git update-ref`` — this ref survives ``git reset --hard`` and is
   the primary witness for the regression belt (see above).
3. Push HEAD to ``refs/heads/research-evidence`` via
   ``optionsr.lib.persist.push_evidence_ref`` (lazy import) for off-machine
   durability.

All three operations are best-effort:

- A commit failure emits a ``persist.trial_commit_failed`` ledger event (if
  ``optionsr.lib.activity_log`` is importable) and continues to exit 0 — the
  increment itself succeeded; durability is best-effort.
- A push failure is already swallowed and ledgered inside
  ``persist.push_evidence_ref``.

LOCK reference
--------------
LOCK-011 (``optionsr_logs/trial_manifest.json`` is the trial counter;
``scripts/log_trial.py`` is the sole legal writer; atomic-increment semantics;
schema; N is monotonic).
LOCK-001 (three-group invariants — Infra owns this script).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
from datetime import UTC, datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = REPO_ROOT / "optionsr_logs" / "trial_manifest.json"
LOCK_PATH = Path(str(MANIFEST_PATH) + ".lock")

# Initial manifest written when the file does not yet exist.
_INITIAL_MANIFEST: dict[str, object] = {"n": 0, "history": []}

# ---------------------------------------------------------------------------
# Locking
# ---------------------------------------------------------------------------

try:
    import fcntl as _fcntl

    _FLOCK_AVAILABLE = True
except ImportError:  # Windows
    _fcntl = None  # type: ignore[assignment]
    _FLOCK_AVAILABLE = False

# Intra-process threading lock guards concurrent callers within one Python
# process.  fcntl.flock is per-process on POSIX (threads within the same
# process share the lock owner); this threading.Lock fills that gap.
_THREAD_LOCK = threading.Lock()


class _AdvisoryLock:
    """Context manager that serialises manifest writes.

    Two-layer locking:
    1. ``threading.Lock`` — prevents races between threads in the same process
       (``fcntl.flock`` is per-process on POSIX, so threads would not be
       mutually excluded by flock alone).
    2. ``fcntl.flock(LOCK_EX)`` on ``<manifest>.lock`` — prevents races
       between independent processes (e.g. two concurrent CLI invocations from
       separate shell sessions).

    Falls back gracefully when ``fcntl`` is unavailable (Windows / some CI
    environments) — the threading lock still protects intra-process callers.
    """

    def __init__(self, lock_path: Path) -> None:
        self._lock_path = lock_path
        self._fh = None

    def __enter__(self) -> _AdvisoryLock:
        # Layer 1: intra-process (thread-safe).
        _THREAD_LOCK.acquire()
        # Layer 2: inter-process (advisory, POSIX only).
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
                # Best-effort removal of the .lock file; ignore if already gone.
                try:
                    self._lock_path.unlink()
                except OSError:
                    pass
        finally:
            _THREAD_LOCK.release()


# ---------------------------------------------------------------------------
# Manifest I/O
# ---------------------------------------------------------------------------


def _load_manifest() -> dict[str, object]:
    """Read and return the manifest dict.

    If the file does not exist, writes the initial manifest and returns it.
    Raises ``SystemExit(1)`` on JSON parse errors.
    """
    if not MANIFEST_PATH.exists():
        _write_manifest_atomic(_INITIAL_MANIFEST)
        return dict(_INITIAL_MANIFEST)

    try:
        with MANIFEST_PATH.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        print(
            f"ABORT: {MANIFEST_PATH} contains invalid JSON: {exc}",
            file=sys.stderr,
        )
        sys.exit(1)

    if not isinstance(data, dict):
        print(
            f"ABORT: {MANIFEST_PATH} top-level must be a JSON object.",
            file=sys.stderr,
        )
        sys.exit(1)

    return data


def _write_manifest_atomic(data: dict[str, object]) -> None:
    """Write *data* to the manifest atomically via tempfile + ``os.replace``."""
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        dir=MANIFEST_PATH.parent,
        prefix=".trial_manifest_tmp_",
        suffix=".json",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
            fh.write("\n")  # POSIX trailing newline
        os.replace(tmp_path, MANIFEST_PATH)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Git helpers
# ---------------------------------------------------------------------------


def _current_git_commit() -> str:
    """Return the current HEAD SHA, or ``'unknown'`` if git is unavailable."""
    try:
        result = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "unknown"


def _is_git_ancestor(ancestor: str, descendant: str) -> bool | None:
    """Return True if *ancestor* is an ancestor of *descendant*, False if not.

    Returns ``None`` if git is unavailable or the check fails (caller must
    treat ``None`` as "tolerate, proceed").
    """
    try:
        result = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "merge-base", "--is-ancestor", ancestor, descendant],
            capture_output=True,
            timeout=5,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return None


def _manifest_n_from_ref(ref: str) -> int | None:
    """Return the ``n`` value from the manifest committed on *ref*.

    Returns ``None`` if git is unavailable, the ref does not exist, or the
    manifest cannot be parsed from that ref.
    """
    try:
        manifest_relpath = str(MANIFEST_PATH.relative_to(REPO_ROOT))
        result = subprocess.run(
            [
                "git",
                "-C",
                str(REPO_ROOT),
                "show",
                f"{ref}:{manifest_relpath}",
            ],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode != 0:
            return None
        data = json.loads(result.stdout)
        if isinstance(data, dict) and isinstance(data.get("n"), int):
            return int(data["n"])
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, ValueError):
        pass
    return None


def _committed_manifest_n() -> int | None:
    """Return the maximum ``n`` seen across all durable refs.

    Checks ``HEAD``, the local ``refs/heads/research-evidence`` ref, and
    ``origin/research-evidence`` (remote-tracking, no network fetch).

    After ``git reset --hard`` HEAD is rewound, but the local
    ``refs/heads/research-evidence`` ref (updated by :func:`_update_local_evidence_ref`
    after every successful commit) still points at the most-recent trial commit.
    Taking the maximum across refs means a hard reset cannot silently hide a
    counted increment.

    Returns the maximum ``n`` found, or ``None`` if no ref yields a parseable
    manifest.
    """
    candidate_refs = [
        "HEAD",
        "refs/heads/research-evidence",
        "origin/research-evidence",
    ]
    max_n: int | None = None
    for ref in candidate_refs:
        n = _manifest_n_from_ref(ref)
        if n is not None:
            if max_n is None or n > max_n:
                max_n = n
    return max_n


def _update_local_evidence_ref(cid: str) -> None:
    """Update the local ``refs/heads/research-evidence`` to point at HEAD.

    This is a LOCAL-ONLY ref update (no network call) that runs after every
    successful :func:`_commit_manifest`.  It ensures the evidence ref survives
    a subsequent ``git reset --hard``, because ``reset --hard`` only moves
    ``HEAD`` (and the branch it points at), not arbitrary named refs.

    Failure is silently swallowed — this is belt-and-suspenders durability on
    top of the remote push in :func:`_push_after_commit`.
    """
    try:
        subprocess.run(
            [
                "git",
                "-C",
                str(REPO_ROOT),
                "update-ref",
                "refs/heads/research-evidence",
                "HEAD",
            ],
            check=True,
            capture_output=True,
            timeout=10,
        )
    except (subprocess.CalledProcessError, OSError, subprocess.TimeoutExpired):
        pass  # best-effort; the remote push is the primary durability mechanism


def _check_ancestry_or_refuse(history: list[object], current_n: int) -> None:
    """Verify that the manifest has not been rewound past a counted trial.

    Two checks (both inside the advisory lock, before any write):

    1. **Ancestry check**: the last history entry's ``git_commit`` must be a
       reachable ancestor of current HEAD — or, failing that, reachable from a
       durable evidence ref (``refs/heads/research-evidence`` /
       ``origin/research-evidence``): squash-merges orphan session SHAs, so a
       manifest restored from the evidence belt is valid even though its last
       commit never joined main's lineage.  A commit reachable from nowhere
       durable refuses (a true reset past a counted trial).

    2. **Regression belt**: the maximum ``n`` seen across all durable refs
       (``HEAD``, ``refs/heads/research-evidence``, ``origin/research-evidence``)
       must not exceed the current working-tree ``n``.  After a ``git reset
       --hard``, HEAD is rewound but the local ``refs/heads/research-evidence``
       ref (updated by :func:`_update_local_evidence_ref` after every successful
       commit) still points at the most-recent trial commit — so the regression
       belt correctly detects the S2-V6 working-tree-revert signature even when
       HEAD has been rewound together with the manifest file.

    Graceful tolerances (proceed without refusing):
    - Empty history.
    - Last entry's ``git_commit`` is ``'unknown'``.
    - Git unavailable (``_is_git_ancestor`` returns ``None``).
    - All checked refs yield no parseable manifest.
    """
    # Regression belt: max committed n across all durable refs > working-tree n
    # -> revert signature (includes canonical git reset --hard scenario).
    committed_n = _committed_manifest_n()
    if committed_n is not None and committed_n > current_n:
        print(
            f"REFUSE: working-tree manifest n={current_n} is less than HEAD-committed "
            f"n={committed_n}.  This is the S2-V6 working-tree-revert signature — the "
            f"manifest file on disk has been reset to a stale state.\n"
            f"\nReconciliation steps:\n"
            f"  1. Inspect refs/heads/research-evidence (origin) for the lost increments:\n"
            f"       git fetch origin refs/heads/research-evidence:refs/heads/research-evidence\n"
            f"       git log research-evidence -- optionsr_logs/trial_manifest.json\n"
            f"  2. Restore the correct manifest from the evidence branch:\n"
            f"       git show research-evidence:optionsr_logs/trial_manifest.json "
            f"> optionsr_logs/trial_manifest.json\n"
            f"  3. Re-run the increment once the manifest is in the correct state.",
            file=sys.stderr,
        )
        sys.exit(1)

    # Ancestry check: last recorded git_commit must be ancestor of HEAD.
    if not history:
        return  # no history yet — tolerate
    last_entry = history[-1]
    if not isinstance(last_entry, dict):
        return
    last_commit = last_entry.get("git_commit", "unknown")
    if not isinstance(last_commit, str) or last_commit == "unknown":
        return  # tolerate unknown
    head = _current_git_commit()
    if head == "unknown":
        return  # git unavailable — tolerate
    result = _is_git_ancestor(last_commit, head)
    if result is None:
        return  # git check failed — tolerate
    if not result:
        # Durable-ref tolerance (2026-07-10, found via the
        # SYSTEM_UNIVERSE_POLICY_AMENDMENT reconciliation): squash-merge
        # workflows orphan the session SHA a trial was recorded under, so a
        # manifest legitimately RESTORED from the evidence belt (this guard's
        # own documented reconciliation, step 2 below) carries a last
        # git_commit that is durable on refs/heads/research-evidence but never
        # part of main's lineage. That is NOT a rewind — the count is
        # preserved on exactly the refs the regression belt above trusts. So:
        # accept iff the recorded commit is reachable from a durable evidence
        # ref; a commit reachable from NOWHERE durable still refuses (the true
        # S2-V6 reset signature is unchanged — fail-closed, LOCK-036).
        for evidence_ref in ("refs/heads/research-evidence", "origin/research-evidence"):
            if _is_git_ancestor(last_commit, evidence_ref):
                return
        print(
            f"REFUSE: the last recorded git_commit {last_commit!r} is NOT an ancestor "
            f"of current HEAD {head!r} (nor reachable from a durable "
            f"research-evidence ref).  HEAD appears to have been reset past a counted "
            f"trial, which would corrupt the DSR deflation count.\n"
            f"\nReconciliation steps:\n"
            f"  1. Inspect refs/heads/research-evidence (origin) for the lost increments:\n"
            f"       git fetch origin refs/heads/research-evidence:refs/heads/research-evidence\n"
            f"       git log research-evidence -- optionsr_logs/trial_manifest.json\n"
            f"  2. Identify the missing trial commits and cherry-pick or restore them.\n"
            f"  3. Ensure the last manifest history entry's git_commit ({last_commit!r}) "
            f"is reachable from the current HEAD before re-running the increment.",
            file=sys.stderr,
        )
        sys.exit(1)


# ---------------------------------------------------------------------------
# Post-increment durability: commit + push
# ---------------------------------------------------------------------------


def _try_activity_log(event: str, cid: str, **fields: object) -> None:
    """Best-effort ledger write (tolerates ImportError if not installed).

    The effective activity root is resolved at call time via
    ``optionsr.lib.activity_log._resolve_activity_root()`` so the
    ``OPTIONSRR_ACTIVITY_ROOT`` environment variable is honoured even if it was
    set after this module was imported.  This prevents test runs from polluting
    the real ``optionsr_logs/activity/`` ledger when the env var points at a
    temporary directory.
    """
    try:
        from optionsr.lib.activity_log import (
            _resolve_activity_root,  # lazy import
            log_activity,  # lazy import
        )

        log_activity(
            event,
            domain="persist",
            env="research",
            actor="log_trial",
            correlation_id=cid,
            activity_root=_resolve_activity_root(),
            **fields,
        )
    except Exception:
        pass  # never crash the caller


def _commit_manifest(new_n: int, cid: str) -> bool:
    """Commit just the manifest path with the required trailer.

    Commit message format::

        trial: n=<N> (<cid>)

        X-Trial-Logged-By: log_trial.py

    The blank line before the trailer is required for git to recognise it as a
    proper git trailer (and for the trial_manifest_guard.yml grep to match
    ``^X-Trial-Logged-By:``).

    Returns ``True`` on success, ``False`` on failure (failure is ledgered as
    ``persist.trial_commit_failed`` and the caller continues to exit 0).
    """
    manifest_relpath = str(MANIFEST_PATH.relative_to(REPO_ROOT))
    commit_msg = f"trial: n={new_n} ({cid})\n\nX-Trial-Logged-By: log_trial.py"
    try:
        subprocess.run(
            ["git", "-C", str(REPO_ROOT), "add", manifest_relpath],
            check=True,
            capture_output=True,
            timeout=15,
        )
        subprocess.run(
            [
                "git",
                "-C",
                str(REPO_ROOT),
                "commit",
                "-m",
                commit_msg,
                "--",
                manifest_relpath,
            ],
            check=True,
            capture_output=True,
            timeout=15,
        )
        # Update the LOCAL research-evidence ref to point at the new HEAD.
        # This is the primary durability witness: git reset --hard only moves
        # HEAD (and its branch), not named refs, so this ref survives a hard
        # reset and the regression belt can compare against it.
        _update_local_evidence_ref(cid)
        return True
    except (subprocess.CalledProcessError, OSError, subprocess.TimeoutExpired) as exc:
        error_msg = str(exc)[:500]
        _try_activity_log("persist.trial_commit_failed", cid, error=error_msg)
        return False


def _push_after_commit(cid: str) -> None:
    """Best-effort push to refs/heads/research-evidence (swallows all errors).

    The activity root for ledger events is resolved at call time via
    ``_resolve_activity_root()`` so the ``OPTIONSRR_ACTIVITY_ROOT`` env var is
    honoured (important for test hermeticity — tests set the var to a tmp dir
    so push-failure events do not pollute the real ledger).
    """
    try:
        from optionsr.lib.activity_log import _resolve_activity_root  # lazy import
        from optionsr.lib.persist import push_evidence_ref  # lazy import

        pushed = push_evidence_ref(
            repo_root=REPO_ROOT,
            activity_root=_resolve_activity_root(),
            correlation_id=cid,
        )
        if not pushed:
            # LOUD (but non-fatal): the remote push is the PRIMARY durability
            # mechanism — a silent failure here is how the 2026-06-16 n=13
            # increment stayed off origin for 24 days (found by the
            # SYSTEM_UNIVERSE_POLICY_AMENDMENT review). The count is still
            # committed locally + on refs/heads/research-evidence; the
            # operator/loop must reconcile origin (a non-fast-forward reject
            # usually means the evidence lineages diverged — join them with a
            # `-s ours`-style merge, never --force).
            print(
                f"WARNING: evidence push to origin/research-evidence FAILED for "
                f"trial cid {cid!r} (see persist.push_failed in the activity "
                f"ledger). The increment is counted and committed locally, but "
                f"it is NOT durable off-machine until the push succeeds.",
                file=sys.stderr,
            )
    except Exception:
        pass  # push_evidence_ref already swallows its own errors; belt-and-suspenders


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def cmd_read() -> int:
    """Print current N to stdout (exit 0).  Initialises manifest if absent."""
    with _AdvisoryLock(LOCK_PATH):
        data = _load_manifest()
    n = data.get("n", 0)
    print(n)
    return 0


def cmd_increment(cid: str = "manual") -> int:
    """Atomically increment N; print new N to stdout; hint git trailer.

    Performs the HEAD-ancestry guard (both ancestry check and regression belt)
    inside the advisory lock before writing.  A refusal exits non-zero without
    writing.

    After a successful write, attempts to commit the manifest into git and push
    to refs/heads/research-evidence (best-effort; failures are ledgered and do
    not change the exit code).
    """
    with _AdvisoryLock(LOCK_PATH):
        data = _load_manifest()

        current_n = int(data.get("n", 0))  # type: ignore[arg-type]
        history = list(data.get("history", []))  # type: ignore[arg-type]

        # Ancestry + regression-belt guard (inside lock, before write).
        _check_ancestry_or_refuse(history, current_n)

        new_n = current_n + 1

        ts = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        git_commit = _current_git_commit()
        caller = Path(sys.argv[0]).name if sys.argv else "unknown"

        history.append(
            {
                "n": new_n,
                "ts": ts,
                "git_commit": git_commit,
                "caller": caller,
            }
        )

        new_data: dict[str, object] = {"n": new_n, "history": history}
        _write_manifest_atomic(new_data)

    print(new_n)
    # Trailer hint for the caller to apply to their git commit (LOCK-011).
    print("X-Trial-Logged-By: log_trial.py", file=sys.stderr)

    # Best-effort durability: commit manifest + push to evidence branch.
    if _commit_manifest(new_n, cid):
        _push_after_commit(cid)

    return 0


def cmd_history() -> int:
    """Print the history array as JSON (exit 0)."""
    with _AdvisoryLock(LOCK_PATH):
        data = _load_manifest()
    history = data.get("history", [])
    print(json.dumps(history, indent=2))
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Sole legal writer for optionsr_logs/trial_manifest.json (LOCK-011). "
            "Emits an 'X-Trial-Logged-By: log_trial.py' hint to stderr on --increment "
            "for the caller to apply as a git trailer."
        )
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--read",
        action="store_true",
        help="Print current N to stdout (initialises manifest to n=0 if absent).",
    )
    group.add_argument(
        "--increment",
        action="store_true",
        help=(
            "Atomically increment N, append a history record, and print the new N. "
            "Emits X-Trial-Logged-By: log_trial.py to stderr as a git-trailer hint. "
            "Performs HEAD-ancestry guard before writing. "
            "Commits manifest + pushes to evidence branch (best-effort)."
        ),
    )
    group.add_argument(
        "--history",
        action="store_true",
        help="Print the full history array as JSON.",
    )
    parser.add_argument(
        "--cid",
        default="manual",
        help=(
            "Correlation id for this increment (embedded in the commit message and "
            "ledger events). Defaults to 'manual'. The research loop passes the cycle's "
            "CAMP- correlation id here."
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.read:
        return cmd_read()
    if args.increment:
        return cmd_increment(cid=args.cid)
    if args.history:
        return cmd_history()
    # Unreachable — argparse requires one of the mutually-exclusive group.
    return 1  # pragma: no cover


if __name__ == "__main__":
    raise SystemExit(main())
