"""Backfill / top-up the Massive bars-only research lake (PR-MASSIVE-BARS-LAKE).

Materialises Massive flat-files -> per-(ticker, year) RAW Parquet, and pulls the
splits/dividends reference. RAW only; adjustment is a read-time concern of
``optionsr.data.massive_bars_lake``.

This is the OPERATOR's bulk-write tool. The destination bucket is operator-gated
(see ``config/massive_bars_lake.yaml``); the FULL ~2,514-day, all-ticker backfill
is an explicit command (``--yes``), never run inside a PR.

Examples
--------
Bounded smoke (handful of tickers, full history) to a LOCAL lake — no AWS:
    .venv/bin/python scripts/backfill_massive_bars.py --smoke --local-root /tmp/mbars_smoke

Bounded smoke against the REAL bucket (after confirming the name/region):
    .venv/bin/python scripts/backfill_massive_bars.py --smoke

Daily incremental top-up (current year only):
    .venv/bin/python scripts/backfill_massive_bars.py --incremental --yes

FULL backfill (operator, explicit):
    .venv/bin/python scripts/backfill_massive_bars.py --start 2016-06-20 --yes
"""

from __future__ import annotations

import argparse
import dataclasses
import logging
import sys
from datetime import UTC, date, datetime

from optionsr.ingest.massive_bars import source as src
from optionsr.ingest.massive_bars.config import load_config
from optionsr.ingest.massive_bars.ingest import ingest_bars, ingest_corporate_actions

# A small, discriminating smoke set: NVDA (clean 10:1 split 2024-06-10) and TWTR
# (delisted Oct-2022 — exercises the survivorship path).
SMOKE_TICKERS = ["NVDA", "TWTR", "AAPL"]
SMOKE_MAX_DAY_FILES = 60


def _today() -> date:
    return datetime.now(UTC).date()


def _parse_date(s: str) -> date:
    return date.fromisoformat(s)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--what", choices=["bars", "corpactions", "both"], default="both")
    ap.add_argument("--start", type=_parse_date, default=None, help="YYYY-MM-DD (default: floor)")
    ap.add_argument("--end", type=_parse_date, default=None, help="YYYY-MM-DD (default: today)")
    ap.add_argument("--tickers", default=None, help="comma-separated; default = ALL (survivorship)")
    ap.add_argument("--local-root", default=None, help="write to file://<root> instead of S3")
    ap.add_argument("--bucket", default=None, help="override config lake bucket")
    ap.add_argument("--region", default=None, help="override config lake region")
    ap.add_argument("--incremental", action="store_true", help="current-year top-up only")
    ap.add_argument("--smoke", action="store_true", help="bounded smoke (few tickers, capped days)")
    ap.add_argument("--max-day-files", type=int, default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--yes", action="store_true", help="confirm a full (all-ticker) S3 write")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config()
    if args.bucket or args.region:
        cfg = dataclasses.replace(
            cfg, bucket=args.bucket or cfg.bucket, region=args.region or cfg.region
        )

    lake_uri = f"file://{args.local_root}" if args.local_root else cfg.lake_uri
    is_s3 = lake_uri.startswith("s3://")

    if args.tickers:
        parsed = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
        if not parsed:
            ap.error("--tickers parsed to an empty set (blank/separator-only value)")
        tickers = parsed
    elif args.smoke:
        tickers = SMOKE_TICKERS
    else:
        tickers = None
    end = args.end or _today()
    start = args.start or (date(end.year, 1, 1) if args.incremental else cfg.floor_date)
    max_days = args.max_day_files or (SMOKE_MAX_DAY_FILES if args.smoke else None)

    # Governance guard: a full (all-ticker) write to the real S3 lake needs --yes.
    if is_s3 and tickers is None and not args.smoke and not args.yes:
        print(
            "REFUSING full all-ticker S3 backfill without --yes.\n"
            f"  lake   = {lake_uri}\n  window = {start} .. {end}\n"
            "Re-run with --yes (operator-gated bulk write), or use --smoke / --tickers / --local-root.",
            file=sys.stderr,
        )
        return 2

    print(f"[backfill] lake={lake_uri} what={args.what} window={start}..{end}")
    print(f"[backfill] tickers={'ALL' if tickers is None else tickers} max_day_files={max_days}")

    dest_client = (
        src.make_dest_s3_client(profile_name="optionsrr", region_name=cfg.region) if is_s3 else None
    )

    if args.what in ("bars", "both"):
        report = ingest_bars(
            cfg=cfg,
            start=start,
            end=end,
            lake_uri=lake_uri,
            dest_client=dest_client,
            universe=set(tickers) if tickers is not None else None,
            force=args.force,
            max_day_files=max_days,
        )
        print(
            f"[bars] years={report.years_processed} skipped={report.years_skipped} "
            f"day_files={report.day_files} forbidden_403={report.forbidden_days} "
            f"partitions={report.partitions_written} rows={report.rows_written}"
        )

    if args.what in ("corpactions", "both"):
        env = src.load_env_file()
        api_key = env.get("MASSIVE_API_KEY", "")
        if not api_key:
            print(
                "[corpactions] MASSIVE_API_KEY missing — skipping corp-actions pull",
                file=sys.stderr,
            )
        else:
            counts = ingest_corporate_actions(
                cfg=cfg,
                api_key=api_key,
                lake_uri=lake_uri,
                dest_client=dest_client,
                tickers=tickers,  # None = all
            )
            print(f"[corpactions] {counts}")

    print("[backfill] done")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
