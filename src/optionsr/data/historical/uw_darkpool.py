"""DEPRECATED 2026-05-19 — superseded by vix_slope.py in PR-P.0.7 (LOCK-006 5-vector). UW historical Dark-Pool endpoint returns 403 for pre-2022 dates; no historical depth available. Kept for git history only; do not extend or import in new code.

Unusual Whales Dark-Pool historical client for Phase 8 backfill.

Fetches historical dark-pool print data required by the 6-vector regime
input (LOCK-006):
  - ``dp_share`` — dark-pool volume as fraction of total volume

UW historical dark-pool endpoint:
  ``GET https://api.unusualwhales.com/api/darkpool/{ticker}``
  with a ``date`` query parameter (YYYY-MM-DD).

Auth pattern mirrors src/optionsr/data/uw.py exactly:
  - Header: ``Authorization: Bearer <token>``
  - Header: ``UW-CLIENT-API-ID: 100001``
  - Token resolution: UW_API_KEY env var or UNUSUAL_WHALES_TOKEN (dotfile).
    See uw_gex.py for the full resolution order and dual-key logic.

Pagination: one request per calendar date (weekdays only).  Rate-limit
pause between requests: INTER_REQUEST_PAUSE_SECONDS.

Retry: exponential back-off on 429 and 5xx (3 attempts, base 2s).

Cache (parquet):
  - S3:    s3://optionsrr-703-research-569016464204/historical/{ticker}/
           uw_darkpool_{start}_{end}.parquet
  - Local: file://<path>/historical/{ticker}/uw_darkpool_{start}_{end}.parquet

Output schema (one row per trade date):
  trade_date      : str    — YYYY-MM-DD
  ticker          : str
  dp_volume       : float  — total dark-pool volume (sum of print sizes)
  dp_buy_volume   : float  — NBBO-edge-classified buy volume
  dp_sell_volume  : float  — NBBO-edge-classified sell volume
  dp_imbalance    : float  — (buy - sell) / total in [-1, 1]
  dp_print_count  : int    — number of dark-pool prints for the day

The dp_imbalance field matches the f12 feature convention from
src/optionsr/signals/S_DP/_common.py (NBBO-edge Lee-Ready classifier).

LOCK references: LOCK-001, LOCK-006.
"""

from __future__ import annotations

import io
import logging
import os
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx
import pandas as pd

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

UW_BASE_URL = "https://api.unusualwhales.com"
UW_CLIENT_ID = "100001"
UW_USER_AGENT = "optionsrr/0.1"
UW_DP_ENDPOINT = "/api/darkpool/{ticker}"

AWS_SECRET_NAME = "optionsr/prod/uw/token"
DEFAULT_ENV_FILE = Path.home() / ".optionsrr" / ".env"

INTER_REQUEST_PAUSE_SECONDS = 0.25
MAX_RETRIES = 3
RETRY_BASE_SECONDS = 2.0

OUTPUT_SCHEMA: dict[str, str] = {
    "trade_date": "object",
    "ticker": "object",
    "dp_volume": "float64",
    "dp_buy_volume": "float64",
    "dp_sell_volume": "float64",
    "dp_imbalance": "float64",
    "dp_print_count": "int64",
}


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class UwDpHistError(Exception):
    """Base class for UW dark-pool historical client errors."""


class UwDpHistAuthError(UwDpHistError):
    """Raised when no valid UW token resolves or UW returns 401/403."""


class UwDpHistHTTPError(UwDpHistError):
    """Raised on non-2xx responses that are not auth failures."""


# ---------------------------------------------------------------------------
# Token resolution (same dual-key logic as uw_gex.py)
# ---------------------------------------------------------------------------


def _load_env_file(path: Path) -> dict[str, str]:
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


def _fetch_uw_token_from_aws() -> str | None:
    try:
        from boto3 import Session  # type: ignore[import-untyped]

        session = Session(profile_name="optionsrr")
        sm = session.client("secretsmanager", region_name="us-east-1")
        resp = sm.get_secret_value(SecretId=AWS_SECRET_NAME)
        value = resp.get("SecretString")
        if value:
            return value.strip()
        return None
    except Exception as exc:
        logger.debug("AWS SM lookup failed for UW token: %s", exc)
        return None


