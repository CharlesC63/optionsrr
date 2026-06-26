"""Backfill / top-up the Massive indices research lake (M1.2).

Destination:
``s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet``.
Every destination Parquet PutObject sets ``StorageClass=INTELLIGENT_TIERING`` at
write time (Path A / K42); the manifest object remains in the default Standard
tier.
"""

from __future__ import annotations

import argparse
import dataclasses
import sys
from datetime import UTC, date, datetime

from optionsr.ingest.massive_indices import source as src
from optionsr.ingest.massive_indices.config import load_config, load_universe_symbols
from optionsr.ingest.massive_indices.ingest import (
    ingest_indices,
    latest_partition_year,
    write_manifest,
)


def _today() -> date:
    return datetime.now(UTC).date()


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def _parse_symbols(value: str) -> list[str]:
    symbols = [s.strip().upper() for s in value.split(",") if s.strip()]
    if not symbols:
        raise argparse.ArgumentTypeError("--symbols parsed to an empty set")
    return symbols


def _is_not_found(exc: Exception) -> bool:
    resp = getattr(exc, "response", {}) or {}
    code = str(resp.get("Error", {}).get("Code", ""))
    status = resp.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return code in {"404", "NoSuchBucket", "NotFound"} or status == 404


def _preflight_s3(cfg, bucket: str) -> int:
    """STS GetCallerIdentity (logged) + HeadBucket on the lake. Return rc."""
    try:
        sts = src.make_dest_sts_client(profile_name="optionsrr", region_name=cfg.region)
        ident = sts.get_caller_identity()
        print(f"[preflight] sts identity account={ident.get('Account')} arn={ident.get('Arn')}")
    except Exception as exc:
        print(f"[preflight] STS GetCallerIdentity FAILED: {exc}", file=sys.stderr)
        return 2
    try:
        s3 = src.make_dest_s3_client(profile_name="optionsrr", region_name=cfg.region)
        s3.head_bucket(Bucket=bucket)
        print(f"[preflight] HeadBucket ok bucket={bucket}")
    except Exception as exc:
        if _is_not_found(exc):
            print(f"[preflight] lake bucket {bucket!r} not found", file=sys.stderr)
        else:
            print(f"[preflight] HeadBucket FAILED for {bucket!r}: {exc}", file=sys.stderr)
        return 2
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", type=_parse_date, default=None, help="YYYY-MM-DD")
    ap.add_argument("--end", type=_parse_date, default=None, help="YYYY-MM-DD (default: today)")
    ap.add_argument("--incremental", action="store_true", help="start at last written year + 1")
    ap.add_argument("--symbols", type=_parse_symbols, default=None, help="comma-separated symbols")
    ap.add_argument("--yes", action="store_true", help="confirm a mutating run")
    ap.add_argument("--manifest-only", action="store_true", help="regenerate manifest from lake state")
    ap.add_argument("--no-manifest", action="store_true", help="skip post-run manifest refresh")
    ap.add_argument("--local-root", default=None, help="write to file://<root> instead of S3")
    ap.add_argument("--bucket", default=None, help="override config lake bucket")
    ap.add_argument("--region", default=None, help="override config lake region")
    args = ap.parse_args(argv)

    cfg = load_config()
    if args.bucket or args.region:
        cfg = dataclasses.replace(
            cfg,
            bucket=args.bucket or cfg.bucket,
            region=args.region or cfg.region,
        )
    lake_uri = f"file://{args.local_root}" if args.local_root else cfg.lake_uri
    is_s3 = lake_uri.startswith("s3://")
    symbols = args.symbols or load_universe_symbols(cfg)
    end = args.end or _today()
    start = args.start or cfg.floor_date

    if args.incremental and args.start is not None:
        ap.error("--incremental and --start are mutually exclusive")
    if args.manifest_only and args.no_manifest:
        ap.error("--manifest-only and --no-manifest are mutually exclusive")

    if not args.yes:
        action = "manifest refresh" if args.manifest_only else "indices ingest"
        window = "incremental" if args.incremental else f"{start}..{end}"
        print(f"[dry-run] would run {action} lake={lake_uri} window={window}")
        print(f"[dry-run] symbols={symbols}")
        print("[dry-run] no destination objects written; re-run with --yes to mutate")
        return 0

    dest_client = None
    if is_s3:
        rc = _preflight_s3(cfg, cfg.bucket)
        if rc != 0:
            return 2
        dest_client = src.make_dest_s3_client(profile_name="optionsrr", region_name=cfg.region)

    if args.incremental:
        last_year = latest_partition_year(lake_uri, dest_client, symbols=set(symbols))
        start = cfg.floor_date if last_year is None else date(last_year + 1, 1, 1)
        if start > end:
            print(f"[backfill] no-op: latest partition year {last_year} already covers {end.year}")
            return 4

    print(f"[backfill] lake={lake_uri} window={start}..{end}")
    print(f"[backfill] symbols={symbols}")
    print(f"[backfill] storage_class={cfg.storage_class} (Path A / K42)")

    if args.manifest_only:
        n = write_manifest(cfg=cfg, lake_uri=lake_uri, dest_client=dest_client)
        print(f"[manifest] regenerated {n} entries at {cfg.manifest_key}")
        return 0 if n else 4

    summary = ingest_indices(
        symbols,
        start,
        end,
        lake_uri=lake_uri,
        cfg=cfg,
        dest_client=dest_client,
        storage_class=cfg.storage_class,
    )
    print(
        f"[indices] days={summary.days_processed} missing={summary.days_missing} "
        f"partial_failures={summary.partial_failures} "
        f"partitions_written={summary.partitions_written} "
        f"partitions_unchanged={summary.partitions_unchanged} rows={summary.rows_written}"
    )
    if not args.no_manifest:
        n = write_manifest(cfg=cfg, lake_uri=lake_uri, dest_client=dest_client)
        print(f"[manifest] refreshed {n} entries at {cfg.manifest_key}")
    if summary.partial_failures:
        return 3
    if summary.partitions_written == 0:
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
