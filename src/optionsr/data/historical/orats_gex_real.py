"""Real OI-weighted GEX from ORATS /hist/strikes (PR-P.0.7, LOCK-006 5-vector).

Replaces ``orats_gex_proxy.py`` in the live ``--source`` set.

--- Diagnosis of the PR-P.0.6 502 bug ---

``orats_gex_proxy.py`` copied the date-chunking logic from ``orats_cores.py``,
which calls ``/hist/dailies`` with ``startDate`` + ``endDate`` range parameters.
``/hist/strikes`` does NOT accept ``startDate``/``endDate`` — it only accepts a
single ``tradeDate`` per request.  Sending ``startDate``/``endDate`` to
``/hist/strikes`` caused the ORATS API to return HTTP 502 (bad gateway /
unrecognised request), masking the true cause.  The correct pattern — confirmed
by a direct curl — is:

    GET https://api.orats.io/datav2/hist/strikes
        ?token=<TOKEN>&ticker=SPY&tradeDate=2023-01-03

Token is a **query-string parameter**, NOT an Authorization header.  The
``/hist/strikes`` endpoint rejects Bearer auth with 502 rather than 401,
which is why the failure mode was non-obvious.

--- URL pattern (authoritative — curl-verified) ---

    GET https://api.orats.io/datav2/hist/strikes
        ?token=<TOKEN>&ticker=<TICKER>&tradeDate=<YYYY-MM-DD>

Single-day per call.  Loop over each trade date in the requested range.
Skip non-trading days: the ORATS server returns an empty ``data`` list
(``{"data": []}``) for non-trading days; log a DEBUG entry and continue.

--- GEX formula ---

Standard market-maker-short convention, OI-weighted per strike:

    GEX_call  = sum_K ( gamma_K * callOpenInterest_K * 100 * stockPrice )
    GEX_put   = sum_K ( gamma_K * putOpenInterest_K  * 100 * stockPrice * -1 )
    GEX_total = GEX_call + GEX_put

    spot_gamma_strike = argmax_K |gamma_K * (callOpenInterest_K + putOpenInterest_K)|

``gamma_K`` is Black-Scholes gamma, which is identical for a call and a put
at the same (K, T, vol, r).  The ORATS /hist/strikes response exposes one
``gamma`` field per row (shared across call/put for a given strike/expiry).
We use that single column for both legs.  If ORATS later exposes separate
``callGamma`` / ``putGamma`` columns they can be substituted here.

``stockPrice`` is the field name in the ORATS response.  The fallback is
``spotPrice`` if ``stockPrice`` is absent; both refer to the underlying price
used to convert per-share delta-gamma into dollar-gamma.  ORATS reports OI
in contracts (not shares); each equity option contract covers 100 shares,
so the dollar multiplier is 100.

--- Auth resolution ---

Mirrors ``orats_cores.py`` and ``_orats_base.py``:
  1. AWS Secrets Manager ``optionsr/prod/orats/token``
  2. ``ORATS_TOKEN`` environment variable
  3. ``~/.optionsrr/.env`` key ``ORATS_TOKEN``

--- Cache ---

    s3://optionsrr-703-research-569016464204/historical/{ticker}/
        orats_gex_real_{start}_{end}.parquet
    file://<path>/historical/{ticker}/
        orats_gex_real_{start}_{end}.parquet

--- Output schema ---

    trade_date        : date (stored as str YYYY-MM-DD)
    ticker            : str
    gex_total         : float64
    gex_call          : float64
    gex_put           : float64
    spot_gamma_strike : float64

LOCK references: LOCK-001, LOCK-006, LOCK-007.
"""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx
import pandas as pd

from optionsr.data.historical._orats_base import (
    ORATS_BASE_URL,
    OratsHistAuthError,
    OratsHistError,  # noqa: F401 — re-exported for callers
    OratsHistHTTPError,
    _get_with_retry,
    _read_parquet_local,
    _read_parquet_s3,
    _write_parquet_local,
    _write_parquet_s3,
    parse_out_uri,
    resolve_orats_token,
)
from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

HIST_STRIKES_ENDPOINT = "hist/strikes"

