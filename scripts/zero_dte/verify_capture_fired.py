"""Self-test: did the SPX 0DTE capture scheduler fire on schedule today?

Reads the capture manifest and writes a one-line verdict to stdout. Stdlib-only —
no venv/env needed — so it runs even in a minimal scheduler environment. Works
against either scheduler; launchd is now the primary path (see CAPTURE_SETUP.md).

A SUCCESS line means the scheduler executed the capture job. If it FAILs, the most
common macOS cause is Full Disk Access: the repo lives under ~/Documents (TCC-
protected), so the launchd job's Python binary (or /usr/sbin/cron) must be granted
Full Disk Access — otherwise the job dies at setup with EX_CONFIG/exit 78 before
writing anything. See docs/zero_dte/CAPTURE_SETUP.md.

Usage:  python scripts/zero_dte/verify_capture_fired.py [BASELINE_RUN_COUNT]
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

MANIFEST = Path("data/capture/zero_dte/capture_manifest.json")


def main() -> None:
    baseline = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    now = dt.datetime.now(dt.UTC)
    stamp = now.isoformat()

    if not MANIFEST.is_file():
        print(f"[{stamp}] FAIL — no manifest at {MANIFEST}; capture has never written.")
        return

    m = json.loads(MANIFEST.read_text())
    runs = m.get("runs", [])
    last = m.get("last_run", "")
    # A scheduled fire would land at ~09:30 ET = 13:30Z; accept anything >= 13:25Z today.
    cutoff = now.replace(hour=13, minute=25, second=0, microsecond=0).isoformat()
    fresh = [r for r in runs if str(r.get("snapshot_ts", "")) >= cutoff]

    if len(runs) > baseline and fresh:
        print(
            f"[{stamp}] SUCCESS ✅ cron fired — {len(runs)} runs (baseline {baseline}), "
            f"{len(fresh)} since 09:25 ET, last_run={last}"
        )
    else:
        print(
            f"[{stamp}] FAIL ❌ no scheduled fire detected — runs={len(runs)} "
            f"(baseline {baseline}), last_run={last}. On macOS the usual cause is Full Disk "
            f"Access: the repo is under ~/Documents (TCC-protected), so the launchd Python "
            f"binary (or /usr/sbin/cron) must be granted Full Disk Access (System Settings > "
            f"Privacy & Security > Full Disk Access) or the job fails with EX_CONFIG/exit 78. "
            f"See docs/zero_dte/CAPTURE_SETUP.md. Verify with: launchctl list | grep optionsrr"
        )


if __name__ == "__main__":
    main()
