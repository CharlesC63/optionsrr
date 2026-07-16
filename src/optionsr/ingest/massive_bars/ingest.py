"""Ingest orchestration for the Massive bars lake.

Transposes Massive's **by-date** flat-files into **per-(ticker, year)** Parquet
on the destination lake, stores RAW OHLCV exactly as delivered, and pulls the
splits/dividends reference from REST. Idempotent and resumable via per-year
``_ingest_state/year=YYYY.done`` markers; the current (end) year is always
reprocessed so a daily top-up run folds in new sessions.

The DQ guards live at the seams: ``date`` comes from the file key
(:func:`source.date_from_key`), ``volume`` is parsed as float
(:func:`source.download_day_frame`), and any pre-floor ``HTTP 403`` day is
skipped + logged rather than crashing the run.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from optionsr.ingest.massive_bars import source as src
from optionsr.ingest.massive_bars.config import LakeConfig
from optionsr.ingest.massive_bars.paths import (
    BARS_PREFIX,
    CORPACTIONS_PREFIX,
    INGEST_STATE_PREFIX,
    BarPartition,
    corpactions_relkey,
    manifest_relkey,
    parse_lake_uri,
)
from optionsr.ingest.massive_bars.schemas import (
    BARS_SCHEMA,
    CORPACTION_SCHEMAS,
    validate_bars_frame,
)

LOGGER = logging.getLogger("optionsr.ingest.massive_bars.ingest")


@dataclass
class IngestReport:
    """Outcome of an ingest run (for logging / smoke assertions)."""

    years_processed: list[int] = field(default_factory=list)
    years_skipped: list[int] = field(default_factory=list)
    day_files: int = 0
    forbidden_days: int = 0
    partitions_written: int = 0
    partitions_unchanged: int = 0
    rows_written: int = 0


def _is_forbidden(exc: BaseException) -> bool:
    msg = str(exc)
    return "403" in msg or "AccessDenied" in msg or "Forbidden" in msg


def _months_in_year(year: int, start: date, end: date) -> list[int]:
    lo = start.month if year == start.year else 1
    hi = end.month if year == end.year else 12
    return list(range(lo, hi + 1))


# --- destination writers -----------------------------------------------------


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
    """Write one lake object. On S3, set ``StorageClass`` at PutObject time.

    Path A / K42 (LOCK-045): every destination ``.parquet`` PutObject (bars +
    corpactions) carries ``storage_class`` at write time — never a post-hoc
    lifecycle transition. ``file://`` lakes ignore the storage class (there is no
    object tier locally).
    """
    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
    if is_s3:
        if dest_client is None:
            raise RuntimeError("S3 lake_uri requires a dest_client")
        if storage_class:
            src.put_lake_object(
                dest_client, bucket=bucket, key=key, body=data, storage_class=storage_class
            )
        else:
            dest_client.put_object(Bucket=bucket, Key=key, Body=data)
    else:
        assert local_base is not None
        path = local_base / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def _exists(lake_uri: str, key: str, dest_client: Any | None) -> bool:
    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
    if is_s3:
        if dest_client is None:
            return False
        try:
            dest_client.head_object(Bucket=bucket, Key=key)
            return True
        except Exception:
            return False
    assert local_base is not None
    p = local_base / key
    return p.is_file() and p.stat().st_size > 0


def _get(lake_uri: str, key: str, dest_client: Any | None) -> bytes | None:
    """Read one lake object's bytes, or ``None`` if the key is genuinely absent.

    Classifies "missing" strictly by the structured S3 ``Error.Code`` (never a
    free-text substring) so a throttle / permission / wrong-bucket error
    propagates rather than masquerading as an empty partition.
    """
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
    p = local_base / key
    return p.read_bytes() if p.is_file() else None


def _year_done_key(year: int) -> str:
    # Markers live under massive-stocks/_ingest_state (sibling of by-ticker), so a
    # by-ticker listing never returns a fake "_ingest_state" pseudo-ticker and the
    # flat by-ticker shape carries no year=YYYY token (LOCK-045 §4.1).
    return f"{INGEST_STATE_PREFIX}/year={year:04d}.done"


def canonical_partition_frame(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per date via the ingest's canonical dedup semantics.

    Sort by ``date``, ``drop_duplicates('date', keep='last')``, reset index —
    the SAME dedup every (ticker, year) partition write applies. Shared with
    the D-1 re-derivation driver (``scripts/ingest/rederive_collision_keys.py``)
    so a rebuilt partition is dedup-identical by construction.
    """
    return rows.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)


