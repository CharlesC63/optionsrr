"""DEPRECATED 2026-05-19 — superseded by vix_slope.py in PR-P.0.7 (LOCK-006 5-vector). Kept for git history only; do not extend or import in new code.

ORATS-derived dark-pool block-flow proxy for Phase 8 backfill.

Computes a per-trade-date "block flow score" that captures regime-discriminating
signal similar to dark-pool prints, using unusual option volume from ORATS
strike-level data.  This replaces ``uw_darkpool.py`` for the LOCK-006 training
window (2010-01-01 to present), since the Unusual Whales historical Dark-Pool
endpoint returns 403 for pre-2022 dates.

Algorithm (per ticker, per trade date):
  1. Pull ORATS ``/hist/strikes`` for a window that includes 5 warm-up days
     before ``start`` to satisfy the rolling-average requirement.
  2. For each strike on each trade date, compute the 5-trading-day rolling
     average volume across the preceding 5 available dates.
  3. Mark a strike "unusual" if:
       volume_today > 5 x avg(volume_prev_5_trading_days)
       AND |open_interest_change| > OI_CHANGE_THRESHOLD  (default 100 contracts)
  4. ``volume_excess = max(0, volume_today - avg_prev_5)`` for each unusual strike.
  5. ``block_flow_score = sum(volume_excess across unusual strikes)``
  6. ``block_call_score`` and ``block_put_score`` split by callPut.
  7. ``n_unusual_strikes`` = count of unusual strikes.

Warm-up convention:
  The first 5 trade dates in the fetched window are warm-up bars.  Their output
  rows are present in the returned DataFrame but have all score columns set to
  NaN.  The consumer (Lead-C) trims these rows before model training.

OI-change threshold:
  Default is 100 contracts (absolute change in open interest between the
  previous trade date and today).  Configurable via the
  ``oi_change_threshold`` parameter.  A value of 0 disables the OI-change
  gate and relies solely on the 5x volume gate.

Output schema (one row per trade date per ticker):
  trade_date       : str    — calendar date (YYYY-MM-DD)
  ticker           : str
  block_flow_score : float  — total volume_excess across all unusual strikes
  block_call_score : float  — volume_excess for call unusual strikes only
  block_put_score  : float  — volume_excess for put unusual strikes only
  n_unusual_strikes: int    — count of unusual strikes

Cache key: ``orats_darkpool_proxy_{start}_{end}.parquet``
  - S3:    s3://optionsrr-703-research-569016464204/historical/{ticker}/
  - Local: file://<path>/historical/{ticker}/

Auth / retry / chunking mirror ``orats_cores.py`` (all helpers in ``_orats_base``).

LOCK references: LOCK-001, LOCK-006, LOCK-007.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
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

# Number of prior trade days required to compute the rolling average.
WARMUP_BARS = 5

# Default OI-change threshold (contracts).  Strikes with |OI change| below
# this are not marked unusual even if they pass the 5x volume gate.
OI_CHANGE_THRESHOLD_DEFAULT = 100

OUTPUT_SCHEMA: dict[str, str] = {
    "trade_date": "object",
    "ticker": "object",
    "block_flow_score": "float64",
    "block_call_score": "float64",
    "block_put_score": "float64",
    "n_unusual_strikes": "Int64",  # nullable integer — NaN during warm-up
}


# ---------------------------------------------------------------------------
# Cache key helpers
# ---------------------------------------------------------------------------


def _s3_key(ticker: str, start: date, end: date) -> str:
    return f"historical/{ticker}/orats_darkpool_proxy_{start.isoformat()}_{end.isoformat()}.parquet"


def _local_path(base_dir: Path, ticker: str, start: date, end: date) -> Path:
    return (
        base_dir
        / "historical"
        / ticker
        / f"orats_darkpool_proxy_{start.isoformat()}_{end.isoformat()}.parquet"
    )


# ---------------------------------------------------------------------------
# Block-flow computation
# ---------------------------------------------------------------------------


def _compute_block_flow(
    rows: list[dict[str, Any]],
    ticker: str,
    *,
    oi_change_threshold: int = OI_CHANGE_THRESHOLD_DEFAULT,
    requested_start: date,
) -> pd.DataFrame:
    """Compute per-trade-date block-flow scores from ORATS /hist/strikes rows.

    Args:
        rows: Raw rows from the ORATS API response ``data`` list.
        ticker: Ticker symbol (used if not present in row).
        oi_change_threshold: Minimum |OI change| (contracts) required to mark
            a strike as unusual alongside the 5x volume gate.
        requested_start: The first date the caller actually requested.  Trade
            dates before this are warm-up and will have NaN score columns.

    Returns:
        DataFrame with OUTPUT_SCHEMA columns, one row per trade date.
        Warm-up dates have NaN for all score columns and n_unusual_strikes.
    """
    if not rows:
        return pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))

    df = pd.DataFrame(rows)

    # Normalise column names
    col_aliases: dict[str, str] = {
        "tradeDate": "trade_date",
        "callPut": "call_put",
        "oi": "oi",
        "openInterest": "oi",
        "volume": "volume",
        "optVolume": "volume",
        "strike": "strike",
        "ticker": "ticker",
    }
    df = df.rename(columns={k: v for k, v in col_aliases.items() if k in df.columns})

    required = {"trade_date", "call_put", "oi", "volume", "strike"}
    missing = required - set(df.columns)
    if missing:
        logger.warning(
            "ORATS /hist/strikes response missing columns for darkpool proxy: %s — returning empty",
            missing,
        )
        return pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))

    if "ticker" not in df.columns:
        df["ticker"] = ticker

    for col in ("oi", "volume", "strike"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["oi", "volume", "strike"])
    df["trade_date"] = df["trade_date"].astype(str)

    # Sort chronologically so rolling averages work correctly
    df = df.sort_values(["trade_date", "strike", "call_put"]).reset_index(drop=True)

    # Get ordered list of unique trade dates
    all_dates = sorted(df["trade_date"].unique())

    # Per-strike rolling 5-day average volume and OI change.
    # We compute these across the entire fetched window (including warm-up dates).
    # We iterate date-by-date to handle sparse strikes cleanly.
    date_results: list[dict[str, Any]] = []

    for date_idx, td in enumerate(all_dates):
        is_warmup = td < requested_start.isoformat()
        day_df = df[df["trade_date"] == td].copy()

        if is_warmup or date_idx < WARMUP_BARS:
            # Warm-up bar — emit NaN scores
            date_results.append(
                {
                    "trade_date": td,
                    "ticker": ticker,
                    "block_flow_score": float("nan"),
                    "block_call_score": float("nan"),
                    "block_put_score": float("nan"),
                    "n_unusual_strikes": pd.NA,
                }
            )
            continue

        # For each strike in today's data, compute rolling avg from prior 5 dates
        prev_dates = all_dates[max(0, date_idx - WARMUP_BARS) : date_idx]
        prev_df = df[df["trade_date"].isin(prev_dates)]

        unusual_call_excess = 0.0
        unusual_put_excess = 0.0
        n_unusual = 0

        for _, strike_row in day_df.iterrows():
            s = strike_row["strike"]
            cp = strike_row["call_put"]
            vol_today = float(strike_row["volume"])
            oi_today = float(strike_row["oi"])

            # Prior volume for this strike/callPut across the previous 5 trade dates
            mask = (prev_df["strike"] == s) & (prev_df["call_put"] == cp)
            prior_vols = prev_df.loc[mask, "volume"].dropna()

            if len(prior_vols) == 0:
                # No prior data — cannot compute rolling avg; skip
                continue

            avg_vol = float(prior_vols.mean())
            if avg_vol <= 0:
                continue

            # 5x volume gate
            if vol_today <= 5.0 * avg_vol:
                continue

            # OI-change gate
            mask_prev = (
                (prev_df["strike"] == s)
                & (prev_df["call_put"] == cp)
                & (prev_df["trade_date"] == prev_dates[-1])
            )
            prev_oi_rows = prev_df.loc[mask_prev, "oi"]
            if len(prev_oi_rows) > 0:
                oi_prev = float(prev_oi_rows.iloc[0])
                oi_change = abs(oi_today - oi_prev)
            else:
                oi_change = 0.0

            if oi_change <= oi_change_threshold:
                continue

            # Both gates passed — this is an unusual strike
            vol_excess = max(0.0, vol_today - avg_vol)
            n_unusual += 1

            if cp == "C":
                unusual_call_excess += vol_excess
            else:
                unusual_put_excess += vol_excess

        date_results.append(
            {
                "trade_date": td,
                "ticker": ticker,
                "block_flow_score": unusual_call_excess + unusual_put_excess,
                "block_call_score": unusual_call_excess,
                "block_put_score": unusual_put_excess,
                "n_unusual_strikes": n_unusual,
            }
        )

    out = pd.DataFrame(date_results)
    for col, dtype in OUTPUT_SCHEMA.items():
        if col not in out.columns:
            if dtype == "Int64":
                out[col] = pd.array([pd.NA] * len(out), dtype="Int64")
            else:
                out[col] = float("nan")
        elif dtype == "float64":
            out[col] = pd.to_numeric(out[col], errors="coerce")
        elif dtype == "Int64":
            out[col] = pd.array(out[col].tolist(), dtype="Int64")

    return out[list(OUTPUT_SCHEMA.keys())]


# ---------------------------------------------------------------------------
# Main public function
# ---------------------------------------------------------------------------


def fetch_orats_darkpool_proxy(
    ticker: str,
    start: date,
    end: date,
    *,
    out_uri: str = f"s3://{OPTIONSRR_RESEARCH_BUCKET}/historical/",
    token: str | None = None,
    force_refresh: bool = False,
    chunk_days: int = CHUNK_DAYS,
    oi_change_threshold: int = OI_CHANGE_THRESHOLD_DEFAULT,
) -> pd.DataFrame:
    """Fetch ORATS-derived block-flow dark-pool proxy for one ticker over [start, end].

    Fetches ORATS ``/hist/strikes`` with a 5-bar warm-up window prepended,
    then applies the unusual-volume gate (5x rolling average AND OI-change >
    threshold) to compute per-date block-flow scores.

    Warm-up rows (dates before ``start``) are included in the output with NaN
    score columns — the consumer trims them.

    Args:
        ticker: Ticker symbol (e.g. "SPY", "VIX").
        start: First requested trade date (inclusive; warm-up dates precede it).
        end: Last trade date (inclusive).
        out_uri: Cache destination.  ``s3://`` or ``file://`` prefix.
        token: ORATS token override.  If None, resolved via hybrid order.
        force_refresh: Re-fetch even if cached parquet exists.
        chunk_days: Days per API request chunk (default 365).
        oi_change_threshold: Minimum absolute OI change (contracts) for the
            OI-change gate.  Default 100.  Set to 0 to disable.

    Returns:
        DataFrame with columns: trade_date, ticker, block_flow_score,
        block_call_score, block_put_score, n_unusual_strikes.
        Sorted ascending by trade_date.  Warm-up rows have NaN scores.
    """
    resolved_token = token if token is not None else resolve_orats_token()

    is_s3, cache_bucket, prefix_base, local_base = parse_out_uri(out_uri)

    # Check cache first
    if not force_refresh:
        if is_s3:
            key = (
                f"{prefix_base}/{ticker}/"
                f"orats_darkpool_proxy_{start.isoformat()}_{end.isoformat()}.parquet"
            )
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

    # Extend start backwards by ~WARMUP_BARS * 1.5 calendar days to ensure
    # we have at least 5 trade dates worth of history before the requested start.
    # We use 10 calendar days as a conservative buffer (accounts for weekends/holidays).
    warmup_start = start - timedelta(days=10)

    chunks = _date_chunks(warmup_start, end, chunk_days)
    all_rows: list[dict[str, Any]] = []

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
                "Fetching ORATS /hist/strikes (darkpool proxy) %s %s..%s",
                ticker,
                chunk_start,
                chunk_end,
            )

            try:
                payload = _get_with_retry(http, HIST_STRIKES_ENDPOINT, params)
            except Exception as exc:
                logger.warning(
                    "ORATS /hist/strikes failed for %s %s..%s (%s); skipping chunk",
                    ticker,
                    chunk_start,
                    chunk_end,
                    exc,
                )
                continue

            rows: list[dict[str, Any]] = payload.get("data", [])
            all_rows.extend(rows)

    if not all_rows:
        logger.warning("ORATS darkpool proxy: no data for %s %s..%s", ticker, start, end)
        result = pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))
    else:
        result = _compute_block_flow(
            all_rows,
            ticker,
            oi_change_threshold=oi_change_threshold,
            requested_start=start,
        )
        result = result.drop_duplicates(subset=["trade_date", "ticker"])
        result = result.sort_values("trade_date").reset_index(drop=True)

    # Write cache (only the requested start..end window)
    if is_s3:
        key = (
            f"{prefix_base}/{ticker}/"
            f"orats_darkpool_proxy_{start.isoformat()}_{end.isoformat()}.parquet"
        )
        _write_parquet_s3(result, cache_bucket, key)
    else:
        assert local_base is not None
        _write_parquet_local(result, _local_path(local_base, ticker, start, end))

    return result
