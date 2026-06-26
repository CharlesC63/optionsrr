"""Ingest orchestration for the Massive indices research lake.

Transposes Massive's by-date ``us_indices/day_aggs_v1`` flat-files into flat
per-``(symbol, year)`` Parquet partitions at
``massive-indices/by-symbol/{SYM}/{YYYY}.parquet``. Source reads reuse the
LOCK-014 puller for vendor ``I:`` -> universe ``^`` mapping; destination writes
are merge-on-write and content-compared so an up-to-date rerun skips PutObject.
"""

from __future__ import annotations

import hashlib
import io
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from optionsr.ingest.massive import pullers
from optionsr.ingest.massive_indices import source as src
from optionsr.ingest.massive_indices.config import LakeConfig, load_config
from optionsr.ingest.massive_indices.paths import (
    INDICES_PREFIX,
    IndexPartition,
    iter_days,
    manifest_relkey,
    parse_lake_uri,
    safe_symbol,
)
from optionsr.ingest.massive_indices.schemas import INDICES_SCHEMA, validate_indices_frame

LOGGER = logging.getLogger("optionsr.ingest.massive_indices.ingest")


@dataclass
class IngestSummary:
    """Outcome of an indices ingest run."""

    days_processed: int = 0
    days_missing: int = 0
    partial_failures: int = 0
    partitions_written: int = 0
    partitions_unchanged: int = 0
    rows_written: int = 0
    symbols_requested: list[str] = field(default_factory=list)


# --- low-level object helpers ------------------------------------------------


def _table_bytes(table: pa.Table) -> bytes:
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="snappy")
    return buf.getvalue()


def _put(
    lake_uri: str,
    key: str,
    data: bytes,
    dest_client: Any | None,
    *,
    storage_class: str | None = None,
) -> None:
    """Write one lake object.

    S3 Parquet writes route through :func:`source.put_lake_object` so Path A
    ``StorageClass=INTELLIGENT_TIERING`` is set at PutObject time. Manifest
    writes pass ``storage_class=None`` and stay in the default Standard tier.
    """
    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
    if is_s3:
        if dest_client is None:
            raise RuntimeError("S3 lake_uri requires a dest_client")
        if storage_class:
            src.put_lake_object(
                dest_client,
                bucket=bucket,
                key=key,
                body=data,
                storage_class=storage_class,
            )
        else:
            dest_client.put_object(Bucket=bucket, Key=key, Body=data)
    else:
        assert local_base is not None
        path = local_base / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def _get(lake_uri: str, key: str, dest_client: Any | None) -> bytes | None:
    """Read one lake object's bytes, or ``None`` if the key is absent."""
    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
    if is_s3:
        if dest_client is None:
            return None
        try:
            resp = dest_client.get_object(Bucket=bucket, Key=key)
        except Exception as exc:
            code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
            if code in ("NoSuchKey", "404", "NotFound"):
                return None
            raise
        return bytes(resp["Body"].read())
    assert local_base is not None
    path = local_base / key
    return path.read_bytes() if path.is_file() else None


def _lake_key(lake_uri: str, relkey: str) -> str:
    """Prefix a lake-relative key with the URI prefix base for I/O."""
    base = parse_lake_uri(lake_uri)[2].strip("/")
    return f"{base}/{relkey}" if base else relkey


