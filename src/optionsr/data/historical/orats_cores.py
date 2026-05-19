"""ORATS historical Cores + Summaries client for Phase 8 backfill.

Fetches the fields required by the 6-vector regime input (LOCK-006):
  - ``ivPctile1y``   from ``/hist/dailies`` (Cores field)
  - ``iv90d``        from ``/hist/dailies`` (Summaries field)
  - ``iv30d``        from ``/hist/dailies`` (Summaries field)

ORATS historical endpoint:
  ``GET https://api.orats.io/datav2/hist/dailies``
  Query params: ``token``, ``ticker``, ``tradeDate`` (YYYY-MM-DD).
  Returns JSON ``{"data": [...]}`` where each row is one trade-date.

The endpoint is the same ``/hist/dailies`` path listed in
``src/optionsr/signals/S_IV/client.py`` (the ``Endpoint`` Literal type
includes it).  S_IV's ``OratsClient`` is LOCK-007-gated to live endpoints
only (``S_IV_ALLOWED_ENDPOINTS`` excludes ``hist/dailies``).  This module
is a SEPARATE historical client in ``data/`` with no restrictions beyond
the data-vendor constraint (ORATS only — never Polygon, Massive, ThetaData).

Auth resolution order (mirrors S_IV client §15):
  1. AWS Secrets Manager ``optionsr/prod/orats/token``
  2. ``ORATS_TOKEN`` environment variable
  3. ``~/.optionsrr/.env`` file (key ``ORATS_TOKEN``)

Pagination: ORATS /hist/dailies returns one row per calendar date for the
requested ticker.  We chunk requests into CHUNK_DAYS-day windows to stay
within server limits (empirically safe at 365 days per request).  Each
chunk response is merged into a single DataFrame before caching.

Retry: exponential back-off on 429 and 5xx (3 attempts, base 2s).

Cache (parquet):
  - S3:    s3://optionsrr-data-569016464204/historical/{ticker}/
           orats_cores_summaries_{start}_{end}.parquet
  - Local: file://<path>/historical/{ticker}/
           orats_cores_summaries_{start}_{end}.parquet

Output schema (one row per trade date):
  trade_date  : date        — calendar date (YYYY-MM-DD)
  ticker      : str
  iv_pctile1y : float       — ivPctile1y (Cores field)
  iv90d       : float       — iv90d (Summaries field)
  iv30d       : float       — iv30d (Summaries field)

LOCK references: LOCK-001, LOCK-006, LOCK-007.
"""

from __future__ import annotations

import io
import json
import logging
import os
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx
import pandas as pd

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ORATS_BASE_URL = "https://api.orats.io/datav2/"
HIST_ENDPOINT = "hist/dailies"
AWS_SECRET_NAME = "optionsr/prod/orats/token"
DEFAULT_ENV_FILE = Path.home() / ".optionsrr" / ".env"

# Chunk size for date-range requests.  Empirically safe at 365 days.
CHUNK_DAYS = 365

# Retry settings
MAX_RETRIES = 3
RETRY_BASE_SECONDS = 2.0

# Fields we extract from the ORATS /hist/dailies response rows.
# ORATS field names from Appendix E / public docs:
#   ivPctile1y — 1-year IV percentile (Cores)
#   iv90d      — 90-day ATM IV (Summaries)
#   iv30d      — 30-day ATM IV (Summaries)
REQUIRED_FIELDS = ("tradeDate", "ticker", "ivPctile1y", "iv90d", "iv30d")

RENAME_MAP = {
    "tradeDate": "trade_date",
    "ticker": "ticker",
    "ivPctile1y": "iv_pctile1y",
    "iv90d": "iv90d",
    "iv30d": "iv30d",
}

OUTPUT_SCHEMA: dict[str, str] = {
    "trade_date": "object",  # stored as string YYYY-MM-DD
    "ticker": "object",
    "iv_pctile1y": "float64",
    "iv90d": "float64",
    "iv30d": "float64",
}


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class OratsHistError(Exception):
    """Base class for historical ORATS client errors."""


