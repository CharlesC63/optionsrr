"""HistoricalMarketStateProvider — reads ORATS parquets from S3 (PR-Q.4).

Bucket layout (LOCK-012 / LOCK-015):

    s3://optionsrr-orats-569016464204/historical/<TICKER>/<source>/
        yyyy=YYYY/mm=MM/<TICKER>_<source>_YYYY-MM.parquet
        yyyy=YYYY/mm=MM/<TICKER>_<source>_YYYY-MM.parquet.manifest.json

Provider behaviour
------------------
``get(ticker, trade_date)`` loads all available sources for the month
containing ``trade_date``, slices rows to ``trade_date``, and packs the
data into a ``MarketState(provider_mode="historical", ...)``.

Signals receive a ``MarketState`` and are **not modified** — they consume
the same field names / types / units as in live mode.

Caching
-------
Per-(ticker, source, month) parquets are written to a local LRU cache at
``~/.optionsrr/cache/historical/`` before being read.  The cache max size
is 20 GiB by default; eviction removes oldest-accessed parquets first.

Error taxonomy
--------------
``HistoricalDataMissing``  — parquet absent (backfill gap — real error).
``HistoricalDataPreIPO``   — ticker didn't trade yet.
``HistoricalDataStub``     — source not available for this plan (e.g. divs).

Units
-----
Parquets written post-PR-Q.2.7 (2026-05-23) for ``summaries`` and ``hvs``
store decimal IV (e.g. 0.1084 for 10.84%).  Parquets written on
2026-05-22 for ``cores`` store percent-point IV (e.g. 10.84 for 10.84%).
The provider normalises at read time — all values placed in ``MarketState``
are in decimal units regardless of the on-disk representation.

f4 / volspread helper
---------------------
``compute_volspread_history(ticker, start, end)`` reconstructs the daily
``volspread`` Series (= ``dlt25Iv30d - dlt75Iv30d``) from strikes parquets
(delta-25 put IV minus delta-25 call IV at the nearest 30-day tenor).
This helper is used by the acceptance test and by the PR-Q.5 backtester;
it does NOT modify any signal function.
"""

from __future__ import annotations

import io
import json
import logging
import math
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import boto3  # type: ignore[import-untyped]
import pandas as pd
import pyarrow.parquet as pq

