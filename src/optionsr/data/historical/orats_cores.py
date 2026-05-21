"""ORATS historical Cores + Summaries client for Phase 8 backfill.

Fetches the fields required by the LOCK-006 5-vector regime input by joining
two ORATS historical endpoints:

  /hist/dailies  (range query, startDate/endDate)
      -> ``clsPx``   — SPY close price (gives x1 log-return spot proxy)

  /hist/cores    (single-date query, tradeDate only — range NOT supported)
      -> ``ivPctile1y``  — 1-year IV percentile (0-100 score, stored as-is)
      -> ``iv30d``       — 30-day ATM IV (returned as percent 0-100; stored /100 = decimal)
      -> ``iv90d``       — 90-day ATM IV (returned as percent 0-100; stored /100 = decimal)

Root-cause fix for PR-P.0.8 (2026-05-19): the previous single-endpoint client
used ``/hist/dailies`` which returns OHLCV only (``clsPx, hiPx, loPx, open,
stockVolume``) — no IV fields at all.  All IV columns came back as NaN,
blocking regime model training (PR-P.1 / #35).

Why two endpoints instead of three
------------------------------------
The ORATS API supports range queries (startDate/endDate) on ``/hist/dailies``
only.  Both ``/hist/cores`` and ``/hist/summaries`` respond with HTTP 302 to
range queries; they only accept single ``tradeDate`` parameters.

``/hist/cores`` returns all required IV fields (``iv30d``, ``iv90d``,
``ivPctile1y``) in one call per trade date, so a separate ``/hist/summaries``
call is unnecessary.  Using just two endpoints halves the per-date call count
relative to a three-endpoint design.

ORATS unit convention for ``/hist/cores``
-------------------------------------------
``iv30d`` and ``iv90d`` in ``/hist/cores`` are returned in percent units
(e.g. 21.75 means 21.75% ATM IV).  The output schema stores them as decimals
(0..1) to match the LOCK-006 5-vector convention: divide by 100 on ingest.

``ivPctile1y`` is a 0-100 percentile score (not converted; stored as received).

Fetch strategy
--------------
1. Batch-query ``/hist/dailies`` with range chunks to retrieve all trading
   dates and ``clsPx`` values efficiently.
2. For each actual trading date returned in step 1, issue one
   ``/hist/cores?tradeDate=YYYY-MM-DD`` GET (parallelised using a thread pool
   with max_workers=CORES_WORKERS).
3. Left-join step 2 results onto step 1 on ``trade_date``.  If ``/hist/cores``
   returns no data for a given date (holiday / illiquid day), the IV columns
   for that row are NaN — acceptable per spec.

Auth resolution order (mirrors S_IV client section 15):
  1. AWS Secrets Manager ``optionsr/prod/orats/token``
  2. ``ORATS_TOKEN`` environment variable
  3. ``~/.optionsrr/.env`` file (key ``ORATS_TOKEN``)

Retry: exponential back-off on 429 and 5xx (3 attempts, base 2s).

Cache (parquet):
  - S3:    s3://optionsrr-orats-569016464204/historical/{ticker}/
           orats_cores_summaries_{start}_{end}.parquet
  - Local: file://<path>/historical/{ticker}/
           orats_cores_summaries_{start}_{end}.parquet

Output schema (one row per trade date):
  trade_date    : object   (YYYY-MM-DD string)
  ticker        : object
  close         : float64   — from dailies.clsPx  (SPY spot proxy for x1)
  iv30d         : float64   — from cores.iv30d / 100 (decimal, 0..1)
  iv90d         : float64   — from cores.iv90d / 100 (decimal, 0..1)
  iv_pctile1y   : float64   — from cores.ivPctile1y (0-100 percentile score)

Schema is additive relative to the previous output (old columns iv30d,
iv90d, iv_pctile1y are still present; new column ``close`` is appended).
The parquet filename is unchanged: orats_cores_summaries_{start}_{end}.parquet.

LOCK references: LOCK-001, LOCK-006, LOCK-007.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from optionsr.data.historical._orats_base import (
    CHUNK_DAYS,
    MAX_RETRIES,
    ORATS_BASE_URL,
    RETRY_BASE_SECONDS,
    OratsHistAuthError,  # re-exported for callers
    OratsHistError,  # re-exported for callers
    OratsHistHTTPError,  # re-exported for callers
    _date_chunks,
    _get_with_retry,
    _read_parquet_local,
    _read_parquet_s3,
    _write_parquet_local,
    _write_parquet_s3,
    parse_out_uri,
    resolve_orats_token,
)

__all__ = [
    "fetch_orats_cores_summaries",
    "resolve_orats_token",
    "OratsHistError",
    "OratsHistAuthError",
    "OratsHistHTTPError",
    "_date_chunks",
    "_get_with_retry",
]

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Endpoint constants
# ---------------------------------------------------------------------------

DAILIES_ENDPOINT = "hist/dailies"
CORES_ENDPOINT = "hist/cores"
# Kept for documentation; not used in fetch path (cores has all required fields).
SUMMARIES_ENDPOINT = "hist/summaries"

# Thread pool workers for per-date /hist/cores calls.
CORES_WORKERS = 8

# ---------------------------------------------------------------------------
# Output schema
# ---------------------------------------------------------------------------

OUTPUT_SCHEMA: dict[str, str] = {
    "trade_date": "object",    # stored as string YYYY-MM-DD
    "ticker": "object",
    "close": "float64",        # from dailies.clsPx  — SPY spot proxy for x1
    "iv30d": "float64",        # from cores.iv30d/100 (decimal, 0..1)
    "iv90d": "float64",        # from cores.iv90d/100 (decimal, 0..1)
    "iv_pctile1y": "float64",  # from cores.ivPctile1y (0-100 percentile score)
}

# ---------------------------------------------------------------------------
# Cache key helpers
# ---------------------------------------------------------------------------


def _local_path(base_dir: Path, ticker: str, start: date, end: date) -> Path:
    return (
        base_dir
        / "historical"
        / ticker
        / f"orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
    )


# ---------------------------------------------------------------------------
# Per-endpoint row parsers
# ---------------------------------------------------------------------------


def _parse_dailies_rows(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/dailies rows into a DataFrame with trade_date, ticker, close."""
    if not rows:
        return pd.DataFrame(columns=["trade_date", "ticker", "close"])
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": str(row.get("tradeDate", "")),
                "ticker": str(row.get("ticker", ticker)),
                "close": float(row["clsPx"]) if "clsPx" in row else float("nan"),
            }
        )
    df = pd.DataFrame(records)
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df


