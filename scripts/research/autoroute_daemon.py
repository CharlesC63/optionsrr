#!/usr/bin/env python
"""Board-audit -> Lead-prompt autoroute watcher (PR-AUTOROUTE-032). OPERATOR-FIRED.

A thin wrapper around :func:`optionsr.agents.research.autoroute.run_watch`. It
polls ``optionsr_logs/audits/`` on an interval (filesystem ``mtime`` scan -- no
extra dependencies) and, on a new Board triplet sharing a campaign, writes a
DRAFT Lead prompt to ``optionsr_logs/handoffs/PR-AUTO-<id>_Lead_prompt.md`` and
logs to ``optionsr_logs/activity/autoroute/<YYYY-MM-DD>.jsonl``. Routing is
idempotent via ``optionsr_logs/autoroute_state.json``.

Autonomy lives behind the operator's "Read and execute ..." line: this daemon
NEVER execs a process. With ``AUTOROUTE_AUTO_DISPATCH=1`` it additionally drops a
``PR-AUTO-<id>.READY_TO_DISPATCH`` sentinel an operator-side launchctl/cron may
pick up; the default (``0``) writes only the draft prompt.

Run it directly::

    AUTOROUTE_AUTO_DISPATCH=0 python scripts/research/autoroute_daemon.py

Env:
  AUTOROUTE_AUTO_DISPATCH   "1" to also write the sentinel (default "0")
  AUTOROUTE_POLL_SECONDS    poll interval in seconds (default "30")
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _env_flag(name: str) -> bool:
    return os.environ.get(name, "0").strip().lower() in ("1", "true", "yes")


def main() -> int:
    # scripts/ is not a package; make the editable `optionsr` importable when run
    # as a bare script (matches the loop scheduler entry points).
    sys.path.insert(0, str(_REPO_ROOT / "src"))
    from optionsr.agents.research.autoroute import DEFAULT_POLL_SECONDS, run_watch

    audit_dir = _REPO_ROOT / "optionsr_logs" / "audits"
    output_dir = _REPO_ROOT / "optionsr_logs" / "handoffs"
    state_path = _REPO_ROOT / "optionsr_logs" / "autoroute_state.json"
    activity_root = _REPO_ROOT / "optionsr_logs" / "activity"
    decisions_dir = _REPO_ROOT / "optionsr_logs" / "decisions"

    auto_dispatch = _env_flag("AUTOROUTE_AUTO_DISPATCH")
    try:
        poll_seconds = int(os.environ.get("AUTOROUTE_POLL_SECONDS", str(DEFAULT_POLL_SECONDS)))
    except ValueError:
        poll_seconds = DEFAULT_POLL_SECONDS

    print(
        f"autoroute-daemon: watching {audit_dir} every {poll_seconds}s "
        f"(auto_dispatch={auto_dispatch})"
    )
    run_watch(
        audit_dir,
        output_dir=output_dir,
        state_path=state_path,
        activity_root=activity_root,
        decisions_dir=decisions_dir,
        poll_seconds=poll_seconds,
        auto_dispatch=auto_dispatch,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
