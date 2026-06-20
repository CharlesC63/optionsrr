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


def _target_has_bars(lake_uri: str, dest_client: object | None) -> bool:
    """True if the lake already holds any bars/ partition (guards ``--fresh``)."""
    from optionsr.ingest.massive_bars.paths import BARS_PREFIX, parse_lake_uri

    is_s3, bucket, prefix, local_base = parse_lake_uri(lake_uri)
    base = prefix.strip("/")
    key_prefix = (f"{base}/" if base else "") + f"{BARS_PREFIX}/"
    if is_s3:
        if dest_client is None:
            return False
        resp = dest_client.list_objects_v2(Bucket=bucket, Prefix=key_prefix, MaxKeys=1)
        return int(resp.get("KeyCount", 0)) > 0
    assert local_base is not None
    d = local_base / BARS_PREFIX
    if not d.exists():
        return False
    # Parquet partitions OR a surviving year done-marker mean "not clean" — the
    # S3 branch already counts markers (they live under bars/), so match it here:
    # a marker without its bars would otherwise let --fresh proceed AND the
    # per-year skip drop those years.
    if any(d.rglob("*.parquet")):
        return True
    return any((d / "_ingest_state").glob("*.done"))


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
    ap.add_argument(
        "--workers",
        type=int,
        default=16,
        help="parallel partition writers (default 16; 1 = serial)",
    )
    ap.add_argument(
        "--fresh",
        action="store_true",
        help="skip the merge-read on a KNOWN-EMPTY lake (faster first backfill); "
        "refuses to run if bars/ already has partitions",
    )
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

    # adaptive_retries: opt-in for the concurrent ingest writes (the reader keeps
    # the default policy — see make_dest_s3_client).
    dest_client = (
        src.make_dest_s3_client(
            profile_name="optionsrr", region_name=cfg.region, adaptive_retries=True
        )
        if is_s3
        else None
    )
    dest_client_factory = (
        (
            lambda: src.make_dest_s3_client(
                profile_name="optionsrr", region_name=cfg.region, adaptive_retries=True
            )
        )
        if is_s3
        else None
    )

    if args.fresh and _target_has_bars(lake_uri, dest_client):
        ap.error(
            "--fresh skips merge-on-write, but the lake already has bars/ partitions; "
            "omit --fresh so existing days are merged rather than overwritten."
        )
    print(f"[backfill] workers={args.workers} merge={'OFF (--fresh)' if args.fresh else 'on'}")

    if args.what in ("bars", "both"):
        report = ingest_bars(
            cfg=cfg,
            start=start,
            end=end,
            lake_uri=lake_uri,
            dest_client=dest_client,
            dest_client_factory=dest_client_factory,
            universe=set(tickers) if tickers is not None else None,
            force=args.force,
            max_day_files=max_days,
            max_workers=args.workers,
            merge_existing=not args.fresh,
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