def resolve_uw_token(*, env_file: Path | None = None, aws_first: bool = True) -> str:
    """Resolve UW API token: AWS SM -> UW_API_KEY -> UNUSUAL_WHALES_TOKEN -> .env.

    Raises:
        UwDpHistAuthError: if no source produces a non-empty token.
    """
    if aws_first:
        token = _fetch_uw_token_from_aws()
        if token:
            return token

    for env_var in ("UW_API_KEY", "UNUSUAL_WHALES_TOKEN"):
        token = os.environ.get(env_var, "").strip()
        if token:
            return token

    path = env_file if env_file is not None else DEFAULT_ENV_FILE
    file_env = _load_env_file(path)
    for env_var in ("UW_API_KEY", "UNUSUAL_WHALES_TOKEN"):
        token = file_env.get(env_var, "").strip()
        if token:
            return token

    raise UwDpHistAuthError(
        f"No UW token found. Tried AWS SM ({AWS_SECRET_NAME!r}), "
        f"env vars UW_API_KEY / UNUSUAL_WHALES_TOKEN, and {path}."
    )


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------


def _get_with_retry(
    client: httpx.Client,
    path: str,
    params: dict[str, str],
    *,
    max_retries: int = MAX_RETRIES,
    base_seconds: float = RETRY_BASE_SECONDS,
) -> dict[str, Any]:
    """GET path with exponential back-off on 429/5xx."""
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            resp = client.get(path, params=params)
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
            raise UwDpHistAuthError(f"UW auth failed ({resp.status_code}) — check token rotation")

        if resp.status_code == 429 or resp.status_code >= 500:
            wait = base_seconds * (2**attempt)
            logger.warning(
                "UW %s returned HTTP %d (attempt %d/%d) — retrying in %.1fs",
                path,
                resp.status_code,
                attempt + 1,
                max_retries,
                wait,
            )
            time.sleep(wait)
            last_exc = UwDpHistHTTPError(
                f"UW {path} returned HTTP {resp.status_code}: {resp.text[:200]}"
            )
            continue

        if resp.status_code >= 400:
            raise UwDpHistHTTPError(
                f"UW {path} returned HTTP {resp.status_code}: {resp.text[:200]}"
            )

        return dict(resp.json())

    raise UwDpHistHTTPError(f"UW {path} failed after {max_retries} attempts") from last_exc


# ---------------------------------------------------------------------------
# Date iteration
# ---------------------------------------------------------------------------


def _weekdays(start: date, end: date) -> list[date]:
    """Return all weekdays in [start, end] inclusive."""
    days: list[date] = []
    current = start
    while current <= end:
        if current.weekday() < 5:
            days.append(current)
        current += timedelta(days=1)
    return days


# ---------------------------------------------------------------------------
# Row parsing (mirrors S_DP._common.infer_side / imbalance_ratio)
# ---------------------------------------------------------------------------


def _infer_side(price: float, nbbo_bid: float, nbbo_ask: float) -> str:
    """Classify a dark-pool print as 'buy', 'sell', or 'mid'.

    Mirrors the NBBO-edge classifier in src/optionsr/signals/S_DP/_common.py.
    """
    import math

    if math.isnan(price) or math.isnan(nbbo_bid) or math.isnan(nbbo_ask):
        return "mid"
    if price >= nbbo_ask:
        return "buy"
    if price <= nbbo_bid:
        return "sell"
    return "mid"


def _parse_payload(payload: dict[str, Any], ticker: str, trade_date: str) -> dict[str, Any] | None:
    """Aggregate a UW darkpool response into a single day-level row.

    Filters out cancelled prints.  Computes dp_imbalance as
    (buy_volume - sell_volume) / total_volume, matching f12 convention.
    """
    rows: list[dict[str, Any]] = payload.get("data", [])
    if not rows:
        return None

    total_volume = 0.0
    buy_volume = 0.0
    sell_volume = 0.0
    print_count = 0

    for row in rows:
        # Skip cancelled prints (matches S_DP._common.rows_to_frame logic)
        if row.get("canceled", False):
            continue

        try:
            size = float(row.get("size", 0) or 0)
            price = float(row.get("price", "nan"))
            nbbo_bid = float(row.get("nbbo_bid", "nan"))
            nbbo_ask = float(row.get("nbbo_ask", "nan"))
        except (ValueError, TypeError):
            continue

        side = _infer_side(price, nbbo_bid, nbbo_ask)
        total_volume += size
        if side == "buy":
            buy_volume += size
        elif side == "sell":
            sell_volume += size
        print_count += 1

    if total_volume == 0.0 or print_count == 0:
        return None

    imbalance = (buy_volume - sell_volume) / total_volume

    return {
        "trade_date": trade_date,
        "ticker": ticker,
        "dp_volume": total_volume,
        "dp_buy_volume": buy_volume,
        "dp_sell_volume": sell_volume,
        "dp_imbalance": imbalance,
        "dp_print_count": print_count,
    }


# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------


def _write_parquet_s3(
    df: pd.DataFrame,
    bucket: str,
    key: str,
    *,
    profile_name: str = "optionsrr",
    region_name: str = "us-east-1",
) -> None:
    from boto3 import Session  # type: ignore[import-untyped]

    session = Session(profile_name=profile_name)
    s3 = session.client("s3", region_name=region_name)
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    buf.seek(0)
    s3.put_object(Bucket=bucket, Key=key, Body=buf.getvalue())
    logger.info("Wrote s3://%s/%s (%d rows)", bucket, key, len(df))


