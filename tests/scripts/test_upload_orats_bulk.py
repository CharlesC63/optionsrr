from __future__ import annotations

import hashlib
import re
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

import scripts.apply_lake_lifecycle as lifecycle
import scripts.upload_orats_bulk as upload

BUCKET = "optionsrr-703-research-569016464204"
REGION = "us-east-1"


@pytest.fixture
def aws(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    with mock_aws():
        s3 = boto3.client("s3", region_name=REGION)
        sts = boto3.client("sts", region_name=REGION)
        yield s3, sts


def _patch_expected_count(monkeypatch, count: int) -> None:
    monkeypatch.setattr(upload, "EXPECTED_ZIP_COUNT", count)
    monkeypatch.setattr(upload, "ZIP_COUNT_MIN", count)
    monkeypatch.setattr(upload, "ZIP_COUNT_MAX", count)


def _write_source(tmp_path: Path, names: list[str]) -> Path:
    source = tmp_path / "ORATS_Historical_Bulk"
    (source / "2026").mkdir(parents=True)
    for name in names:
        (source / "2026" / name).write_bytes(f"payload:{name}".encode())
    (source / upload.DOCX_NAME).write_bytes(b"docx-bytes")
    return source


def _local_object(path: Path, key: str | None = None) -> upload.LocalObject:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return upload.LocalObject(
        path=path,
        basename=path.name,
        size=path.stat().st_size,
        sha256=digest,
        key=key or f"orats-strikes/raw/{path.name}",
        content_type="application/zip",
    )


def test_bucket_substrate_creation_is_idempotent(aws):
    s3, sts = aws

    upload.preflight_aws(s3, sts, BUCKET, REGION, dry_run=False)
    upload.preflight_aws(s3, sts, BUCKET, REGION, dry_run=False)

    assert s3.get_bucket_versioning(Bucket=BUCKET)["Status"] == "Enabled"
    pab = s3.get_public_access_block(Bucket=BUCKET)["PublicAccessBlockConfiguration"]
    assert pab == upload.PUBLIC_ACCESS_BLOCK
    enc = s3.get_bucket_encryption(Bucket=BUCKET)["ServerSideEncryptionConfiguration"]
    assert upload.encryption_is_sse_s3(enc)


def test_sha256_manifest_format_is_two_spaces_basename_only_sorted(tmp_path, monkeypatch):
    names = ["ORATS_SMV_Strikes_20260103.zip", "ORATS_SMV_Strikes_20250102.zip"]
    _patch_expected_count(monkeypatch, len(names))
    source = _write_source(tmp_path, names)
    manifest_path = tmp_path / "manifest.sha256"

    objects = upload.build_manifest(source, "orats-strikes/raw/", manifest_path)

    assert [obj.basename for obj in objects] == sorted(names)
    lines = manifest_path.read_text().splitlines()
    assert len(lines) == len(names)
    assert lines == sorted(lines, key=lambda line: line.split("  ", 1)[1])
    for line in lines:
        assert re.fullmatch(r"[0-9a-f]{64}  ORATS_SMV_Strikes_\d{8}\.zip", line)
        assert "/" not in line.split("  ", 1)[1]
        assert "  " in line
        assert "   " not in line


def test_idempotent_reupload_skips_when_metadata_and_size_match(aws, tmp_path):
    s3, sts = aws
    upload.preflight_aws(s3, sts, BUCKET, REGION, dry_run=False)
    path = tmp_path / "ORATS_SMV_Strikes_20260103.zip"
    path.write_bytes(b"zip-bytes")
    obj = _local_object(path)

    first = upload.upload_once(s3, BUCKET, obj)
    second = upload.upload_once(s3, BUCKET, obj)

    assert first.status == "uploaded"
    assert second.status == "skipped"


def test_mismatched_metadata_triggers_reupload(aws, tmp_path):
    s3, sts = aws
    upload.preflight_aws(s3, sts, BUCKET, REGION, dry_run=False)
    path = tmp_path / "ORATS_SMV_Strikes_20260103.zip"
    path.write_bytes(b"zip-bytes")
    obj = _local_object(path)
    s3.put_object(
        Bucket=BUCKET,
        Key=obj.key,
        Body=path.read_bytes(),
        Metadata={"orats_source_sha256": "0" * 64},
        ContentType="application/zip",
        StorageClass=upload.ZIP_STORAGE_CLASS,
    )

    result = upload.upload_once(s3, BUCKET, obj)
    head = s3.head_object(Bucket=BUCKET, Key=obj.key)

    assert result.status == "re_uploaded"
    assert head["Metadata"]["orats_source_sha256"] == obj.sha256


def test_dry_run_writes_nothing_to_s3(aws, tmp_path, monkeypatch):
    names = ["ORATS_SMV_Strikes_20260103.zip"]
    _patch_expected_count(monkeypatch, len(names))
    source = _write_source(tmp_path, names)

    rc = upload.main(["--source", str(source), "--bucket", BUCKET, "--dry-run"])

    assert rc == 0
    s3, _sts = aws
    assert s3.list_buckets()["Buckets"] == []


def test_uploaded_zip_uses_intelligent_tiering_storage_class(aws, tmp_path):
    s3, sts = aws
    upload.preflight_aws(s3, sts, BUCKET, REGION, dry_run=False)
    path = tmp_path / "ORATS_SMV_Strikes_20260103.zip"
    path.write_bytes(b"zip-bytes")
    obj = _local_object(path)

    upload.upload_once(s3, BUCKET, obj)
    head = s3.head_object(Bucket=BUCKET, Key=obj.key)

    assert head["StorageClass"] == upload.ZIP_STORAGE_CLASS


def test_manifest_object_omits_storage_class_and_defaults_standard(aws, tmp_path):
    s3, sts = aws
    upload.preflight_aws(s3, sts, BUCKET, REGION, dry_run=False)
    manifest = tmp_path / "manifest.sha256"
    manifest.write_text(f"{'a' * 64}  ORATS_SMV_Strikes_20260103.zip\n", encoding="utf-8")

    upload.finalize_manifest(s3, BUCKET, manifest)
    head = s3.head_object(Bucket=BUCKET, Key=upload.MANIFEST_KEY)

    assert head.get("StorageClass") in (None, "STANDARD")
    assert head.get("StorageClass") != upload.ZIP_STORAGE_CLASS


def test_lifecycle_policy_has_exactly_two_locked_rules(aws):
    s3, _sts = aws
    s3.create_bucket(Bucket=BUCKET)
    policy = lifecycle.build_lifecycle_policy()

    lifecycle.apply_lifecycle_policy(s3, BUCKET, policy)
    applied = s3.get_bucket_lifecycle_configuration(Bucket=BUCKET)

    rule_ids = {rule["ID"] for rule in applied["Rules"]}
    assert len(applied["Rules"]) == 2
    assert rule_ids == {"orats-raw-to-glacier-ir", "manifest-versioning-cleanup"}
    raw = next(rule for rule in applied["Rules"] if rule["ID"] == "orats-raw-to-glacier-ir")
    assert raw["Filter"] == {"Prefix": "orats-strikes/raw/"}
    assert raw["Transitions"] == [{"Days": 180, "StorageClass": "GLACIER_IR"}]
    manifest = next(rule for rule in applied["Rules"] if rule["ID"] == "manifest-versioning-cleanup")
    assert manifest["Filter"] == {"Prefix": "_manifests/"}
    assert "Transitions" not in manifest