class OratsHistAuthError(OratsHistError):
    """Raised when no valid token resolves or ORATS returns 401/403."""


class OratsHistHTTPError(OratsHistError):
    """Raised on non-2xx responses that are not auth failures."""


# ---------------------------------------------------------------------------
# Token resolution (mirrors src/optionsr/signals/S_IV/client.py)
# ---------------------------------------------------------------------------


def _load_env_file(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE env file into a dict."""
    if not path.exists():
        return {}
    out: dict[str, str] = {}
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def _fetch_token_from_aws() -> str | None:
    try:
        from boto3 import Session  # type: ignore[import-untyped]
    except ImportError:
        logger.debug("boto3 not installed; skipping AWS Secrets Manager lookup")
        return None
    try:
        session = Session(profile_name="optionsrr")
        client = session.client("secretsmanager", region_name="us-east-1")
        resp = client.get_secret_value(SecretId=AWS_SECRET_NAME)
        secret = resp.get("SecretString")
        if not secret:
            return None
        try:
            parsed = json.loads(secret)
            if isinstance(parsed, dict) and "token" in parsed:
                return str(parsed["token"])
        except json.JSONDecodeError:
            pass
        return secret.strip()
    except Exception as exc:
        logger.debug("AWS Secrets Manager lookup failed: %s", exc)
        return None


def resolve_orats_token(*, env_file: Path | None = None, aws_first: bool = True) -> str:
    """Resolve ORATS token: AWS SM -> ORATS_TOKEN env var -> .env file.

    Raises:
        OratsHistAuthError: if no source produces a non-empty token.
    """
    if aws_first:
        token = _fetch_token_from_aws()
        if token:
            return token

    token = os.environ.get("ORATS_TOKEN", "").strip()
    if token:
        return token

    path = env_file if env_file is not None else DEFAULT_ENV_FILE
    file_tokens = _load_env_file(path)
    token = file_tokens.get("ORATS_TOKEN", "").strip()
    if token:
        return token

    raise OratsHistAuthError(
        f"No ORATS token found. Tried AWS SM ({AWS_SECRET_NAME!r}), "
        f"env var ORATS_TOKEN, and {path}."
    )


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------


def _get_with_retry(
    client: httpx.Client,
    endpoint: str,
    params: dict[str, str],
    *,
    max_retries: int = MAX_RETRIES,
    base_seconds: float = RETRY_BASE_SECONDS,
) -> dict[str, Any]:
    """GET endpoint with exponential back-off on 429/5xx.

    Args:
        client: Configured httpx.Client with base_url set.
        endpoint: Path relative to base_url.
        params: Query parameters (token must be included).
        max_retries: Total attempts including the first.
        base_seconds: Initial sleep before first retry.

    Returns:
        Parsed JSON response dict.

    Raises:
        OratsHistAuthError: on 401/403.
        OratsHistHTTPError: on persistent 429/5xx after max_retries.
    """
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            resp = client.get(endpoint, params=params)
        except httpx.TransportError as exc:
            last_exc = exc
            wait = base_seconds * (2**attempt)
            logger.warning(
                "Transport error (attempt %d/%d): %s — retrying in %.1fs",
                attempt + 1,
                max_retries,
                exc,
                wait,
            )
            time.sleep(wait)
            continue

        if resp.status_code in (401, 403):
            raise OratsHistAuthError(
                f"ORATS auth failed ({resp.status_code}) — check token rotation"
            )

        if resp.status_code == 429 or resp.status_code >= 500:
            wait = base_seconds * (2**attempt)
            logger.warning(
                "ORATS %s returned HTTP %d (attempt %d/%d) — retrying in %.1fs",
                endpoint,
                resp.status_code,
                attempt + 1,
                max_retries,
                wait,
            )
            time.sleep(wait)
            last_exc = OratsHistHTTPError(
                f"ORATS {endpoint} returned HTTP {resp.status_code}: {resp.text[:200]}"
            )
            continue

        if resp.status_code >= 400:
            raise OratsHistHTTPError(
                f"ORATS {endpoint} returned HTTP {resp.status_code}: {resp.text[:200]}"
            )

        return dict(resp.json())

    raise OratsHistHTTPError(f"ORATS {endpoint} failed after {max_retries} attempts") from last_exc


# ---------------------------------------------------------------------------
# Date chunking
# ---------------------------------------------------------------------------


def _date_chunks(start: date, end: date, chunk_days: int = CHUNK_DAYS) -> list[tuple[date, date]]:
    """Split [start, end] into chunks of at most chunk_days days each."""
    chunks: list[tuple[date, date]] = []
    current = start
    while current <= end:
        chunk_end = min(current + timedelta(days=chunk_days - 1), end)
        chunks.append((current, chunk_end))
        current = chunk_end + timedelta(days=1)
    return chunks


# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------


def _s3_key(ticker: str, start: date, end: date) -> str:
    return (
        f"historical/{ticker}/orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
    )


def _local_path(base_dir: Path, ticker: str, start: date, end: date) -> Path:
    return (
        base_dir
        / "historical"
        / ticker
        / f"orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
    )


def _write_parquet_s3(
    df: pd.DataFrame,
    bucket: str,
    key: str,
    *,
    profile_name: str = "optionsrr",
    region_name: str = "us-east-1",
) -> None:
    """Write DataFrame to S3 as parquet (boto3 with optionsrr profile)."""
    try:
        from boto3 import Session  # type: ignore[import-untyped]

        session = Session(profile_name=profile_name)
        s3 = session.client("s3", region_name=region_name)
        buf = io.BytesIO()
        df.to_parquet(buf, index=False)
        buf.seek(0)
        s3.put_object(Bucket=bucket, Key=key, Body=buf.getvalue())
        logger.info("Wrote s3://%s/%s (%d rows, %.1f KB)", bucket, key, len(df), buf.tell() / 1024)
    except Exception as exc:
        logger.error("S3 write failed (s3://%s/%s): %s", bucket, key, exc)
        raise


def _read_parquet_s3(
    bucket: str,
    key: str,
    *,
    profile_name: str = "optionsrr",
    region_name: str = "us-east-1",
) -> pd.DataFrame | None:
    """Read parquet from S3; return None if not found."""
    try:
        from boto3 import Session  # type: ignore[import-untyped]

        session = Session(profile_name=profile_name)
        s3 = session.client("s3", region_name=region_name)
        resp = s3.get_object(Bucket=bucket, Key=key)
        buf = io.BytesIO(resp["Body"].read())
        return pd.read_parquet(buf)
    except Exception as exc:
        logger.debug("S3 read miss (s3://%s/%s): %s", bucket, key, exc)
        return None


def _write_parquet_local(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    logger.info("Wrote %s (%d rows)", path, len(df))


def _read_parquet_local(path: Path) -> pd.DataFrame | None:
    if path.exists():
        return pd.read_parquet(path)
    return None


# ---------------------------------------------------------------------------
# Row parsing
# ---------------------------------------------------------------------------


def _parse_rows(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Convert raw ORATS /hist/dailies rows to the output schema DataFrame."""
    if not rows:
        return pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))

    records = []
    for row in rows:
        record: dict[str, Any] = {}
        # tradeDate may come from the row or be injected as the query ticker
        record["trade_date"] = str(row.get("tradeDate", ""))
        record["ticker"] = str(row.get("ticker", ticker))
        record["iv_pctile1y"] = float(row["ivPctile1y"]) if "ivPctile1y" in row else float("nan")
        record["iv90d"] = float(row["iv90d"]) if "iv90d" in row else float("nan")
        record["iv30d"] = float(row["iv30d"]) if "iv30d" in row else float("nan")
        records.append(record)

    df = pd.DataFrame(records)
    for col, dtype in OUTPUT_SCHEMA.items():
        if col not in df.columns:
            df[col] = float("nan")
        if dtype == "float64":
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df[list(OUTPUT_SCHEMA.keys())]


