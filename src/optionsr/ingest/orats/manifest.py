"""Per-partition integrity manifest (LOCK-009 v2 / PR-Q.1).

For every parquet the backfill writes, a sibling JSON manifest is
co-located in the same S3 prefix. The manifest records:

  - source identifier (matches ``SourceSchema.name``)
  - ticker + partition (year, month)
  - row count
  - sha256 of the parquet bytes (defensive: detects corruption on read)
  - sha256 of the canonicalised primary-key column hash
    (cheap re-fetch check — see ``row_key_hash``)
  - ORATS fetch metadata (UTC timestamp, ORATS API version string,
    backfill script version)

The (parquet, manifest) pair is the unit of idempotency: a re-run skips
the cell iff both files exist AND the manifest's parquet sha matches
the on-disk bytes. A bare parquet without a manifest is treated as a
partial write and re-fetched.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

import pandas as pd

from optionsr.ingest.orats.schemas import get_schema

MANIFEST_VERSION = "v1"
BACKFILL_SCRIPT_VERSION = "0.2.0"  # PR-Q.1


@dataclass(frozen=True)
class Manifest:
    manifest_version: str
    backfill_script_version: str
    source: str
    ticker: str
    year: int
    month: int
    n_rows: int
    parquet_sha256: str
    row_key_hash: str
    written_at_utc: str

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True) + "\n"

    @classmethod
    def from_json(cls, raw: str | bytes) -> Manifest:
        d: dict[str, Any] = json.loads(raw)
        return cls(
            manifest_version=str(d["manifest_version"]),
            backfill_script_version=str(d["backfill_script_version"]),
            source=str(d["source"]),
            ticker=str(d["ticker"]),
            year=int(d["year"]),
            month=int(d["month"]),
            n_rows=int(d["n_rows"]),
            parquet_sha256=str(d["parquet_sha256"]),
            row_key_hash=str(d["row_key_hash"]),
            written_at_utc=str(d["written_at_utc"]),
        )


def parquet_sha256(parquet_bytes: bytes) -> str:
    """sha256 hex digest of the parquet file's raw bytes."""
    return hashlib.sha256(parquet_bytes).hexdigest()


def row_key_hash(df: pd.DataFrame, source: str) -> str:
    """Order-insensitive sha256 over the (sorted) primary-key columns.

    For sparse sources with zero rows the hash is the digest of the
    literal string ``"<empty>"`` — sufficient to distinguish "we fetched
    and confirmed no events" from "we never fetched". The hash is
    intentionally derived from primary-key columns only so that minor
    floating-point jitter on derived columns (e.g. dtype-rounded ``mid_iv``)
    does not invalidate a healthy partition.
    """
    schema = get_schema(source)
    if df.empty:
        return hashlib.sha256(b"<empty>").hexdigest()

    pk_cols = list(schema.primary_key)
    missing = [c for c in pk_cols if c not in df.columns]
    if missing:
        raise ValueError(
            f"{source}: cannot hash row keys — missing PK columns {missing}"
        )

    sub = df[pk_cols].astype(str)
    sub = sub.sort_values(by=pk_cols, kind="mergesort").reset_index(drop=True)
    joined = sub.agg("|".join, axis=1)
    payload = "\n".join(joined.tolist()).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build_manifest(
    *,
    source: str,
    ticker: str,
    year: int,
    month: int,
    df: pd.DataFrame,
    parquet_bytes: bytes,
    written_at_utc: str | None = None,
) -> Manifest:
    """Construct a Manifest record for ``(source, ticker, year, month)``."""
    ts = written_at_utc or datetime.now(UTC).isoformat().replace("+00:00", "Z")
    return Manifest(
        manifest_version=MANIFEST_VERSION,
        backfill_script_version=BACKFILL_SCRIPT_VERSION,
        source=source,
        ticker=ticker,
        year=year,
        month=month,
        n_rows=int(len(df)),
        parquet_sha256=parquet_sha256(parquet_bytes),
        row_key_hash=row_key_hash(df, source),
        written_at_utc=ts,
    )


def verify_manifest_matches_bytes(manifest: Manifest, parquet_bytes: bytes) -> bool:
    """True iff the stored sha256 matches the live parquet bytes."""
    return parquet_sha256(parquet_bytes) == manifest.parquet_sha256