def partition_parquet_bytes(rows: pd.DataFrame) -> bytes:
    """Canonical Parquet bytes for a (ticker, year) partition frame.

    ``BARS_SCHEMA`` (volume float64, window_start_ns int64), snappy, no index —
    the single serialisation path shared by :func:`_write_bar_partition` and
    the D-1 re-derivation driver, so byte-compatibility with the lake is by
    construction, not convention.
    """
    validate_bars_frame(rows)
    table = pa.Table.from_pandas(rows, schema=BARS_SCHEMA, preserve_index=False)
    return _table_bytes(table)


def _write_bar_partition(
    lake_uri: str,
    partition: BarPartition,
    rows: pd.DataFrame,
    dest_client: Any | None,
    *,
    storage_class: str | None = None,
) -> tuple[int, bool]:
    """Merge ``rows`` into the existing (ticker, year) partition and rewrite it.

    Reads any existing partition and unions it with the new rows, deduping by
    ``date`` (new rows win). Merge-on-write — never overwrite-truncate — is what
    makes a sub-year top-up (or a later full backfill over a smoke-truncated
    year) idempotent without silently dropping out-of-window or earlier days.

    Idempotency no-op (hard rule #8): the merge already GETs the existing object,
    so when the re-serialised partition is byte-identical to what is already in
    the lake (the up-to-date case — Parquet serialisation here is deterministic
    across read→rewrite) the PutObject is SKIPPED. Re-running ``--incremental``
    on a current lake therefore issues zero destination writes. Returns
    ``(row_count, wrote)`` where ``wrote`` is ``False`` for the skipped no-op.
    """
    validate_bars_frame(rows)
    key = partition.s3_key(parse_lake_uri(lake_uri)[2])
    existing = _get(lake_uri, key, dest_client)
    if existing is not None:
        prior = pd.read_parquet(io.BytesIO(existing))
        rows = pd.concat([prior, rows], ignore_index=True)
    rows = canonical_partition_frame(rows)
    new_bytes = partition_parquet_bytes(rows)
    if existing is not None and existing == new_bytes:
        return len(rows), False  # up-to-date: no destination write
    _put(lake_uri, key, new_bytes, dest_client, storage_class=storage_class)
    return len(rows), True


# --- bars ingest -------------------------------------------------------------


def ingest_bars(
    *,
    cfg: LakeConfig,
    start: date,
    end: date,
    lake_uri: str | None = None,
    source_client: Any | None = None,
    dest_client: Any | None = None,
    universe: set[str] | None = None,
    force: bool = False,
    max_day_files: int | None = None,
    storage_class: str | None = None,
) -> IngestReport:
    """Materialise RAW per-(ticker, year) bar partitions over ``[start, end]``.

    ``start`` is clamped up to the entitlement floor. ``universe`` (a ticker set)
    scopes the ingest — ``None`` ingests **all** tickers (the survivorship lake);
    a small set is the bounded smoke. ``max_day_files`` caps total day files read
    (smoke guard). Historical years carry a ``_DONE`` marker for cheap re-runs;
    the ``end`` year is always reprocessed.

    ``storage_class`` (default :attr:`LakeConfig.storage_class`) is applied to
    every destination PutObject at write time (Path A / K42). On a ``file://``
    lake it is a no-op (no object tier locally).
    """
    lake_uri = lake_uri or cfg.lake_uri
    storage_class = storage_class if storage_class is not None else cfg.storage_class
    start = max(start, cfg.floor_date)
    if end < start:
        LOGGER.warning("ingest_bars: empty window after floor clamp (%s..%s)", start, end)
        return IngestReport()
    source_client = source_client or src.make_source_s3_client(endpoint=cfg.source_endpoint)
    uni = {t.upper() for t in universe} if universe is not None else None
    report = IngestReport()
    budget = max_day_files

    for year in range(start.year, end.year + 1):
        done_key = _year_done_key(year)
        if not force and year < end.year and _exists(lake_uri, done_key, dest_client):
            report.years_skipped.append(year)
            LOGGER.info("ingest_bars: year %d already complete — skip", year)
            continue

        per_ticker: dict[str, list[pd.DataFrame]] = defaultdict(list)
        for month in _months_in_year(year, start, end):
            keys = src.list_day_keys(
                source_client, cfg.source_bucket, cfg.day_aggs_prefix, year, month
            )
            for key in keys:
                d = src.date_from_key(key)
                if d < start or d > end:
                    continue
                if budget is not None and report.day_files >= budget:
                    break
                try:
                    day = src.download_day_frame(source_client, cfg.source_bucket, key)
                except Exception as exc:
                    if _is_forbidden(exc):
                        report.forbidden_days += 1
                        LOGGER.warning("ingest_bars: HTTP 403 on %s — skip (entitlement)", key)
                        continue
                    raise
                report.day_files += 1
                if day.empty:
                    continue
                if uni is not None:
                    day = day[day["ticker"].isin(uni)]
                for tkr, grp in day.groupby("ticker", sort=False):
                    per_ticker[str(tkr)].append(grp)
            if budget is not None and report.day_files >= budget:
                break

        for tkr, frames in per_ticker.items():
            rows = pd.concat(frames, ignore_index=True)
            if rows.empty:
                continue
            # No existence-skip: the year-level done-marker (above) is the sole
            # idempotency authority for download cost, and _write_bar_partition
            # MERGES, so re-processing a non-done year completes it rather than
            # freezing a stale/partial partition.
            part = BarPartition(ticker=tkr, year=year)
            n_rows, wrote = _write_bar_partition(
                lake_uri, part, rows, dest_client, storage_class=storage_class
            )
            report.rows_written += n_rows
            if wrote:
                report.partitions_written += 1
            else:
                report.partitions_unchanged += 1

        report.years_processed.append(year)
        # Mark a fully-covered historical year done (only when its whole
        # in-entitlement span was in-window and the run was not budget-truncated).
        # The floor year is "whole" from the floor date, not Jan-1, so it too
        # earns a marker and is skipped on later backfills.
        whole_year = start <= max(date(year, 1, 1), cfg.floor_date) and end >= date(year, 12, 31)
        if year < end.year and whole_year and budget is None:
            _put(
                lake_uri,
                done_key,
                json.dumps({"partitions": report.partitions_written}).encode(),
                dest_client,
                storage_class=storage_class,
            )

    LOGGER.info(
        "ingest_bars: storage_class=%s years=%s skipped=%s partitions_written=%s "
        "partitions_unchanged=%s rows=%s",
        storage_class,
        report.years_processed,
        report.years_skipped,
        report.partitions_written,
        report.partitions_unchanged,
        report.rows_written,
    )
    return report


