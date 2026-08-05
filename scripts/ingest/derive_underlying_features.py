"""Derive per-(ticker, trade_date) ``underlying_features`` partitions from the LOCAL bars mirror.

OPERATOR-RUN driver for :mod:`optionsr.ingest.massive_bars.underlying_features`
(LOCK-048 amendment 002, Decision A1b). Input is the local Massive bars mirror
ONLY — zero data GETs, vendor or otherwise; the sole GET is the job's own
coverage manifest, enforced in code by ``LocalOnlyClient``. Missing local
inputs (SPY bars, the corpactions splits/dividends tables) are HARD errors,
never silent degradations. S3 spend is publish PUTs, HALTED by the R4 budget;
the budget itself is refused above the LOCK-048 am-003 Condition-2 ceilings
(4,000,000 requests / 15 GB decimal up) — overruns require operator
re-confirmation via a LOCK amendment, not a bigger flag.

Full-mirror publish run (the ONLY roster a publishing run should use —
``dollar_vol_pctile_21d`` is cross-sectional, so a subset roster produces
different bytes and the R3' version guard will HALT it against full-roster
partitions). The current code generation is the hv_{5,10}d extension of the
LOCK-048 am-004 realized-vol family (``hv_{20,60,5,10}d`` close-to-close +
``_yz`` Yang-Zhang + ``_gk`` Garman-Klass; the 5/10 windows are the
PREREGISTERED GEN-hv5-overshoot-vrp / GEN-rv10spike-dipbuy-cdv-01 triggers,
``generated_edges.json``) and is derivation_version 3 by definition — v2
partitions predate the 5/10d windows (v1 the family entirely), so a full run
OVERWRITES the v2 lake (the explicit version bump authorises the overwrite,
R3'). ``--derivation-version`` defaults to 3 and the writer refuses anything
lower::

    PYTHONPATH=src uv run --no-sync python scripts/ingest/derive_underlying_features.py \\
        --start-month 2016-07 --end-month 2026-07 \\
        --budget-requests 4000000 --budget-gb 15

A later re-derivation (e.g. after a bars-mirror top-up changes history, or a
roster change) is the SAME command with ``--derivation-version 4`` (or higher) —
the explicit version bump is what authorises overwriting existing partitions
(R3'; never a silent overwrite).

Memory note: the cross-sectional percentile requires the whole roster's
trailing dollar-volume means in memory at once (pass 2); a full-mirror run
holds one small feature frame per ticker (~4 float columns x its trading
days). Do NOT shard by ticker to save memory — sharding changes the
percentile pool and therefore the bytes.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from optionsr.ingest.massive_bars.underlying_features import (
    MAX_BUDGET_REQUESTS,
    MAX_BUDGET_UPLOAD_BYTES,
    MIN_DERIVATION_VERSION,
    run_derivation,
)
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

LOGGER = logging.getLogger("derive_underlying_features")

DEFAULT_STAGING = Path("data/cache/underlying_features_staging")
DEFAULT_BARS_ROOT = Path("data/cache/massive_bars")
DEFAULT_LAKE_CACHE = Path("data/cache/orats_lake")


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
    parser.add_argument(
        "--start-month", required=True, help="publish-range start YYYY-MM (substrate: 2016-07+)"
    )
    parser.add_argument("--end-month", required=True, help="publish-range end YYYY-MM")
    parser.add_argument(
        "--tickers",
        help="comma-separated allowlist — SMOKE/TEST ONLY; a publishing run must use the "
        "whole local mirror (cross-sectional percentile; see module docstring)",
    )
    parser.add_argument(
        "--budget-requests",
        type=int,
        required=True,
        help=f"R4 request ceiling (hard max {MAX_BUDGET_REQUESTS}, LOCK-048 am-003 cond. 2)",
    )
    parser.add_argument(
        "--budget-gb",
        type=float,
        required=True,
        help=f"R4 bytes ceiling, decimal GB (10^9 bytes; hard max "
        f"{MAX_BUDGET_UPLOAD_BYTES / 10**9:.0f}, LOCK-048 am-003 cond. 2)",
    )
    parser.add_argument(
        "--derivation-version",
        type=int,
        default=MIN_DERIVATION_VERSION,
        help=f"R3' version (default {MIN_DERIVATION_VERSION}, the am-004 realized-vol "
        f"family floor incl. the hv_5d/hv_10d extension; lower is refused): overwriting "
        f"an existing partition with different bytes requires this to EXCEED the "
        f"manifest's recorded version",
    )
    parser.add_argument("--staging", type=Path, default=DEFAULT_STAGING)
    parser.add_argument(
        "--bars-root",
        type=Path,
        default=DEFAULT_BARS_ROOT,
        help="local bars mirror root (contains massive-stocks/by-ticker + corpactions)",
    )
    parser.add_argument(
        "--lake-cache",
        type=Path,
        default=DEFAULT_LAKE_CACHE,
        help="local MonthPartition mirror the published partitions are copied into "
        "(the orats_lake reader cache layout)",
    )
    parser.add_argument(
        "--publish-workers",
        type=int,
        default=1,
        help="Pass-3 publish concurrency (ticker-major). 1 = serial = byte-identical "
        "(default). Operator dials up (e.g. 16); pool + retries scale automatically.",
    )
    args = parser.parse_args(argv)
    if args.publish_workers < 1:
        parser.error("--publish-workers must be >= 1")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    start, end = _parse_month(args.start_month), _parse_month(args.end_month)
    if end < start:
        parser.error("--end-month precedes --start-month")
    if start < (2016, 7):
        parser.error("--start-month precedes the bars substrate floor (2016-07)")
    months = _month_range(start, end)

    # LOCK-048 am-003 Condition-2 ceilings — enforced here AND inside
    # run_derivation (belt and braces; the module raises BudgetCeilingError).
    # --budget-gb is DECIMAL GB (10^9 bytes), matching the decimal-GB module
    # constant and derive_iv_surface_v2's driver, so --budget-gb 15 lands
    # exactly at (not over) the 15 GB ceiling.
    if args.budget_requests > MAX_BUDGET_REQUESTS:
        parser.error(
            f"--budget-requests {args.budget_requests} exceeds the LOCK-048 am-003 "
            f"ceiling {MAX_BUDGET_REQUESTS}"
        )
    if int(args.budget_gb * 10**9) > MAX_BUDGET_UPLOAD_BYTES:
        parser.error(
            f"--budget-gb {args.budget_gb} GB (decimal, 10^9 bytes) exceeds the "
            f"LOCK-048 am-003 ceiling {MAX_BUDGET_UPLOAD_BYTES / 10**9:.0f} GB"
        )

    tickers = [t.strip().upper() for t in args.tickers.split(",")] if args.tickers else None
    if tickers is not None:
        LOGGER.warning(
            "--tickers subset roster: dollar_vol_pctile_21d is cross-sectional; these "
            "bytes are NOT comparable to a full-mirror run (smoke/test use only)."
        )
    budget = S3Budget(max_requests=args.budget_requests, max_bytes=int(args.budget_gb * 10**9))

    try:
        totals = run_derivation(
            months,
            tickers=tickers,
            bars_root=args.bars_root,
            staging_root=args.staging,
            budget=budget,
            derivation_version=args.derivation_version,
            local_mirror=args.lake_cache,
            publish_workers=args.publish_workers,
        )
    except S3BudgetExceededError as exc:
        LOGGER.error("HALT (R4): %s", exc)
        return 3
    LOGGER.info("done. totals=%s final budget: %s", totals, budget.snapshot())
    return 0


if __name__ == "__main__":
    sys.exit(main())