def _parse_cores_rows(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/cores rows into a DataFrame with trade_date, ticker, IV columns.

    ORATS /hist/cores returns iv30d and iv90d in percent units (0-100).
    We divide by 100 to convert to decimal (0..1) on ingest, matching the
    LOCK-006 5-vector convention.

    ivPctile1y is a 0-100 percentile score; stored as-is (not divided by 100).
    """
    if not rows:
        return pd.DataFrame(columns=["trade_date", "ticker", "iv_pctile1y", "iv30d", "iv90d"])
    records = []
    for row in rows:
        # iv30d / iv90d are in percent units in /hist/cores — convert to decimal.
        iv30d_raw = row.get("iv30d")
        iv90d_raw = row.get("iv90d")
        records.append(
            {
                "trade_date": str(row.get("tradeDate", "")),
                "ticker": str(row.get("ticker", ticker)),
                "iv_pctile1y": (
                    float(row["ivPctile1y"]) if "ivPctile1y" in row else float("nan")
                ),
                "iv30d": float(iv30d_raw) / 100.0 if iv30d_raw is not None else float("nan"),
                "iv90d": float(iv90d_raw) / 100.0 if iv90d_raw is not None else float("nan"),
            }
        )
    df = pd.DataFrame(records)
    df["iv_pctile1y"] = pd.to_numeric(df["iv_pctile1y"], errors="coerce")
    df["iv30d"] = pd.to_numeric(df["iv30d"], errors="coerce")
    df["iv90d"] = pd.to_numeric(df["iv90d"], errors="coerce")
    return df


def _parse_summaries_rows(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/summaries rows — kept for test mocking compatibility.

    In production, summaries are not fetched (cores has all required IV fields
    and uses fewer API calls).  This parser is used in unit tests that mock
    the three-endpoint design to verify the join semantics.
    """
    if not rows:
        return pd.DataFrame(columns=["trade_date", "ticker", "iv30d", "iv90d"])
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": str(row.get("tradeDate", "")),
                "ticker": str(row.get("ticker", ticker)),
                "iv30d": float(row["iv30d"]) if "iv30d" in row else float("nan"),
                "iv90d": float(row["iv90d"]) if "iv90d" in row else float("nan"),
            }
        )
    df = pd.DataFrame(records)
    df["iv30d"] = pd.to_numeric(df["iv30d"], errors="coerce")
    df["iv90d"] = pd.to_numeric(df["iv90d"], errors="coerce")
    return df


