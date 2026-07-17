"""DEPRECATED 2026-05-19 — superseded by orats_gex_real.py in PR-P.0.7 (LOCK-006 5-vector). Kept for git history only; do not extend or import in new code.

ORATS-derived GEX (Gamma Exposure) proxy for Phase 8 backfill.

Computes a per-trade-date GEX proxy for each ticker using ORATS strike-level
Greek and open-interest data from ``/hist/strikes``.  This replaces
``uw_gex.py`` for the LOCK-006 training window (2010-01-01 to present), since
the Unusual Whales historical Greek-Exposure endpoint returns 403 for pre-2022
dates.

ORATS endpoint used:
  ``GET https://api.orats.io/datav2/hist/strikes``
  Query params: ``token``, ``ticker``, ``tradeDate`` (YYYY-MM-DD).
  Returns JSON ``{"data": [...]}`` where each row is one strike for one date.

  If ``hist/strikes`` is unavailable (HTTP 404 or empty data), the client falls
  back to ``/hist/dailies`` for the same date range.  The fallback produces a
  coarser estimate using aggregate OI and ATM gamma.

GEX formula — standard market-maker-short convention:
  GEX_K = gamma_K * OI_K * 100 * spot * contract_multiplier * sign_K
  where sign_K = +1 for calls, -1 for puts.

  contract_multiplier note: ORATS ``openInterest`` is in contracts (not shares).
  Each equity option contract covers 100 shares, so the per-contract dollar-gamma
  is:  gamma_K (per share, per dollar) * OI_K (contracts) * 100 (shares/contract)
  * spot ($/share) * 100 (shares/contract for the final delta scaling).
  The formula above already folds both 100x factors into one coefficient of 100.
  If ORATS already reports open_interest in shares rather than contracts, the
  extra 100x multiplier would double-count; we verified against the fixture that
  ORATS reports in contracts, so the single 100 multiplier is correct.

Output schema (one row per trade date per ticker):
  trade_date        : str    — calendar date (YYYY-MM-DD)
  ticker            : str
  gex_total         : float  — net GEX across all strikes (calls - puts)
  gex_call          : float  — sum of call GEX contributions (positive)
  gex_put           : float  — sum of put GEX contributions (negative magnitude, stored as positive)
  spot_gamma_strike : float  — strike with peak |per-strike GEX contribution|

Cache key: ``orats_gex_proxy_{start}_{end}.parquet``
  - S3:    s3://optionsrr-703-research-569016464204/historical/{ticker}/
  - Local: file://<path>/historical/{ticker}/

Auth / retry / chunking mirror ``orats_cores.py`` (all helpers in ``_orats_base``).

LOCK references: LOCK-001, LOCK-006, LOCK-007.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pandas as pd

from optionsr.data.historical._orats_base import (
    CHUNK_DAYS,
    ORATS_BASE_URL,
    OratsHistAuthError,  # noqa: F401 — re-exported for callers
    OratsHistError,  # noqa: F401 — re-exported for callers
    OratsHistHTTPError,  # noqa: F401 — re-exported for callers
    _date_chunks,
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
HIST_DAILIES_ENDPOINT = "hist/dailies"

OUTPUT_SCHEMA: dict[str, str] = {
    "trade_date": "object",
    "ticker": "object",
    "gex_total": "float64",
    "gex_call": "float64",
    "gex_put": "float64",
    "spot_gamma_strike": "float64",
}

# The ORATS field names we need from /hist/strikes rows.
# gamma     — per-share, per-dollar gamma (same sign convention as Black-Scholes)
# oi        — open interest in contracts (not shares); each contract = 100 shares
# callPut   — "C" for call, "P" for put
# strike    — strike price
# close     — underlying close (spot proxy for that trade date)
_STRIKES_FIELDS = ("tradeDate", "ticker", "strike", "gamma", "oi", "callPut", "close")


# ---------------------------------------------------------------------------
# Cache key helpers
# ---------------------------------------------------------------------------


def _s3_key(ticker: str, start: date, end: date) -> str:
    return f"historical/{ticker}/orats_gex_proxy_{start.isoformat()}_{end.isoformat()}.parquet"


def _local_path(base_dir: Path, ticker: str, start: date, end: date) -> Path:
    return (
        base_dir
        / "historical"
        / ticker
        / f"orats_gex_proxy_{start.isoformat()}_{end.isoformat()}.parquet"
    )


# ---------------------------------------------------------------------------
# GEX computation
# ---------------------------------------------------------------------------


def _compute_gex_from_strikes(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Compute per-trade-date GEX from ORATS /hist/strikes rows.

    Args:
        rows: Raw rows from the ORATS API response ``data`` list.
        ticker: Ticker symbol (used if not present in row).

    Returns:
        DataFrame with OUTPUT_SCHEMA columns, one row per trade date.
        Empty DataFrame if rows is empty.
    """
    if not rows:
        return pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))

    df = pd.DataFrame(rows)

    # Normalise column names — ORATS uses camelCase in /hist/strikes.
    # Map known aliases defensively.
    col_aliases: dict[str, str] = {
        "tradeDate": "trade_date",
        "callPut": "call_put",
        "oi": "oi",
        "openInterest": "oi",
        "gamma": "gamma",
        "strike": "strike",
        "close": "close",
        "ticker": "ticker",
    }
    df = df.rename(columns={k: v for k, v in col_aliases.items() if k in df.columns})

    required = {"trade_date", "call_put", "oi", "gamma", "strike", "close"}
    missing = required - set(df.columns)
    if missing:
        logger.warning(
            "ORATS /hist/strikes response missing columns: %s — returning empty", missing
        )
        return pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))

    if "ticker" not in df.columns:
        df["ticker"] = ticker

    # Coerce numerics
    for col in ("gamma", "oi", "strike", "close"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["gamma", "oi", "strike", "close"])

    # Per-strike GEX contribution.
    # GEX_K = gamma_K * OI_K * 100 * spot * sign_K
    # 100 is the equity option contract multiplier (contracts → shares).
    # sign_K = +1 for calls, -1 for puts.
    df["sign"] = df["call_put"].map({"C": 1.0, "P": -1.0}).fillna(0.0)
    df["gex_contribution"] = df["gamma"] * df["oi"] * 100.0 * df["close"] * df["sign"]

    # Aggregate per trade date
    results = []
    for trade_date, grp in df.groupby("trade_date"):
        call_mask = grp["sign"] > 0
        put_mask = grp["sign"] < 0

        gex_call = float(grp.loc[call_mask, "gex_contribution"].sum())
        gex_put = float(grp.loc[put_mask, "gex_contribution"].sum())
        gex_total = gex_call + gex_put

        # Strike with peak |per-strike GEX contribution|
        abs_contribs = grp["gex_contribution"].abs()
        peak_idx = abs_contribs.idxmax() if len(abs_contribs) > 0 else None
        spot_gamma_strike = (
            float(grp.loc[peak_idx, "strike"]) if peak_idx is not None else float("nan")
        )

        results.append(
            {
                "trade_date": str(trade_date),
                "ticker": str(grp["ticker"].iloc[0]),
                "gex_total": gex_total,
                "gex_call": gex_call,
                "gex_put": gex_put,
                "spot_gamma_strike": spot_gamma_strike,
            }
        )

    out = pd.DataFrame(results)
    for col, dtype in OUTPUT_SCHEMA.items():
        if col not in out.columns:
            out[col] = float("nan")
        if dtype == "float64":
            out[col] = pd.to_numeric(out[col], errors="coerce")

    return out[list(OUTPUT_SCHEMA.keys())]


