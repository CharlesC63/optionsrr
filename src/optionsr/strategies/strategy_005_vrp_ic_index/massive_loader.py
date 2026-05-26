"""Strategy 005 Massive OHLCV panel loader (read-side, LOCK-014 v2).

Mirrors :mod:`optionsr.strategies.strategy_005_vrp_ic_index.orats_loader`
in shape — a cache-then-fetch parquet reader that returns a
``(trade_date, ticker)``-MultiIndexed DataFrame the L1 indicators can
consume directly.

Architecture
============

* **Source bucket.** Reads from the **canonical OptionsRR carve-out**
  (``s3://optionsrr-data-569016464204/historical/massive/...``) — i.e.
  the partitioned parquet files written by
  ``scripts/backfill_massive.py``. The vendor (Massive flat-files)
  bucket is the writer's concern, not the reader's; cache pre-warming
  and live reads both come from the canonical bucket.
* **Partition layout** — reused verbatim from
  :mod:`optionsr.ingest.massive.paths` so the cache directory mirrors
  S3 1:1, making ``rsync``-style pre-warming a no-op::

      <cache_dir>/<asset_class>/<TICKER>/yyyy=YYYY/mm=MM/
          <TICKER>_<asset_class>_<YYYY-MM>.parquet

* **Schema validation.** Every pulled (or cached) partition is run
  through :func:`optionsr.ingest.massive.schemas.validate_dataframe`.
  Schema failures raise — silent corruption of the L1 indicator inputs
  is the kind of bug that turns a green run into a months-late
  discovery.
* **Missing partitions** (404 / ``NoSuchKey``) are logged and yield
  NaN cells under the reindex; missing partitions are NOT a fatal
  error because the operator may legitimately want to read a
  date range that pre-dates a ticker's backfill (a single ETF that
  IPO'd mid-window, for example).
* **Reindex.** The final panel is reindexed onto the full
  ``business_days × tickers`` cartesian — same pattern as
  :func:`live_panel._ensure_orats_index_complete` — so missing rows
  surface as NaN at a well-defined seam rather than getting silently
  inner-joined away downstream.

This loader does **not** write to S3 and does **not** trigger a
backfill. If a partition is absent from S3, the operator runs
``scripts/backfill_massive.py`` (out of scope for this module);
see ``scripts/strategy_005/verify_massive_coverage.py`` for the audit.
"""

from __future__ import annotations

import datetime as dt
import logging
import os
from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from optionsr.ingest.massive.paths import (
    CANONICAL_BUCKET,
    MassivePartition,
    iter_months,
)
from optionsr.ingest.massive.schemas import (
    SchemaValidationError,
    validate_dataframe,
)

__all__ = [
    "MassiveLoadError",
    "load_massive_panel",
]

LOGGER = logging.getLogger("strategy_005.massive_loader")

# Columns the loader returns (post-validation, post-reindex).
_OHLCV_COLUMNS: tuple[str, ...] = (
    "open",
    "high",
    "low",
    "close",
    "volume",
    "vwap",
    "n_trades",
)


class MassiveLoadError(RuntimeError):
    """Raised when the loader cannot produce a usable panel."""


# --- S3 client factory -------------------------------------------------------


def _make_canonical_s3_client() -> object:
    """boto3 S3 client for the canonical OptionsRR bucket.

    Uses the default credential chain (env vars / shared profile / IAM
    role). The Massive vendor-bucket client lives in
    :func:`optionsr.ingest.massive.pullers.make_massive_s3_client` and
    targets a different endpoint with vendor-issued creds; this loader
    reads parquet from the OptionsRR-owned bucket and so needs the
    standard AWS chain instead.
    """
    import boto3  # type: ignore[import-untyped]

    return boto3.client("s3", region_name="us-east-1")


# --- Cache layer -------------------------------------------------------------


def _local_cache_path(cache_dir: Path, partition: MassivePartition) -> Path:
    """Cache path mirroring the S3 partition layout exactly."""
    return (
        cache_dir
        / partition.asset_class
        / partition.ticker
        / f"yyyy={partition.year:04d}"
        / f"mm={partition.month:02d}"
        / partition.parquet_filename()
    )


def _read_cache(path: Path) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    try:
        return pd.read_parquet(path)
    except Exception:  # pragma: no cover — corrupted cache, re-pull
        LOGGER.warning("massive cache read failed at %s; re-pulling", path)
        return None


def _write_cache(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)


# --- S3 fetch ----------------------------------------------------------------


def _is_not_found(exc: BaseException) -> bool:
    """boto3 surfaces 404s as ``ClientError`` with various error-code shapes."""
    msg = str(exc)
    return "404" in msg or "NoSuchKey" in msg or "Not Found" in msg or "NoSuchBucket" in msg


def _fetch_partition_from_s3(
    client: object,
    *,
    bucket: str,
    prefix: str,
    partition: MassivePartition,
) -> pd.DataFrame | None:
    """Pull one partition's parquet from S3. Returns None on 404."""
    import io

    key = partition.s3_key(prefix)
    try:
        resp = client.get_object(Bucket=bucket, Key=key)  # type: ignore[union-attr]
        body = bytes(resp["Body"].read())
    except Exception as exc:
        if _is_not_found(exc):
            return None
        raise
    return pd.read_parquet(io.BytesIO(body))


