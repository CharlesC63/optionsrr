"""Mirror-lake layout + writer for the free-source mirrors (LOCK-048 am-002 A2).

Bucket layout (new top-level ``mirrors/`` prefix beside ``orats/`` /
``massive/`` / ``historical/`` — BUCKET_STUDY.md conventions)::

    mirrors/{source}/yyyy=YYYY/mm=MM/{source}_{YYYY-MM}.parquet        (month kind)
    mirrors/{source}/yyyy=YYYY/mm=MM/{source}_{YYYY-MM}.manifest.json
    mirrors/{source}/snapshot_date=YYYY-MM-DD/{source}_{DATE}.parquet  (snapshot kind)
    mirrors/{source}/snapshot_date=YYYY-MM-DD/{source}_{DATE}.manifest.json
    mirrors/_manifests/{source}_coverage.parquet                        (coverage)

Month-kind sources partition by the **published_at UTC month** — the month a
row became publicly knowable. That choice makes closed months FREEZE (a later
mirror run can only add rows to newer months), which is what lets the R3
byte-stability rail hold for a continuously-topped-up mirror.

Rails (mirroring :mod:`optionsr.ingest.orats.strikes_transcode` /
:mod:`optionsr.ingest.orats.iv_surface`):

* **R3 atomic immutable writes** — local writes are tmp + ``os.replace``; S3
  PUTs are atomic. An existing partition is NEVER silently overwritten with
  different bytes: byte-identical republish is skipped (idempotent resume);
  different bytes require an explicit ``mirror_version`` bump above the
  coverage manifest's recorded version, else :class:`MirrorVersionError`
  HALTS the run. The coverage manifest is saved after EVERY changed partition,
  and a partition that exists on S3 WITHOUT a coverage record (a run halted
  between the partition PUT and its coverage save, or an out-of-band upload)
  is HEAD-checked: identical bytes heal the record; different bytes HALT
  unless an explicit version bump (> the assumed version 1) authorises it.
* **Sidecar-only resume** — :class:`MirrorRunSidecar` under the staging dir is
  the ONLY resume signal; file existence never is.
* **R4 budget, HALT-never-degrade** — every S3 call is charged against an
  :class:`optionsr.lib.s3_budget.S3Budget` BEFORE it is issued.
  :func:`mirrors_budget` pins the LOCK-048 am-002 condition-2 ceiling
  (100k requests / 10 GB up) IN CODE: a larger ceiling cannot be constructed
  through this module.
* **R9' provenance** — the per-partition manifest records the real source
  URLs the operator run fetched, the fetch instant, row count, and the
  parquet/row-key hashes.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import logging
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from optionsr.ingest.mirrors.rail import require_rail
from optionsr.ingest.mirrors.schemas import get_mirror_schema, validate_mirror_frame
from optionsr.lib.s3_budget import S3Budget

__all__ = [
    "MIRRORS_BUDGET_MAX_REQUESTS",
    "MIRRORS_BUDGET_MAX_UPLOAD_BYTES",
    "MIRRORS_MANIFEST_PREFIX",
    "MIRRORS_PREFIX",
    "MirrorManifest",
    "MirrorPartition",
    "MirrorRunSidecar",
    "MirrorVersionError",
    "coverage_key",
    "load_coverage",
    "mirrors_budget",
    "partition_frame",
    "publish_source_frame",
    "save_coverage",
]

logger = logging.getLogger("optionsr.ingest.mirrors.lake")

MIRRORS_PREFIX = "mirrors"
MIRRORS_MANIFEST_PREFIX = "mirrors/_manifests"

#: LOCK-048 am-002 condition 2 — code-enforced ceiling for mirror jobs:
#: 100k S3 requests / 10 GB uploaded per run. Overrun -> HALT (R4), operator
#: re-confirmation required. Changing these constants requires a LOCK
#: amendment; :func:`mirrors_budget` refuses to construct a larger budget.
MIRRORS_BUDGET_MAX_REQUESTS = 100_000
MIRRORS_BUDGET_MAX_UPLOAD_BYTES = 10 * 1024**3

MANIFEST_VERSION = "mirrors-v1"


class MirrorVersionError(RuntimeError):
    """Partition bytes differ and no ``mirror_version`` bump authorises it (R3')."""


def mirrors_budget(
    max_requests: int = MIRRORS_BUDGET_MAX_REQUESTS,
    max_bytes: int = MIRRORS_BUDGET_MAX_UPLOAD_BYTES,
) -> S3Budget:
    """The LOCK-pinned mirror-run budget. A ceiling above the pin is refused."""
    if max_requests > MIRRORS_BUDGET_MAX_REQUESTS or max_bytes > MIRRORS_BUDGET_MAX_UPLOAD_BYTES:
        raise ValueError(
            f"mirror budget ceiling ({max_requests} requests / {max_bytes} bytes) exceeds "
            f"the LOCK-048 am-002 condition-2 pin ({MIRRORS_BUDGET_MAX_REQUESTS} / "
            f"{MIRRORS_BUDGET_MAX_UPLOAD_BYTES}); raising it requires a LOCK amendment."
        )
    return S3Budget(max_requests=max_requests, max_bytes=max_bytes)


@dataclass(frozen=True)
class MirrorPartition:
    """One (source, label) partition; label = ``YYYY-MM`` or ``YYYY-MM-DD``."""

    source: str
    label: str

    @property
    def kind(self) -> str:
        return get_mirror_schema(self.source).kind

    def _dir(self) -> str:
        if self.kind == "month":
            yyyy, mm = self.label.split("-")
            return f"{MIRRORS_PREFIX}/{self.source}/yyyy={yyyy}/mm={mm}"
        return f"{MIRRORS_PREFIX}/{self.source}/snapshot_date={self.label}"

    def s3_key(self, *, manifest: bool = False) -> str:
        suffix = "manifest.json" if manifest else "parquet"
        return f"{self._dir()}/{self.source}_{self.label}.{suffix}"

    def local_path(self, base: Path, *, manifest: bool = False) -> Path:
        # Local mirror mirrors the bucket layout minus the top-level prefix
        # (base IS the mirrors root, e.g. data/cache/mirrors).
        key = self.s3_key(manifest=manifest)
        return base / key[len(MIRRORS_PREFIX) + 1 :]


@dataclass(frozen=True)
class MirrorManifest:
    """Per-partition provenance record, co-located with its parquet."""

    manifest_version: str
    source: str
    partition: str  # the label
    mirror_version: int
    n_rows: int
    parquet_sha256: str
    row_key_hash: str
    source_urls: tuple[str, ...]
    fetched_at_utc: str
    written_at_utc: str

    def to_json(self) -> str:
        d = asdict(self)
        d["source_urls"] = list(self.source_urls)
        return json.dumps(d, indent=2, sort_keys=True) + "\n"

    @classmethod
    def from_json(cls, raw: str | bytes) -> MirrorManifest:
        d = json.loads(raw)
        return cls(
            manifest_version=str(d["manifest_version"]),
            source=str(d["source"]),
            partition=str(d["partition"]),
            mirror_version=int(d["mirror_version"]),
            n_rows=int(d["n_rows"]),
            parquet_sha256=str(d["parquet_sha256"]),
            row_key_hash=str(d["row_key_hash"]),
            source_urls=tuple(d.get("source_urls", [])),
            fetched_at_utc=str(d["fetched_at_utc"]),
            written_at_utc=str(d["written_at_utc"]),
        )


@dataclass
class MirrorRunSidecar:
    """Per-run progress record under the staging dir; the ONLY resume signal."""

    source: str
    run_id: str  # e.g. the run's UTC date-time stamp
    partitions: dict[str, str] = field(default_factory=dict)  # label -> status
    complete: bool = False

    def to_json(self) -> str:
        return json.dumps(
            {
                "source": self.source,
                "run_id": self.run_id,
                "partitions": self.partitions,
                "complete": self.complete,
            },
            indent=2,
            sort_keys=True,
        )

    @classmethod
    def load(cls, path: Path) -> MirrorRunSidecar:
        d = json.loads(path.read_text())
        return cls(
            source=d["source"],
            run_id=d["run_id"],
            partitions=d.get("partitions", {}),
            complete=bool(d.get("complete", False)),
        )

    def save(self, staging_dir: Path) -> None:
        staging_dir.mkdir(parents=True, exist_ok=True)
        path = staging_dir / f"{self.source}_sidecar.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(self.to_json())
        os.replace(tmp, path)


# --------------------------------------------------------------------------
# Frame -> partitions
# --------------------------------------------------------------------------


def _row_key_hash(frame: pd.DataFrame, source: str) -> str:
    pk = list(get_mirror_schema(source).primary_key)
    if frame.empty:
        return hashlib.sha256(b"<empty>").hexdigest()
    sub = frame[pk].astype(str).sort_values(by=pk, kind="mergesort").reset_index(drop=True)
    payload = "\n".join(sub.agg("|".join, axis=1).tolist()).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _partition_table(frame: pd.DataFrame, source: str) -> pa.Table:
    """Deterministic arrow table: pinned schema, pinned column order, PK-sorted."""
    schema = get_mirror_schema(source)
    pk = list(schema.primary_key)
    ordered = (
        frame[list(schema.required_columns)]
        .sort_values(by=pk, kind="mergesort")
        .reset_index(drop=True)
    )
    return pa.Table.from_pandas(ordered, schema=schema.arrow_schema, preserve_index=False)


def partition_frame(frame: pd.DataFrame, source: str) -> dict[str, pd.DataFrame]:
    """Split a normalized source frame into its lake partitions (label -> rows).

    Month-kind sources: label = the row's ``published_at`` UTC month (see
    module docstring — closed months freeze). Snapshot-kind sources: label =
    the frame's single ``snapshot_date`` (a mixed-snapshot frame is an error).
    """
    validate_mirror_frame(frame, source)
    require_rail(frame, source)
    schema = get_mirror_schema(source)
    if schema.kind == "snapshot":
        labels = sorted(set(frame["snapshot_date"].astype(str)))
        if len(labels) != 1:
            raise ValueError(f"{source}: one snapshot per publish, got snapshot_dates {labels}")
        return {labels[0]: frame.reset_index(drop=True)}
    months = frame["published_at"].dt.tz_convert("UTC").dt.strftime("%Y-%m")
    return {
        str(label): part.reset_index(drop=True) for label, part in frame.groupby(months, sort=True)
    }


# --------------------------------------------------------------------------
# Coverage manifest (single-writer read-modify-write, like strikes_universe)
# --------------------------------------------------------------------------


def coverage_key(source: str) -> str:
    return f"{MIRRORS_MANIFEST_PREFIX}/{source}_coverage.parquet"


def _is_missing_key_error(exc: Exception) -> bool:
    code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
    return code in ("NoSuchKey", "404", "NotFound")


def load_coverage(
    client: Any, *, bucket: str, source: str, budget: S3Budget
) -> dict[str, dict[str, Any]]:
    """label -> {parquet_sha256, mirror_version, n_rows} from the coverage manifest."""
    try:
        budget.charge(requests=1)
        body = client.get_object(Bucket=bucket, Key=coverage_key(source))["Body"].read()
        budget.charge(requests=0, nbytes=len(body))
    except Exception as exc:
        if _is_missing_key_error(exc):
            return {}
        raise
    df = pd.read_parquet(io.BytesIO(body))
    return {
        str(r.partition): {
            "parquet_sha256": str(r.parquet_sha256),
            "mirror_version": int(r.mirror_version),
            "n_rows": int(r.n_rows),
        }
        for r in df.itertuples(index=False)
    }


def save_coverage(
    client: Any,
    *,
    bucket: str,
    source: str,
    coverage: dict[str, dict[str, Any]],
    budget: S3Budget,
) -> None:
    df = pd.DataFrame(
        {
            "partition": list(coverage),
            "parquet_sha256": [v["parquet_sha256"] for v in coverage.values()],
            "mirror_version": [int(v["mirror_version"]) for v in coverage.values()],
            "n_rows": [int(v["n_rows"]) for v in coverage.values()],
        }
    ).sort_values("partition", kind="mergesort")
    sink = io.BytesIO()
    df.to_parquet(sink, index=False)
    blob = sink.getvalue()
    budget.charge(requests=1, nbytes=len(blob))
    client.put_object(Bucket=bucket, Key=coverage_key(source), Body=blob)


# --------------------------------------------------------------------------
# Publish
# --------------------------------------------------------------------------


def _utc_now_iso() -> str:
    return dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")


def publish_source_frame(
    client: Any,
    *,
    bucket: str,
    source: str,
    frame: pd.DataFrame,
    budget: S3Budget,
    source_urls: tuple[str, ...],
    fetched_at_utc: str,
    mirror_version: int = 1,
    local_mirror: Path | None = None,
    staging_dir: Path | None = None,
    run_id: str | None = None,
) -> MirrorRunSidecar:
    """Publish a normalized source frame as immutable lake partitions.

    Per partition: byte-identical to the coverage record -> ``skipped_identical``
    (idempotent resume); different bytes at the recorded version ->
    :class:`MirrorVersionError` (R3' — a re-mirror that changes history is an
    explicit, versioned event, never a silent overwrite); new or version-bumped
    -> one parquet PUT + one manifest PUT, both charged to *budget* first.
    The coverage manifest is saved after EVERY changed partition (single-writer
    read-modify-write; the PUT is atomic so readers never see a torn manifest),
    so the crash window between a partition PUT and its coverage record is one
    partition wide — and even that window is closed by the HEAD guard below.
    """
    parts = partition_frame(frame, source)
    coverage = load_coverage(client, bucket=bucket, source=source, budget=budget)
    sidecar = MirrorRunSidecar(source=source, run_id=run_id or _utc_now_iso())
    if staging_dir is not None:
        existing = staging_dir / f"{source}_sidecar.json"
        if existing.exists():
            prior = MirrorRunSidecar.load(existing)
            if prior.run_id == sidecar.run_id and not prior.complete:
                sidecar = prior  # resume THIS run from its sidecar, never from files

    written_at = _utc_now_iso()
    for label, part in parts.items():
        if sidecar.partitions.get(label) in ("published", "skipped_identical"):
            continue  # sidecar-only resume
        partition = MirrorPartition(source=source, label=label)
        table = _partition_table(part, source)
        sink = io.BytesIO()
        pq.write_table(table, sink)
        blob = sink.getvalue()
        sha = hashlib.sha256(blob).hexdigest()

        recorded = coverage.get(label)
        if recorded is not None:
            if recorded["parquet_sha256"] == sha:
                sidecar.partitions[label] = "skipped_identical"
                if staging_dir is not None:
                    sidecar.save(staging_dir)
                continue
            if mirror_version <= recorded["mirror_version"]:
                raise MirrorVersionError(
                    f"{source} {label}: bytes differ from the recorded partition "
                    f"(sha {recorded['parquet_sha256'][:12]}… -> {sha[:12]}…) at "
                    f"mirror_version {recorded['mirror_version']} — republishing requires "
                    f"an explicit --mirror-version > {recorded['mirror_version']} (R3'); "
                    "never a silent overwrite."
                )
        else:
            # HEAD guard: an S3 object WITHOUT a coverage record (a prior run
            # halted between the partition PUT and its coverage save, or an
            # out-of-band upload) is still immutable under R3'. put_object
            # writes carry the plain-MD5 ETag; an unverifiable (multipart)
            # ETag is treated as "differs" — the safe direction.
            budget.charge(requests=1)
            try:
                head = client.head_object(Bucket=bucket, Key=partition.s3_key())
            except Exception as exc:
                if not _is_missing_key_error(exc):
                    raise
                head = None
            if head is not None:
                etag = str(head.get("ETag", "")).strip('"')
                if etag == hashlib.md5(blob).hexdigest():
                    # Identical bytes: heal the missing coverage record.
                    coverage[label] = {
                        "parquet_sha256": sha,
                        "mirror_version": mirror_version,
                        "n_rows": len(part),
                    }
                    save_coverage(
                        client, bucket=bucket, source=source, coverage=coverage, budget=budget
                    )
                    sidecar.partitions[label] = "skipped_identical"
                    if staging_dir is not None:
                        sidecar.save(staging_dir)
                    continue
                if mirror_version <= 1:
                    raise MirrorVersionError(
                        f"{source} {label}: an S3 object exists WITHOUT a coverage record "
                        f"and its bytes differ (crash artifact or out-of-band upload; the "
                        f"unrecorded object is treated as mirror_version 1 under R3') — "
                        "republishing requires an explicit --mirror-version >= 2; never a "
                        "silent overwrite."
                    )

        manifest = MirrorManifest(
            manifest_version=MANIFEST_VERSION,
            source=source,
            partition=label,
            mirror_version=mirror_version,
            n_rows=len(part),
            parquet_sha256=sha,
            row_key_hash=_row_key_hash(part, source),
            source_urls=tuple(source_urls),
            fetched_at_utc=fetched_at_utc,
            written_at_utc=written_at,
        )
        man_blob = manifest.to_json().encode()
        budget.charge(requests=1, nbytes=len(blob))
        client.put_object(Bucket=bucket, Key=partition.s3_key(), Body=blob)
        budget.charge(requests=1, nbytes=len(man_blob))
        client.put_object(Bucket=bucket, Key=partition.s3_key(manifest=True), Body=man_blob)
        if local_mirror is not None:
            for path, payload in (
                (partition.local_path(local_mirror), blob),
                (partition.local_path(local_mirror, manifest=True), man_blob),
            ):
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(path.suffix + ".tmp")
                tmp.write_bytes(payload)
                os.replace(tmp, path)
        coverage[label] = {
            "parquet_sha256": sha,
            "mirror_version": mirror_version,
            "n_rows": len(part),
        }
        save_coverage(client, bucket=bucket, source=source, coverage=coverage, budget=budget)
        sidecar.partitions[label] = "published"
        if staging_dir is not None:
            sidecar.save(staging_dir)
        logger.info(
            "mirrors: published %s %s (%d rows) [budget %s]",
            source,
            label,
            len(part),
            budget.snapshot(),
        )

    sidecar.complete = True
    if staging_dir is not None:
        sidecar.save(staging_dir)
    return sidecar
