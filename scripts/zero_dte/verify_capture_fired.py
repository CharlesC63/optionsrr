"""Self-test: did the SPX 0DTE capture scheduler fire on schedule today?

Reads the capture manifest and writes a one-line verdict to stdout. Stdlib-only —
no venv/env needed — so it runs even in a minimal scheduler environment. Works
against either scheduler; launchd is now the primary path (see CAPTURE_SETUP.md).

Exit codes are real: 0 on SUCCESS, 1 on FAIL, so schedulers and shell checks can
branch on the verdict. A FAIL diagnosis reports manifest staleness (last_run age)
and looks for auth-death evidence (recent 401/403 lines in the capture log, e.g.
a dead/expired vendor token) before falling back to the scheduler/Full-Disk-Access
checklist — the 2026-06 freeze was an expired UW token misdiagnosed as TCC.

Usage:  python scripts/zero_dte/verify_capture_fired.py [BASELINE_RUN_COUNT]
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

MANIFEST = Path("data/capture/zero_dte/capture_manifest.json")
CAPTURE_LOG = Path.home() / "Library" / "Logs" / "optionsrr" / "capture.log"
_LOG_TAIL_LINES = 200


def _staleness(last: str, now: dt.datetime) -> str:
    """Human-readable last_run age; unparseable stamps are reported, not fatal."""
    try:
        last_dt = dt.datetime.fromisoformat(last)
    except ValueError:
        return f"last_run={last!r} (unparseable)"
    if last_dt.tzinfo is None:
        last_dt = last_dt.replace(tzinfo=dt.UTC)
    age = now - last_dt
    hours = age.seconds // 3600
    return f"last_run={last} ({age.days}d {hours}h ago)"


def _auth_death_evidence(log_path: Path | None = None) -> str | None:
    """Count 401/403 lines in the log tail (best-effort; unreadable -> None)."""
    path = CAPTURE_LOG if log_path is None else log_path
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    tail = lines[-_LOG_TAIL_LINES:]
    hits = sum(1 for ln in tail if "401 Unauthorized" in ln or "403 Forbidden" in ln)
    if not hits:
        return None
    return (
        f"{hits} auth-failure (401/403) lines in the last {len(tail)} lines of "
        f"{path} -- a vendor token is dead/expired; renew it or retire the "
        f"capture job"
    )


def main() -> int:
    baseline = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    now = dt.datetime.now(dt.UTC)
    stamp = now.isoformat()

    if not MANIFEST.is_file():
        print(f"[{stamp}] FAIL — no manifest at {MANIFEST}; capture has never written.")
        return 1

    m = json.loads(MANIFEST.read_text())
    runs = m.get("runs", [])
    last = m.get("last_run", "")
    # A scheduled fire would land at ~09:30 ET = 13:30Z; accept anything >= 13:25Z today.
    cutoff = now.replace(hour=13, minute=25, second=0, microsecond=0).isoformat()
    fresh = [r for r in runs if str(r.get("snapshot_ts", "")) >= cutoff]

    if len(runs) > baseline and fresh:
        print(
            f"[{stamp}] SUCCESS ✅ scheduler fired — {len(runs)} runs (baseline {baseline}), "
            f"{len(fresh)} since 09:25 ET, last_run={last}"
        )
        return 0

    lines = [
        f"[{stamp}] FAIL ❌ no scheduled fire detected — runs={len(runs)} "
        f"(baseline {baseline}), {_staleness(last, now)}."
    ]
    auth = _auth_death_evidence()
    if auth:
        lines.append(f"  likely cause: {auth}.")
    else:
        lines.append(
            "  no auth failures visible in the log tail; check the scheduler "
            "(launchctl list | grep optionsrr) and, on macOS, Full Disk Access for "
            "the job's binary (the repo is under ~/Documents, TCC-protected — a "
            "denied job dies with EX_CONFIG/exit 78 before writing anything). "
            "See docs/zero_dte/CAPTURE_SETUP.md."
        )
    print("\n".join(lines))
    return 1


if __name__ == "__main__":
    sys.exit(main())
