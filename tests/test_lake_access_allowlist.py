"""CI guardrail: ONLY allowlisted files may instantiate boto3 S3 clients.

Per LOCK-045 §8.3 (allowlist) and §6.1 ("CI allowlist rejects any *new*
boto3.client('s3') call outside query_lake.py").

Reconciliation note (necessary deviation from the charter §5 verbatim template):
The repo already contains five pre-existing files that instantiate a boto3 S3
client and are NOT in the LOCK-045 §8.3 allowlist. M1.4 (PR-ORATS-LIB-001) is
forbidden from modifying those out-of-scope source files (charter §11), so a
strictly-empty-violations assertion would be red on arrival and could never go
green in this PR. LOCK-045 §6.1 scopes the guardrail to *new* callers, so this
test encodes the pre-existing set as an explicit, documented BASELINE that is
grandfathered. The test still fails — as intended — the moment any NEW file
outside the allowlist introduces an S3 client. Retiring a baseline entry (by
routing it through the facade) should also remove it here.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent

# LOCK-045 §8.3 — files permitted to hold a boto3 S3 client.
ALLOWLIST = {
    "src/optionsr/data/query_lake.py",
    "scripts/sync_lake_cache.py",
    "scripts/backfill_massive_bars.py",
    "scripts/backfill_massive_indices.py",
    "scripts/transcode_orats_to_parquet.py",
    "scripts/upload_orats_bulk.py",
    "scripts/ingest_massive_flatfiles.py",  # LOCK-045 am-002-2 (vendor-mirror ingest, PR-INGEST-703-001)
    "scripts/scan_minute_day_gaps.py",  # PR-DATA-SCAN-001 (read-only mirror gap scan)
}

# Pre-existing (pre-LOCK-045-enforcement) S3-client callers outside the
# allowlist. Grandfathered per LOCK-045 §6.1 ("any *new* ... call"). Each is
# slated to route through query_lake.py in a later milestone; this PR is scoped
# out of touching them (charter §11). Do NOT add to this set — new violations
# must fail the test.
BASELINE_PREEXISTING = {
    "src/optionsr/data/uw.py",
    "src/optionsr/ingest/massive/pullers.py",
    "src/optionsr/signals/S_IV/client.py",
    "src/optionsr/strategies/strategy_005_vrp_ic_index/massive_loader.py",
    "scripts/strategy_005/verify_massive_coverage.py",
}

S3_CLIENT_PATTERN = re.compile(
    r"""boto3\.(client|resource)\(\s*['"]s3['"]""",
    re.MULTILINE,
)


def _scan_violations() -> set[str]:
    found: set[str] = set()
    for path in REPO_ROOT.rglob("*.py"):
        rel = path.relative_to(REPO_ROOT).as_posix()
        if not (rel.startswith("src/") or rel.startswith("scripts/")):
            continue
        if rel in ALLOWLIST:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if S3_CLIENT_PATTERN.search(text):
            found.add(rel)
    return found


def test_no_new_s3_client_outside_allowlist():
    found = _scan_violations()
    new_violations = sorted(found - BASELINE_PREEXISTING)
    assert not new_violations, (
        "boto3 S3 client found outside LOCK-045 §8.3 allowlist (and not in the "
        "grandfathered baseline):\n" + "\n".join(f"  - {v}" for v in new_violations)
    )


def test_baseline_entries_still_exist_or_are_pruned():
    """Keep BASELINE honest: a grandfathered entry that no longer holds an S3
    client (e.g. it was routed through the facade) must be pruned from the set."""
    found = _scan_violations()
    stale = sorted(BASELINE_PREEXISTING - found)
    assert not stale, (
        "BASELINE_PREEXISTING lists files that no longer instantiate an S3 client; "
        "remove them so the guardrail stays tight:\n" + "\n".join(f"  - {v}" for v in stale)
    )


def test_facade_is_allowlisted():
    assert "src/optionsr/data/query_lake.py" in ALLOWLIST
