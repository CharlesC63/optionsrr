"""VIX term-structure slope compute module (PR-P.0.7, LOCK-006 5-vector).

Pure local compute — no API calls.  Reads the already-backfilled VIX cores
parquet and derives the IV term-structure slope per trade date.

--- VIX parquet columns (discovered 2026-05-19) ---

The existing parquet at:
    s3://optionsrr-703-research-569016464204/historical/VIX/
        orats_cores_summaries_2010-01-01_2026-05-01.parquet

has columns: trade_date, ticker, iv_pctile1y, iv90d, iv30d

These are the three fields written by ``orats_cores.py``:
  - ``iv_pctile1y`` — 1-year IV percentile (Cores field ivPctile1y)
  - ``iv90d``       — 90-day ATM IV (Summaries field iv90d)
  - ``iv30d``       — 30-day ATM IV (Summaries field iv30d)

There are no M1/M2 (front-month / second-month) columns.  The fallback
path is used.

--- Slope formula (fallback path, chosen columns: iv90d and iv30d) ---

The parquet does not have M1/M2 VIX futures columns.  We use the two
available DTE-bucketed ATM IV columns:

    VX1 = iv30d   (30-day ATM IV — nearest to front-month)
    VX2 = iv90d   (90-day ATM IV — nearest to second-month)

    slope = (VX2 - VX1) / VX1

A positive slope (VX2 > VX1) signals contango — the VIX term structure is
upward-sloping, typically associated with low-fear regimes.  A negative
slope (backwardation) signals elevated near-term fear, typically associated
with high-volatility regimes.  This is a well-known textbook regime
indicator.

Division-by-zero: if VX1 == 0 or NaN, slope is set to NaN.

--- Output schema ---

    trade_date : str    (YYYY-MM-DD)
    ticker     : str
    vix_slope  : float64 — (VX2 - VX1) / VX1
    vx1        : float64 — iv30d (30-day ATM IV)
    vx2        : float64 — iv90d (90-day ATM IV)

--- Parquet cache key ---

    orats_gex_real_{start}_{end}.parquet   (input, read-only)
    vix_slope_{start}_{end}.parquet        (output)

Layout mirrors the other historical modules:
    s3://optionsrr-703-research-569016464204/historical/{ticker}/vix_slope_{start}_{end}.parquet
    file://<path>/historical/{ticker}/vix_slope_{start}_{end}.parquet

--- Performance ---

Reading 5,133 rows of parquet takes well under 2s (in-memory pandas
computation; no network I/O except the initial S3 read of the input).

LOCK references: LOCK-001, LOCK-006.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import pandas as pd

from optionsr.data.historical._orats_base import (
    _read_parquet_local,
    _read_parquet_s3,
    _write_parquet_local,
    _write_parquet_s3,
    parse_out_uri,
)
from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Output schema
# ---------------------------------------------------------------------------

OUTPUT_SCHEMA: dict[str, str] = {
    "trade_date": "object",
    "ticker": "object",
    "vix_slope": "float64",
    "vx1": "float64",
    "vx2": "float64",
}

# Column pair used for the slope formula (fallback path — M1/M2 absent).
# VX1 = iv30d (30-day ATM IV, nearest to front-month VIX futures)
# VX2 = iv90d (90-day ATM IV, nearest to second-month VIX futures)
_VX1_COL = "iv30d"
_VX2_COL = "iv90d"

# Preferred M1/M2 column names — checked first; if present the preferred path
# is taken instead of the fallback.
_M1_CANDIDATES = ("atmIvM1", "iv_m1", "ivM1", "m1_iv")
_M2_CANDIDATES = ("atmIvM2", "iv_m2", "ivM2", "m2_iv")


# ---------------------------------------------------------------------------
# Cache key helpers
# ---------------------------------------------------------------------------


def _s3_key_input(ticker: str, start: date, end: date) -> str:
    """S3 key for the input VIX cores parquet (written by orats_cores.py)."""
    return (
        f"historical/{ticker}/orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
    )


def _s3_key_output(ticker: str, start: date, end: date) -> str:
    return f"historical/{ticker}/vix_slope_{start.isoformat()}_{end.isoformat()}.parquet"


def _local_path_input(base_dir: Path, ticker: str, start: date, end: date) -> Path:
    return (
        base_dir
        / "historical"
        / ticker
        / f"orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
    )


def _local_path_output(base_dir: Path, ticker: str, start: date, end: date) -> Path:
    return (
        base_dir
        / "historical"
        / ticker
        / f"vix_slope_{start.isoformat()}_{end.isoformat()}.parquet"
    )


# ---------------------------------------------------------------------------
# Slope computation
# ---------------------------------------------------------------------------


def compute_vix_slope(df_cores: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Compute VIX term-structure slope from a cores-summaries DataFrame.

    Preferred path: if M1/M2 columns (e.g. atmIvM1, atmIvM2) are present,
    use slope = (VX2 - VX1) / VX1 with VX1=M1, VX2=M2.

    Fallback path (used when M1/M2 absent — the current schema):
    slope = (iv90d - iv30d) / iv30d

    Args:
        df_cores: DataFrame with at least ``trade_date`` and the IV columns.
        ticker: Ticker symbol for the output column.

    Returns:
        DataFrame with OUTPUT_SCHEMA columns.
    """
    if df_cores.empty:
        return pd.DataFrame(columns=list(OUTPUT_SCHEMA.keys()))

    cols = set(df_cores.columns)

    # Check preferred path first
    m1_col = next((c for c in _M1_CANDIDATES if c in cols), None)
    m2_col = next((c for c in _M2_CANDIDATES if c in cols), None)

    if m1_col is not None and m2_col is not None:
        logger.info("vix_slope: preferred path — using M1=%s, M2=%s columns", m1_col, m2_col)
        vx1 = pd.to_numeric(df_cores[m1_col], errors="coerce")
        vx2 = pd.to_numeric(df_cores[m2_col], errors="coerce")
    else:
        logger.info(
            "vix_slope: fallback path — M1/M2 columns absent; using %s (VX1) and %s (VX2)",
            _VX1_COL,
            _VX2_COL,
        )
        if _VX1_COL not in cols or _VX2_COL not in cols:
            missing = [c for c in (_VX1_COL, _VX2_COL) if c not in cols]
            raise ValueError(
                f"vix_slope: required columns {missing} not found in input DataFrame. "
                f"Available: {sorted(cols)}"
            )
        vx1 = pd.to_numeric(df_cores[_VX1_COL], errors="coerce")
        vx2 = pd.to_numeric(df_cores[_VX2_COL], errors="coerce")

    # slope = (VX2 - VX1) / VX1; NaN where VX1 is zero or NaN
    slope = (vx2 - vx1) / vx1.replace(0.0, float("nan"))

    out = pd.DataFrame(
        {
            "trade_date": df_cores["trade_date"].astype(str),
            "ticker": ticker,
            "vix_slope": slope.values,
            "vx1": vx1.values,
            "vx2": vx2.values,
        }
    )

    for col, dtype in OUTPUT_SCHEMA.items():
        if dtype == "float64":
            out[col] = pd.to_numeric(out[col], errors="coerce")

    out = out.drop_duplicates(subset=["trade_date", "ticker"])
    out = out.sort_values("trade_date").reset_index(drop=True)
    return out[list(OUTPUT_SCHEMA.keys())]