# --- corporate-actions ingest ------------------------------------------------


def _normalize_corpactions(kind: str, raw: list[dict[str, Any]]) -> pd.DataFrame:
    """Map REST result rows to the corpactions schema (deduped by id)."""
    recs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in raw:
        rid = str(r.get("id", ""))
        if rid and rid in seen:
            continue
        seen.add(rid)
        if kind == "splits":
            sf = float(r.get("split_from", 0) or 0)
            st = float(r.get("split_to", 0) or 0)
            recs.append(
                {
                    "ticker": str(r.get("ticker", "")).upper(),
                    "ex_date": _as_date(r.get("execution_date")),
                    "split_from": sf,
                    "split_to": st,
                    "ratio": (st / sf) if sf else float("nan"),
                    "id": rid,
                }
            )
        else:
            recs.append(
                {
                    "ticker": str(r.get("ticker", "")).upper(),
                    "ex_date": _as_date(r.get("ex_dividend_date")),
                    "cash_amount": float(r.get("cash_amount", 0) or 0),
                    "currency": str(r.get("currency", "") or ""),
                    "dividend_type": str(r.get("dividend_type", "") or ""),
                    "frequency": int(r.get("frequency", 0) or 0),
                    "pay_date": _as_date(r.get("pay_date")),
                    "record_date": _as_date(r.get("record_date")),
                    "id": rid,
                }
            )
    df = pd.DataFrame.from_records(recs)
    if not df.empty:
        df = df.sort_values(["ticker", "ex_date"]).reset_index(drop=True)
    return df


def _as_date(value: object) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def ingest_corporate_actions(
    *,
    cfg: LakeConfig,
    api_key: str,
    lake_uri: str | None = None,
    dest_client: Any | None = None,
    tickers: list[str] | None = None,
    rest_fetch: Any = src.fetch_corporate_actions,
    storage_class: str | None = None,
) -> dict[str, int]:
    """Pull splits + dividends from REST and write the corpactions reference tables.

    ``tickers`` scopes the pull (the bounded smoke); ``None`` pulls every ticker.
    ``rest_fetch`` is injectable for hermetic tests. Returns ``{kind: row_count}``.

    Path A / K42: each corpactions Parquet PutObject carries ``storage_class``
    (default :attr:`LakeConfig.storage_class`) at write time. A re-pull that
    yields byte-identical Parquet skips the destination write (idempotency).
    """
    lake_uri = lake_uri or cfg.lake_uri
    storage_class = storage_class if storage_class is not None else cfg.storage_class
    counts: dict[str, int] = {}
    for kind, schema in CORPACTION_SCHEMAS.items():
        raw: list[dict[str, Any]] = []
        if tickers:
            for t in tickers:
                raw.extend(rest_fetch(api_key, kind, rest_base=cfg.rest_base, ticker=t))
        else:
            raw.extend(rest_fetch(api_key, kind, rest_base=cfg.rest_base))
        df = _normalize_corpactions(kind, raw)
        table = pa.Table.from_pandas(df, schema=schema, preserve_index=False)
        key = corpactions_relkey(kind, parse_lake_uri(lake_uri)[2])
        new_bytes = _table_bytes(table)
        existing = _get(lake_uri, key, dest_client)
        counts[kind] = len(df)
        if existing is not None and existing == new_bytes:
            LOGGER.info(
                "ingest_corporate_actions: %s unchanged (%d rows) — skip write", kind, len(df)
            )
            continue
        _put(lake_uri, key, new_bytes, dest_client, storage_class=storage_class)
        LOGGER.info(
            "ingest_corporate_actions: wrote %d %s rows (storage_class=%s)",
            len(df),
            kind,
            storage_class,
        )
    return counts


