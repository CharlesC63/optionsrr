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

import io
import json
import logging
import threading
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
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
    BarPartition,
    corpactions_relkey,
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


def _put(lake_uri: str, key: str, data: bytes, dest_client: Any | None) -> None:
    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
    if is_s3:
        if dest_client is None:
            raise RuntimeError("S3 lake_uri requires a dest_client")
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
    return f"{BARS_PREFIX}/_ingest_state/year={year:04d}.done"


def _write_bar_partition(
    lake_uri: str,
    partition: BarPartition,
    rows: pd.DataFrame,
    dest_client: Any | None,
    *,
    merge: bool = True,
) -> int:
    """Merge ``rows`` into the existing (ticker, year) partition and rewrite it.

    Reads any existing partition and unions it with the new rows, deduping by
    ``date`` (new rows win). Merge-on-write — never overwrite-truncate — is what
    makes a sub-year top-up (or a later full backfill over a smoke-truncated
    year) idempotent without silently dropping out-of-window or earlier days.

    ``merge=False`` (operator ``--fresh`` only, guarded against a non-empty
    target) skips the read-existing step for a known-clean lake; it is NEVER the
    default because the daily/incremental path MUST merge.
    """
    validate_bars_frame(rows)
    key = partition.s3_key(parse_lake_uri(lake_uri)[2])
    if merge:
        existing = _get(lake_uri, key, dest_client)
        if existing is not None:
            prior = pd.read_parquet(io.BytesIO(existing))
            rows = pd.concat([prior, rows], ignore_index=True)
    rows = rows.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)
    table = pa.Table.from_pandas(rows, schema=BARS_SCHEMA, preserve_index=False)
    _put(lake_uri, key, _table_bytes(table), dest_client)
    return len(rows)


def _thread_local_client(factory: Callable[[], Any]) -> Callable[[], Any]:
    """Return a getter that lazily builds one client per calling thread.

    boto3 clients are not guaranteed thread-safe, so each worker thread gets its
    own client (built once, on first use in that thread).
    """
    local = threading.local()

    def get() -> Any:
        client = getattr(local, "client", None)
        if client is None:
            client = factory()
            local.client = client
        return client

    return get


def _write_one_partition(
    lake_uri: str,
    ticker: str,
    year: int,
    frames: list[pd.DataFrame],
    get_client: Callable[[], Any],
    merge: bool,
) -> tuple[int, int]:
    """Concat + write one (ticker, year) partition. Returns (rows, partitions)."""
    rows = pd.concat(frames, ignore_index=True)
    if rows.empty:
        return (0, 0)
    part = BarPartition(ticker=ticker, year=year)
    written = _write_bar_partition(lake_uri, part, rows, get_client(), merge=merge)
    return (written, 1)


def _write_year_partitions(
    lake_uri: str,
    year: int,
    per_ticker: dict[str, list[pd.DataFrame]],
    *,
    dest_client: Any | None,
    dest_client_factory: Callable[[], Any] | None,
    max_workers: int,
    merge: bool,
) -> tuple[int, int]:
    """Write all of one year's partitions (serial or bounded-parallel).

    The partitions are independent (distinct keys), so they fan out across a
    bounded ``ThreadPoolExecutor``. Each worker uses its own thread-local client.
    A worker exception is re-raised by ``fut.result()`` and fails the whole run —
    never swallowed — so the caller does NOT write the year's done-marker on a
    partial year. Counters are summed in this (single) thread.
    """
    items = list(per_ticker.items())
    rows_written = 0
    partitions_written = 0

    if max_workers <= 1:
        for ticker, frames in items:
            r, p = _write_one_partition(lake_uri, ticker, year, frames, lambda: dest_client, merge)
            rows_written += r
            partitions_written += p
        return rows_written, partitions_written

    is_s3 = parse_lake_uri(lake_uri)[0]
    if is_s3:
        if dest_client_factory is None:
            raise ValueError("parallel S3 ingest requires dest_client_factory (per-thread clients)")
        get_client = _thread_local_client(dest_client_factory)
    else:

        def get_client() -> Any:  # file:// needs no client
            return None

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [
            pool.submit(_write_one_partition, lake_uri, ticker, year, frames, get_client, merge)
            for ticker, frames in items
        ]
        for fut in as_completed(futures):
            r, p = fut.result()  # re-raises a worker exception -> fails the run loudly
            rows_written += r
            partitions_written += p
    return rows_written, partitions_written


# --- bars ingest -------------------------------------------------------------


def ingest_bars(
    *,
    cfg: LakeConfig,
    start: date,
    end: date,
    lake_uri: str | None = None,
    source_client: Any | None = None,
    dest_client: Any | None = None,
    dest_client_factory: Callable[[], Any] | None = None,
    universe: set[str] | None = None,
    force: bool = False,
    max_day_files: int | None = None,
    max_workers: int = 1,
    merge_existing: bool = True,
) -> IngestReport:
    """Materialise RAW per-(ticker, year) bar partitions over ``[start, end]``.

    ``start`` is clamped up to the entitlement floor. ``universe`` (a ticker set)
    scopes the ingest — ``None`` ingests **all** tickers (the survivorship lake);
    a small set is the bounded smoke. ``max_day_files`` caps total day files read
    (smoke guard). Historical years carry a ``_DONE`` marker for cheap re-runs;
    the ``end`` year is always reprocessed.

    ``max_workers`` fans a year's independent partition writes across a bounded
    thread pool (default ``1`` = serial, byte-identical to the pre-parallel path).
    For S3 with ``max_workers > 1``, pass ``dest_client_factory`` so each worker
    builds its own client (boto3 clients are not thread-safe). ``merge_existing``
    stays ``True`` on every normal path (the merge-on-write idempotency); only the
    guarded operator ``--fresh`` sets it ``False`` for a known-clean lake.
    """
    lake_uri = lake_uri or cfg.lake_uri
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

        # Write the year's partitions (serial or bounded-parallel). No
        # existence-skip: the year-level done-marker (above) is the sole
        # idempotency authority for download cost, and the write MERGES, so
        # re-processing a non-done year completes it rather than freezing a
        # stale/partial partition. A worker failure raises here (before the
        # done-marker), so a partial year is never marked complete.
        rw, pw = _write_year_partitions(
            lake_uri,
            year,
            per_ticker,
            dest_client=dest_client,
            dest_client_factory=dest_client_factory,
            max_workers=max_workers,
            merge=merge_existing,
        )
        report.rows_written += rw
        report.partitions_written += pw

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
) -> dict[str, int]:
    """Pull splits + dividends from REST and write the corpactions reference tables.

    ``tickers`` scopes the pull (the bounded smoke); ``None`` pulls every ticker.
    ``rest_fetch`` is injectable for hermetic tests. Returns ``{kind: row_count}``.
    """
    lake_uri = lake_uri or cfg.lake_uri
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
        _put(
            lake_uri,
            corpactions_relkey(kind, parse_lake_uri(lake_uri)[2]),
            _table_bytes(table),
            dest_client,
        )
        counts[kind] = len(df)
        LOGGER.info("ingest_corporate_actions: wrote %d %s rows", len(df), kind)
    return counts