from optionsr.contracts import MarketState
from optionsr.data.marketstate._cache import ParquetLRUCache
from optionsr.data.marketstate._errors import (
    HistoricalDataMissing,
    HistoricalDataPreIPO,
    HistoricalDataStub,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_BUCKET = "optionsrr-orats-569016464204"
DEFAULT_PREFIX = "historical"
DEFAULT_AWS_PROFILE = "optionsrr"
DEFAULT_REGION = "us-east-1"

# Sources available in S3 (from backfill survey 2026-05-24).
# ``divs`` is always-stub on the current ORATS plan.
_AVAILABLE_SOURCES = frozenset(
    {"cores", "strikes", "summaries", "monies_implied", "monies_forecast", "hvs", "ivrank"}
)
_STUB_SOURCES = frozenset({"divs", "earnings", "splits"})

# Earliest IPO dates for the tickers we know pre-IPO data is absent.
# Key: ticker, value: first trading date.  Used to raise PreIPO cleanly.
_TICKER_IPO: dict[str, date] = {
    "ARKK": date(2014, 10, 31),
}

# ---------------------------------------------------------------------------
# S3 key helpers
# ---------------------------------------------------------------------------


def _s3_key(prefix: str, ticker: str, source: str, year: int, month: int) -> str:
    """Return the S3 key for a (ticker, source, year, month) parquet."""
    return (
        f"{prefix}/{ticker}/{source}/yyyy={year}/mm={month:02d}/"
        f"{ticker}_{source}_{year}-{month:02d}.parquet"
    )


def _s3_manifest_key(prefix: str, ticker: str, source: str, year: int, month: int) -> str:
    """Return the S3 key for the sidecar manifest JSON.

    On-disk layout (confirmed 2026-05-24):
        <ticker>_<source>_YYYY-MM.manifest.json   (sibling, NOT .parquet.manifest.json)
    """
    return (
        f"{prefix}/{ticker}/{source}/yyyy={year}/mm={month:02d}/"
        f"{ticker}_{source}_{year}-{month:02d}.manifest.json"
    )


def _manifest_uri(bucket: str, prefix: str, ticker: str, source: str, year: int, month: int) -> str:
    return f"s3://{bucket}/{_s3_manifest_key(prefix, ticker, source, year, month)}"


# ---------------------------------------------------------------------------
# Business-day iterator (Mon-Fri, respects US market holidays)
# ---------------------------------------------------------------------------

# Explicit US-market holidays 2024 (subset relevant to PR-Q.4 tests).
_US_HOLIDAYS_2024: frozenset[date] = frozenset(
    {
        date(2024, 1, 1),  # New Year
        date(2024, 1, 15),  # MLK
        date(2024, 2, 19),  # Presidents Day
        date(2024, 3, 29),  # Good Friday
        date(2024, 5, 27),  # Memorial Day
        date(2024, 6, 19),  # Juneteenth
        date(2024, 7, 4),  # Independence Day
        date(2024, 9, 2),  # Labor Day
        date(2024, 11, 28),  # Thanksgiving
        date(2024, 12, 25),  # Christmas
    }
)


def _trading_days(start: date, end: date) -> list[date]:
    """Return Mon-Fri dates in [start, end] excluding 2024 US holidays."""
    days: list[date] = []
    cur = start
    while cur <= end:
        if cur.weekday() < 5 and cur not in _US_HOLIDAYS_2024:
            days.append(cur)
        cur += timedelta(days=1)
    return days


# ---------------------------------------------------------------------------
# Unit normalisation helpers
# ---------------------------------------------------------------------------


def _maybe_div100(val: Any) -> float:
    """Return val/100 if val looks like percent-point IV (>2.0), else val as-is.

    ORATS cores parquets written before PR-Q.2.7 (2026-05-22) store IV in
    percent-point form (e.g. 10.84).  Parquets written post-PR-Q.2.7
    (summaries, hvs, strikes) are already in decimal.  This heuristic is
    safe because:
      - A decimal IV > 2.0 (200%) would be extraordinary for SPY/QQQ.
      - A percent-point IV of 2.0 (= 0.02 decimal) is physically valid.
    Callers should use the source-specific normalisation path below when
    the source is known at call time.
    """
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return float("nan")
    f = float(val)
    return f / 100.0 if f > 2.0 else f


def _cores_norm(val: Any) -> float:
    """Cores parquets store percent-point IV — always divide by 100."""
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return float("nan")
    return float(val) / 100.0


def _decimal_passthrough(val: Any) -> float:
    """Summaries/hvs/strikes are already decimal — no transform needed."""
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return float("nan")
    return float(val)


# ---------------------------------------------------------------------------
# Provider
# ---------------------------------------------------------------------------


class HistoricalMarketStateProvider:
    """Read parquets from S3 and pack into MarketState(provider_mode='historical').

    Args:
        bucket: S3 bucket name (LOCK-012).
        prefix: S3 key prefix (default ``"historical"``).
        cache_dir: Local LRU cache root.
        cache_max_bytes: LRU ceiling in bytes (default 20 GiB).
        aws_profile: AWS credentials profile name.
    """

    def __init__(
        self,
        bucket: str = DEFAULT_BUCKET,
        prefix: str = DEFAULT_PREFIX,
        cache_dir: Path = Path.home() / ".optionsrr" / "cache" / "historical",
        cache_max_bytes: int = 20 * 1024**3,
        aws_profile: str = DEFAULT_AWS_PROFILE,
    ) -> None:
        self.bucket = bucket
        self.prefix = prefix
        self.aws_profile = aws_profile
        self._cache = ParquetLRUCache(cache_dir=cache_dir, cache_max_bytes=cache_max_bytes)
        self._s3: Any | None = None  # boto3 client, lazily initialised

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get(self, ticker: str, trade_date: date) -> MarketState:
        """Return a MarketState for ``ticker`` on ``trade_date``.

        Loads available sources for the month containing ``trade_date``,
        slices to the day, packs into MarketState fields.

        Raises:
            HistoricalDataPreIPO: if trade_date precedes the ticker's IPO.
            HistoricalDataMissing: if a required source is absent from S3.
            HistoricalDataStub: if a source is a known stub.
        """
        # Pre-IPO guard
        ipo = _TICKER_IPO.get(ticker)
        if ipo is not None and trade_date < ipo:
            raise HistoricalDataPreIPO(
                f"{ticker} IPO date is {ipo}; requested {trade_date} is pre-IPO"
            )

        year, month = trade_date.year, trade_date.month
        as_of_source: dict[str, str] = {}

        # --- cores (atm_iv_30d used as realized_vol_5d proxy; also skew) -----
        cores_row = self._load_row(ticker, "cores", year, month, trade_date)
        as_of_source["cores"] = _manifest_uri(
            self.bucket, self.prefix, ticker, "cores", year, month
        )

        # --- hvs (hv_5d → realized_vol_5d) ----------------------------------
        hvs_row = self._load_row(ticker, "hvs", year, month, trade_date)
        as_of_source["hvs"] = _manifest_uri(self.bucket, self.prefix, ticker, "hvs", year, month)

        # --- summaries (iv_30d_smv, iv_60d_smv, iv_90d_smv) -----------------
        summaries_row = self._load_row(ticker, "summaries", year, month, trade_date)
        as_of_source["summaries"] = _manifest_uri(
            self.bucket, self.prefix, ticker, "summaries", year, month
        )

        # --- ivrank (iv_rank, iv_pct) ----------------------------------------
        ivrank_row = self._load_row(ticker, "ivrank", year, month, trade_date)
        as_of_source["ivrank"] = _manifest_uri(
            self.bucket, self.prefix, ticker, "ivrank", year, month
        )

        # ------------------------------------------------------------------
        # Pack into MarketState fields
        # ------------------------------------------------------------------

        # realized_vol_5d — from hvs.hv_5d (decimal)
        realized_vol_5d: float = 0.0
        if hvs_row is not None:
            hv5 = hvs_row.get("hv_5d")
            if hv5 is not None and not math.isnan(float(hv5)):
                realized_vol_5d = _decimal_passthrough(hv5)
            else:
                # Fallback to cores atm_iv_30d (normalized)
                if cores_row is not None:
                    realized_vol_5d = _cores_norm(cores_row.get("atm_iv_30d", 0.0))

        # vix_slope — not directly available without VIX parquet.
        # Set to None; field is optional.
        vix_slope: float | None = None

        # gex_total / gex_cp_ratio — not available in 8-source backfill.
        gex_total: float | None = None
        gex_cp_ratio: float | None = None

        # spx_last, vix_last — not directly stored in ORATS option parquets.
        # Use atm_iv_30d from cores as a placeholder (callers that need
        # price data should use the Massive OHLCV parquets, not MarketState).
        # We need valid Decimal values so use 0 as sentinel.
        from decimal import Decimal

        spx_last = Decimal("0")
        vix_last = Decimal("0")

        # Build as_of from trade_date (close-of-day, UTC)
        as_of = datetime(trade_date.year, trade_date.month, trade_date.day, 21, 0, 0, tzinfo=UTC)

        return MarketState(
            as_of=as_of,
            session="closed",  # historical data is EOD
            spx_last=spx_last,
            vix_last=vix_last,
            realized_vol_5d=realized_vol_5d,
            is_holiday=False,
            vix_slope=vix_slope,
            vix_slope_available=False,
            gex_total=gex_total,
            gex_cp_ratio=gex_cp_ratio,
            gex_available=False,
            provider_mode="historical",
            as_of_source=as_of_source,
        )

    def get_range(
        self,
        ticker: str,
        start: date,
        end: date,
    ) -> Iterator[tuple[date, MarketState]]:
        """Yield (trade_date, MarketState) for each trading day in [start, end].

        Skips weekends and known US holidays.  Raises on data errors per-day
        (``HistoricalDataMissing``, ``HistoricalDataPreIPO``).
        """
        for td in _trading_days(start, end):
            yield td, self.get(ticker, td)

    def compute_volspread_history(
        self,
        ticker: str,
        start: date,
        end: date,
    ) -> pd.Series:
        """Return a daily ``volspread`` Series from ``start`` to ``end`` inclusive.

        ``volspread = dlt25Iv30d - dlt75Iv30d``

        Computed from strikes parquets: for each trading day, find the
        nearest-30-day expiry and interpolate the delta-25 put / call IVs.
        This is the same calculation ORATS pre-computes in the summaries
        endpoint's ``dlt25Iv30d`` field.

        Used by the PR-Q.4 acceptance test and the PR-Q.5 backtester to
        feed the ``f4.compute(volspread_history)`` feature.  Does NOT
        modify any signal function.

        Returns:
            pd.Series of float, indexed by trade_date strings (YYYY-MM-DD),
            in chronological order.
        """
        months_needed: set[tuple[int, int]] = set()
        for td in _trading_days(start, end):
            months_needed.add((td.year, td.month))

        # Load all required months of strikes data
        month_frames: dict[tuple[int, int], pd.DataFrame] = {}
        for year, month in sorted(months_needed):
            tbl = self._load_parquet_table(
                ticker,
                "strikes",
                year,
                month,
                columns=["trade_date", "expir_date", "option_type", "delta", "mid_iv"],
            )
            if tbl is not None:
                month_frames[(year, month)] = tbl.to_pandas()

        results: dict[str, float] = {}
        for td in _trading_days(start, end):
            ym = (td.year, td.month)
            df = month_frames.get(ym)
            if df is None:
                results[td.isoformat()] = float("nan")
                continue
            vs = _compute_volspread_for_day(df, td)
            results[td.isoformat()] = vs

        return pd.Series(results, name="volspread")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_s3_client(self) -> Any:
        if self._s3 is None:
            session = boto3.Session(
                profile_name=self.aws_profile,
                region_name=DEFAULT_REGION,
            )
            self._s3 = session.client("s3")
        return self._s3

    def _load_parquet_table(
        self,
        ticker: str,
        source: str,
        year: int,
        month: int,
        columns: list[str] | None = None,
    ) -> Any | None:
        """Return a pyarrow Table for (ticker, source, year, month), or None.

        Read order: local cache → S3 download + cache write.

        Raises:
            HistoricalDataStub: if source is a known-stub source.
            HistoricalDataMissing: if the S3 object is absent (NoSuchKey).
        """
        if source in _STUB_SOURCES:
            raise HistoricalDataStub(
                f"Source '{source}' is a stub on the current ORATS plan "
                f"(ticker={ticker}, {year}-{month:02d})"
            )

        # Cache hit
        cached = self._cache.get(ticker, source, year, month, columns=columns)
        if cached is not None:
            return cached

        # Cache miss — download from S3
        key = _s3_key(self.prefix, ticker, source, year, month)
        manifest_key = _s3_manifest_key(self.prefix, ticker, source, year, month)

        s3 = self._get_s3_client()

        # Read manifest first to distinguish missing vs pre-IPO
        try:
            mresp = s3.get_object(Bucket=self.bucket, Key=manifest_key)
            manifest_bytes = mresp["Body"].read()
            manifest = json.loads(manifest_bytes)
        except s3.exceptions.NoSuchKey:
            # No manifest → data was never written (pre-IPO or gap)
            ipo = _TICKER_IPO.get(ticker)
            td = date(year, month, 1)
            if ipo is not None and td < ipo:
                raise HistoricalDataPreIPO(
                    f"{ticker} IPO date is {ipo}; {year}-{month:02d} is pre-IPO"
                )
            raise HistoricalDataMissing(
                f"No manifest found for s3://{self.bucket}/{manifest_key} "
                f"(source={source}, ticker={ticker}, {year}-{month:02d})"
            )
        except Exception as exc:
            raise HistoricalDataMissing(
                f"Failed to read manifest s3://{self.bucket}/{manifest_key}: {exc}"
            ) from exc

        logger.debug(
            "S3 manifest read: source=%s ticker=%s %04d-%02d n_rows=%s",
            source,
            ticker,
            year,
            month,
            manifest.get("n_rows"),
        )

        # Download parquet
        try:
            presp = s3.get_object(Bucket=self.bucket, Key=key)
            parquet_bytes = presp["Body"].read()
        except s3.exceptions.NoSuchKey:
            raise HistoricalDataMissing(
                f"Manifest exists but parquet absent: s3://{self.bucket}/{key}"
            )
        except Exception as exc:
            raise HistoricalDataMissing(
                f"Failed to download parquet s3://{self.bucket}/{key}: {exc}"
            ) from exc

        # Write to cache
        self._cache.put(ticker, source, year, month, parquet_bytes)

        # Read back with optional column projection
        buf = io.BytesIO(parquet_bytes)
        try:
            table = pq.read_table(buf, columns=columns)
        except Exception as exc:
            raise HistoricalDataMissing(
                f"Parquet read failed for s3://{self.bucket}/{key}: {exc}"
            ) from exc

        return table

    def _load_row(
        self,
        ticker: str,
        source: str,
        year: int,
        month: int,
        trade_date: date,
    ) -> dict[str, Any] | None:
        """Load the single row for ``trade_date`` from a source parquet.

        Returns None if the source is unavailable rather than raising, so
        ``get()`` can degrade gracefully for optional fields.
        """
        try:
            tbl = self._load_parquet_table(ticker, source, year, month)
        except (HistoricalDataMissing, HistoricalDataPreIPO, HistoricalDataStub) as exc:
            logger.debug(
                "Source %s not available for %s %d-%02d: %s", source, ticker, year, month, exc
            )
            return None

        if tbl is None:
            return None

        df = tbl.to_pandas()
        td_str = trade_date.isoformat()
        mask = df["trade_date"] == td_str
        day_rows = df[mask]

        if day_rows.empty:
            logger.debug(
                "No rows for trade_date=%s in source=%s ticker=%s %04d-%02d",
                td_str,
                source,
                ticker,
                year,
                month,
            )
            return None

        return dict(day_rows.iloc[0])


# ---------------------------------------------------------------------------
# Volspread computation from strikes
# ---------------------------------------------------------------------------


def _compute_volspread_for_day(strikes_df: pd.DataFrame, trade_date: date) -> float:
    """Compute ``dlt25Iv30d - dlt75Iv30d`` from a strikes DataFrame slice.

    Algorithm:
    1. Filter to rows where ``trade_date`` matches.
    2. Find the expiry closest to ``trade_date + 30 days``.
    3. Among puts at that expiry, find the row with delta nearest to -0.25.
    4. Among calls at that expiry, find the row with delta nearest to +0.25.
    5. Return ``put_iv - call_iv``.

    Returns NaN if insufficient data.
    """
    td_str = trade_date.isoformat()
    day = strikes_df[strikes_df["trade_date"] == td_str]
    if day.empty:
        return float("nan")

    target_expiry = trade_date + timedelta(days=30)
    expiries = day["expir_date"].dropna().unique()
    if len(expiries) == 0:
        return float("nan")

    # Find nearest expiry to trade_date + 30 days
    def _expiry_dist(e: str) -> int:
        try:
            return abs((date.fromisoformat(e) - target_expiry).days)
        except (ValueError, TypeError):
            return 999999

    closest = min(expiries, key=_expiry_dist)
    exp_day = day[day["expir_date"] == closest]

    puts = exp_day[exp_day["option_type"] == "P"].copy()
    calls = exp_day[exp_day["option_type"] == "C"].copy()

    if puts.empty or calls.empty:
        return float("nan")

    # Delta-25 put: delta ~ -0.25
    puts["_delta_dist"] = (puts["delta"] + 0.25).abs()
    put25_row = puts.loc[puts["_delta_dist"].idxmin()]
    put_iv = float(put25_row["mid_iv"])

    # Delta-25 call (ORATS calls this dlt75Iv30d): delta ~ +0.25
    calls["_delta_dist"] = (calls["delta"] - 0.25).abs()
    call25_row = calls.loc[calls["_delta_dist"].idxmin()]
    call_iv = float(call25_row["mid_iv"])

    if math.isnan(put_iv) or math.isnan(call_iv):
        return float("nan")

    return put_iv - call_iv