# --- manifest -----------------------------------------------------------------


def _iter_lake_parquet_relkeys(lake_uri: str, dest_client: Any | None) -> list[str]:
    """Lake-relative keys of every materialised ``.parquet`` object (sorted).

    Covers both the per-(ticker, year) bars under ``massive-stocks/by-ticker/``
    and the two corpactions tables under ``massive-stocks/corpactions/``. The
    internal ``_ingest_state`` markers are NOT manifested (they are not data).
    """
    is_s3, bucket, prefix_base, local_base = parse_lake_uri(lake_uri)
    base = prefix_base.strip("/")
    prefixes = [BARS_PREFIX, CORPACTIONS_PREFIX]
    rels: list[str] = []
    if is_s3:
        if dest_client is None:
            raise RuntimeError("S3 lake_uri requires a dest_client")
        paginator = dest_client.get_paginator("list_objects_v2")
        for pref in prefixes:
            full_pref = f"{base}/{pref}/" if base else f"{pref}/"
            for page in paginator.paginate(Bucket=bucket, Prefix=full_pref):
                for obj in page.get("Contents", []) or []:
                    key = obj["Key"]
                    if not key.endswith(".parquet"):
                        continue
                    rel = key[len(base) + 1 :] if base else key
                    rels.append(rel)
    else:
        assert local_base is not None
        for pref in prefixes:
            root = local_base / base / pref if base else local_base / pref
            if not root.exists():
                continue
            for path in root.rglob("*.parquet"):
                rel_to_lake = (
                    path.relative_to(local_base / base) if base else path.relative_to(local_base)
                )
                rels.append(rel_to_lake.as_posix())
    rels.sort()
    return rels


def _sha256_hex(data: bytes) -> str:
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def build_manifest_bytes(lake_uri: str, dest_client: Any | None) -> bytes:
    """Canonical ``<64-hex>␣␣<lake-relative-key>`` manifest for the substrate.

    Two-space delimiter, sorted lexicographically (LOCK-045 §4.4 / hard rule
    #10). The by-ticker shape makes file *basenames* collide (every ticker has a
    ``{YYYY}.parquet``), so the verifiable column is the LAKE-RELATIVE KEY
    (e.g. ``massive-stocks/by-ticker/NVDA/2024.parquet``); this preserves the
    two-space sorted-sha256 format while keeping each entry unique. Hashing
    streams each object once via GetObject.
    """
    rels = _iter_lake_parquet_relkeys(lake_uri, dest_client)
    lines: list[str] = []
    for rel in rels:
        data = _get(lake_uri, _lake_key(lake_uri, rel), dest_client)
        if data is None:  # raced delete between list and get — skip, never crash
            LOGGER.warning("build_manifest: object vanished during hash — skip %s", rel)
            continue
        lines.append(f"{_sha256_hex(data)}  {rel}")
    lines.sort(key=lambda line: line.split("  ", 1)[1])
    return ("\n".join(lines) + "\n").encode() if lines else b""


def _lake_key(lake_uri: str, relkey: str) -> str:
    """Prefix a lake-relative key with the URI's prefix_base for I/O."""
    base = parse_lake_uri(lake_uri)[2].strip("/")
    return f"{base}/{relkey}" if base else relkey


def write_manifest(
    *,
    cfg: LakeConfig,
    lake_uri: str | None = None,
    dest_client: Any | None = None,
) -> int:
    """(Re)generate and write the substrate manifest; return the entry count.

    The manifest object itself stays in the default (Standard) tier — it is the
    small index, not by-ticker data, so Path A does NOT apply to it (mirrors the
    M1.0 ORATS pattern). Writes/verifies via read-back on S3.
    """
    lake_uri = lake_uri or cfg.lake_uri
    body = build_manifest_bytes(lake_uri, dest_client)
    key = manifest_relkey(parse_lake_uri(lake_uri)[2])
    _put(lake_uri, key, body, dest_client)  # no storage_class -> Standard tier
    if parse_lake_uri(lake_uri)[0] and dest_client is not None:
        fetched = _get(lake_uri, key, dest_client)
        if fetched != body:
            raise RuntimeError(f"manifest read-back mismatch at {key}")
    n = body.count(b"\n")
    LOGGER.info("write_manifest: wrote %d entries to %s", n, key)
    return n