# Source-level garbage guard. A handful of ORATS /hist/strikes rows carry
# degenerate gamma or open-interest (e.g. a near-expiry deep-ITM strike) whose
# ``|gamma * OI|`` blows up to ~1e218, which then dominates the OI-weighted sum
# and produces a |gex_total| of ~1e222 — vs a sane per-day max of ~1e9 across
# the pilot universe. Any single strike whose ``|gamma * callOI|`` or
# ``|gamma * putOI|`` exceeds this bound is dropped (and logged) before the sum,
# so the garbage never reaches the parquet. Legit per-strike ``|gamma * OI|`` is
# O(1e3-1e6), so 1e12 leaves a vast margin. (The XGBoost meta-labeler also nulls
# float32-overflow magnitudes downstream; this fixes it at the source instead.)
GEX_STRIKE_ABS_BOUND: float = 1e12

OUTPUT_SCHEMA: dict[str, str] = {
    "trade_date": "object",
    "ticker": "object",
    "gex_total": "float64",
    "gex_call": "float64",
    "gex_put": "float64",
    "spot_gamma_strike": "float64",
}


# ---------------------------------------------------------------------------
# Cache key helpers
# ---------------------------------------------------------------------------


def _s3_key(ticker: str, start: date, end: date) -> str:
    return f"historical/{ticker}/orats_gex_real_{start.isoformat()}_{end.isoformat()}.parquet"


def _local_path(base_dir: Path, ticker: str, start: date, end: date) -> Path:
    return (
        base_dir
        / "historical"
        / ticker
        / f"orats_gex_real_{start.isoformat()}_{end.isoformat()}.parquet"
    )


# ---------------------------------------------------------------------------
# GEX computation from a single day's strike rows
# ---------------------------------------------------------------------------


def _compute_gex_for_day(
    rows: list[dict[str, Any]], ticker: str, trade_date: str
) -> dict[str, Any] | None:
    """Compute GEX metrics from one trade-date's strike rows.

    Args:
        rows: Raw strike rows from ORATS /hist/strikes for a single trade date.
        ticker: Ticker symbol (used if not present in row).
        trade_date: ISO date string for this day (YYYY-MM-DD).

    Returns:
        Dict with keys matching OUTPUT_SCHEMA, or None if rows is empty.
    """
    if not rows:
        return None

    df = pd.DataFrame(rows)

    # Resolve stock price field — ORATS uses 'stockPrice'; fall back to 'spotPrice'.
    if "stockPrice" in df.columns:
        df["_price"] = pd.to_numeric(df["stockPrice"], errors="coerce")
    elif "spotPrice" in df.columns:
        df["_price"] = pd.to_numeric(df["spotPrice"], errors="coerce")
    else:
        logger.warning(
            "ORATS /hist/strikes rows missing stockPrice and spotPrice for %s %s — skipping",
            ticker,
            trade_date,
        )
        return None

    # Resolve gamma — single shared gamma column (Black-Scholes gamma is
    # identical for call and put at the same K/T/vol/r).
    if "gamma" not in df.columns:
        logger.warning(
            "ORATS /hist/strikes rows missing gamma column for %s %s — skipping",
            ticker,
            trade_date,
        )
        return None

    df["_gamma"] = pd.to_numeric(df["gamma"], errors="coerce")

    # Resolve OI columns: prefer callOpenInterest / putOpenInterest.
    if "callOpenInterest" in df.columns and "putOpenInterest" in df.columns:
        df["_call_oi"] = pd.to_numeric(df["callOpenInterest"], errors="coerce")
        df["_put_oi"] = pd.to_numeric(df["putOpenInterest"], errors="coerce")
    else:
        # Legacy fallback — some responses may have combined oi + callPut flag.
        logger.debug(
            "callOpenInterest/putOpenInterest absent for %s %s; trying oi+callPut split",
            ticker,
            trade_date,
        )
        if "oi" not in df.columns:
            logger.warning(
                "ORATS /hist/strikes: no OI columns for %s %s — skipping",
                ticker,
                trade_date,
            )
            return None
        df["_oi"] = pd.to_numeric(df.get("oi", 0), errors="coerce")
        call_put = df.get("callPut", pd.Series([""] * len(df)))
        df["_call_oi"] = df["_oi"].where(call_put == "C", 0.0)
        df["_put_oi"] = df["_oi"].where(call_put == "P", 0.0)

    if "strike" not in df.columns:
        logger.warning(
            "ORATS /hist/strikes rows missing strike column for %s %s — skipping",
            ticker,
            trade_date,
        )
        return None

    df["_strike"] = pd.to_numeric(df["strike"], errors="coerce")

    # Drop rows where any required numeric is NaN
    df = df.dropna(subset=["_gamma", "_call_oi", "_put_oi", "_price", "_strike"])

    if df.empty:
        return None

    # Source-level garbage guard: drop degenerate strikes whose |gamma * OI|
    # exceeds the sane bound before they can dominate the OI-weighted sum.
    gamma_abs = df["_gamma"].abs()
    degenerate = ((gamma_abs * df["_call_oi"].abs()) > GEX_STRIKE_ABS_BOUND) | (
        (gamma_abs * df["_put_oi"].abs()) > GEX_STRIKE_ABS_BOUND
    )
    if bool(degenerate.any()):
        bad = df.loc[degenerate, ["_strike", "_gamma", "_call_oi", "_put_oi"]]
        logger.warning(
            "ORATS /hist/strikes %s %s: dropping %d degenerate strike(s) with "
            "|gamma*OI| > %.0e (garbage gamma/OI): %s",
            ticker,
            trade_date,
            int(degenerate.sum()),
            GEX_STRIKE_ABS_BOUND,
            bad.to_dict("records"),
        )
        df = df.loc[~degenerate]
        if df.empty:
            return None

    # GEX formula — OI-weighted, 100x contract multiplier
    # GEX_call = sum_K ( gamma_K * callOI_K * 100 * stockPrice )
    # GEX_put  = sum_K ( gamma_K * putOI_K  * 100 * stockPrice * -1 )
    df["_call_gex"] = df["_gamma"] * df["_call_oi"] * 100.0 * df["_price"]
    df["_put_gex"] = df["_gamma"] * df["_put_oi"] * 100.0 * df["_price"] * -1.0

    gex_call = float(df["_call_gex"].sum())
    gex_put = float(df["_put_gex"].sum())
    gex_total = gex_call + gex_put

    # spot_gamma_strike: strike with peak |gamma * (callOI + putOI)|
    df["_abs_weight"] = df["_gamma"].abs() * (df["_call_oi"] + df["_put_oi"])
    peak_idx = df["_abs_weight"].idxmax()
    spot_gamma_strike = float(df.loc[peak_idx, "_strike"])

    return {
        "trade_date": trade_date,
        "ticker": str(rows[0].get("ticker", ticker)),
        "gex_total": gex_total,
        "gex_call": gex_call,
        "gex_put": gex_put,
        "spot_gamma_strike": spot_gamma_strike,
    }