# ---------------------------------------------------------------------------
# Main public function
# ---------------------------------------------------------------------------


def fetch_orats_cores_summaries(
    ticker: str,
    start: date,
    end: date,
    *,
    out_uri: str = "s3://optionsrr-data-569016464204/historical/",
    token: str | None = None,
    force_refresh: bool = False,
    chunk_days: int = CHUNK_DAYS,
) -> pd.DataFrame:
    """Fetch ORATS historical Cores + Summaries for one ticker over [start, end].

    Fetches ivPctile1y (Cores) and iv90d/iv30d (Summaries) fields from
    ``/hist/dailies``, chunked into CHUNK_DAYS windows.  Results are
    cached as parquet at out_uri.

    Args:
        ticker: Ticker symbol (e.g. "SPY", "VIX").
        start: First trade date (inclusive).
        end: Last trade date (inclusive).
        out_uri: Cache destination.  Prefix with ``s3://`` for S3 or
            ``file://`` for local filesystem.  The parquet file is written
            to ``<out_uri>/<ticker>/orats_cores_summaries_<start>_<end>.parquet``.
        token: ORATS token override.  If None, resolved via the hybrid
            order (AWS SM -> env -> .env).
        force_refresh: If True, skip cache read and re-fetch from ORATS.
        chunk_days: Number of days per API request chunk.

    Returns:
        DataFrame with columns: trade_date, ticker, iv_pctile1y, iv90d, iv30d.
        Sorted ascending by trade_date.  Empty if no data returned.
    """
    resolved_token = token if token is not None else resolve_orats_token()

    # Determine cache location
    is_s3 = out_uri.startswith("s3://")
    if is_s3:
        # Parse bucket from s3://bucket/prefix/
        without_scheme = out_uri[len("s3://") :]
        bucket, _, prefix = without_scheme.partition("/")
        # prefix is e.g. "historical/" — we build the full key ourselves
        prefix_base = prefix.rstrip("/")
        cache_bucket = bucket
    else:
        local_base = Path(out_uri.removeprefix("file://"))

    # Check cache first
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
            local_path = _local_path(local_base, ticker, start, end)
            cached = _read_parquet_local(local_path)
            if cached is not None:
                logger.info("Cache hit: %s", local_path)
                return cached

    # Fetch in date chunks
    chunks = _date_chunks(start, end, chunk_days)
    all_frames: list[pd.DataFrame] = []

    with httpx.Client(
        base_url=ORATS_BASE_URL,
        timeout=30.0,
        headers={"Accept": "application/json"},
    ) as http:
        for chunk_start, chunk_end in chunks:
            params: dict[str, str] = {
                "token": resolved_token,
                "ticker": ticker,
                "tradeDate": chunk_start.isoformat(),
            }
            # ORATS /hist/dailies accepts a range via startDate/endDate parameters.
            # If the server supports a single date, we iterate; for range support
            # we pass startDate + endDate.  Use the range form when chunk_end != chunk_start.
            if chunk_end != chunk_start:
                params["startDate"] = chunk_start.isoformat()
                params["endDate"] = chunk_end.isoformat()
                del params["tradeDate"]

            logger.info(
                "Fetching ORATS /hist/dailies %s %s..%s",
                ticker,
                chunk_start,
                chunk_end,
            )
            payload = _get_with_retry(http, HIST_ENDPOINT, params)
            rows: list[dict[str, Any]] = payload.get("data", [])
            if rows:
                all_frames.append(_parse_rows(rows, ticker))

    if not all_frames:
        logger.warning("ORATS returned no data for %s %s..%s", ticker, start, end)
        result = pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))
    else:
        result = pd.concat(all_frames, ignore_index=True)
        result = result.drop_duplicates(subset=["trade_date", "ticker"])
        result = result.sort_values("trade_date").reset_index(drop=True)

    # Write cache
    if is_s3:
        key = (
            f"{prefix_base}/{ticker}/"
            f"orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
        )
        _write_parquet_s3(result, cache_bucket, key)
    else:
        local_path = _local_path(local_base, ticker, start, end)
        _write_parquet_local(result, local_path)

    return result
