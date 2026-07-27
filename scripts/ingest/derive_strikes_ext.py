"""Derive per-contract ``strikes_ext`` partitions from the LOCAL raw SMV mirror.

OPERATOR-RUN driver for :mod:`optionsr.ingest.orats.strikes_ext` (LOCK-048
amendment 005 / DF-2). Recovers the dropped signal-bearing ORATS SMV strikes
fields into the NEW ``strikes_ext`` derived dataset, keyed identically to the
frozen ``strikes`` chain so it joins 1:1. The frozen ``strikes`` v1 partitions
stay BYTE-IDENTICAL (am-005 A1): strikes_ext is a separate MonthPartition
source, so it only ever writes ``historical/{ticker}/strikes_ext/…``.

Input is the LOCAL raw SMV zip mirror ONLY (``orats/smv_strikes/**``) — zero
data GETs, no ORATS API; the sole legal GET is the job's own coverage manifest,
enforced in code by ``LocalOnlyClient``. Missing local input for the window is a
HARD error (DF-1 honest-data gate). S3 spend is publish PUTs, HALTED by the R4
budget; the budget itself is refused above the LOCK-048 am-003 ceilings
(4,000,000 requests / 15 GB decimal up) — overruns require operator
re-confirmation via a LOCK amendment, not a bigger flag.

Brand-new dataset: ``--derivation-version`` defaults to 1 (the writer refuses
anything lower). A later re-derivation (bars-mirror top-up, or a fix) is the SAME
command with ``--derivation-version 2`` (or higher) — the explicit version bump
authorises overwriting existing partitions (R3'; never a silent overwrite).

One bounded exception, the REOPEN: a republish carrying strictly MORE trading
days than the coverage manifest records for that partition is completing an
under-complete partition — a vendor day that failed at source and healed, or a
top-up day zip — not re-deriving it, so it lands at the SAME version with a
WARNING naming both day counts. Equal day counts with different bytes is a
vendor restatement and still requires a bump; FEWER days is refused outright.

Two ways this run stops that are not budget or missing input, both hard errors:

* ``DerivationVersionError: ... would DROP N trading day(s)`` — the staged
  material for some (ticker, month) has fewer trading days than the partition
  already published. Almost always a damaged or partially-cleared local staging
  directory, or a source day missing from the mirror. Re-mirror the missing
  day(s) and re-run. Only pass a higher ``--derivation-version`` if the shorter
  partition is genuinely correct (e.g. the vendor withdrew a day).
* ``StageStateError`` — ``<staging>/_stage_state.json`` (the reopen watermark)
  exists but will not parse. Repair or restore it; do NOT just delete it, since
  an empty watermark makes every complete ticker take the resume fast path and a
  pending heal would be dropped at exit 0. To rebuild from scratch, clear the
  WHOLE staging directory (per-ticker done records included)::

    PYTHONPATH=src uv run --no-sync python scripts/ingest/derive_strikes_ext.py \\
        --start-month 2007-01 --end-month 2026-06 \\
        --budget-requests 4000000 --budget-gb 15

NOTE (am-005 hard-safety): the real transcode run is a DEFERRED operator step —
this driver is unit-tested with a fake S3 client and must not be pointed at the
real lake until the box is free.
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import sys
from pathlib import Path

from optionsr.ingest.orats.iv_surface import discover_local_strikes_tickers
from optionsr.ingest.orats.paths import iter_months
from optionsr.ingest.orats.strikes_ext import (
    MAX_BUDGET_REQUESTS,
    MAX_BUDGET_UPLOAD_BYTES,
    MIN_DERIVATION_VERSION,
    discover_local_smv_zips,
    run_derivation,
)
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

LOGGER = logging.getLogger("derive_strikes_ext")

DEFAULT_SMV_MIRROR = Path("data/cache/orats_smv_strikes")
DEFAULT_STAGING = Path("data/cache/strikes_ext_staging")
DEFAULT_LAKE_CACHE = Path("data/cache/orats_lake")


def _parse_month(s: str) -> tuple[int, int]:
    y, m = s.split("-")
    return int(y), int(m)


def _month_end(ym: tuple[int, int]) -> dt.date:
    y, m = ym
    return (dt.date(y + 1, 1, 1) if m == 12 else dt.date(y, m + 1, 1)) - dt.timedelta(days=1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-month", required=True, help="range start YYYY-MM")
    parser.add_argument("--end-month", required=True, help="range end YYYY-MM")
    parser.add_argument(
        "--tickers",
        help="comma-separated allowlist (SMOKE/TEST); default: every local strikes ticker "
        "(discover_local_strikes_tickers), falling back to the full staged SMV roster",
    )
    parser.add_argument(
        "--budget-requests",
        type=int,
        required=True,
        help=f"R4 request ceiling (hard max {MAX_BUDGET_REQUESTS}, LOCK-048 am-003)",
    )
    parser.add_argument(
        "--budget-gb",
        type=float,
        required=True,
        help=f"R4 bytes ceiling, decimal GB (10^9 bytes; hard max "
        f"{MAX_BUDGET_UPLOAD_BYTES / 10**9:.0f}, LOCK-048 am-003)",
    )
    parser.add_argument(
        "--derivation-version",
        type=int,
        default=MIN_DERIVATION_VERSION,
        help=f"R3' version (default {MIN_DERIVATION_VERSION}, the strikes_ext floor; lower is "
        f"refused): overwriting an existing partition with different bytes requires this to "
        f"EXCEED the manifest's recorded version",
    )
    parser.add_argument("--smv-mirror-root", type=Path, default=DEFAULT_SMV_MIRROR)
    parser.add_argument("--staging", type=Path, default=DEFAULT_STAGING)
    parser.add_argument(
        "--lake-cache",
        type=Path,
        default=DEFAULT_LAKE_CACHE,
        help="local strikes MonthPartition mirror — used to resolve the default ticker roster "
        "AND as the local mirror the published partitions are copied into",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    start, end = _parse_month(args.start_month), _parse_month(args.end_month)
    if end < start:
        parser.error("--end-month precedes --start-month")
    months = iter_months(dt.date(start[0], start[1], 1), _month_end(end))

    # LOCK-048 am-003 ceilings — enforced here AND inside run_derivation (belt and
    # braces; the module raises BudgetCeilingError). --budget-gb is DECIMAL GB.
    if args.budget_requests > MAX_BUDGET_REQUESTS:
        parser.error(
            f"--budget-requests {args.budget_requests} exceeds the LOCK-048 am-003 "
            f"ceiling {MAX_BUDGET_REQUESTS}"
        )
    if int(args.budget_gb * 10**9) > MAX_BUDGET_UPLOAD_BYTES:
        parser.error(
            f"--budget-gb {args.budget_gb} GB (decimal) exceeds the LOCK-048 am-003 "
            f"ceiling {MAX_BUDGET_UPLOAD_BYTES / 10**9:.0f} GB"
        )

    smv_zip_paths = discover_local_smv_zips(args.smv_mirror_root)
    if not smv_zip_paths:
        LOGGER.error("no local raw SMV zips under %s — nothing to derive", args.smv_mirror_root)
        return 1

    tickers = [t.strip().upper() for t in args.tickers.split(",")] if args.tickers else None
    # Default roster: every local strikes ticker (falls back to the full staged
    # SMV roster inside run_derivation when the local strikes lake is absent).
    roster_fn = (
        (lambda: discover_local_strikes_tickers(args.lake_cache)) if tickers is None else None
    )

    budget = S3Budget(max_requests=args.budget_requests, max_bytes=int(args.budget_gb * 10**9))
    try:
        totals = run_derivation(
            months,
            tickers=tickers,
            smv_zip_paths=smv_zip_paths,
            staging_root=args.staging,
            budget=budget,
            derivation_version=args.derivation_version,
            local_mirror=args.lake_cache,
            roster_fn=roster_fn,
        )
    except S3BudgetExceededError as exc:
        LOGGER.error("HALT (R4): %s", exc)
        return 3
    LOGGER.info("done. totals=%s final budget: %s", totals, budget.snapshot())
    return 0


if __name__ == "__main__":
    sys.exit(main())
