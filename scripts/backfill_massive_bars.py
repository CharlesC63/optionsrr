"""Backfill / top-up the Massive bars-only research lake (M1.1 PR-MASSIVE-TOPUP-001).

Materialises Massive flat-files -> per-(ticker, year) RAW Parquet, and pulls the
splits/dividends reference. RAW only; adjustment is a read-time concern of
``optionsr.data.massive_bars_lake``.

Destination is the consolidated research lake
``s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet``
(LOCK-045 §4.1). Every destination Parquet PutObject sets
``StorageClass=INTELLIGENT_TIERING`` at write time (Path A / K42) — the manifest
object stays in the default Standard tier. Re-running ``--incremental --yes`` on
an up-to-date lake is a no-op (existing partitions are GET-compared and skipped
when byte-identical).

This is the OPERATOR's bulk-write tool. The destination bucket is operator-gated;
the FULL ~2,514-day, all-ticker backfill is an explicit command (``--yes``),
never run inside a PR.

Examples
--------
Bounded smoke (handful of tickers, full history) to a LOCAL lake — no AWS:
    uv run python scripts/backfill_massive_bars.py --smoke --local-root /tmp/mbars_smoke

Daily incremental top-up (current year only):
    uv run python scripts/backfill_massive_bars.py --incremental --yes

FULL backfill (operator, explicit):
    uv run python scripts/backfill_massive_bars.py --start 2016-06-20 --yes

Refresh the SHA256 manifest from existing lake objects (no ingest):
    uv run python scripts/backfill_massive_bars.py --manifest-only --yes
"""

from __future__ import annotations

import argparse
import dataclasses
import logging
import sys
from datetime import UTC, date, datetime

from optionsr.ingest.massive_bars import source as src
from optionsr.ingest.massive_bars.config import load_config
from optionsr.ingest.massive_bars.ingest import (
    ingest_bars,
    ingest_corporate_actions,
    write_manifest,
)

# A small, discriminating smoke set: NVDA (clean 10:1 split 2024-06-10) and TWTR
# (delisted Oct-2022 — exercises the survivorship path).
SMOKE_TICKERS = ["NVDA", "TWTR", "AAPL"]
SMOKE_MAX_DAY_FILES = 60


def _today() -> date:
    return datetime.now(UTC).date()


def _parse_date(s: str) -> date:
    return date.fromisoformat(s)


def _is_not_found(exc: Exception) -> bool:
    resp = getattr(exc, "response", {}) or {}
    code = str(resp.get("Error", {}).get("Code", ""))
    status = resp.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return code in {"404", "NoSuchBucket", "NotFound"} or status == 404


def _preflight_s3(cfg, bucket: str) -> int:
    """STS GetCallerIdentity (logged) + HeadBucket on the lake. Return rc.

    Identity is logged before any write so the operator can confirm the role is
    ``OptionsRR-DevSurface-MacBook`` (the script never mints credentials). A 404
    on HeadBucket means the lake is missing — that is an operator-facing failure
    (the lake should already exist from M1.0), not an auto-create.
    """
    try:
        sts = src.make_dest_sts_client(profile_name="optionsrr", region_name=cfg.region)
        ident = sts.get_caller_identity()
        print(
            f"[preflight] sts identity account={ident.get('Account')} arn={ident.get('Arn')}",
        )
    except Exception as exc:
        print(f"[preflight] STS GetCallerIdentity FAILED: {exc}", file=sys.stderr)
        return 1
    try:
        s3 = src.make_dest_s3_client(profile_name="optionsrr", region_name=cfg.region)
        s3.head_bucket(Bucket=bucket)
        print(f"[preflight] HeadBucket ok bucket={bucket}")
    except Exception as exc:
        if _is_not_found(exc):
            print(
                f"[preflight] lake bucket {bucket!r} not found (HeadBucket 404). "
                "The research lake should already exist from M1.0 — create/verify it "
                "before running the top-up writer.",
                file=sys.stderr,
            )
        else:
            print(f"[preflight] HeadBucket FAILED for {bucket!r}: {exc}", file=sys.stderr)
        return 1
    return 0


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
        "--manifest-only",
        action="store_true",
        help="skip ingest; regenerate _manifests/massive-stocks.sha256 from existing lake objects",
    )
    ap.add_argument(
        "--no-manifest",
        action="store_true",
        help="skip the post-run manifest refresh (ingest only)",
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

    # Governance guard: any mutating S3 run needs --yes. A full (all-ticker)
    # backfill, an incremental top-up, OR a manifest rewrite all touch the real
    # lake, so all of them are gated (a local file:// lake and the bounded smoke
    # / explicit --tickers scope are exempt for fast iteration).
    needs_yes = is_s3 and not args.smoke and (tickers is None or args.manifest_only)
    if needs_yes and not args.yes:
        print(
            "REFUSING mutating S3 run without --yes.\n"
            f"  lake   = {lake_uri}\n  window = {start} .. {end}\n"
            "Re-run with --yes (operator-gated bulk write), or use --smoke / --tickers / --local-root.",
            file=sys.stderr,
        )
        return 2

    print(f"[backfill] lake={lake_uri} what={args.what} window={start}..{end}")
    print(f"[backfill] tickers={'ALL' if tickers is None else tickers} max_day_files={max_days}")
    print(f"[backfill] storage_class={cfg.storage_class} (Path A / K42)")

    # Pre-flight (S3 only): STS identity logged + HeadBucket before any write.
    if is_s3:
        rc = _preflight_s3(cfg, cfg.bucket)
        if rc != 0:
            return rc

    dest_client = (
        src.make_dest_s3_client(profile_name="optionsrr", region_name=cfg.region) if is_s3 else None
    )

    # --manifest-only: regenerate the manifest from existing lake objects, no ingest.
    if args.manifest_only:
        n = write_manifest(cfg=cfg, lake_uri=lake_uri, dest_client=dest_client)
        print(f"[manifest] regenerated {n} entries at {cfg.manifest_key}")
        print("[backfill] done")
        return 0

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
            storage_class=cfg.storage_class,
        )
        print(
            f"[bars] years={report.years_processed} skipped={report.years_skipped} "
            f"day_files={report.day_files} forbidden_403={report.forbidden_days} "
            f"partitions_written={report.partitions_written} "
            f"partitions_unchanged={report.partitions_unchanged} rows={report.rows_written}"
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
                storage_class=cfg.storage_class,
            )
            print(f"[corpactions] {counts}")

    # Post-run: refresh the substrate manifest (unless suppressed).
    if not args.no_manifest:
        n = write_manifest(cfg=cfg, lake_uri=lake_uri, dest_client=dest_client)
        print(f"[manifest] refreshed {n} entries at {cfg.manifest_key}")

    print("[backfill] done")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