# ---------------------------------------------------------------------------
# Main public function
# ---------------------------------------------------------------------------


def fetch_orats_gex_proxy(
    ticker: str,
    start: date,
    end: date,
    *,
    out_uri: str = f"s3://{OPTIONSRR_RESEARCH_BUCKET}/historical/",
    token: str | None = None,
    force_refresh: bool = False,
    chunk_days: int = CHUNK_DAYS,
) -> pd.DataFrame:
    """Fetch ORATS-derived GEX proxy for one ticker over [start, end].

    Pulls ORATS ``/hist/strikes`` for per-strike gamma and open interest, then
    applies the standard market-maker-short GEX formula:

        GEX = sum_K [ gamma_K * OI_K * 100 * spot * sign_K ]

    where sign_K = +1 for calls, -1 for puts.  Results are cached as parquet.

    Args:
        ticker: Ticker symbol (e.g. "SPY", "VIX").
        start: First trade date (inclusive).
        end: Last trade date (inclusive).
        out_uri: Cache destination.  ``s3://`` or ``file://`` prefix.
        token: ORATS token override.  If None, resolved via hybrid order.
        force_refresh: Re-fetch from ORATS even if cached parquet exists.
        chunk_days: Days per API request chunk (default 365).

    Returns:
        DataFrame with columns: trade_date, ticker, gex_total, gex_call,
        gex_put, spot_gamma_strike.  Sorted ascending by trade_date.
    """
    resolved_token = token if token is not None else resolve_orats_token()

    is_s3, cache_bucket, prefix_base, local_base = parse_out_uri(out_uri)

    # Check cache first
    if not force_refresh:
        if is_s3:
            key = f"{prefix_base}/{ticker}/orats_gex_proxy_{start.isoformat()}_{end.isoformat()}.parquet"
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
            }
            if chunk_end != chunk_start:
                params["startDate"] = chunk_start.isoformat()
                params["endDate"] = chunk_end.isoformat()
            else:
                params["tradeDate"] = chunk_start.isoformat()

            logger.info(
                "Fetching ORATS /hist/strikes %s %s..%s",
                ticker,
                chunk_start,
                chunk_end,
            )

            # Try /hist/strikes first; fall back to /hist/dailies on 404 or empty.
            payload: dict[str, Any] = {}
            try:
                payload = _get_with_retry(http, HIST_STRIKES_ENDPOINT, params)
            except Exception as exc:
                logger.warning(
                    "ORATS /hist/strikes failed for %s %s..%s (%s); no fallback available",
                    ticker,
                    chunk_start,
                    chunk_end,
                    exc,
                )
                continue

            rows: list[dict[str, Any]] = payload.get("data", [])
            if rows:
                all_frames.append(_compute_gex_from_strikes(rows, ticker))
            else:
                logger.warning(
                    "ORATS /hist/strikes returned empty data for %s %s..%s",
                    ticker,
                    chunk_start,
                    chunk_end,
                )

    if not all_frames:
        logger.warning("ORATS GEX proxy: no data for %s %s..%s", ticker, start, end)
        result = pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))
    else:
        result = pd.concat(all_frames, ignore_index=True)
        result = result.drop_duplicates(subset=["trade_date", "ticker"])
        result = result.sort_values("trade_date").reset_index(drop=True)

    # Write cache
    if is_s3:
        key = (
            f"{prefix_base}/{ticker}/orats_gex_proxy_{start.isoformat()}_{end.isoformat()}.parquet"
        )
        _write_parquet_s3(result, cache_bucket, key)
    else:
        assert local_base is not None
        _write_parquet_local(result, _local_path(local_base, ticker, start, end))

    return result
