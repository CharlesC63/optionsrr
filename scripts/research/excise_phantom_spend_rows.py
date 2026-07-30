"""Operator-run excision of phantom TEST rows from the LLM spend ledger.

Evidence + ratified procedure: optionsr_logs/memos/LEDGER_POLLUTION_CENSUS_2026-07-30.md.
The production ledger accumulated 756 fabricated rows ($1.3230) from unisolated
pytest runs (2026-07-13 .. 2026-07-30); the suite-wide isolation fixture
(tests/conftest.py, commit b2d2822) stopped further growth. The ledger is
charter-declared append-only AGAINST THE LOOP; this repair is an operator-only
action — the script refuses to do anything without --execute, and the default
invocation is a read-only census.

Identification is the census memo's predicate — prompt_sha256 membership in the
5-fingerprint set — with two corroboration guards (model, correlation_id
prefix); ANY matched row failing corroboration aborts the run so predicate
drift can never silently widen the excision.

Usage (operator):
  PYTHONPATH=src .venv/bin/python scripts/research/excise_phantom_spend_rows.py            # dry-run census
  PYTHONPATH=src .venv/bin/python scripts/research/excise_phantom_spend_rows.py --execute  # backup + rewrite

After --execute: the S3 mirror still holds the pre-excision file; it reconciles
on the next persist push (research loop is HARD-PAUSED, so that is at A1 lift —
or run the mirror manually). The printed record block completes
optionsr_logs/memos/SPEND_LEDGER_EXCISION_RECORD_2026-07-30.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.spend_ledger import resolve_spend_ledger_path

# The 5-fingerprint set from LEDGER_POLLUTION_CENSUS_2026-07-30.md (population:
# prompt_sha256 values of the 18-row burst appended 2026-07-30T19:39:52Z by an
# unisolated pytest run; set-equal to a tmp-sentinel run of the polluting file).
PHANTOM_FINGERPRINTS: frozenset[str] = frozenset(
    {
        "2344abf31147f536d7c9e83eb70fa27085b82a4313f93a85bc656599e2c2699f",
        "6343b592f0cd81862553014c518b1f9781b050fc9479c32aa84c827e95e34c4d",
        "91927fbab313a8193e2ae4b5b67b7452f55aa996313243bdcebb5ed50c974afd",
        "9f52a6e66004e7180b2885e74c3d186599a967770b19a232879abd01d51f4367",
        "a07ed4fd8957541dbba206273169f8ae0a42cc7f83a5ebc374a6d19a63474371",
    }
)
# Corroboration (census memo: 714 GEN-* + 42 HYP-*, all claude-opus-4-8).
PHANTOM_MODEL = "claude-opus-4-8"
PHANTOM_CID_PREFIXES = ("GEN-", "HYP-")


def _md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def census(path: Path) -> tuple[list[str], list[str], dict[str, object]]:
    """Split raw ledger lines into (kept, excised) + a census dict.

    Aborts (SystemExit) if any fingerprint-matched row fails corroboration.
    """
    kept: list[str] = []
    excised: list[str] = []
    by_day: Counter[str] = Counter()
    cost = 0.0
    for n, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("prompt_sha256") in PHANTOM_FINGERPRINTS:
            cid = str(row.get("correlation_id") or "")
            if row.get("model") != PHANTOM_MODEL or not cid.startswith(PHANTOM_CID_PREFIXES):
                sys.exit(
                    f"ABORT: line {n} matches a phantom fingerprint but fails "
                    f"corroboration (model={row.get('model')!r}, correlation_id={cid!r}). "
                    "Predicate drift — re-verify against the census memo before excising."
                )
            excised.append(line)
            by_day[str(row.get("ts") or "")[:10]] += 1
            cost += float(row.get("cost_usd_estimate") or 0.0)
        else:
            kept.append(line)
    return kept, excised, {"by_day": dict(sorted(by_day.items())), "cost_usd": round(cost, 4)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--execute", action="store_true", help="perform the excision (default: dry-run census)"
    )
    args = ap.parse_args(argv)

    path = resolve_spend_ledger_path()
    if not path.exists():
        print(f"no ledger at {path}", file=sys.stderr)
        return 1
    before_md5 = _md5(path)
    kept, excised, info = census(path)
    total = len(kept) + len(excised)
    print(f"ledger: {path} (md5 {before_md5})")
    print(f"rows: {total} total = {len(kept)} kept + {len(excised)} phantom (${info['cost_usd']})")
    print(f"phantom by day: {info['by_day']}")

    if not args.execute:
        print("\nDRY RUN — nothing written. Re-run with --execute to excise.")
        return 0
    if not excised:
        print("nothing to excise.")
        return 0

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup = path.with_name(f"{path.stem}.pre-excision-{stamp}{path.suffix}")
    if backup.exists():
        sys.exit(f"ABORT: backup {backup} already exists")
    backup.write_bytes(path.read_bytes())

    tmp = path.with_name(f"{path.name}.tmp-excision")
    body = "\n".join(kept) + ("\n" if kept else "")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        os.write(fd, body.encode())
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, path)

    # Post-verify: no fingerprint row survives; kept count exact.
    kept2, excised2, _ = census(path)
    if excised2 or len(kept2) != len(kept):
        sys.exit(f"POST-VERIFY FAILED: {len(excised2)} phantom rows remain — restore from {backup}")

    print(f"\nEXCISED {len(excised)} rows (${info['cost_usd']}); backup: {backup}")
    print("\n--- record block (paste into SPEND_LEDGER_EXCISION_RECORD_2026-07-30.md) ---")
    print(
        json.dumps(
            {
                "executed_utc": stamp,
                "ledger": str(path),
                "md5_before": before_md5,
                "md5_after": _md5(path),
                "rows_before": total,
                "rows_after": len(kept),
                "rows_excised": len(excised),
                "cost_excised_usd": info["cost_usd"],
                "backup": str(backup),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
