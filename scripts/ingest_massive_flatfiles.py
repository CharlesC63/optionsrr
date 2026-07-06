"""PR-INGEST-703-001 — verbatim Massive flat-files mirror ingest.

Streams vendor objects byte-identically from the Massive S3-compatible
flat-files endpoint into the vendor-mirror bucket chartered by LOCK-045
am-002 (``optionsrr-703-research-569016464204``). No transcode, no gzip
re-encoding, no schema mutation. Dest key = ``massive/`` + source key
(1:1 vendor path).

Credentials: Massive creds are read from AWS Secrets Manager
(``optionsrr/massive_flatfiles``) at runtime per LOCK-045 am-002-3.
No env-var files, no dotenv, nothing committed.

Allowlisted in tests/test_lake_access_allowlist.py per LOCK-045 am-002-2
(+1 entry, shipped in the same PR as this script). This script never
touches the curated lake bucket; query_lake.py remains the lake's sole
reader.

Usage (smoke test — one year of stock day aggregates):

    ~/.local/bin/uv run --no-sync python scripts/ingest_massive_flatfiles.py \
        --group stocks --datasets day_aggs_v1 --years 2016

Usage (full stocks ingest):

    ~/.local/bin/uv run --no-sync python scripts/ingest_massive_flatfiles.py \
        --group stocks
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.client import Config as BotoConfig
from botocore.exceptions import (
    ClientError,
    EndpointConnectionError,
    HTTPClientError,
    ReadTimeoutError,
)
from botocore.exceptions import ConnectionError as BotoConnectionError

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

# Transient network failures retried by _with_retries. Botocore's connection
# errors inherit from Exception, NOT stdlib ConnectionError, so both families
# are listed (operator-approved catch-set, 2026-07-04).
_RETRYABLE_NETWORK_ERRORS = (
    BotoConnectionError,
    EndpointConnectionError,
    HTTPClientError,
    ReadTimeoutError,
    ConnectionError,
    TimeoutError,
)

DEST_BUCKET_DEFAULT = OPTIONSRR_RESEARCH_BUCKET
SECRET_ID_DEFAULT = "optionsrr/massive_flatfiles"
DEST_PREFIX = "massive/"

GROUPS: dict[str, dict] = {
    "stocks": {"vendor_prefix": "us_stocks_sip", "default_years": list(range(2016, 2027))},
    "indices": {"vendor_prefix": "us_indices", "default_years": list(range(2023, 2027))},
}
DATASETS_DEFAULT = ["day_aggs_v1", "minute_aggs_v1"]

RETRIES = 3
BACKOFF_BASE_S = 1.0

# Vendor day files are named YYYY-MM-DD.csv.gz — used for manifest date_range.
_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})\.csv\.gz$")

_print_lock = threading.Lock()


def _log(msg: str) -> None:
    with _print_lock:
        print(f"[ingest-703] {msg}", file=sys.stderr, flush=True)


def _status_code(exc: ClientError) -> int:
    return int(exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0) or 0)


def _is_403(exc: ClientError) -> bool:
    code = str(exc.response.get("Error", {}).get("Code", ""))
    return _status_code(exc) == 403 or code in {"AccessDenied", "403"}


def _is_5xx(exc: ClientError) -> bool:
    return 500 <= _status_code(exc) <= 599


def _with_retries(fn, what: str):
    """Run fn(); retry on 5xx / connection failures 3x with exponential backoff."""
    attempt = 0
    while True:
        try:
            return fn()
        except ClientError as exc:
            if _is_5xx(exc) and attempt < RETRIES:
                delay = BACKOFF_BASE_S * (2**attempt)
                _log(f"5xx on {what} (attempt {attempt + 1}/{RETRIES}); retrying in {delay:.0f}s")
                time.sleep(delay)
                attempt += 1
                continue
            raise
        except _RETRYABLE_NETWORK_ERRORS as exc:
            if attempt < RETRIES:
                delay = BACKOFF_BASE_S * (2**attempt)
                _log(
                    f"{type(exc).__name__} on {what} (attempt {attempt + 1}/{RETRIES}); retrying in {delay:.0f}s"
                )
                time.sleep(delay)
                attempt += 1
                continue
            raise


class _HashingReader:
    """File-like wrapper that SHA256-hashes and counts bytes as they stream through."""

    def __init__(self, raw) -> None:
        self._raw = raw
        self.sha256 = hashlib.sha256()
        self.bytes_read = 0

    def read(self, amt: int | None = None) -> bytes:
        chunk = self._raw.read(amt) if amt is not None else self._raw.read()
        if chunk:
            self.sha256.update(chunk)
            self.bytes_read += len(chunk)
        return chunk


def load_massive_creds(session: boto3.Session, secret_id: str, region: str) -> dict:
    sm = session.client("secretsmanager", region_name=region)
    resp = _with_retries(
        lambda: sm.get_secret_value(SecretId=secret_id), f"GetSecretValue {secret_id}"
    )
    secret = json.loads(resp["SecretString"])
    missing = {"access_key_id", "secret_access_key", "endpoint", "bucket"} - set(secret)
    if missing:
        raise SystemExit(f"secret {secret_id} missing keys: {sorted(missing)}")
    return secret


def make_source_client(secret: dict):
    return boto3.client(
        "s3",
        endpoint_url=secret["endpoint"],
        aws_access_key_id=secret["access_key_id"],
        aws_secret_access_key=secret["secret_access_key"],
        config=BotoConfig(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def list_year_keys(source, src_bucket: str, prefix: str) -> list[dict] | None:
    """List all objects under prefix. Returns None on 403 (plan-tier gating)."""
    keys: list[dict] = []
    try:
        paginator = source.get_paginator("list_objects_v2")

        def _run() -> list[dict]:
            out: list[dict] = []
            for page in paginator.paginate(Bucket=src_bucket, Prefix=prefix):
                out.extend(
                    {"key": obj["Key"], "size": obj["Size"]} for obj in page.get("Contents", [])
                )
            return out

        keys = _with_retries(_run, f"ListObjectsV2 {prefix}")
    except ClientError as exc:
        if _is_403(exc):
            return None
        raise
    return keys


def dest_size_if_exists(dest, dest_bucket: str, key: str) -> int | None:
    try:
        head = dest.head_object(Bucket=dest_bucket, Key=key)
        return int(head["ContentLength"])
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        if _status_code(exc) == 404 or code in {"404", "NoSuchKey", "NotFound"}:
            return None
        raise


def copy_object(
    source, dest, src_bucket: str, dest_bucket: str, src_key: str, expected_size: int
) -> dict:
    """Stream one object source→dest, hashing en route. Returns manifest record."""
    dest_key = DEST_PREFIX + src_key

    def _copy() -> dict:
        resp = source.get_object(Bucket=src_bucket, Key=src_key)
        extra: dict = {}
        if resp.get("ContentType"):
            extra["ContentType"] = resp["ContentType"]
        if resp.get("ContentEncoding"):
            extra["ContentEncoding"] = resp["ContentEncoding"]
        reader = _HashingReader(resp["Body"])
        dest.upload_fileobj(
            reader,
            dest_bucket,
            dest_key,
            ExtraArgs=extra,
            Config=TransferConfig(use_threads=False),
        )
        if reader.bytes_read != expected_size:
            raise RuntimeError(
                f"BYTE MISMATCH {src_key}: streamed {reader.bytes_read}, listing said {expected_size}"
            )
        return {
            "key": dest_key,
            "source_key": src_key,
            "bytes": reader.bytes_read,
            "sha256": reader.sha256.hexdigest(),
        }

    return _with_retries(_copy, f"copy {src_key}")


def _tqdm(iterable, total: int, desc: str):
    try:
        from tqdm import tqdm

        return tqdm(iterable, total=total, desc=desc, unit="obj", file=sys.stderr)
    except ImportError:
        _log(f"tqdm not installed; plain progress for {desc} ({total} objects)")
        return iterable


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--group", required=True, choices=sorted(GROUPS))
    ap.add_argument("--datasets", nargs="+", default=DATASETS_DEFAULT)
    ap.add_argument("--years", nargs="+", type=int, default=None)
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--force", action="store_true", help="re-copy even if dest size matches")
    ap.add_argument("--dest-bucket", default=DEST_BUCKET_DEFAULT)
    ap.add_argument("--profile", default="optionsrr")
    ap.add_argument("--region", default="us-east-1")
    ap.add_argument("--secret-id", default=SECRET_ID_DEFAULT)
    ap.add_argument(
        "--manifest-dir",
        default="data/manifests",
        help="local dir for the repo manifest copy ('' disables the local copy)",
    )
    args = ap.parse_args()

    if not 1 <= args.workers <= 32:
        raise SystemExit(f"--workers {args.workers} outside sane range 1..32")

    group = GROUPS[args.group]
    years = args.years or group["default_years"]
    vendor_prefix = group["vendor_prefix"]

    session = boto3.Session(profile_name=args.profile)
    secret = load_massive_creds(session, args.secret_id, args.region)
    source = make_source_client(secret)
    dest = session.client("s3", region_name=args.region)
    src_bucket = secret["bucket"]

    started = _utcnow()
    run_date = datetime.now(UTC).strftime("%Y-%m-%d")
    manifest: dict = {
        "ingest_run_id": f"703-{run_date}-{args.group}",
        "bucket": args.dest_bucket,
        "source_endpoint": secret["endpoint"],
        "group": args.group,
        "started_at_utc": started,
        "completed_at_utc": None,
        "datasets": {},
        "objects": [],
    }

    for dataset in args.datasets:
        ds_name = f"{vendor_prefix}/{dataset}"
        ds_stats = {
            "objects": 0,
            "bytes": 0,
            "skipped_existing": 0,
            "skipped_403_years": [],
            "skipped_403_objects": 0,
            "skipped_403_dates": [None, None],
            "date_range": [None, None],
        }
        manifest["datasets"][ds_name] = ds_stats

        for year in years:
            prefix = f"{vendor_prefix}/{dataset}/{year}/"
            listing = list_year_keys(source, src_bucket, prefix)
            if listing is None:
                _log(f"403 on {prefix} — plan tier does not grant this year; skipping")
                ds_stats["skipped_403_years"].append(year)
                continue
            if not listing:
                _log(f"empty listing for {prefix}; nothing to copy")
                continue
            _log(f"{prefix}: {len(listing)} objects, {sum(o['size'] for o in listing):,} bytes")

            todo: list[dict] = []
            for obj in listing:
                existing = (
                    None
                    if args.force
                    else dest_size_if_exists(dest, args.dest_bucket, DEST_PREFIX + obj["key"])
                )
                if existing is not None and existing == obj["size"]:
                    ds_stats["skipped_existing"] += 1
                else:
                    todo.append(obj)

            failures: list[str] = []
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                futures = {
                    pool.submit(
                        copy_object,
                        source,
                        dest,
                        src_bucket,
                        args.dest_bucket,
                        obj["key"],
                        obj["size"],
                    ): obj["key"]
                    for obj in todo
                }
                for fut in _tqdm(
                    as_completed(futures), total=len(futures), desc=f"{ds_name}/{year}"
                ):
                    key = futures[fut]
                    try:
                        record = fut.result()
                    except ClientError as exc:
                        if _is_403(exc):
                            # Rolling plan-tier window enforced per object
                            # (discovered 2026-07-04 smoke test): record + continue.
                            ds_stats["skipped_403_objects"] += 1
                            m = _DATE_RE.search(key)
                            if m:
                                d = m.group(1)
                                lo, hi = ds_stats["skipped_403_dates"]
                                ds_stats["skipped_403_dates"] = [
                                    d if lo is None or d < lo else lo,
                                    d if hi is None or d > hi else hi,
                                ]
                            continue
                        failures.append(f"{key}: {exc}")
                        continue
                    except Exception as exc:
                        failures.append(f"{key}: {exc}")
                        continue
                    manifest["objects"].append(record)
                    ds_stats["objects"] += 1
                    ds_stats["bytes"] += record["bytes"]
                    m = _DATE_RE.search(key)
                    if m:
                        d = m.group(1)
                        lo, hi = ds_stats["date_range"]
                        ds_stats["date_range"] = [
                            d if lo is None or d < lo else lo,
                            d if hi is None or d > hi else hi,
                        ]

            if failures:
                _log(f"FAIL LOUD: {len(failures)} object(s) failed in {prefix}:")
                for f in failures[:20]:
                    _log(f"  - {f}")
                return 1

    manifest["completed_at_utc"] = _utcnow()
    manifest_key = f"_manifests/ingest_703_{args.group}_{run_date}.json"
    body = json.dumps(manifest, indent=2).encode()
    _with_retries(
        lambda: dest.put_object(
            Bucket=args.dest_bucket, Key=manifest_key, Body=body, ContentType="application/json"
        ),
        f"PutObject {manifest_key}",
    )
    _log(f"manifest written: s3://{args.dest_bucket}/{manifest_key} ({len(body):,} bytes)")

    if args.manifest_dir:
        local = Path(args.manifest_dir) / f"ingest_703_{args.group}_{run_date}.json"
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(body)
        _log(f"local manifest copy: {local}")

    total_objs = sum(d["objects"] for d in manifest["datasets"].values())
    total_bytes = sum(d["bytes"] for d in manifest["datasets"].values())
    skipped = sum(d["skipped_existing"] for d in manifest["datasets"].values())
    skipped_403 = sum(d["skipped_403_objects"] for d in manifest["datasets"].values())
    _log(
        f"DONE group={args.group} copied={total_objs} bytes={total_bytes:,} "
        f"skipped_existing={skipped} skipped_403_objects={skipped_403}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