def _normalise_indices_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Coerce the legacy puller output into the M1.2 Parquet schema."""
    if df.empty:
        return pd.DataFrame(columns=[field.name for field in INDICES_SCHEMA])
    out = df.copy()
    out["ticker"] = out["ticker"].astype(str).map(safe_symbol)
    out["trade_date"] = pd.to_datetime(out["trade_date"]).dt.date
    for col in ("open", "high", "low", "close", "vwap"):
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")
    out["volume"] = pd.to_numeric(out["volume"], errors="coerce").fillna(0).astype("int64")
    out["n_trades"] = pd.to_numeric(out["n_trades"], errors="coerce").fillna(0).astype("int64")
    out = out[[field.name for field in INDICES_SCHEMA]]
    return out.sort_values(["ticker", "trade_date"]).reset_index(drop=True)


def _write_index_partition(
    lake_uri: str,
    partition: IndexPartition,
    rows: pd.DataFrame,
    dest_client: Any | None,
    *,
    storage_class: str,
) -> tuple[int, bool]:
    """Merge ``rows`` into one ``(symbol, year)`` partition and write if changed."""
    rows = _normalise_indices_frame(rows)
    validate_indices_frame(rows)
    key = partition.s3_key(parse_lake_uri(lake_uri)[2])
    existing = _get(lake_uri, key, dest_client)
    if existing is not None:
        prior = pd.read_parquet(io.BytesIO(existing))
        rows = pd.concat([prior, rows], ignore_index=True)
        rows = _normalise_indices_frame(rows)
    rows = (
        rows.sort_values("trade_date")
        .drop_duplicates("trade_date", keep="last")
        .reset_index(drop=True)
    )
    table = pa.Table.from_pandas(rows, schema=INDICES_SCHEMA, preserve_index=False)
    new_bytes = _table_bytes(table)
    if existing is not None and existing == new_bytes:
        return len(rows), False
    _put(lake_uri, key, new_bytes, dest_client, storage_class=storage_class)
    return len(rows), True


# --- public ingest -----------------------------------------------------------


def ingest_indices(
    symbols: list[str] | tuple[str, ...] | set[str],
    start: date,
    end: date,
    lake_uri: str | None = None,
    *,
    cfg: LakeConfig | None = None,
    source_client: Any | None = None,
    dest_client: Any | None = None,
    storage_class: str | None = None,
) -> IngestSummary:
    """Materialise index partitions over ``[start, end]``.

    ``symbols`` are universe symbols such as ``^SPX`` and ``^VIX``. The source
    fetch uses ``pull_day_aggregates(asset_class="indices")`` so vendor rows
    like ``I:VIX`` are mapped back to ``^VIX`` before partitioning.
    """
    cfg = cfg or load_config()
    lake_uri = lake_uri or cfg.lake_uri
    storage_class = storage_class if storage_class is not None else cfg.storage_class
    wanted = [safe_symbol(s) for s in symbols if str(s).strip()]
    if not wanted:
        raise ValueError("symbols is empty; nothing to ingest")
    wanted_set = set(wanted)
    summary = IngestSummary(symbols_requested=wanted)
    start = max(start, cfg.floor_date)
    if end < start:
        LOGGER.info("ingest_indices: empty window after floor clamp (%s..%s)", start, end)
        return summary
    source_client = source_client or src.make_source_s3_client()

    per_partition: dict[tuple[str, int], list[pd.DataFrame]] = defaultdict(list)
    for day in iter_days(start, end):
        try:
            raw = pullers.pull_day_aggregates(
                client=source_client,
                asset_class="indices",
                date=day,
                tickers=wanted_set,
            )
        except FileNotFoundError:
            summary.days_missing += 1
            continue
        except Exception as exc:
            msg = str(exc)
            if "403" in msg or "AccessDenied" in msg or "Forbidden" in msg:
                summary.days_missing += 1
                LOGGER.warning("ingest_indices: source access denied for %s — skip", day)
                continue
            summary.partial_failures += 1
            LOGGER.warning("ingest_indices: source pull failed for %s: %s", day, exc)
            continue
        summary.days_processed += 1
        frame = _normalise_indices_frame(raw)
        if frame.empty:
            continue
        frame["_year"] = pd.to_datetime(frame["trade_date"]).dt.year
        for (symbol, year), grp in frame.groupby(["ticker", "_year"], sort=False):
            if str(symbol) in wanted_set:
                per_partition[(str(symbol), int(year))].append(grp.drop(columns=["_year"]))

    for (symbol, year), frames in sorted(per_partition.items()):
        rows = pd.concat(frames, ignore_index=True)
        partition = IndexPartition(symbol, year)
        n_rows, wrote = _write_index_partition(
            lake_uri,
            partition,
            rows,
            dest_client,
            storage_class=storage_class,
        )
        summary.rows_written += n_rows
        if wrote:
            summary.partitions_written += 1
        else:
            summary.partitions_unchanged += 1

    LOGGER.info(
        "ingest_indices: storage_class=%s days=%d missing=%d failures=%d "
        "partitions_written=%d partitions_unchanged=%d rows=%d",
        storage_class,
        summary.days_processed,
        summary.days_missing,
        summary.partial_failures,
        summary.partitions_written,
        summary.partitions_unchanged,
        summary.rows_written,
    )
    return summary


# --- manifest + incremental helpers -----------------------------------------


def _iter_lake_parquet_relkeys(lake_uri: str, dest_client: Any | None) -> list[str]:
    """Lake-relative indices Parquet keys, sorted lexicographically."""
    is_s3, bucket, prefix_base, local_base = parse_lake_uri(lake_uri)
    base = prefix_base.strip("/")
    rels: list[str] = []
    if is_s3:
        if dest_client is None:
            raise RuntimeError("S3 lake_uri requires a dest_client")
        paginator = dest_client.get_paginator("list_objects_v2")
        full_pref = f"{base}/{INDICES_PREFIX}/" if base else f"{INDICES_PREFIX}/"
        for page in paginator.paginate(Bucket=bucket, Prefix=full_pref):
            for obj in page.get("Contents", []) or []:
                key = obj["Key"]
                if not key.endswith(".parquet"):
                    continue
                rel = key[len(base) + 1 :] if base else key
                rels.append(rel)
    else:
        assert local_base is not None
        root = local_base / base / INDICES_PREFIX if base else local_base / INDICES_PREFIX
        if root.exists():
            for path in root.rglob("*.parquet"):
                rel_to_lake = path.relative_to(local_base / base) if base else path.relative_to(
                    local_base
                )
                rels.append(rel_to_lake.as_posix())
    rels.sort()
    return rels


def _sha256_hex(data: bytes) -> str:
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def build_manifest_bytes(lake_uri: str, dest_client: Any | None) -> bytes:
    """Build ``<64-hex>  <lake-relative-key>`` manifest bytes sorted by key."""
    lines: list[str] = []
    for rel in _iter_lake_parquet_relkeys(lake_uri, dest_client):
        data = _get(lake_uri, _lake_key(lake_uri, rel), dest_client)
        if data is None:
            LOGGER.warning("build_manifest: object vanished during hash — skip %s", rel)
            continue
        lines.append(f"{_sha256_hex(data)}  {rel}")
    lines.sort(key=lambda line: line.split("  ", 1)[1])
    return ("\n".join(lines) + "\n").encode() if lines else b""


def write_manifest(
    *,
    cfg: LakeConfig | None = None,
    lake_uri: str | None = None,
    dest_client: Any | None = None,
) -> int:
    """Regenerate and write the substrate manifest; return entry count."""
    cfg = cfg or load_config()
    lake_uri = lake_uri or cfg.lake_uri
    body = build_manifest_bytes(lake_uri, dest_client)
    key = manifest_relkey(parse_lake_uri(lake_uri)[2])
    _put(lake_uri, key, body, dest_client)  # manifest remains Standard tier
    if parse_lake_uri(lake_uri)[0] and dest_client is not None:
        fetched = _get(lake_uri, key, dest_client)
        if fetched != body:
            raise RuntimeError(f"manifest read-back mismatch at {key}")
    return body.count(b"\n")


def latest_partition_year(
    lake_uri: str,
    dest_client: Any | None,
    *,
    symbols: set[str] | None = None,
) -> int | None:
    """Return the highest materialised index partition year, optionally scoped."""
    wanted = {safe_symbol(s) for s in symbols} if symbols else None
    years: list[int] = []
    for rel in _iter_lake_parquet_relkeys(lake_uri, dest_client):
        parts = rel.split("/")
        if len(parts) < 4 or parts[:2] != ["massive-indices", "by-symbol"]:
            continue
        symbol = parts[-2]
        if wanted is not None and symbol not in wanted:
            continue
        stem = parts[-1].removesuffix(".parquet")
        if stem.isdigit():
            years.append(int(stem))
    return max(years) if years else None
