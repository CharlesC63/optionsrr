"""Massive indices ingest: Path A, shape, idempotency, manifest, namespace mapping."""

from __future__ import annotations

import gzip
import io
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from optionsr.data.massive_indices_lake import load_indices_raw
from optionsr.ingest.massive.pullers import day_s3_key
from optionsr.ingest.massive_indices.config import load_config
from optionsr.ingest.massive_indices.ingest import ingest_indices, write_manifest
from optionsr.ingest.massive_indices.paths import IndexPartition, manifest_relkey


def _ns(d: date) -> int:
    return int(pd.Timestamp(d, tz="UTC").value)


def _csv_gz(rows: list[dict[str, object]]) -> bytes:
    df = pd.DataFrame(rows)[["ticker", "open", "close", "high", "low", "window_start"]]
    raw = df.to_csv(index=False).encode()
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(raw)
    return buf.getvalue()


class _FakeSource:
    """Minimal stand-in for the Massive vendor S3 client."""

    def __init__(self, days: dict[str, bytes]) -> None:
        self._days = days

    def get_object(self, *, Bucket: str, Key: str):  # noqa: N803
        return {"Body": io.BytesIO(self._days[Key])}


def _source() -> _FakeSource:
    d1 = date(2024, 6, 6)
    d2 = date(2024, 6, 7)
    rows1 = [
        {"ticker": "I:VIX", "open": 13.0, "close": 12.8, "high": 13.4, "low": 12.5, "window_start": _ns(d1)},
        {"ticker": "I:SPX", "open": 5300.0, "close": 5320.0, "high": 5330.0, "low": 5290.0, "window_start": _ns(d1)},
    ]
    rows2 = [
        {"ticker": "I:VIX", "open": 12.9, "close": 13.1, "high": 13.3, "low": 12.7, "window_start": _ns(d2)},
        {"ticker": "I:SPX", "open": 5321.0, "close": 5340.0, "high": 5350.0, "low": 5310.0, "window_start": _ns(d2)},
    ]
    return _FakeSource({day_s3_key("indices", d1): _csv_gz(rows1), day_s3_key("indices", d2): _csv_gz(rows2)})


@pytest.fixture
def aws(monkeypatch):
    boto3 = pytest.importorskip("boto3")
    moto = pytest.importorskip("moto")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    with moto.mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=load_config().bucket)
        yield s3


def test_indices_putobject_sets_intelligent_tiering_and_preserves_shape(aws) -> None:
    s3 = aws
    cfg = load_config()
    report = ingest_indices(
        ["^VIX", "^SPX"],
        date(2024, 6, 6),
        date(2024, 6, 7),
        lake_uri=cfg.lake_uri,
        cfg=cfg,
        source_client=_source(),
        dest_client=s3,
        storage_class=cfg.storage_class,
    )
    assert report.partitions_written == 2
    key = IndexPartition("^VIX", 2024).s3_key()
    assert key == "massive-indices/by-symbol/^VIX/2024.parquet"
    head = s3.head_object(Bucket=cfg.bucket, Key=key)
    assert head["StorageClass"] == "INTELLIGENT_TIERING"

    rows = pd.read_parquet(io.BytesIO(s3.get_object(Bucket=cfg.bucket, Key=key)["Body"].read()))
    assert set(rows["ticker"]) == {"^VIX"}  # vendor I: namespace mapped to universe ^
    assert set(rows["volume"]) == {0}  # calculated-level zero volume accepted
    assert set(rows["n_trades"]) == {0}


def test_incremental_rerun_is_noop_and_etag_stable(aws) -> None:
    s3 = aws
    cfg = load_config()
    kwargs = dict(
        symbols=["^VIX"],
        start=date(2024, 6, 6),
        end=date(2024, 6, 7),
        lake_uri=cfg.lake_uri,
        cfg=cfg,
        source_client=_source(),
        dest_client=s3,
        storage_class=cfg.storage_class,
    )
    r1 = ingest_indices(**kwargs)
    assert r1.partitions_written == 1 and r1.partitions_unchanged == 0
    key = IndexPartition("^VIX", 2024).s3_key()
    etag_before = s3.head_object(Bucket=cfg.bucket, Key=key)["ETag"]

    r2 = ingest_indices(**kwargs)
    assert r2.partitions_written == 0
    assert r2.partitions_unchanged == 1
    etag_after = s3.head_object(Bucket=cfg.bucket, Key=key)["ETag"]
    assert etag_before == etag_after


def test_manifest_two_space_sorted_format_and_standard_tier(aws) -> None:
    s3 = aws
    cfg = load_config()
    ingest_indices(
        ["^VIX", "^SPX"],
        date(2024, 6, 6),
        date(2024, 6, 7),
        lake_uri=cfg.lake_uri,
        cfg=cfg,
        source_client=_source(),
        dest_client=s3,
        storage_class=cfg.storage_class,
    )
    n = write_manifest(cfg=cfg, lake_uri=cfg.lake_uri, dest_client=s3)
    assert n == 2
    body = s3.get_object(Bucket=cfg.bucket, Key=manifest_relkey())["Body"].read().decode()
    lines = body.splitlines()
    assert len(lines) == 2
    for line in lines:
        digest, _, key = line.partition("  ")
        assert len(digest) == 64 and all(c in "0123456789abcdef" for c in digest)
        assert "  " in line and "   " not in line
        assert key.startswith("massive-indices/by-symbol/")
        assert "%5E" not in key
    assert lines == sorted(lines, key=lambda ln: ln.split("  ", 1)[1])

    head = s3.head_object(Bucket=cfg.bucket, Key=manifest_relkey())
    assert head.get("StorageClass") in (None, "STANDARD")


def test_local_roundtrip_uses_reader(tmp_path: Path) -> None:
    cfg = load_config()
    lake = f"file://{tmp_path}"
    ingest_indices(
        ["^VIX"],
        date(2024, 6, 6),
        date(2024, 6, 7),
        lake_uri=lake,
        cfg=cfg,
        source_client=_source(),
        dest_client=None,
        storage_class=cfg.storage_class,
    )
    panel = load_indices_raw(["^VIX"], start=date(2024, 6, 1), end=date(2024, 6, 30), lake_uri=lake, cache_dir=None)
    assert len(panel) == 2
    assert set(panel.index.get_level_values("ticker")) == {"^VIX"}
    assert float(panel["close"].iloc[-1]) == 13.1
