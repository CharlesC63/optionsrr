#!/usr/bin/env python
"""Mirror research artifacts to S3 (PR-PERSIST-034).

Incrementally mirrors research evidence to
``s3://optionsrr-703-research-569016464204/research_mirror/<hostname>/...``
so that trial proofs survive local working-tree loss.

Usage
-----
    # Dry run — print plan, zero writes, no AWS creds needed:
    uv run python scripts/persist/mirror_research_artifacts.py --dry-run

    # Live mirror (requires AWS optionsrr profile):
    uv run python scripts/persist/mirror_research_artifacts.py

    # Override hostname key component:
    uv run python scripts/persist/mirror_research_artifacts.py --hostname mac-mini

    # Override state file location:
    uv run python scripts/persist/mirror_research_artifacts.py \\
        --state-path /tmp/mirror_state.json

Kill-switch: set RESEARCH_MIRROR_DISABLED=1 to skip.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Ensure src/ is on sys.path when invoked as a script (avoids uv-installed-package
# vs. local-src ambiguity in development).
_REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC = _REPO_ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from optionsr.lib.persist import dry_run_report, mirror_artifacts  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Mirror OptionsRR research artifacts to S3 (PERSIST-034).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the upload plan; issue zero writes and construct no S3 client.",
    )
    parser.add_argument(
        "--hostname",
        default=None,
        help="Override the hostname component of the S3 key prefix.",
    )
    parser.add_argument(
        "--state-path",
        default=None,
        type=Path,
        help="Path to the local sha256 mirror-state JSON file.",
    )
    parser.add_argument(
        "--correlation-id",
        default="operator-mirror",
        help="Correlation ID for activity-log events.",
    )
    args = parser.parse_args()

    disabled = os.environ.get("RESEARCH_MIRROR_DISABLED", "").strip().lower()
    if disabled in ("1", "true", "yes"):
        print("research-mirror: disabled via RESEARCH_MIRROR_DISABLED — skipping.")
        return 0

    if args.dry_run:
        report = dry_run_report(
            hostname=args.hostname,
            state_path=args.state_path,
        )
        print(report)
        return 0

    result = mirror_artifacts(
        hostname=args.hostname,
        state_path=args.state_path,
        correlation_id=args.correlation_id,
    )

    if result.ok:
        print(
            f"research-mirror: ok — "
            f"uploaded={result.uploaded} skipped={result.skipped} "
            f"bytes={result.total_bytes}"
        )
        return 0
    else:
        print(f"research-mirror: FAILED — {result.error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