def _read_parquet_s3(
    bucket: str,
    key: str,
    *,
    profile_name: str = "optionsrr",
    region_name: str = "us-east-1",
) -> pd.DataFrame | None:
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
# Main public function
# ---------------------------------------------------------------------------


def fetch_uw_darkpool(
    ticker: str,
    start: date,
    end: date,
    *,
    out_uri: str = f"s3://{OPTIONSRR_RESEARCH_BUCKET}/historical/",
    token: str | None = None,
    force_refresh: bool = False,
    inter_request_pause: float = INTER_REQUEST_PAUSE_SECONDS,
) -> pd.DataFrame:
    """Fetch UW Dark-Pool history for one ticker over [start, end].

    Iterates weekdays in the range, fetching one date per API call.
    Results are aggregated to day-level and cached as parquet.

    Args:
        ticker: Ticker symbol (e.g. "SPY", "VIX").
        start: First trade date (inclusive).
        end: Last trade date (inclusive).
        out_uri: Cache destination.  ``s3://`` or ``file://`` prefix.
        token: UW token override.  If None, resolved via the hybrid order.
        force_refresh: Skip cache and re-fetch.
        inter_request_pause: Seconds to pause between individual date requests.

    Returns:
        DataFrame with columns: trade_date, ticker, dp_volume,
        dp_buy_volume, dp_sell_volume, dp_imbalance, dp_print_count.
        Sorted ascending by trade_date.
    """
    resolved_token = token if token is not None else resolve_uw_token()

    is_s3 = out_uri.startswith("s3://")
    if is_s3:
        without_scheme = out_uri[len("s3://") :]
        bucket, _, prefix = without_scheme.partition("/")
        prefix_base = prefix.rstrip("/")
        cache_bucket = bucket
    else:
        local_base = Path(out_uri.removeprefix("file://"))

    cache_filename = f"uw_darkpool_{start.isoformat()}_{end.isoformat()}.parquet"

    if not force_refresh:
        if is_s3:
            key = f"{prefix_base}/{ticker}/{cache_filename}"
            cached = _read_parquet_s3(cache_bucket, key)
            if cached is not None:
                logger.info("Cache hit: s3://%s/%s", cache_bucket, key)
                return cached
        else:
            local_path = local_base / "historical" / ticker / cache_filename
            cached = _read_parquet_local(local_path)
            if cached is not None:
                logger.info("Cache hit: %s", local_path)
                return cached

    weekdays = _weekdays(start, end)
    records: list[dict[str, Any]] = []

    headers = {
        "Authorization": f"Bearer {resolved_token}",
        "UW-CLIENT-API-ID": UW_CLIENT_ID,
        "User-Agent": UW_USER_AGENT,
        "Accept": "application/json",
    }

    with httpx.Client(base_url=UW_BASE_URL, timeout=30.0, headers=headers) as http:
        for trade_date in weekdays:
            path = UW_DP_ENDPOINT.replace("{ticker}", ticker)
            params: dict[str, str] = {"date": trade_date.isoformat()}

            logger.debug("Fetching UW darkpool %s %s", ticker, trade_date)
            try:
                payload = _get_with_retry(http, path, params)
            except UwDpHistHTTPError as exc:
                logger.warning("UW DP %s %s: %s (skipping)", ticker, trade_date, exc)
                continue

            row = _parse_payload(payload, ticker, trade_date.isoformat())
            if row is not None:
                records.append(row)

            if inter_request_pause > 0:
                time.sleep(inter_request_pause)

    if not records:
        logger.warning("UW darkpool returned no data for %s %s..%s", ticker, start, end)
        result = pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))
    else:
        result = pd.DataFrame(records)
        for col, dtype in OUTPUT_SCHEMA.items():
            if col not in result.columns:
                result[col] = (
                    0 if dtype == "int64" else (float("nan") if dtype == "float64" else "")
                )
            if dtype == "float64":
                result[col] = pd.to_numeric(result[col], errors="coerce")
            elif dtype == "int64":
                result[col] = pd.to_numeric(result[col], errors="coerce").fillna(0).astype("int64")
        result = result[list(OUTPUT_SCHEMA.keys())]
        result = result.drop_duplicates(subset=["trade_date", "ticker"])
        result = result.sort_values("trade_date").reset_index(drop=True)

    if is_s3:
        key = f"{prefix_base}/{ticker}/{cache_filename}"
        _write_parquet_s3(result, cache_bucket, key)
    else:
        local_path = local_base / "historical" / ticker / cache_filename
        _write_parquet_local(result, local_path)

    return result
