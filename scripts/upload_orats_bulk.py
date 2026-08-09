"""One-shot ORATS Historical Bulk uploader for the OptionsRR research lake.

Uploads locally staged ORATS Historical Strikes zip archives into
``s3://{OPTIONSRR_RESEARCH_BUCKET}/orats-strikes/raw/`` (historically
``optionsrr-research-lake``, deleted 2026-07-04 — LOCK-045 am-003).

The uploader is intentionally idempotent and resumable.  It hashes each local
zip, writes a sha256sum-compatible manifest, uploads missing or mismatched S3
objects with the hash recorded as object metadata, and skips objects whose size
and metadata already match.  Raw zip objects are written directly into S3
Intelligent-Tiering at PutObject time (LOCK-045 Path A); the small manifest is
left in Standard storage.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import shutil
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

DEFAULT_BUCKET = OPTIONSRR_RESEARCH_BUCKET
DEFAULT_PREFIX = "orats-strikes/raw/"
DEFAULT_REGION = "us-east-1"
DEFAULT_MAX_CONCURRENCY = 8
DOCX_NAME = "ORATS Strikes Description 1.1.docx"
DOCX_KEY = "orats-strikes/_docs/ORATS_Strikes_Description_1.1.docx"
MANIFEST_LOCAL = Path("/tmp/orats_strikes_raw_manifest_pending.sha256")
MANIFEST_KEY = "_manifests/orats-strikes-raw.sha256"
EXPECTED_ZIP_COUNT = 4_905
ZIP_COUNT_MIN = 4_500
ZIP_COUNT_MAX = 5_200
HASH_CHUNK_BYTES = 8 * 1024 * 1024
ZIP_STORAGE_CLASS = "INTELLIGENT_TIERING"
PUBLIC_ACCESS_BLOCK = {
    "BlockPublicAcls": True,
    "IgnorePublicAcls": True,
    "BlockPublicPolicy": True,
    "RestrictPublicBuckets": True,
}

LOG = logging.getLogger("upload_orats_bulk")


class PreflightError(RuntimeError):
    """Pre-flight validation failed."""


class ManifestMismatchError(RuntimeError):
    """Uploaded manifest does not match local manifest bytes."""


@dataclass(frozen=True)
class LocalObject:
    path: Path
    basename: str
    size: int
    sha256: str
    key: str
    content_type: str


@dataclass(frozen=True)
class UploadResult:
    status: str
    key: str
    bytes_transferred: int = 0
    error: str | None = None


def configure_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="Bulk archive root (H2, addendum 55: no machine-baked default — "
        "post-migration home is /Volumes/ORR-DATA/ORATS_Historical_Bulk)",
    )
    parser.add_argument("--bucket", default=DEFAULT_BUCKET)
    parser.add_argument("--prefix", default=DEFAULT_PREFIX)
    parser.add_argument("--region", default=DEFAULT_REGION)
    parser.add_argument("--dry-run", action="store_true", help="Enumerate/check only; no writes")
    parser.add_argument(
        "--manifest-only",
        action="store_true",
        help="Regenerate the S3 manifest from existing objects and skip data uploads",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Required for all mutating runs; dry-run is exempt",
    )
    parser.add_argument(
        "--max-concurrency",
        type=int,
        default=DEFAULT_MAX_CONCURRENCY,
        help="Parallel upload worker count (default: 8)",
    )
    parser.add_argument(
        "--relocate",
        action="store_true",
        help="After full success, move local source contents to the cold-backup archive",
    )
    parser.add_argument(
        "--relocate-target",
        type=Path,
        default=None,
        help="Cold-backup archive path; REQUIRED with --relocate (H2, addendum "
        "55: no silent Application-Support default)",
    )
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    if getattr(args, "relocate", False) and args.relocate_target is None:
        parser.error("--relocate requires an explicit --relocate-target")
    return args


def normalize_prefix(prefix: str) -> str:
    cleaned = prefix.strip().lstrip("/")
    return cleaned if cleaned.endswith("/") else f"{cleaned}/"


def make_clients(region: str):
    session = boto3.Session(region_name=region)
    config = Config(retries={"max_attempts": 5, "mode": "standard"}, max_pool_connections=32)
    return session.client("s3", config=config), session.client("sts", config=config)


def sha256_file(path: Path, chunk_bytes: int = HASH_CHUNK_BYTES) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_bytes), b""):
            digest.update(chunk)
    return digest.hexdigest()


def discover_zip_paths(source: Path) -> list[Path]:
    if not source.exists() or not source.is_dir():
        raise PreflightError(f"source directory not readable: {source}")
    zips = [p for p in source.rglob("ORATS_SMV_Strikes_*.zip") if p.is_file()]
    zips.sort(key=lambda p: p.name)
    count = len(zips)
    if count != EXPECTED_ZIP_COUNT:
        LOG.warning(
            "zip_count_drift expected=%s actual=%s source=%s", EXPECTED_ZIP_COUNT, count, source
        )
    if count < ZIP_COUNT_MIN or count > ZIP_COUNT_MAX:
        raise PreflightError(
            f"zip count outside safety bounds: actual={count} expected={EXPECTED_ZIP_COUNT} "
            f"bounds={ZIP_COUNT_MIN}-{ZIP_COUNT_MAX}"
        )
    return zips


def build_manifest(
    source: Path,
    prefix: str,
    manifest_path: Path = MANIFEST_LOCAL,
    write_file: bool = True,
) -> list[LocalObject]:
    """Hash local zips and write canonical `<sha>  <basename>` manifest lines."""
    prefix = normalize_prefix(prefix)
    zips = discover_zip_paths(source)
    objects: list[LocalObject] = []
    for idx, path in enumerate(zips, start=1):
        digest = sha256_file(path)
        objects.append(
            LocalObject(
                path=path,
                basename=path.name,
                size=path.stat().st_size,
                sha256=digest,
                key=f"{prefix}{path.name}",
                content_type="application/zip",
            )
        )
        if idx % 250 == 0:
            LOG.info("manifest_hash_progress hashed=%s total=%s", idx, len(zips))

    objects.sort(key=lambda item: item.basename)
    if write_file:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        payload = "".join(f"{obj.sha256}  {obj.basename}\n" for obj in objects)
        manifest_path.write_text(payload, encoding="utf-8")
        LOG.info("manifest_written path=%s entries=%s", manifest_path, len(objects))
    return objects


def validate_docx(source: Path) -> Path:
    docx = source / DOCX_NAME
    if not docx.is_file():
        raise PreflightError(f"companion docx missing: {docx}")
    return docx


def build_docx_object(source: Path) -> LocalObject:
    docx = validate_docx(source)
    return LocalObject(
        path=docx,
        basename=docx.name,
        size=docx.stat().st_size,
        sha256=sha256_file(docx),
        key=DOCX_KEY,
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


def is_not_found(exc: ClientError) -> bool:
    code = str(exc.response.get("Error", {}).get("Code", ""))
    status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return code in {"404", "NoSuchBucket", "NoSuchKey", "NotFound"} or status == 404


def ensure_bucket(s3, bucket: str, region: str, dry_run: bool = False) -> None:
    try:
        s3.head_bucket(Bucket=bucket)
        LOG.info("bucket_exists bucket=%s", bucket)
        return
    except ClientError as exc:
        if not is_not_found(exc):
            raise PreflightError(f"HeadBucket failed for {bucket}: {exc}") from exc

    if dry_run:
        LOG.info("dry_run_would_create_bucket bucket=%s region=%s", bucket, region)
        return

    kwargs: dict[str, object] = {"Bucket": bucket}
    # S3's us-east-1 API requires omitting CreateBucketConfiguration; the result
    # is still a us-east-1 bucket.  Non-us-east-1 regions must pass the constraint.
    if region != "us-east-1":
        kwargs["CreateBucketConfiguration"] = {"LocationConstraint": region}
    s3.create_bucket(**kwargs)
    LOG.info("bucket_created bucket=%s region=%s", bucket, region)


def ensure_versioning(s3, bucket: str, dry_run: bool = False) -> None:
    status = s3.get_bucket_versioning(Bucket=bucket).get("Status")
    if status == "Enabled":
        LOG.info("versioning_enabled bucket=%s", bucket)
        return
    if dry_run:
        LOG.info("dry_run_would_enable_versioning bucket=%s current=%s", bucket, status)
        return
    s3.put_bucket_versioning(Bucket=bucket, VersioningConfiguration={"Status": "Enabled"})
    LOG.info("versioning_applied bucket=%s", bucket)


def ensure_public_access_block(s3, bucket: str, dry_run: bool = False) -> None:
    current: dict[str, bool] | None = None
    try:
        current = s3.get_public_access_block(Bucket=bucket).get("PublicAccessBlockConfiguration")
    except ClientError as exc:
        if not is_not_found(exc) and exc.response.get("Error", {}).get("Code") not in {
            "NoSuchPublicAccessBlockConfiguration"
        }:
            raise PreflightError(f"GetPublicAccessBlock failed for {bucket}: {exc}") from exc
    if current == PUBLIC_ACCESS_BLOCK:
        LOG.info("public_access_block_ok bucket=%s", bucket)
        return
    if dry_run:
        LOG.info("dry_run_would_apply_public_access_block bucket=%s", bucket)
        return
    s3.put_public_access_block(Bucket=bucket, PublicAccessBlockConfiguration=PUBLIC_ACCESS_BLOCK)
    LOG.info("public_access_block_applied bucket=%s", bucket)


def encryption_is_sse_s3(config: dict) -> bool:
    for rule in config.get("Rules", []):
        default = rule.get("ApplyServerSideEncryptionByDefault", {})
        if default.get("SSEAlgorithm") == "AES256":
            return True
    return False


def ensure_encryption(s3, bucket: str, dry_run: bool = False) -> None:
    current: dict | None = None
    try:
        current = s3.get_bucket_encryption(Bucket=bucket).get("ServerSideEncryptionConfiguration")
    except ClientError as exc:
        if not is_not_found(exc) and exc.response.get("Error", {}).get("Code") not in {
            "ServerSideEncryptionConfigurationNotFoundError"
        }:
            raise PreflightError(f"GetBucketEncryption failed for {bucket}: {exc}") from exc
    if current and encryption_is_sse_s3(current):
        LOG.info("encryption_ok bucket=%s algorithm=AES256", bucket)
        return
    if dry_run:
        LOG.info("dry_run_would_apply_encryption bucket=%s algorithm=AES256", bucket)
        return
    s3.put_bucket_encryption(
        Bucket=bucket,
        ServerSideEncryptionConfiguration={
            "Rules": [
                {
                    "ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"},
                    "BucketKeyEnabled": False,
                }
            ]
        },
    )
    LOG.info("encryption_applied bucket=%s algorithm=AES256", bucket)


def preflight_aws(s3, sts, bucket: str, region: str, dry_run: bool = False) -> None:
    ident = sts.get_caller_identity()
    LOG.info("sts_identity account=%s arn=%s", ident.get("Account"), ident.get("Arn"))
    ensure_bucket(s3, bucket, region, dry_run=dry_run)
    if dry_run:
        try:
            s3.head_bucket(Bucket=bucket)
        except ClientError as exc:
            if is_not_found(exc):
                return
            raise
    ensure_versioning(s3, bucket, dry_run=dry_run)
    ensure_public_access_block(s3, bucket, dry_run=dry_run)
    ensure_encryption(s3, bucket, dry_run=dry_run)


def remote_matches(s3, bucket: str, obj: LocalObject) -> bool:
    head = s3.head_object(Bucket=bucket, Key=obj.key)
    metadata = {k.lower(): v for k, v in head.get("Metadata", {}).items()}
    return (
        head.get("ContentLength") == obj.size and metadata.get("orats_source_sha256") == obj.sha256
    )


def upload_once(s3, bucket: str, obj: LocalObject) -> UploadResult:
    try:
        if remote_matches(s3, bucket, obj):
            return UploadResult(status="skipped", key=obj.key)
        status = "re_uploaded"
    except ClientError as exc:
        if not is_not_found(exc):
            raise
        status = "uploaded"

    s3.upload_file(
        str(obj.path),
        bucket,
        obj.key,
        ExtraArgs={
            "Metadata": {"orats_source_sha256": obj.sha256},
            "ContentType": obj.content_type,
            "StorageClass": ZIP_STORAGE_CLASS,
        },
    )
    return UploadResult(status=status, key=obj.key, bytes_transferred=obj.size)


def upload_with_retries(
    s3,
    bucket: str,
    obj: LocalObject,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> UploadResult:
    delays = [1, 4, 16]
    for attempt in range(len(delays) + 1):
        try:
            return upload_once(s3, bucket, obj)
        except Exception as exc:
            if attempt == len(delays):
                return UploadResult(status="failed", key=obj.key, error=repr(exc))
            LOG.warning(
                "upload_retry key=%s attempt=%s next_delay_s=%s error=%r",
                obj.key,
                attempt + 1,
                delays[attempt],
                exc,
            )
            sleep_fn(delays[attempt])
    raise AssertionError("unreachable")


def append_log(path: Path, line: str, lock: Lock) -> None:
    with lock:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line.rstrip() + "\n")


def upload_objects(
    s3,
    bucket: str,
    objects: list[LocalObject],
    max_concurrency: int,
    log_dir: Path | None = None,
) -> list[UploadResult]:
    if log_dir is None:
        log_dir = Path.cwd()
    failures: list[UploadResult] = []
    total = len(objects)
    start = time.time()
    lock = Lock()
    processed = 0
    transferred = 0
    reuploaded_log = log_dir / "re_uploaded.log"
    failed_log = log_dir / "failed_uploads.log"

    with ThreadPoolExecutor(max_workers=max(1, max_concurrency)) as executor:
        futures = [executor.submit(upload_with_retries, s3, bucket, obj) for obj in objects]
        for future in as_completed(futures):
            result = future.result()
            processed += 1
            transferred += result.bytes_transferred
            if result.status == "re_uploaded":
                append_log(reuploaded_log, result.key, lock)
            elif result.status == "failed":
                append_log(failed_log, f"{result.key}\t{result.error}", lock)
                failures.append(result)

            if processed % 50 == 0 or processed == total:
                elapsed = max(time.time() - start, 0.001)
                rate = processed / elapsed
                remaining = max(total - processed, 0)
                eta = remaining / rate if rate else 0.0
                LOG.info(
                    "upload_progress processed=%s total=%s transferred_mb=%.1f elapsed_s=%.1f eta_s=%.1f",
                    processed,
                    total,
                    transferred / (1024 * 1024),
                    elapsed,
                    eta,
                )
    return failures


def finalize_manifest(s3, bucket: str, manifest_path: Path = MANIFEST_LOCAL) -> None:
    body = manifest_path.read_bytes()
    s3.put_object(Bucket=bucket, Key=MANIFEST_KEY, Body=body, ContentType="text/plain")
    fetched = s3.get_object(Bucket=bucket, Key=MANIFEST_KEY)["Body"].read()
    if fetched != body:
        raise ManifestMismatchError(f"S3 manifest mismatch key={MANIFEST_KEY}")
    LOG.info(
        "manifest_uploaded_and_verified bucket=%s key=%s bytes=%s", bucket, MANIFEST_KEY, len(body)
    )


def manifest_from_existing_s3(s3, bucket: str, prefix: str, manifest_path: Path) -> int:
    prefix = normalize_prefix(prefix)
    rows: list[tuple[str, str]] = []
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for item in page.get("Contents", []) or []:
            key = item["Key"]
            if not key.endswith(".zip"):
                continue
            head = s3.head_object(Bucket=bucket, Key=key)
            digest = {k.lower(): v for k, v in head.get("Metadata", {}).items()}.get(
                "orats_source_sha256"
            )
            if not digest or len(digest) != 64:
                raise PreflightError(f"missing or invalid sha256 metadata on s3://{bucket}/{key}")
            rows.append((Path(key).name, digest))
    rows.sort(key=lambda row: row[0])
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text("".join(f"{digest}  {basename}\n" for basename, digest in rows))
    LOG.info("manifest_rebuilt_from_s3 path=%s entries=%s", manifest_path, len(rows))
    return len(rows)


def relocate_source(source: Path, target: Path, bucket: str, prefix: str) -> None:
    target.mkdir(parents=True, exist_ok=True)
    moved = 0
    for item in source.iterdir():
        if item.name == "README.txt":
            continue
        dest = target / item.name
        if dest.exists():
            raise PreflightError(f"relocation target already exists: {dest}")
        shutil.move(str(item), str(dest))
        moved += 1
    readme = source / "README.txt"
    readme.write_text(
        "ORATS Historical Bulk archive relocated.\n"
        f"Local cold backup: {target}\n"
        f"S3 raw prefix: s3://{bucket}/{normalize_prefix(prefix)}\n",
        encoding="utf-8",
    )
    LOG.info("source_relocated moved_entries=%s target=%s", moved, target)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    configure_logging(args.verbose)

    if not args.dry_run and not args.yes:
        LOG.error("missing_confirmation_gate add --yes for mutating runs")
        return 4
    if args.max_concurrency < 1:
        LOG.error("invalid_max_concurrency value=%s", args.max_concurrency)
        return 1

    try:
        s3, sts = make_clients(args.region)
        preflight_aws(s3, sts, args.bucket, args.region, dry_run=args.dry_run)

        if args.dry_run:
            zips = discover_zip_paths(args.source)
            docx = args.source / DOCX_NAME
            LOG.info(
                "dry_run_complete source=%s zip_count=%s docx_present=%s writes=0",
                args.source,
                len(zips),
                docx.is_file(),
            )
            return 0

        if args.manifest_only:
            manifest_from_existing_s3(s3, args.bucket, args.prefix, MANIFEST_LOCAL)
            finalize_manifest(s3, args.bucket, MANIFEST_LOCAL)
            return 0

        objects = build_manifest(args.source, args.prefix, MANIFEST_LOCAL, write_file=True)
        failures = upload_objects(s3, args.bucket, objects, args.max_concurrency)
        if failures:
            LOG.error("partial_upload_failure failed=%s", len(failures))
            return 2

        docx_obj = build_docx_object(args.source)
        docx_result = upload_with_retries(s3, args.bucket, docx_obj)
        if docx_result.status == "failed":
            LOG.error("docx_upload_failed key=%s error=%s", docx_result.key, docx_result.error)
            return 2
        LOG.info("docx_upload_status status=%s key=%s", docx_result.status, docx_result.key)

        finalize_manifest(s3, args.bucket, MANIFEST_LOCAL)

        if args.relocate:
            relocate_source(args.source, args.relocate_target, args.bucket, args.prefix)
        return 0
    except ManifestMismatchError as exc:
        LOG.error("manifest_mismatch error=%s", exc)
        return 3
    except PreflightError as exc:
        LOG.error("preflight_failure error=%s", exc)
        return 1
    except ClientError as exc:
        LOG.error("aws_failure error=%s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
