"""Derive per-(ticker, trade_date) ``iv_surface`` partitions from the LOCAL strikes mirror.

Driver for :mod:`optionsr.ingest.orats.iv_surface` (P1.3 / GATE 3, LOCK-048
amendment 001 A3). Input is the local lake cache ONLY — a ticker-month absent
locally is skipped and counted, never fetched (zero S3 GETs on the data path;
the sole GET is the job's own coverage manifest, enforced in code by
``LocalOnlyClient``). S3 spend is publish PUTs. Tickers process one at a time,
months chronologically (``iv_pctile_1y`` carries trailing state across month
boundaries); per-ticker done-record JSONs under the staging dir make a crash
resume cleanly.

Run the validation harness FIRST (fail = stop, publish nothing):
    PYTHONPATH=src uv run --no-sync python scripts/ingest/derive_iv_surface.py \
        --start-month 2022-01 --end-month 2026-07 --validate-only

C-1 working window (full local market; ceilings from LOCK-048 am-001 cond. 3):
    PYTHONPATH=src uv run --no-sync python scripts/ingest/derive_iv_surface.py \
        --start-month 2022-01 --end-month 2026-07 \
        --budget-requests 1500000 --budget-gb 30

C-2-style re-derivation after the deep window lands is the SAME command with
``--derivation-version 2`` — the explicit version bump is what authorises
overwriting warm-up-affected partitions (R3'; never a silent overwrite).
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import sys
from pathlib import Path

from optionsr.ingest.orats.iv_surface import run_derivation
from optionsr.ingest.orats.iv_surface_validation import run_validation
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

LOGGER = logging.getLogger("derive_iv_surface")

DEFAULT_STAGING = Path("data/cache/iv_surface_staging")
DEFAULT_LAKE_CACHE = Path("data/cache/orats_lake")
DEFAULT_REST_CACHE = Path("data/cache/orats/hist-eod-cores")
DEFAULT_VALIDATION_JSON = Path("optionsr_logs/build_2026_07_10/iv_surface_validation.json")


def _parse_month(s: str) -> tuple[int, int]:
    y, m = s.split("-")
    return int(y), int(m)


def _month_range(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    months = []
    y, m = start
    while (y, m) <= end:
        months.append((y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return months


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-month", required=True, help="range start YYYY-MM")
    parser.add_argument("--end-month", required=True, help="range end YYYY-MM")
    parser.add_argument("--tickers", help="comma-separated allowlist (default: whole local mirror)")
    parser.add_argument(
        "--budget-requests", type=int, help="R4 request ceiling (required to publish)"
    )
    parser.add_argument(
        "--budget-gb", type=float, help="R4 bytes ceiling, GB (required to publish)"
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="run ONLY the validation harness (no publishes); nonzero exit on FAIL",
    )
    parser.add_argument(
        "--derivation-version",
        type=int,
        default=1,
        help="R3' version: overwriting an existing partition with different bytes "
        "requires this to EXCEED the manifest's recorded version",
    )
    parser.add_argument("--staging", type=Path, default=DEFAULT_STAGING)
    parser.add_argument("--lake-cache", type=Path, default=DEFAULT_LAKE_CACHE)
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    start, end = _parse_month(args.start_month), _parse_month(args.end_month)
    if end < start:
        parser.error("--end-month precedes --start-month")
    months = _month_range(start, end)

    if args.validate_only:
        result = run_validation(
            lake_cache=args.lake_cache,
            rest_root=DEFAULT_REST_CACHE,
            start=dt.date(start[0], start[1], 1),
            end=_month_end(end),
            out_json=DEFAULT_VALIDATION_JSON,
        )
        if not result.passed:
            LOGGER.error(
                "VALIDATION FAILED (%d criteria) — STOP; nothing may publish. Report: %s",
                len(result.report["failures"]),
                DEFAULT_VALIDATION_JSON,
            )
            return 2
        LOGGER.info("validation PASSED — report: %s", DEFAULT_VALIDATION_JSON)
        return 0

    if args.budget_requests is None or args.budget_gb is None:
        parser.error("--budget-requests and --budget-gb are required to publish (rail R4)")

    # The pre-declared acceptance criteria GATE the run (RESEARCH_COMPLETE
    # P1.3: "fail = stop, not caveat") — the publish path always validates
    # first, in-process, with no bypass flag.
    result = run_validation(
        lake_cache=args.lake_cache,
        rest_root=DEFAULT_REST_CACHE,
        start=dt.date(start[0], start[1], 1),
        end=_month_end(end),
        out_json=DEFAULT_VALIDATION_JSON,
    )
    if not result.passed:
        LOGGER.error(
            "VALIDATION FAILED (%d criteria) — STOP; nothing may publish. Report: %s",
            len(result.report["failures"]),
            DEFAULT_VALIDATION_JSON,
        )
        return 2
    LOGGER.info("validation PASSED — publishing may proceed (report: %s)", DEFAULT_VALIDATION_JSON)

    tickers = [t.strip().upper() for t in args.tickers.split(",")] if args.tickers else None
    budget = S3Budget(max_requests=args.budget_requests, max_bytes=int(args.budget_gb * 1024**3))

    try:
        totals = run_derivation(
            months,
            tickers=tickers,
            lake_cache=args.lake_cache,
            staging_root=args.staging,
            budget=budget,
            derivation_version=args.derivation_version,
            local_mirror=args.lake_cache,
        )
    except S3BudgetExceededError as exc:
        LOGGER.error("HALT (R4): %s", exc)
        return 3
    LOGGER.info("done. totals=%s final budget: %s", totals, budget.snapshot())
    return 0


def _month_end(ym: tuple[int, int]) -> dt.date:
    y, m = ym
    return (dt.date(y + 1, 1, 1) if m == 12 else dt.date(y, m + 1, 1)) - dt.timedelta(days=1)


if __name__ == "__main__":
    sys.exit(main())
