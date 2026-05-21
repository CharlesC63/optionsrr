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

    def __enter__(self) -> "_AdvisoryLock":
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
# Git helper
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


def cmd_increment() -> int:
    """Atomically increment N; print new N to stdout; hint git trailer."""
    with _AdvisoryLock(LOCK_PATH):
        data = _load_manifest()

        current_n = int(data.get("n", 0))  # type: ignore[arg-type]
        new_n = current_n + 1

        ts = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        git_commit = _current_git_commit()
        caller = Path(sys.argv[0]).name if sys.argv else "unknown"

        history = list(data.get("history", []))  # type: ignore[arg-type]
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
            "Emits X-Trial-Logged-By: log_trial.py to stderr as a git-trailer hint."
        ),
    )
    group.add_argument(
        "--history",
        action="store_true",
        help="Print the full history array as JSON.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.read:
        return cmd_read()
    if args.increment:
        return cmd_increment()
    if args.history:
        return cmd_history()
    # Unreachable — argparse requires one of the mutually-exclusive group.
    return 1  # pragma: no cover


if __name__ == "__main__":
    raise SystemExit(main())
