#!/usr/bin/env python3
"""Per-ticker Massive-S3 backfill coverage audit (LOCK-014 v2).

For each requested (asset_class, ticker) pair, enumerates the
month-partitions that should exist for ``[start, end]`` and counts
how many are actually present in S3. Prints a coverage table and exits
non-zero if any ticker has incomplete coverage so this script can
gate cache pre-warming in CI / make targets.

This script does **not** download partition data — it only checks
for partition presence via ``head_object``. It does **not** trigger
a backfill; on incomplete coverage it prints the
``scripts/backfill_massive.py`` command the operator should run in
real Terminal with AWS creds.

Usage::

    .venv/bin/python scripts/strategy_005/verify_massive_coverage.py \\
        --tickers SPY,QQQ,IWM,DIA,XLK,XLF,XLE,XLV,XLI,XLC,XLU,XLY,\\
                  XLP,XLRE,XLB,SMH,XBI,KRE,ITB,IYR,XOP,GDX,ARKK \\
        --start 2021-12-01 --end 2026-05-26 \\
        --asset-class equities

Exit codes:
    0  — every ticker is 100% covered.
    1  — at least one ticker is below 100% coverage.
    2  — S3 access failure (creds / endpoint), no partitions inspected.
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import sys
from collections.abc import Iterable
from dataclasses import dataclass

from optionsr.ingest.massive.paths import (
    CANONICAL_BUCKET,
    MassivePartition,
    iter_months,
)

LOGGER = logging.getLogger("strategy_005.verify_massive_coverage")

DEFAULT_PREFIX = "historical/massive"


@dataclass
class TickerCoverage:
    ticker: str
    expected: int
    found: int
    missing: list[tuple[int, int]]  # (year, month) pairs absent in S3

    @property
    def pct(self) -> float:
        if self.expected == 0:
            return 0.0
        return 100.0 * self.found / self.expected


def _parse_date(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Verify per-ticker S3 backfill coverage for Massive OHLCV.",
    )
    p.add_argument(
        "--tickers",
        required=True,
        help="Comma-separated ticker list (e.g. SPY,QQQ,IWM).",
    )
    p.add_argument("--start", required=True, type=_parse_date, help="YYYY-MM-DD")
    p.add_argument("--end", required=True, type=_parse_date, help="YYYY-MM-DD")
    p.add_argument(
        "--asset-class",
        default="equities",
        choices=("equities", "indices"),
        help="Massive asset class (default: equities).",
    )
    p.add_argument(
        "--s3-bucket",
        default=CANONICAL_BUCKET,
        help=f"Source bucket (default {CANONICAL_BUCKET}).",
    )
    p.add_argument(
        "--s3-prefix",
        default=DEFAULT_PREFIX,
        help=f"Source prefix (default {DEFAULT_PREFIX}).",
    )
    return p.parse_args(argv)


def _make_s3_client():  # pragma: no cover — exercised via integration only
    import boto3  # type: ignore[import-untyped]

    return boto3.client("s3", region_name="us-east-1")


def _partition_present(client, *, bucket: str, key: str) -> bool:
    """``head_object`` true/false — fast partition-presence check."""
    try:
        client.head_object(Bucket=bucket, Key=key)
        return True
    except Exception as exc:
        msg = str(exc)
        if "404" in msg or "NoSuchKey" in msg or "Not Found" in msg:
            return False
        raise


def audit_coverage(
    tickers: Iterable[str],
    *,
    start: dt.date,
    end: dt.date,
    asset_class: str,
    s3_bucket: str,
    s3_prefix: str,
    client=None,
) -> list[TickerCoverage]:
    """Pure-Python audit (callable from tests with a fake client)."""
    months = iter_months(start, end)
    if not months:
        raise ValueError(f"empty month range from {start} to {end}")

    if client is None:  # pragma: no cover — real S3 path
        client = _make_s3_client()

    out: list[TickerCoverage] = []
    for ticker in tickers:
        upper = ticker.upper()
        missing: list[tuple[int, int]] = []
        found = 0
        for year, month in months:
            part = MassivePartition(
                asset_class=asset_class,
                ticker=upper,
                year=year,
                month=month,
            )
            key = part.s3_key(s3_prefix)
            if _partition_present(client, bucket=s3_bucket, key=key):
                found += 1
            else:
                missing.append((year, month))
        out.append(
            TickerCoverage(
                ticker=upper,
                expected=len(months),
                found=found,
                missing=missing,
            )
        )
    return out


def format_report(rows: list[TickerCoverage]) -> str:
    """Render the coverage table operators eyeball before running backfill."""
    lines: list[str] = []
    header = f"{'ticker':<8}{'expected':>10}{'found':>8}{'missing':>10}  pct_coverage"
    lines.append(header)
    lines.append("-" * len(header))
    for r in rows:
        missing_str = (
            ""
            if not r.missing
            else f"({r.missing[0][0]:04d}-{r.missing[0][1]:02d}"
            + (", ...)" if len(r.missing) > 1 else ")")
        )
        lines.append(
            f"{r.ticker:<8}{r.expected:>10}{r.found:>8}"
            f"{len(r.missing):>4} {missing_str:<6}  {r.pct:6.1f}%"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = _parse_args(argv)

    if args.start > args.end:
        print(f"start ({args.start}) must be <= end ({args.end})", file=sys.stderr)
        return 2

    tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    if not tickers:
        print("empty ticker list", file=sys.stderr)
        return 2

    LOGGER.info(
        "auditing %d %s ticker(s) across %s → %s " "(bucket=%s prefix=%s)",
        len(tickers),
        args.asset_class,
        args.start,
        args.end,
        args.s3_bucket,
        args.s3_prefix,
    )

    try:
        rows = audit_coverage(
            tickers,
            start=args.start,
            end=args.end,
            asset_class=args.asset_class,
            s3_bucket=args.s3_bucket,
            s3_prefix=args.s3_prefix,
        )
    except Exception as exc:
        print(f"S3 audit failed: {exc}", file=sys.stderr)
        return 2

    print(format_report(rows))

    incomplete = [r for r in rows if r.pct < 100.0]
    if not incomplete:
        print("\nAll tickers 100% covered.")
        return 0

    print(
        f"\n{len(incomplete)} ticker(s) below 100% coverage. "
        "Run the following in real Terminal (with AWS creds) to fill the gaps:\n"
    )
    for r in incomplete:
        if not r.missing:
            continue
        # Coalesce first/last missing months into a single backfill window
        # call — operator can refine per gap if they prefer surgical pulls.
        first_y, first_m = r.missing[0]
        last_y, last_m = r.missing[-1]
        gap_start = dt.date(first_y, first_m, 1)
        # Last day of last missing month (use day=28 to stay safe; the
        # backfill driver expands month-by-month internally).
        gap_end = dt.date(last_y, last_m, 28)
        print(
            "  .venv/bin/python scripts/backfill_massive.py "
            f"--tickers {r.ticker} "
            f"--start {gap_start.isoformat()} --end {gap_end.isoformat()} "
            f"--asset-class {args.asset_class}"
        )
    return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
