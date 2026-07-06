"""Verify every lock_manifest.txt entry hashes correctly (LOCK-045 am-003).

Local replica of the `.github/workflows/lock_integrity.yml` tripwire, shipped
so multi-LOCK ceremonies (like am-003's successor-note sweep) can verify the
manifest before pushing. Checks both directions:

1. every manifest entry's SHA256 matches the file on disk;
2. every ``LOCK-*.md`` under ``optionsr_logs/decisions/`` has a manifest entry.

Usage:

    ~/.local/bin/uv run --no-sync python scripts/verify_lock_manifest.py
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

DECISIONS = Path(__file__).resolve().parent.parent / "optionsr_logs" / "decisions"
MANIFEST = DECISIONS / "lock_manifest.txt"


def main() -> int:
    if not MANIFEST.is_file():
        print(f"FAIL: {MANIFEST} missing", file=sys.stderr)
        return 1

    failures = 0
    manifested: set[str] = set()
    for line in MANIFEST.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        expected, _, name = line.partition("  ")
        name = name.strip()
        manifested.add(name)
        target = DECISIONS / name
        if not target.is_file():
            print(f"FAIL: manifest references missing file: {name}", file=sys.stderr)
            failures += 1
            continue
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != expected.strip():
            print(
                f"FAIL: LOCK file modified: {name}\n"
                f"  expected sha256: {expected.strip()}\n"
                f"  actual sha256:   {actual}",
                file=sys.stderr,
            )
            failures += 1

    for lock in sorted(DECISIONS.glob("LOCK-*.md")):
        if lock.name not in manifested:
            print(f"FAIL: LOCK file present but not in manifest: {lock.name}", file=sys.stderr)
            failures += 1

    if failures:
        print(f"verify_lock_manifest: {failures} failure(s)", file=sys.stderr)
        return 1
    print(
        f"verify_lock_manifest: all {len(manifested)} manifest entries verified; coverage complete."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