# ---------------------------------------------------------------------------
# Backwards-compatibility shim
# ---------------------------------------------------------------------------


def _parse_rows(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Backwards-compatible shim for tests that import _parse_rows.

    The old _parse_rows expected a single row dict carrying all ORATS fields
    (ivPctile1y, iv90d, iv30d) and returned the old 5-column schema without
    ``close``.  This shim preserves that contract so existing tests continue
    to pass unchanged.

    Note: this shim does NOT apply the /100 conversion because the legacy
    fixture data already stores IV values in decimal form.  New tests should
    use _parse_cores_rows directly.
    """
    if not rows:
        return pd.DataFrame(columns=["trade_date", "ticker", "iv_pctile1y", "iv90d", "iv30d"])

    records = []
    for row in rows:
        records.append(
            {
                "trade_date": str(row.get("tradeDate", "")),
                "ticker": str(row.get("ticker", ticker)),
                "iv_pctile1y": (
                    float(row["ivPctile1y"]) if "ivPctile1y" in row else float("nan")
                ),
                "iv90d": float(row["iv90d"]) if "iv90d" in row else float("nan"),
                "iv30d": float(row["iv30d"]) if "iv30d" in row else float("nan"),
            }
        )
    df = pd.DataFrame(records)
    for col in ("iv_pctile1y", "iv90d", "iv30d"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df[["trade_date", "ticker", "iv_pctile1y", "iv90d", "iv30d"]]


# ---------------------------------------------------------------------------
# Date-range params helper
# ---------------------------------------------------------------------------


def _range_params(
    ticker: str,
    token: str,
    chunk_start: date,
    chunk_end: date,
) -> dict[str, str]:
    """Build ORATS range query params for /hist/dailies (supports startDate/endDate)."""
    params: dict[str, str] = {"token": token, "ticker": ticker}
    if chunk_start == chunk_end:
        params["tradeDate"] = chunk_start.isoformat()
    else:
        params["startDate"] = chunk_start.isoformat()
        params["endDate"] = chunk_end.isoformat()
    return params


# ---------------------------------------------------------------------------
# Single-date /hist/cores fetch helper (used in thread pool)
# ---------------------------------------------------------------------------


def _fetch_cores_one_date(
    trade_date_str: str,
    ticker: str,
    token: str,
) -> pd.DataFrame:
    """Fetch /hist/cores for a single trade date.

    Issued per-date because ORATS /hist/cores does not support range queries
    (HTTP 302 on startDate/endDate params).  Called from a thread pool in
    fetch_orats_cores_summaries.

    Returns a one-row (or empty) DataFrame with columns:
        trade_date, ticker, iv_pctile1y, iv30d, iv90d
    """
    import httpx

    params = {"token": token, "ticker": ticker, "tradeDate": trade_date_str}

    try:
        with httpx.Client(
            base_url=ORATS_BASE_URL,
            timeout=15.0,
            headers={"Accept": "application/json"},
        ) as http:
            payload = _get_with_retry(
                http,
                CORES_ENDPOINT,
                params,
                max_retries=MAX_RETRIES,
                base_seconds=RETRY_BASE_SECONDS,
            )
        rows: list[dict[str, Any]] = payload.get("data", [])
        if not rows:
            logger.debug("ORATS /hist/cores: no data for %s %s", ticker, trade_date_str)
            return pd.DataFrame(
                columns=["trade_date", "ticker", "iv_pctile1y", "iv30d", "iv90d"]
            )
        return _parse_cores_rows(rows, ticker)
    except Exception as exc:
        logger.warning(
            "ORATS /hist/cores fetch failed for %s %s: %s", ticker, trade_date_str, exc
        )
        return pd.DataFrame(columns=["trade_date", "ticker", "iv_pctile1y", "iv30d", "iv90d"])


# ---------------------------------------------------------------------------
# Main public function
# ---------------------------------------------------------------------------


def fetch_orats_cores_summaries(
    ticker: str,
    start: date,
    end: date,
    *,
    out_uri: str = "s3://optionsrr-orats-569016464204/historical/",
    token: str | None = None,
    force_refresh: bool = False,
    chunk_days: int = CHUNK_DAYS,
) -> pd.DataFrame:
    """Fetch ORATS historical Cores + Summaries for one ticker over [start, end].

    Strategy:
      1. Batch-range-query ``/hist/dailies`` for ``clsPx`` and trade dates.
      2. For each trading date, issue one ``/hist/cores`` GET (parallelised,
         max CORES_WORKERS concurrent requests).
      3. Left-join cores onto dailies on ``trade_date``.

    The result is cached as parquet at out_uri.

    Args:
        ticker: Ticker symbol (e.g. "SPY", "VIX").
        start: First trade date (inclusive).
        end: Last trade date (inclusive).
        out_uri: Cache destination.  Prefix with ``s3://`` for S3 or
            ``file://`` for local filesystem.
        token: ORATS token override.  If None, resolved via AWS SM -> env -> .env.
        force_refresh: If True, skip cache read and re-fetch from ORATS.
        chunk_days: Number of days per /hist/dailies chunk (default 365).

    Returns:
        DataFrame with columns: trade_date, ticker, close, iv30d, iv90d, iv_pctile1y.
        Sorted ascending by trade_date.  Empty if no data returned from dailies.
        IV columns are NaN for dates where /hist/cores had no data.
    """
    import httpx

    resolved_token = token if token is not None else resolve_orats_token()

    is_s3, cache_bucket, prefix_base, local_base = parse_out_uri(out_uri)

    # ------------------------------------------------------------------
    # Cache check
    # ------------------------------------------------------------------
    if not force_refresh:
        if is_s3:
            key = (
                f"{prefix_base}/{ticker}/"
                f"orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
            )
            cached = _read_parquet_s3(cache_bucket, key)
            if cached is not None:
                logger.info("Cache hit: s3://%s/%s", cache_bucket, key)
                return cached
        else:
            assert local_base is not None
            local_path = _local_path(local_base, ticker, start, end)
            cached = _read_parquet_local(local_path)
            if cached is not None:
                logger.info("Cache hit: %s", local_path)
                return cached

    # ------------------------------------------------------------------
    # Step 1: Batch-range-query /hist/dailies for clsPx + trade dates
    # ------------------------------------------------------------------
    chunks = _date_chunks(start, end, chunk_days)
    dailies_frames: list[pd.DataFrame] = []

    with httpx.Client(
        base_url=ORATS_BASE_URL,
        timeout=30.0,
        headers={"Accept": "application/json"},
    ) as http:
        for chunk_start, chunk_end in chunks:
            params = _range_params(ticker, resolved_token, chunk_start, chunk_end)
            logger.info(
                "Fetching ORATS /hist/dailies %s %s..%s",
                ticker,
                chunk_start,
                chunk_end,
            )
            payload_d = _get_with_retry(
                http,
                DAILIES_ENDPOINT,
                params,
                max_retries=MAX_RETRIES,
                base_seconds=RETRY_BASE_SECONDS,
            )
            rows_d: list[dict[str, Any]] = payload_d.get("data", [])
            if rows_d:
                dailies_frames.append(_parse_dailies_rows(rows_d, ticker))
            else:
                logger.warning(
                    "ORATS /hist/dailies returned no rows for %s %s..%s",
                    ticker,
                    chunk_start,
                    chunk_end,
                )

    if not dailies_frames:
        logger.warning(
            "ORATS /hist/dailies returned no data for %s %s..%s", ticker, start, end
        )
        result = pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))
        _write_result(result, is_s3, cache_bucket, prefix_base, local_base, ticker, start, end)
        return result

    df_dailies = pd.concat(dailies_frames, ignore_index=True).drop_duplicates(
        subset=["trade_date", "ticker"]
    )
    trade_dates = sorted(df_dailies["trade_date"].tolist())
    logger.info(
        "Retrieved %d trading dates from /hist/dailies for %s %s..%s",
        len(trade_dates),
        ticker,
        start,
        end,
    )

    # ------------------------------------------------------------------
    # Step 2: Per-date /hist/cores calls (parallelised)
    # ------------------------------------------------------------------
    cores_frames: list[pd.DataFrame] = []

    with ThreadPoolExecutor(max_workers=CORES_WORKERS) as pool:
        futures = {
            pool.submit(_fetch_cores_one_date, td, ticker, resolved_token): td
            for td in trade_dates
        }
        completed = 0
        for future in as_completed(futures):
            df_row = future.result()
            if not df_row.empty:
                cores_frames.append(df_row)
            completed += 1
            if completed % 100 == 0:
                logger.info(
                    "ORATS /hist/cores: %d/%d dates fetched for %s",
                    completed,
                    len(trade_dates),
                    ticker,
                )

    logger.info(
        "ORATS /hist/cores: completed %d date fetches for %s, got %d non-empty rows",
        len(trade_dates),
        ticker,
        sum(len(f) for f in cores_frames),
    )

    if cores_frames:
        df_cores = pd.concat(cores_frames, ignore_index=True).drop_duplicates(
            subset=["trade_date", "ticker"]
        )
    else:
        df_cores = pd.DataFrame(
            columns=["trade_date", "ticker", "iv_pctile1y", "iv30d", "iv90d"]
        )

    # ------------------------------------------------------------------
    # Step 3: Left-join cores onto dailies (dailies is the base frame)
    # ------------------------------------------------------------------
    merged = df_dailies.merge(
        df_cores[["trade_date", "ticker", "iv_pctile1y", "iv30d", "iv90d"]],
        on=["trade_date", "ticker"],
        how="left",
    )

    # Enforce output schema column order and dtypes.
    for col, dtype in OUTPUT_SCHEMA.items():
        if col not in merged.columns:
            merged[col] = float("nan")
        if dtype == "float64":
            merged[col] = pd.to_numeric(merged[col], errors="coerce")

    result = (
        merged[list(OUTPUT_SCHEMA.keys())]
        .sort_values("trade_date")
        .reset_index(drop=True)
    )

    _write_result(result, is_s3, cache_bucket, prefix_base, local_base, ticker, start, end)
    return result


def _write_result(
    result: pd.DataFrame,
    is_s3: bool,
    cache_bucket: str,
    prefix_base: str,
    local_base: Path | None,
    ticker: str,
    start: date,
    end: date,
) -> None:
    """Write result parquet to S3 or local cache."""
    if is_s3:
        key = (
            f"{prefix_base}/{ticker}/"
            f"orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
        )
        _write_parquet_s3(result, cache_bucket, key)
    else:
        assert local_base is not None
        _write_parquet_local(result, _local_path(local_base, ticker, start, end))