# ---------------------------------------------------------------------------
# Trading-day enumeration (mirrors orats_cores non-trading-day skip logic)
# ---------------------------------------------------------------------------


def _iter_days(start: date, end: date):
    """Yield each calendar date in [start, end] inclusive."""
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


# ---------------------------------------------------------------------------
# Main public function
# ---------------------------------------------------------------------------


def fetch_orats_gex_real(
    ticker: str,
    start: date,
    end: date,
    *,
    out_uri: str = f"s3://{OPTIONSRR_RESEARCH_BUCKET}/historical/",
    token: str | None = None,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Fetch real OI-weighted GEX from ORATS /hist/strikes for one ticker.

    Uses single-day ``tradeDate`` queries (the only form accepted by
    /hist/strikes).  Non-trading days return empty ``data``; those days are
    skipped.  Results are cached as parquet.

    URL pattern (curl-verified, token in query string):
        GET https://api.orats.io/datav2/hist/strikes
            ?token=<TOKEN>&ticker=<TICKER>&tradeDate=<YYYY-MM-DD>

    Args:
        ticker: Ticker symbol (e.g. "SPY", "VIX").
        start: First calendar date to attempt (inclusive).
        end: Last calendar date to attempt (inclusive).
        out_uri: Cache destination.  ``s3://`` or ``file://`` prefix.
        token: ORATS token override.  If None, resolved via hybrid order.
        force_refresh: Re-fetch from ORATS even if cached parquet exists.

    Returns:
        DataFrame with columns: trade_date, ticker, gex_total, gex_call,
        gex_put, spot_gamma_strike.  Sorted ascending by trade_date.
        Empty DataFrame if no trading days in range return data.
    """
    resolved_token = token if token is not None else resolve_orats_token()

    is_s3, cache_bucket, prefix_base, local_base = parse_out_uri(out_uri)

    # Check cache first
    if not force_refresh:
        if is_s3:
            key = f"{prefix_base}/{ticker}/orats_gex_real_{start.isoformat()}_{end.isoformat()}.parquet"
            cached = _read_parquet_s3(cache_bucket, key)
            if cached is not None:
                logger.info("Cache hit: s3://%s/%s", cache_bucket, key)
                return cached
        else:
            assert local_base is not None
            lp = _local_path(local_base, ticker, start, end)
            cached = _read_parquet_local(lp)
            if cached is not None:
                logger.info("Cache hit: %s", lp)
                return cached

    # Single-day loop — /hist/strikes only accepts tradeDate (no range form)
    records: list[dict[str, Any]] = []
    skip_empty_body = 0
    skip_missing_key = 0
    skip_empty_array = 0

    with httpx.Client(
        base_url=ORATS_BASE_URL,
        timeout=30.0,
        headers={"Accept": "application/json"},
    ) as http:
        for day in _iter_days(start, end):
            trade_date_str = day.isoformat()
            params: dict[str, str] = {
                "token": resolved_token,
                "ticker": ticker,
                "tradeDate": trade_date_str,
            }

            logger.debug(
                "Fetching ORATS /hist/strikes %s %s",
                ticker,
                trade_date_str,
            )

            try:
                payload = _get_with_retry(http, HIST_STRIKES_ENDPOINT, params)
            except OratsHistAuthError:
                raise
            except OratsHistHTTPError as exc:
                logger.warning(
                    "ORATS /hist/strikes HTTP error for %s %s: %s — skipping day",
                    ticker,
                    trade_date_str,
                    exc,
                )
                continue
            except (ValueError, json.JSONDecodeError) as exc:
                # Empty or malformed response body (e.g. ORATS returns "" on
                # transient gateway timeouts).  Log and skip — do not propagate.
                skip_empty_body += 1
                logger.warning(
                    "ORATS /hist/strikes empty body for %s %s: %s — skipping day",
                    ticker,
                    trade_date_str,
                    exc,
                )
                continue

            # --- data key checks ---
            if "data" not in payload:
                skip_missing_key += 1
                logger.warning(
                    "ORATS /hist/strikes missing data key for %s %s — skipping day",
                    ticker,
                    trade_date_str,
                )
                continue

            raw_data = payload["data"]

            # Distinguish None/null from empty list — both skip, different messages.
            if raw_data is None:
                skip_empty_array += 1
                logger.warning(
                    "ORATS /hist/strikes null data for %s %s — skipping day",
                    ticker,
                    trade_date_str,
                )
                continue

            if not raw_data:
                # Empty list — non-trading day or no data for this date (normal).
                logger.debug(
                    "ORATS /hist/strikes empty data array for %s %s (non-trading day or no data)",
                    ticker,
                    trade_date_str,
                )
                continue

            rows: list[dict[str, Any]] = raw_data
            record = _compute_gex_for_day(rows, ticker, trade_date_str)
            if record is not None:
                records.append(record)
                logger.info(
                    "ORATS /hist/strikes %s %s: gex_total=%.0f gex_call=%.0f gex_put=%.0f",
                    ticker,
                    trade_date_str,
                    record["gex_total"],
                    record["gex_call"],
                    record["gex_put"],
                )

    # Log skip summary so counts are visible in the run output.
    if skip_empty_body or skip_missing_key or skip_empty_array:
        logger.warning(
            "ORATS /hist/strikes %s skip summary: empty_body=%d missing_key=%d empty_array=%d",
            ticker,
            skip_empty_body,
            skip_missing_key,
            skip_empty_array,
        )

    if not records:
        logger.warning("ORATS GEX real: no data returned for %s %s..%s", ticker, start, end)
        result = pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))
    else:
        result = pd.DataFrame(records)
        for col, dtype in OUTPUT_SCHEMA.items():
            if col not in result.columns:
                result[col] = float("nan")
            if dtype == "float64":
                result[col] = pd.to_numeric(result[col], errors="coerce")
        result = result[list(OUTPUT_SCHEMA.keys())]
        result = result.drop_duplicates(subset=["trade_date", "ticker"])
        result = result.sort_values("trade_date").reset_index(drop=True)

    # Write cache
    if is_s3:
        key = f"{prefix_base}/{ticker}/orats_gex_real_{start.isoformat()}_{end.isoformat()}.parquet"
        _write_parquet_s3(result, cache_bucket, key)
    else:
        assert local_base is not None
        _write_parquet_local(result, _local_path(local_base, ticker, start, end))

    return result
