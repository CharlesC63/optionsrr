"""Transcode ORATS SMV daily strikes zips into per-(ticker, month) lake partitions.

Driver for :mod:`optionsr.ingest.orats.strikes_transcode` (build 2026-07-10,
O-1). Month-major, resumable via per-month sidecars, budget-ceilinged (R4),
collision-guarded (R3). See the module docstring for write mechanics.

Examples
--------
O-1.5 smoke slice (one ticker, one month):
    PYTHONPATH=src uv run --no-sync python scripts/ingest/transcode_orats_strikes.py \
        --months 2024-01 --tickers AAPL --budget-requests 500 --budget-gb 5

O-2 working window (whole market, 2022 -> current; the long-pole job):
    PYTHONPATH=src uv run --no-sync python scripts/ingest/transcode_orats_strikes.py \
        --start-month 2022-01 --end-month 2026-07 \
        --budget-requests 1500000 --budget-gb 700

O-3 deep backfill process shape (2007-2021) — NOTE the forbid guard covering
the O-2 working window, so a misconfigured restart can never collide with it:
    PYTHONPATH=src uv run --no-sync python scripts/ingest/transcode_orats_strikes.py \
        --start-month 2007-01 --end-month 2021-12 \
        --forbid-from 2022-01-01 --forbid-to 2099-12-31 \
        --budget-requests 4000000 --budget-gb 2000
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import sys
from pathlib import Path

from optionsr.data.orats_lake import CHAIN_UNIVERSE
from optionsr.ingest.orats.strikes_transcode import (
    list_legacy_strike_partitions,
    list_smv_zip_keys,
    run_month,
)
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

LOGGER = logging.getLogger("transcode_orats_strikes")

DEFAULT_STAGING = Path("data/cache/orats_transcode_staging")
DEFAULT_LOCAL_MIRROR = Path("data/cache/orats_lake")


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
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--months", nargs="+", help="explicit months, e.g. 2024-01 2024-02")
    group.add_argument("--start-month", help="range start YYYY-MM (with --end-month)")
    parser.add_argument("--end-month", help="range end YYYY-MM")
    parser.add_argument("--tickers", help="comma-separated allowlist (smoke slices)")
    parser.add_argument("--staging", type=Path, default=DEFAULT_STAGING)
    parser.add_argument("--no-publish", action="store_true", help="stage+assemble only")
    parser.add_argument(
        "--no-local-mirror",
        action="store_true",
        help="skip writing published partitions into the local lake cache mirror",
    )
    parser.add_argument("--budget-requests", type=int, required=True, help="R4 request ceiling")
    parser.add_argument("--budget-gb", type=float, required=True, help="R4 bytes ceiling (GB)")
    parser.add_argument("--forbid-from", type=dt.date.fromisoformat, default=None)
    parser.add_argument("--forbid-to", type=dt.date.fromisoformat, default=None)
    parser.add_argument(
        "--overwrite-legacy",
        action="store_true",
        help="allow overwriting legacy 22-ETF partitions (default: skip them)",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.months:
        months = [_parse_month(m) for m in args.months]
    else:
        if not args.end_month:
            parser.error("--start-month requires --end-month")
        months = _month_range(_parse_month(args.start_month), _parse_month(args.end_month))

    forbid = None
    if (args.forbid_from is None) != (args.forbid_to is None):
        parser.error("--forbid-from and --forbid-to must be given together")
    if args.forbid_from is not None:
        forbid = (args.forbid_from, args.forbid_to)

    tickers = {t.strip().upper() for t in args.tickers.split(",")} if args.tickers else None
    budget = S3Budget(max_requests=args.budget_requests, max_bytes=int(args.budget_gb * 1024**3))

    from optionsr.data.historical._orats_base import _get_s3_client

    client = _get_s3_client()
    years = sorted({y for y, _ in months})
    zip_keys = list_smv_zip_keys(client, years, budget=budget)
    LOGGER.info("discovered %d day zips across years %s", len(zip_keys), years)

    skip = set()
    if not args.overwrite_legacy and not args.no_publish:
        skip = list_legacy_strike_partitions(client, sorted(CHAIN_UNIVERSE), budget=budget)
        LOGGER.info("legacy partitions protected from overwrite: %d", len(skip))

    try:
        for year, month in months:
            sidecar = run_month(
                year,
                month,
                zip_keys=zip_keys,
                staging_root=args.staging,
                budget=budget,
                tickers=tickers,
                skip_partitions=skip,
                forbid=forbid,
                publish=not args.no_publish,
                local_lake_mirror=None if args.no_local_mirror else DEFAULT_LOCAL_MIRROR,
            )
            LOGGER.info(
                "month %04d-%02d: complete=%s days=%d tickers_published=%d budget=%s",
                year,
                month,
                sidecar.complete,
                len(sidecar.days_staged),
                len(sidecar.published),
                budget.snapshot(),
            )
    except S3BudgetExceededError as exc:
        LOGGER.error("HALT (R4): %s", exc)
        return 3
    LOGGER.info("done. final budget: %s", budget.snapshot())
    return 0


if __name__ == "__main__":
    sys.exit(main())