# ---------------------------------------------------------------------------
# Main public function
# ---------------------------------------------------------------------------


def fetch_vix_slope(
    ticker: str,
    start: date,
    end: date,
    *,
    out_uri: str = f"s3://{OPTIONSRR_RESEARCH_BUCKET}/historical/",
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Compute and cache VIX term-structure slope for one ticker.

    Reads the already-backfilled VIX cores parquet (written by
    ``orats_cores.py``) and computes the term-structure slope per trade date.
    No API calls are made.

    Args:
        ticker: Ticker symbol (default "VIX" for VIX term structure; the
            signature accepts any ticker so SPY can be added if needed later).
        start: First trade date (inclusive) — used to locate the input
            parquet and to name the output cache file.
        end: Last trade date (inclusive).
        out_uri: Cache destination.  ``s3://`` or ``file://`` prefix.
            Input is read from the same URI root.
        force_refresh: Recompute and overwrite the output cache.

    Returns:
        DataFrame with columns: trade_date, ticker, vix_slope, vx1, vx2.
        Sorted ascending by trade_date.  Rows with missing input IV data
        will have NaN slopes.
    """
    is_s3, cache_bucket, prefix_base, local_base = parse_out_uri(out_uri)

    # Check output cache first
    if not force_refresh:
        if is_s3:
            out_key = (
                f"{prefix_base}/{ticker}/vix_slope_{start.isoformat()}_{end.isoformat()}.parquet"
            )
            cached = _read_parquet_s3(cache_bucket, out_key)
            if cached is not None:
                logger.info("Cache hit: s3://%s/%s", cache_bucket, out_key)
                return cached
        else:
            assert local_base is not None
            lp_out = _local_path_output(local_base, ticker, start, end)
            cached = _read_parquet_local(lp_out)
            if cached is not None:
                logger.info("Cache hit: %s", lp_out)
                return cached

    # Read input cores parquet
    df_cores: pd.DataFrame | None = None
    if is_s3:
        in_key = f"{prefix_base}/{ticker}/orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
        df_cores = _read_parquet_s3(cache_bucket, in_key)
        if df_cores is None:
            raise FileNotFoundError(
                f"Input VIX cores parquet not found: s3://{cache_bucket}/{in_key}. "
                f"Run `backfill --source orats` for ticker={ticker} first."
            )
    else:
        assert local_base is not None
        lp_in = _local_path_input(local_base, ticker, start, end)
        df_cores = _read_parquet_local(lp_in)
        if df_cores is None:
            raise FileNotFoundError(
                f"Input VIX cores parquet not found: {lp_in}. "
                f"Run `backfill --source orats` for ticker={ticker} first."
            )

    # Filter to requested date range
    df_cores = df_cores[
        (df_cores["trade_date"] >= start.isoformat()) & (df_cores["trade_date"] <= end.isoformat())
    ].copy()

    result = compute_vix_slope(df_cores, ticker)

    # Write output cache
    if is_s3:
        out_key = f"{prefix_base}/{ticker}/vix_slope_{start.isoformat()}_{end.isoformat()}.parquet"
        _write_parquet_s3(result, cache_bucket, out_key)
    else:
        assert local_base is not None
        _write_parquet_local(result, _local_path_output(local_base, ticker, start, end))

    return result
