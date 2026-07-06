"""warm_marketstate_cache.py — pre-fetch ORATS parquets to local LRU cache.

Usage
-----
    python scripts/warm_marketstate_cache.py \\
        --tickers SPY,QQQ \\
        --start 2024-01-01 \\
        --end 2024-12-31 \\
        --sources cores,strikes,summaries,hvs,ivrank

Idempotent: skips cells already present in the local cache.
Prints a summary of ok / skip / fail counts plus total bytes transferred.

AWS profile: ``optionsrr`` (from ~/.aws/credentials).
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

_DEFAULT_SOURCES = "cores,strikes,summaries,hvs,ivrank"


def _month_range(start: date, end: date) -> list[tuple[int, int]]:
    """Return list of (year, month) tuples covering [start, end]."""
    months: list[tuple[int, int]] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        months.append((y, m))
        if m == 12:
            y, m = y + 1, 1
        else:
            m += 1
    return months


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Pre-fetch ORATS parquets to local LRU cache.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--tickers",
        required=True,
        help="Comma-separated ticker list, e.g. SPY,QQQ",
    )
    parser.add_argument(
        "--start",
        required=True,
        help="Start date YYYY-MM-DD (inclusive)",
    )
    parser.add_argument(
        "--end",
        required=True,
        help="End date YYYY-MM-DD (inclusive)",
    )
    parser.add_argument(
        "--sources",
        default=_DEFAULT_SOURCES,
        help=f"Comma-separated source list (default: {_DEFAULT_SOURCES})",
    )
    parser.add_argument(
        "--cache-dir",
        default=str(Path.home() / ".optionsrr" / "cache" / "historical"),
        help="Local cache directory (default: ~/.optionsrr/cache/historical)",
    )
    parser.add_argument(
        "--cache-max-gb",
        type=float,
        default=20.0,
        help="LRU ceiling in gigabytes (default: 20)",
    )
    parser.add_argument(
        "--bucket",
        default=OPTIONSRR_RESEARCH_BUCKET,
        help="S3 bucket name (default: canonical bucket per LOCK-045 am-003)",
    )
    parser.add_argument(
        "--aws-profile",
        default="optionsrr",
        help="AWS credentials profile (default: optionsrr)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be downloaded without downloading",
    )
    args = parser.parse_args()

    tickers = [t.strip() for t in args.tickers.split(",") if t.strip()]
    sources = [s.strip() for s in args.sources.split(",") if s.strip()]
    start = date.fromisoformat(args.start)
    end = date.fromisoformat(args.end)
    cache_dir = Path(args.cache_dir)
    cache_max_bytes = int(args.cache_max_gb * 1024**3)

    months = _month_range(start, end)

    from optionsr.data.marketstate._cache import ParquetLRUCache
    from optionsr.data.marketstate._errors import HistoricalDataError
    from optionsr.data.marketstate.historical_provider import (
        HistoricalMarketStateProvider,
    )

    cache = ParquetLRUCache(cache_dir=cache_dir, cache_max_bytes=cache_max_bytes)
    provider = HistoricalMarketStateProvider(
        bucket=args.bucket,
        cache_dir=cache_dir,
        cache_max_bytes=cache_max_bytes,
        aws_profile=args.aws_profile,
    )

    total_ok = 0
    total_skip = 0
    total_fail = 0
    total_bytes = 0

    cells = [
        (ticker, source, year, month)
        for ticker in tickers
        for source in sources
        for year, month in months
    ]

    logger.info(
        "Warming cache: %d tickers × %d sources × %d months = %d cells",
        len(tickers),
        len(sources),
        len(months),
        len(cells),
    )

    for ticker, source, year, month in cells:
        label = f"{ticker}/{source}/{year}-{month:02d}"

        if cache.contains(ticker, source, year, month):
            logger.debug("SKIP (cached) %s", label)
            total_skip += 1
            continue

        if args.dry_run:
            logger.info("DRY-RUN would fetch: %s", label)
            total_ok += 1
            continue

        try:
            tbl = provider._load_parquet_table(ticker, source, year, month)
            if tbl is not None:
                path = cache.parquet_path(ticker, source, year, month)
                nbytes = path.stat().st_size if path.exists() else 0
                total_bytes += nbytes
                total_ok += 1
                logger.info("OK %s (%.1f KB)", label, nbytes / 1024)
            else:
                total_skip += 1
                logger.debug("SKIP (no table) %s", label)
        except HistoricalDataError as exc:
            total_fail += 1
            logger.warning("FAIL %s: %s", label, exc)
        except Exception as exc:
            total_fail += 1
            logger.error("FAIL %s: unexpected error: %s", label, exc)

    logger.info(
        "Done. ok=%d skip=%d fail=%d total_bytes=%.1f MB",
        total_ok,
        total_skip,
        total_fail,
        total_bytes / 1024**2,
    )

    if total_fail > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
