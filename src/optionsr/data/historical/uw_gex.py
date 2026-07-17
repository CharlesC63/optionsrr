"""Unusual Whales Greek-Exposure historical client for Phase 8 backfill.

Fetches historical GEX data required by the 6-vector regime input (LOCK-006):
  - ``gex_sign``     — sign of net dealer gamma (derived from net GEX total)
  - ``gex_distance`` — distance to zero-gamma flip level

UW historical endpoint:
  ``GET https://api.unusualwhales.com/api/stock/{ticker}/greek-exposure``
  with a ``date`` query parameter (YYYY-MM-DD).

Auth pattern mirrors src/optionsr/data/uw.py exactly:
  - Header: ``Authorization: Bearer <token>``
  - Header: ``UW-CLIENT-API-ID: 100001``
  - Token env var: ``UW_API_KEY`` (AWS SM secret: ``optionsr/prod/uw/token``)

Note: The env file at ``~/.optionsrr/.env`` uses ``UNUSUAL_WHALES_TOKEN``
as the key name.  The live UW client in ``src/optionsr/data/uw.py`` reads
``UW_API_KEY``.  This module reads BOTH keys (UW_API_KEY first, then
UNUSUAL_WHALES_TOKEN) so that the same .env file works for both the live
signal path and the historical backfill.

Pagination: one request per calendar date.  We iterate day by day (weekdays
only, skipping weekends) across the requested date range.  Rate-limit pause
between requests: INTER_REQUEST_PAUSE_SECONDS.

Retry: exponential back-off on 429 and 5xx (3 attempts, base 2s).

Cache (parquet):
  - S3:    s3://optionsrr-703-research-569016464204/historical/{ticker}/
           uw_gex_{start}_{end}.parquet
  - Local: file://<path>/historical/{ticker}/uw_gex_{start}_{end}.parquet

Output schema (one row per trade date):
  trade_date  : str    — YYYY-MM-DD
  ticker      : str
  net_gex     : float  — total net dealer gamma (sum across strikes)
  gex_sign    : float  — sign of net_gex: +1.0, -1.0, or 0.0
  flip_strike : float  — zero-gamma flip level (NaN if no crossing)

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
UW_GEX_ENDPOINT = "/api/stock/{ticker}/greek-exposure"

AWS_SECRET_NAME = "optionsr/prod/uw/token"
DEFAULT_ENV_FILE = Path.home() / ".optionsrr" / ".env"

# Pause between individual date requests to avoid rate-limiting.
INTER_REQUEST_PAUSE_SECONDS = 0.25

# Retry settings
MAX_RETRIES = 3
RETRY_BASE_SECONDS = 2.0

OUTPUT_SCHEMA: dict[str, str] = {
    "trade_date": "object",
    "ticker": "object",
    "net_gex": "float64",
    "gex_sign": "float64",
    "flip_strike": "float64",
}


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class UwGexHistError(Exception):
    """Base class for UW GEX historical client errors."""


class UwGexHistAuthError(UwGexHistError):
    """Raised when no valid UW token resolves or UW returns 401/403."""


class UwGexHistHTTPError(UwGexHistError):
    """Raised on non-2xx responses that are not auth failures."""


# ---------------------------------------------------------------------------
# Token resolution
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
    """Resolve UW API token: AWS SM -> UW_API_KEY env -> UNUSUAL_WHALES_TOKEN env -> .env.

    Reads both ``UW_API_KEY`` (live client convention) and
    ``UNUSUAL_WHALES_TOKEN`` (.env file convention) so that the same
    ~/.optionsrr/.env works for live and historical paths.

    Raises:
        UwGexHistAuthError: if no source produces a non-empty token.
    """
    if aws_first:
        token = _fetch_uw_token_from_aws()
        if token:
            return token

    # Try both env var names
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

    raise UwGexHistAuthError(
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
            raise UwGexHistAuthError(f"UW auth failed ({resp.status_code}) — check token rotation")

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
            last_exc = UwGexHistHTTPError(
                f"UW {path} returned HTTP {resp.status_code}: {resp.text[:200]}"
            )
            continue

        if resp.status_code >= 400:
            raise UwGexHistHTTPError(
                f"UW {path} returned HTTP {resp.status_code}: {resp.text[:200]}"
            )

        return dict(resp.json())

    raise UwGexHistHTTPError(f"UW {path} failed after {max_retries} attempts") from last_exc


# ---------------------------------------------------------------------------
# Date iteration (weekdays only)
# ---------------------------------------------------------------------------


def _weekdays(start: date, end: date) -> list[date]:
    """Return all weekdays in [start, end] inclusive."""
    days: list[date] = []
    current = start
    while current <= end:
        if current.weekday() < 5:  # 0=Mon .. 4=Fri
            days.append(current)
        current += timedelta(days=1)
    return days


# ---------------------------------------------------------------------------
# Row parsing
# ---------------------------------------------------------------------------


def _compute_net_gex(rows: list[dict[str, Any]]) -> tuple[float, float, float]:
    """Compute net_gex, gex_sign, and flip_strike from per-strike rows.

    Mirrors the GEX sign convention from src/optionsr/signals/S_GEX/_common.py:
      net_gex(strike) = call_gamma_oi + put_gamma_oi
    where put_gamma_oi is already signed negative by UW.

    Zero-gamma flip: first strike where cumulative net GEX crosses zero
    (linear interpolation between bracketing strikes).
    """
    import math

    if not rows:
        return float("nan"), float("nan"), float("nan")

    strikes: list[float] = []
    net_gex_per_strike: list[float] = []

    for row in rows:
        try:
            strike = float(row.get("strike", "nan"))
            call_oi = float(row.get("call_gamma_oi", "nan"))
            put_oi = float(row.get("put_gamma_oi", "nan"))
        except (ValueError, TypeError):
            continue
        if math.isfinite(strike) and math.isfinite(call_oi) and math.isfinite(put_oi):
            strikes.append(strike)
            net_gex_per_strike.append(call_oi + put_oi)

    if not strikes:
        return float("nan"), float("nan"), float("nan")

    # Sort by strike ascending
    paired = sorted(zip(strikes, net_gex_per_strike, strict=True))
    strikes_sorted = [p[0] for p in paired]
    ngex_sorted = [p[1] for p in paired]

    net_total = sum(ngex_sorted)
    gex_sign = 1.0 if net_total > 0 else (-1.0 if net_total < 0 else 0.0)

    # Zero-gamma flip via cumulative sum
    cumulative = 0.0
    flip_strike = float("nan")
    prev_cum = 0.0
    for i, ngex in enumerate(ngex_sorted):
        prev_cum = cumulative
        cumulative += ngex
        if i == 0:
            continue
        if prev_cum == 0.0:
            flip_strike = strikes_sorted[i - 1]
            break
        if (prev_cum < 0.0 < cumulative) or (cumulative < 0.0 < prev_cum):
            span = cumulative - prev_cum
            if span != 0.0:
                frac = -prev_cum / span
                flip_strike = strikes_sorted[i - 1] + frac * (
                    strikes_sorted[i] - strikes_sorted[i - 1]
                )
            else:
                flip_strike = strikes_sorted[i]
            break
        if cumulative == 0.0:
            flip_strike = strikes_sorted[i]
            break

    return net_total, gex_sign, flip_strike


def _parse_payload(payload: dict[str, Any], ticker: str, trade_date: str) -> dict[str, Any] | None:
    """Convert a UW greek-exposure response to a single output row dict."""
    rows: list[dict[str, Any]] = payload.get("data", [])
    if not rows:
        return None
    net_gex, gex_sign, flip_strike = _compute_net_gex(rows)
    return {
        "trade_date": trade_date,
        "ticker": ticker,
        "net_gex": net_gex,
        "gex_sign": gex_sign,
        "flip_strike": flip_strike,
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


def fetch_uw_gex(
    ticker: str,
    start: date,
    end: date,
    *,
    out_uri: str = f"s3://{OPTIONSRR_RESEARCH_BUCKET}/historical/",
    token: str | None = None,
    force_refresh: bool = False,
    inter_request_pause: float = INTER_REQUEST_PAUSE_SECONDS,
) -> pd.DataFrame:
    """Fetch UW Greek-Exposure history for one ticker over [start, end].

    Iterates weekdays in the range, fetching one date per API call.
    Results are cached as parquet at out_uri.

    Args:
        ticker: Ticker symbol (e.g. "SPY", "VIX").
        start: First trade date (inclusive).
        end: Last trade date (inclusive).
        out_uri: Cache destination.  ``s3://`` or ``file://`` prefix.
        token: UW token override.  If None, resolved via the hybrid order.
        force_refresh: Skip cache and re-fetch.
        inter_request_pause: Seconds to pause between individual date requests.

    Returns:
        DataFrame with columns: trade_date, ticker, net_gex, gex_sign,
        flip_strike.  Sorted ascending by trade_date.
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

    cache_filename = f"uw_gex_{start.isoformat()}_{end.isoformat()}.parquet"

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
            path = UW_GEX_ENDPOINT.replace("{ticker}", ticker)
            params: dict[str, str] = {"date": trade_date.isoformat()}

            logger.debug("Fetching UW GEX %s %s", ticker, trade_date)
            try:
                payload = _get_with_retry(http, path, params)
            except UwGexHistHTTPError as exc:
                # Log and continue — some dates have no data (holidays, etc.)
                logger.warning("UW GEX %s %s: %s (skipping)", ticker, trade_date, exc)
                continue

            row = _parse_payload(payload, ticker, trade_date.isoformat())
            if row is not None:
                records.append(row)

            if inter_request_pause > 0:
                time.sleep(inter_request_pause)

    if not records:
        logger.warning("UW GEX returned no data for %s %s..%s", ticker, start, end)
        result = pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))
    else:
        result = pd.DataFrame(records)
        for col, dtype in OUTPUT_SCHEMA.items():
            if col not in result.columns:
                result[col] = float("nan") if dtype == "float64" else ""
            if dtype == "float64":
                result[col] = pd.to_numeric(result[col], errors="coerce")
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
