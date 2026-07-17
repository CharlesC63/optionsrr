"""Mirror-lake writer rails (R3/R3'/R4) — hermetic, dict-backed fake S3.

Covers: immutable atomic publishes with provenance manifests, byte-identical
republish skipped (idempotent resume), differing bytes HALT without an explicit
mirror_version bump (R3'), sidecar-only resume, the LOCK-048 am-002 condition-2
budget pin (code-enforced ceiling; overrun HALTs, never degrades), and the
published_at-month partitioning rule.
"""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pandas as pd
import pytest

from optionsr.ingest.mirrors.lake import (
    MIRRORS_BUDGET_MAX_REQUESTS,
    MIRRORS_BUDGET_MAX_UPLOAD_BYTES,
    MirrorManifest,
    MirrorPartition,
    MirrorRunSidecar,
    MirrorVersionError,
    coverage_key,
    mirrors_budget,
    partition_frame,
    publish_source_frame,
)
from optionsr.ingest.mirrors.rail import PublicationTimeRailError
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

_BUCKET = "test-bucket"


class _FakeS3:
    """Dict-backed S3 (get/head/put) that records every call per method."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.get_keys: list[str] = []
        self.head_keys: list[str] = []
        self.put_keys: list[str] = []

    def get_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        self.get_keys.append(Key)
        if Key not in self.objects:
            exc = Exception("NoSuchKey")
            exc.response = {"Error": {"Code": "NoSuchKey"}}  # type: ignore[attr-defined]
            raise exc
        return {"Body": io.BytesIO(self.objects[Key])}

    def head_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        self.head_keys.append(Key)
        if Key not in self.objects:
            exc = Exception("404")
            exc.response = {"Error": {"Code": "404"}}  # type: ignore[attr-defined]
            raise exc
        # put_object semantics: ETag == plain MD5 of the body.
        return {
            "ETag": f'"{hashlib.md5(self.objects[Key]).hexdigest()}"',
            "ContentLength": len(self.objects[Key]),
        }

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> dict:  # noqa: N803
        self.put_keys.append(Key)
        self.objects[Key] = bytes(Body)
        return {}


def _budget() -> S3Budget:
    return S3Budget(max_requests=1000, max_bytes=10**8)


def _fred_frame(rows: list[tuple[str, str, float]]) -> pd.DataFrame:
    """(event_date, published iso-UTC, value) -> a valid fred frame."""
    return pd.DataFrame(
        {
            "event_date": [r[0] for r in rows],
            "published_at": pd.to_datetime([r[1] for r in rows], utc=True).astype(
                "datetime64[us, UTC]"
            ),
            "series_id": "DGS10",
            "value": [r[2] for r in rows],
            "realtime_start": [r[1][:10] for r in rows],
        }
    )


def _publish(fake: _FakeS3, frame: pd.DataFrame, **kw: object) -> MirrorRunSidecar:
    return publish_source_frame(
        fake,
        bucket=_BUCKET,
        source="fred",
        frame=frame,
        budget=kw.pop("budget", None) or _budget(),  # type: ignore[arg-type]
        source_urls=("https://api.stlouisfed.org/fred/series/observations?...",),
        fetched_at_utc="2026-07-16T00:00:00Z",
        **kw,  # type: ignore[arg-type]
    )


# --------------------------------------------------------------------------
# Partitioning rule
# --------------------------------------------------------------------------


def test_month_kind_partitions_by_published_at_utc_month() -> None:
    frame = _fred_frame(
        [
            ("2020-01-01", "2024-01-05 04:00:00+00:00", 1.0),  # vintage Jan-2024
            ("2020-01-01", "2024-02-07 04:00:00+00:00", 1.1),  # revision Feb-2024
        ]
    )
    parts = partition_frame(frame, "fred")
    assert sorted(parts) == ["2024-01", "2024-02"]  # published month, NOT event month
    assert parts["2024-01"]["value"].tolist() == [1.0]


def test_partitioning_refuses_frames_without_the_rail() -> None:
    frame = _fred_frame([("2020-01-01", "2024-01-05 04:00:00+00:00", 1.0)])
    with pytest.raises(PublicationTimeRailError):
        partition_frame(frame.drop(columns=["published_at"]).assign(published_at=None), "fred")


def test_partition_keys_and_local_paths() -> None:
    month = MirrorPartition(source="fred", label="2024-01")
    assert month.s3_key() == "mirrors/fred/yyyy=2024/mm=01/fred_2024-01.parquet"
    assert month.s3_key(manifest=True) == "mirrors/fred/yyyy=2024/mm=01/fred_2024-01.manifest.json"
    snap = MirrorPartition(source="sec_master", label="2026-07-16")
    assert (
        snap.s3_key() == "mirrors/sec_master/snapshot_date=2026-07-16/sec_master_2026-07-16.parquet"
    )
    local = month.local_path(Path("/mirror/root"))
    assert str(local) == "/mirror/root/fred/yyyy=2024/mm=01/fred_2024-01.parquet"


# --------------------------------------------------------------------------
# Publish + R3' + resume
# --------------------------------------------------------------------------


def test_publish_writes_parquet_manifest_and_coverage() -> None:
    fake = _FakeS3()
    frame = _fred_frame([("2020-01-01", "2024-01-05 04:00:00+00:00", 1.0)])
    sidecar = _publish(fake, frame)
    data_key = "mirrors/fred/yyyy=2024/mm=01/fred_2024-01.parquet"
    man_key = "mirrors/fred/yyyy=2024/mm=01/fred_2024-01.manifest.json"
    assert sidecar.partitions == {"2024-01": "published"}
    assert data_key in fake.objects and man_key in fake.objects
    manifest = MirrorManifest.from_json(fake.objects[man_key])
    assert manifest.n_rows == 1
    assert manifest.mirror_version == 1
    assert manifest.source_urls  # provenance recorded

    assert manifest.parquet_sha256 == hashlib.sha256(fake.objects[data_key]).hexdigest()
    cov = pd.read_parquet(io.BytesIO(fake.objects[coverage_key("fred")]))
    assert cov["partition"].tolist() == ["2024-01"]
    assert cov["mirror_version"].tolist() == [1]


def test_byte_identical_republish_is_skipped_idempotently() -> None:
    fake = _FakeS3()
    frame = _fred_frame([("2020-01-01", "2024-01-05 04:00:00+00:00", 1.0)])
    _publish(fake, frame)
    puts_before = len(fake.put_keys)
    sidecar = _publish(fake, frame)  # same bytes, fresh run
    assert sidecar.partitions == {"2024-01": "skipped_identical"}
    assert len(fake.put_keys) == puts_before  # zero new PUTs


def test_different_bytes_without_version_bump_halts() -> None:
    fake = _FakeS3()
    _publish(fake, _fred_frame([("2020-01-01", "2024-01-05 04:00:00+00:00", 1.0)]))
    changed = _fred_frame([("2020-01-01", "2024-01-05 04:00:00+00:00", 2.0)])
    with pytest.raises(MirrorVersionError, match="mirror-version"):
        _publish(fake, changed)
    # Explicit bump authorises the re-mirror (R3': versioned, never silent).
    sidecar = _publish(fake, changed, mirror_version=2)
    assert sidecar.partitions == {"2024-01": "published"}
    cov = pd.read_parquet(io.BytesIO(fake.objects[coverage_key("fred")]))
    assert cov["mirror_version"].tolist() == [2]


def test_unrecorded_existing_object_identical_bytes_heals_coverage() -> None:
    # Crash window: partition PUT landed but the coverage save never ran.
    fake = _FakeS3()
    frame = _fred_frame([("2020-01-01", "2024-01-05 04:00:00+00:00", 1.0)])
    _publish(fake, frame)
    del fake.objects[coverage_key("fred")]  # simulate the lost coverage record
    sidecar = _publish(fake, frame)  # same bytes -> HEAD/ETag heals, no re-PUT
    assert sidecar.partitions == {"2024-01": "skipped_identical"}
    data_key = "mirrors/fred/yyyy=2024/mm=01/fred_2024-01.parquet"
    assert data_key in fake.head_keys  # the HEAD guard ran
    cov = pd.read_parquet(io.BytesIO(fake.objects[coverage_key("fred")]))
    assert cov["partition"].tolist() == ["2024-01"]  # record restored


def test_unrecorded_existing_object_with_different_bytes_halts() -> None:
    # An S3 object with NO coverage record and DIFFERENT bytes (crash artifact
    # or out-of-band upload) must never be silently overwritten (R3').
    fake = _FakeS3()
    _publish(fake, _fred_frame([("2020-01-01", "2024-01-05 04:00:00+00:00", 1.0)]))
    del fake.objects[coverage_key("fred")]
    changed = _fred_frame([("2020-01-01", "2024-01-05 04:00:00+00:00", 2.0)])
    with pytest.raises(MirrorVersionError, match="WITHOUT a coverage record"):
        _publish(fake, changed)
    # The explicit bump (>= 2: the unrecorded object counts as version 1)
    # authorises the overwrite.
    sidecar = _publish(fake, changed, mirror_version=2)
    assert sidecar.partitions == {"2024-01": "published"}


def test_sidecar_is_the_resume_signal(tmp_path: Path) -> None:
    fake = _FakeS3()
    frame = _fred_frame([("2020-01-01", "2024-01-05 04:00:00+00:00", 1.0)])
    # Pre-seed a sidecar claiming the partition is already published for THIS
    # run id: the writer must skip it without inspecting any file.
    sidecar = MirrorRunSidecar(source="fred", run_id="run-1")
    sidecar.partitions["2024-01"] = "published"
    sidecar.save(tmp_path)
    out = _publish(fake, frame, staging_dir=tmp_path, run_id="run-1")
    assert out.partitions["2024-01"] == "published"
    assert not any(k.endswith(".parquet") for k in fake.put_keys)  # nothing re-published

    loaded = MirrorRunSidecar.load(tmp_path / "fred_sidecar.json")
    assert loaded.complete


def test_local_mirror_receives_partition_and_manifest(tmp_path: Path) -> None:
    fake = _FakeS3()
    frame = _fred_frame([("2020-01-01", "2024-01-05 04:00:00+00:00", 1.0)])
    _publish(fake, frame, local_mirror=tmp_path)
    local = tmp_path / "fred/yyyy=2024/mm=01/fred_2024-01.parquet"
    assert local.is_file()
    man = json.loads((tmp_path / "fred/yyyy=2024/mm=01/fred_2024-01.manifest.json").read_text())
    assert man["n_rows"] == 1
    # Atomic write: no .tmp leftovers.
    assert not list(tmp_path.rglob("*.tmp"))


# --------------------------------------------------------------------------
# R4 budget — LOCK-048 am-002 condition 2, code-enforced
# --------------------------------------------------------------------------


def test_budget_pin_matches_lock_048_am_002_condition_2() -> None:
    assert MIRRORS_BUDGET_MAX_REQUESTS == 100_000
    assert MIRRORS_BUDGET_MAX_UPLOAD_BYTES == 10 * 1024**3
    default = mirrors_budget()
    assert default.max_requests == 100_000
    assert default.max_bytes == 10 * 1024**3


def test_budget_above_the_pin_is_refused_in_code() -> None:
    with pytest.raises(ValueError, match="LOCK-048 am-002"):
        mirrors_budget(max_requests=100_001)
    with pytest.raises(ValueError, match="LOCK-048 am-002"):
        mirrors_budget(max_bytes=10 * 1024**3 + 1)
    smaller = mirrors_budget(max_requests=10, max_bytes=1024)
    assert (smaller.max_requests, smaller.max_bytes) == (10, 1024)


def test_budget_overrun_halts_before_the_put() -> None:
    fake = _FakeS3()
    frame = _fred_frame([("2020-01-01", "2024-01-05 04:00:00+00:00", 1.0)])
    tiny = S3Budget(max_requests=1, max_bytes=10**8)  # coverage GET consumes it
    with pytest.raises(S3BudgetExceededError):
        _publish(fake, frame, budget=tiny)
    assert not fake.put_keys  # HALT means the PUT was never issued


def test_snapshot_kind_refuses_mixed_snapshot_frames() -> None:
    frame = pd.DataFrame(
        {
            "event_date": ["2026-07-01", "2026-07-02"],
            "published_at": pd.to_datetime(
                ["2026-07-01 20:00:00+00:00", "2026-07-02 20:00:00+00:00"], utc=True
            ).astype("datetime64[us, UTC]"),
            "snapshot_date": ["2026-07-01", "2026-07-02"],
            "cik": [1, 2],
            "ticker": ["A", "B"],
            "company_name": ["A", "B"],
            "sic": ["", ""],
            "sic_description": ["", ""],
            "shares_outstanding": [1.0, 2.0],
            "shares_asof": ["", ""],
            "shares_filed": ["", ""],
        }
    )
    with pytest.raises(ValueError, match="one snapshot per publish"):
        partition_frame(frame, "sec_master")
