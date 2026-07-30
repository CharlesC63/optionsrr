"""Operator-run excision of phantom TEST rows from the LLM spend ledger.

Evidence + ratified procedure: optionsr_logs/memos/LEDGER_POLLUTION_CENSUS_2026-07-30.md.
The production ledger accumulated 756 fabricated rows ($1.3230) from unisolated
pytest runs (2026-07-13 .. 2026-07-30); the suite-wide isolation fixture
(tests/conftest.py, commit b2d2822) stopped further growth. The ledger is
charter-declared append-only AGAINST THE LOOP; this repair is an operator-only
action — the script refuses to do anything without --execute, and the default
invocation is a read-only census.

Identification is the census memo's full three-part predicate — prompt_sha256
membership in the 5-fingerprint set, corroborated by model, correlation_id
prefix, AND membership in one of the eight burst days; ANY matched row failing
corroboration aborts the run so predicate drift can never silently widen the
excision. The memo's freeze precondition is mechanized: the ledger md5 must
equal the census-pinned value and the research loop must be paused (KILL file
present) — each overridable only by an explicit flag.

Usage (operator):
  PYTHONPATH=src .venv/bin/python scripts/research/excise_phantom_spend_rows.py            # dry-run census
  PYTHONPATH=src .venv/bin/python scripts/research/excise_phantom_spend_rows.py --execute  # backup + rewrite

--execute writes THREE artifacts: a gitignored pre-excision backup, the
COMMITTABLE quarantine file of the removed rows (memo step 3 — commit it with
the record so the excision is auditable off-machine), and the rewritten ledger.
The S3 mirror still holds the pre-excision bytes; it reconciles on the next
persist push (loop HARD-PAUSED, so at A1 lift — or run the mirror manually).
The printed record block completes SPEND_LEDGER_EXCISION_RECORD_2026-07-30.md.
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
# Corroboration (census memo step 2): 714 GEN-* + 42 HYP-*, all claude-opus-4-8,
# all inside the eight burst days.
PHANTOM_MODEL = "claude-opus-4-8"
PHANTOM_CID_PREFIXES = ("GEN-", "HYP-")
PHANTOM_BURST_DAYS: frozenset[str] = frozenset(
    {
        "2026-07-13",
        "2026-07-15",
        "2026-07-17",
        "2026-07-18",
        "2026-07-27",
        "2026-07-28",
        "2026-07-29",
        "2026-07-30",
    }
)
# Census-pinned pre-excision state (memo step 1 freeze + step 5 verify).
CENSUS_MD5 = "84cd1ff9160ffa4a717f16eb9fe8b26e"
CENSUS_KEPT_ROWS = 577
CENSUS_KEPT_COST_USD = 179.1363


def _repo_root() -> Path:
    # scripts/research/excise_phantom_spend_rows.py -> repo root is parents[2]
    return Path(__file__).resolve().parents[2]


def _md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def census(path: Path) -> tuple[list[str], list[str], dict[str, object]]:
    """Split raw ledger lines into (kept, excised) + a census dict.

    Aborts (SystemExit) if any fingerprint-matched row fails the three-part
    corroboration (model, correlation_id prefix, burst-day membership).
    """
    kept: list[str] = []
    excised: list[str] = []
    by_day: Counter[str] = Counter()
    kept_cost = 0.0
    cost = 0.0
    for n, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("prompt_sha256") in PHANTOM_FINGERPRINTS:
            cid = str(row.get("correlation_id") or "")
            day = str(row.get("ts") or "")[:10]
            if (
                row.get("model") != PHANTOM_MODEL
                or not cid.startswith(PHANTOM_CID_PREFIXES)
                or day not in PHANTOM_BURST_DAYS
            ):
                sys.exit(
                    f"ABORT: line {n} matches a phantom fingerprint but fails "
                    f"corroboration (model={row.get('model')!r}, correlation_id={cid!r}, "
                    f"day={day!r}). Predicate drift — re-verify against the census memo "
                    "before excising."
                )
            excised.append(line)
            by_day[day] += 1
            cost += float(row.get("cost_usd_estimate") or 0.0)
        else:
            kept.append(line)
            kept_cost += float(row.get("cost_usd_estimate") or 0.0)
    return (
        kept,
        excised,
        {
            "by_day": dict(sorted(by_day.items())),
            "cost_usd": round(cost, 4),
            "kept_cost_usd": round(kept_cost, 4),
        },
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--execute", action="store_true", help="perform the excision (default: dry-run census)"
    )
    ap.add_argument(
        "--allow-md5-drift",
        action="store_true",
        help="proceed although the ledger md5 differs from the census-pinned value "
        "(exact post-state assertions are skipped; fingerprint-zero verify still runs)",
    )
    ap.add_argument(
        "--allow-live-loop",
        action="store_true",
        help="proceed although optionsr_logs/research/KILL is absent (loop not provably paused)",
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
    print(
        f"rows: {total} total = {len(kept)} kept (${info['kept_cost_usd']:.4f}) "
        f"+ {len(excised)} phantom (${info['cost_usd']:.4f})"
    )
    print(f"phantom by day: {info['by_day']}")

    if not args.execute:
        print("\nDRY RUN — nothing written. Re-run with --execute to excise.")
        return 0
    if not excised:
        print("nothing to excise.")
        return 0

    # Memo step 1 (freeze) mechanized: pinned md5 + loop provably paused.
    pinned = before_md5 == CENSUS_MD5
    if not pinned and not args.allow_md5_drift:
        sys.exit(
            f"ABORT: ledger md5 {before_md5} != census-pinned {CENSUS_MD5}. The ledger "
            "changed since the census — re-verify the census memo, then re-run with "
            "--allow-md5-drift to proceed without the exact post-state assertions."
        )
    if (
        not (_repo_root() / "optionsr_logs" / "research" / "KILL").exists()
        and not args.allow_live_loop
    ):
        sys.exit(
            "ABORT: optionsr_logs/research/KILL not found — the research loop is not "
            "provably paused (memo freeze precondition). Pause it, or re-run with "
            "--allow-live-loop if pausing is impossible."
        )

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup = path.with_name(f"{path.stem}.pre-excision-{stamp}{path.suffix}")
    quarantine = path.with_name(f"{path.stem}.EXCISED-{stamp[:8]}{path.suffix}")
    for artifact in (backup, quarantine):
        if artifact.exists():
            sys.exit(f"ABORT: {artifact} already exists")
    backup.write_bytes(path.read_bytes())
    # Memo step 3: the quarantine file is NOT gitignored — commit it with the
    # record so the excision is auditable off this machine.
    quarantine.write_text("\n".join(excised) + "\n")

    tmp = path.with_name(f"{path.name}.tmp-excision")
    body = "\n".join(kept) + ("\n" if kept else "")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        os.write(fd, body.encode())
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, path)
    dir_fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)

    # Post-verify (memo step 5): no fingerprint row survives; kept count exact;
    # under the pinned md5, the exact census post-state must reproduce.
    kept2, excised2, info2 = census(path)
    if excised2 or len(kept2) != len(kept):
        sys.exit(f"POST-VERIFY FAILED: {len(excised2)} phantom rows remain — restore from {backup}")
    if pinned and (
        len(kept2) != CENSUS_KEPT_ROWS or info2["kept_cost_usd"] != CENSUS_KEPT_COST_USD
    ):
        sys.exit(
            f"POST-VERIFY FAILED: expected {CENSUS_KEPT_ROWS} rows / "
            f"${CENSUS_KEPT_COST_USD:.4f} after excision, got {len(kept2)} / "
            f"${info2['kept_cost_usd']:.4f} — restore from {backup}"
        )

    print(f"\nEXCISED {len(excised)} rows (${info['cost_usd']:.4f})")
    print(f"backup (gitignored): {backup}")
    print(f"quarantine (COMMIT THIS with the record): {quarantine}")
    print("\n--- record block (paste into SPEND_LEDGER_EXCISION_RECORD_2026-07-30.md) ---")
    print(
        json.dumps(
            {
                "executed_utc": stamp,
                "ledger": str(path),
                "md5_before": before_md5,
                "md5_after": _md5(path),
                "md5_matched_census_pin": pinned,
                "rows_before": total,
                "rows_after": len(kept),
                "rows_excised": len(excised),
                "cost_excised_usd": f"{info['cost_usd']:.4f}",
                "kept_cost_usd": f"{info['kept_cost_usd']:.4f}",
                "backup": str(backup),
                "quarantine": str(quarantine),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