def _load_one_partition(
    *,
    partition: MassivePartition,
    cache_dir: Path | None,
    client_factory,
    client_ref: list[object],
    bucket: str,
    prefix: str,
) -> pd.DataFrame | None:
    """Resolve one partition — cache first, then S3 on miss. Returns None on 404."""
    if cache_dir is not None:
        cached = _read_cache(_local_cache_path(cache_dir, partition))
        if cached is not None:
            return cached

    if not client_ref:
        client_ref.append(client_factory())
    client = client_ref[0]

    df = _fetch_partition_from_s3(client, bucket=bucket, prefix=prefix, partition=partition)
    if df is None:
        return None

    if cache_dir is not None:
        _write_cache(_local_cache_path(cache_dir, partition), df)
    return df


# --- Public API --------------------------------------------------------------


def load_massive_panel(
    tickers: Sequence[str],
    *,
    start: dt.date,
    end: dt.date,
    asset_class: str = "equities",
    cache_dir: Path | None = Path("data/cache/massive"),
    s3_bucket: str = CANONICAL_BUCKET,
    s3_prefix: str = "historical/massive",
    client_factory=_make_canonical_s3_client,
) -> pd.DataFrame:
    """Load daily Massive OHLCV bars for a ticker set into a MultiIndex panel.

    Args:
        tickers: Universe symbols. Indices use the ``^TICKER`` form
            (``^VIX``, ``^SPX``); equities use the plain symbol.
        start: Inclusive first trade-date.
        end: Inclusive last trade-date.
        asset_class: ``"equities"`` (default) or ``"indices"``.
        cache_dir: Local parquet cache root mirroring the S3 partition
            layout. ``None`` disables caching (every call re-fetches).
        s3_bucket: Source bucket — defaults to the LOCK-014 canonical
            carve-out.
        s3_prefix: Source prefix under the bucket — defaults to
            ``historical/massive``.
        client_factory: Zero-arg callable returning a boto3 S3 client.
            Override in tests to fail-loud on unintended S3 access.

    Returns:
        DataFrame indexed by ``MultiIndex(trade_date, ticker)`` with
        columns ``open, high, low, close, volume, vwap, n_trades``.
        ``trade_date`` is a ``DatetimeIndex`` level (business-day cadence
        from :func:`pandas.bdate_range`); missing cells are NaN.

    Raises:
        MassiveLoadError: Empty result (no partitions returned any
            rows for the requested window).
        SchemaValidationError: A pulled partition violates the
            asset-class schema — propagates from
            :func:`validate_dataframe` so callers see the offending
            partition's filename in the traceback.
        ValueError: ``start > end`` or empty ticker list.
    """
    if start > end:
        raise ValueError(f"start ({start}) must be <= end ({end})")
    if not tickers:
        raise ValueError("tickers is empty; nothing to load")
    if cache_dir is not None:
        cache_dir = Path(cache_dir)

    months = iter_months(start, end)
    if not months:
        raise ValueError(f"empty month range from {start} to {end}")

    client_ref: list[object] = []  # lazily-created shared client
    pieces: list[pd.DataFrame] = []
    missing: list[str] = []

    for ticker in tickers:
        upper = ticker.upper()
        for year, month in months:
            part = MassivePartition(
                asset_class=asset_class,
                ticker=upper,
                year=year,
                month=month,
            )
            try:
                df = _load_one_partition(
                    partition=part,
                    cache_dir=cache_dir,
                    client_factory=client_factory,
                    client_ref=client_ref,
                    bucket=s3_bucket,
                    prefix=s3_prefix,
                )
            except SchemaValidationError:
                raise
            except Exception as exc:
                raise MassiveLoadError(
                    f"failed to load partition "
                    f"{part.asset_class}/{part.ticker}/{part.year:04d}-{part.month:02d}: "
                    f"{exc}"
                ) from exc

            if df is None:
                missing.append(f"{part.asset_class}/{part.ticker}/{part.year:04d}-{part.month:02d}")
                continue

            validate_dataframe(df, asset_class)
            pieces.append(df)

    if missing:
        LOGGER.warning(
            "massive loader: %d missing partition(s) — first 10: %s",
            len(missing),
            missing[:10],
        )

    if not pieces:
        raise MassiveLoadError(
            "Massive loader returned empty panel; check S3 backfill coverage "
            f"for {asset_class} tickers {list(tickers)} over [{start}, {end}]"
        )

    combined = pd.concat(pieces, ignore_index=True)
    combined["trade_date"] = pd.to_datetime(combined["trade_date"])
    combined["ticker"] = combined["ticker"].astype(str).str.upper()

    # Filter to the [start, end] window before reindexing — partitions are
    # month-aligned so we typically over-fetch the edges.
    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end)
    mask = (combined["trade_date"] >= start_ts) & (combined["trade_date"] <= end_ts)
    combined = combined.loc[mask]

    if combined.empty:
        raise MassiveLoadError(
            "Massive loader returned empty panel after [start, end] filter; "
            f"check S3 backfill coverage for {asset_class} tickers {list(tickers)} "
            f"over [{start}, {end}]"
        )

    combined = combined.set_index(["trade_date", "ticker"]).sort_index()
    # Drop any unexpected source columns we don't expose downstream
    # (e.g. a vendor adds a column later — validate_dataframe would
    # have already rejected genuinely-unknown columns, so this just
    # narrows to the documented contract).
    keep = [c for c in _OHLCV_COLUMNS if c in combined.columns]
    combined = combined[keep]

    bdates = pd.bdate_range(start=start, end=end).normalize()
    full_idx = pd.MultiIndex.from_product(
        [bdates, tuple(t.upper() for t in tickers)],
        names=["trade_date", "ticker"],
    )
    return combined.reindex(full_idx)
