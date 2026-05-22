"""ORATS REST pullers — one function per raw endpoint (LOCK-009 v2 §4).

Each puller fetches one (ticker, calendar-month) partition's worth of
data from a single ORATS endpoint and returns a parsed pandas DataFrame
matching the schema declared in ``schemas.py``.

Pullers do NOT write to S3 — that responsibility lives in the backfill
driver in ``scripts/backfill_orats.py``, which sequences:

    puller.fetch -> schemas.validate_dataframe -> manifest.build -> writer

Derived sources (``gex_real``, ``vix_slope``) intentionally have no
puller here. Their computation modules live under Lead-C ownership and
are wired in a separate post-Q.3 PR.

Token resolution, retry/backoff, and HTTP client construction are
delegated to ``optionsr.data.historical._orats_base`` so the puller
surface stays small and the existing v1 auth path is preserved.
"""

from __future__ import annotations

import calendar
import logging
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
from typing import Any

import pandas as pd

from optionsr.data.historical._orats_base import (
    MAX_RETRIES,
    ORATS_BASE_URL,
    RETRY_BASE_SECONDS,
    _get_with_retry,
)
from optionsr.ingest.orats.schemas import RAW_SOURCES, get_schema

logger = logging.getLogger(__name__)

HTTP_TIMEOUT_S = 30.0

# Maximum concurrent requests during per-day fan-out. Mirrors CORES_WORKERS
# in orats_cores.py (the pre-existing LOCK-006 client).
PER_DAY_WORKERS = 8

# ---------------------------------------------------------------------------
# Date column name for ticker_only sources (used when slicing to month bounds)
# ---------------------------------------------------------------------------

_DATE_COL: dict[str, str] = {
    "divs": "ex_date",
    "earnings": "report_date",
    "splits": "ex_date",
}


def _business_days(start: date, end: date) -> Iterator[date]:
    """Yield each weekday (Mon-Fri) between start and end inclusive.

    ORATS recognises M-F trading days. Weekends yield 404 which the
    per-day path drops as no-data, so we skip them upfront to avoid
    wasted round-trips.
    """
    cur = start
    while cur <= end:
        if cur.weekday() < 5:  # 0=Mon … 4=Fri
            yield cur
        cur += timedelta(days=1)


# ---------------------------------------------------------------------------
# Month-range helper
# ---------------------------------------------------------------------------


def month_bounds(year: int, month: int) -> tuple[date, date]:
    """Return (first-of-month, last-of-month) inclusive."""
    _, last_day = calendar.monthrange(year, month)
    return date(year, month, 1), date(year, month, last_day)


# ---------------------------------------------------------------------------
# Common parsing helpers
# ---------------------------------------------------------------------------


def _coerce_float(value: Any) -> float:
    if value is None:
        return float("nan")
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def _coerce_int(value: Any) -> int:
    if value is None:
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _str_or_empty(value: Any) -> str:
    return "" if value is None else str(value)


# ---------------------------------------------------------------------------
# Per-source row parsers — each turns a ORATS row dict into a DataFrame row.
# ---------------------------------------------------------------------------


def _parse_cores(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/cores response rows.

    ORATS /hist/cores returns IV fields in percent units (e.g. 21.5 = 21.5%);
    they are stored as percent here (the downstream feature card layer
    applies any normalisation). ``ivPctile1y`` is a 0-100 percentile and is
    passed through.
    """
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": _str_or_empty(row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "atm_iv_30d": _coerce_float(row.get("iv30d")),
                "atm_iv_60d": _coerce_float(row.get("iv60d")),
                "atm_iv_90d": _coerce_float(row.get("iv90d")),
                "iv_pctile_1y": _coerce_float(row.get("ivPctile1y")),
                "skew_30d": _coerce_float(
                    row.get("skew30d") or row.get("slope") or row.get("skew")
                ),
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_strikes(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/strikes — multi-row, one per (expiry, strike, type).

    ORATS returns separate ``smvVol`` for call/put IV; we normalise to a
    single ``mid_iv`` column and an ``option_type`` discriminator.
    """
    records: list[dict[str, Any]] = []
    for row in rows:
        trade_date = _str_or_empty(row.get("tradeDate"))
        expir_date = _str_or_empty(row.get("expirDate"))
        strike = _coerce_float(row.get("strike"))
        # ORATS encodes both sides on each row; we emit two rows.
        for side, prefix in (("C", "call"), ("P", "put")):
            bid = _coerce_float(row.get(f"{prefix}Bid"))
            ask = _coerce_float(row.get(f"{prefix}Ask"))
            if bid == 0.0 and ask == 0.0 and row.get(f"{prefix}MidIv") is None:
                # Skip empty side (no quoted contract).
                continue
            records.append(
                {
                    "trade_date": trade_date,
                    "ticker": _str_or_empty(row.get("ticker") or ticker),
                    "expir_date": expir_date,
                    "strike": strike,
                    "option_type": side,
                    "bid": bid,
                    "ask": ask,
                    "mid_iv": _coerce_float(row.get(f"{prefix}MidIv")),
                    "delta": _coerce_float(row.get(f"{prefix}Delta")),
                    "gamma": _coerce_float(row.get(f"{prefix}Gamma")),
                    "theta": _coerce_float(row.get(f"{prefix}Theta")),
                    "vega": _coerce_float(row.get(f"{prefix}Vega")),
                    "open_interest": _coerce_int(row.get(f"{prefix}OpenInterest")),
                    "volume": _coerce_int(row.get(f"{prefix}Volume")),
                }
            )
    return pd.DataFrame.from_records(records)


def _parse_dailies(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": _str_or_empty(row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "open": _coerce_float(row.get("openPx") or row.get("open")),
                "high": _coerce_float(row.get("hiPx") or row.get("high")),
                "low": _coerce_float(row.get("loPx") or row.get("low")),
                "close": _coerce_float(row.get("clsPx") or row.get("close")),
                "volume": _coerce_int(row.get("stockVolume") or row.get("volume")),
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_monies_implied(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": _str_or_empty(row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "tenor_days": _coerce_int(row.get("dte") or row.get("tenor")),
                "moneyness": _coerce_float(row.get("moneyness") or row.get("delta")),
                "iv": _coerce_float(row.get("smvVol") or row.get("iv")),
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_monies_forecast(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": _str_or_empty(row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "tenor_days": _coerce_int(row.get("dte") or row.get("tenor")),
                "moneyness": _coerce_float(row.get("moneyness") or row.get("delta")),
                "iv_forecast": _coerce_float(
                    row.get("smvVolForecast") or row.get("ivForecast") or row.get("iv")
                ),
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_summaries(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": _str_or_empty(row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "iv_30d_smv": _coerce_float(row.get("iv30dSmv") or row.get("iv30d")),
                "iv_60d_smv": _coerce_float(row.get("iv60dSmv") or row.get("iv60d")),
                "iv_90d_smv": _coerce_float(row.get("iv90dSmv") or row.get("iv90d")),
                "term_slope": _coerce_float(row.get("termSlope") or row.get("slope")),
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_hvs(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": _str_or_empty(row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "hv_5d": _coerce_float(row.get("hv5d") or row.get("orHv5d")),
                "hv_10d": _coerce_float(row.get("hv10d") or row.get("orHv10d")),
                "hv_20d": _coerce_float(row.get("hv20d") or row.get("orHv20d")),
                "hv_30d": _coerce_float(row.get("hv30d") or row.get("orHv30d")),
                "hv_60d": _coerce_float(row.get("hv60d") or row.get("orHv60d")),
                "hv_90d": _coerce_float(row.get("hv90d") or row.get("orHv90d")),
                "hv_180d": _coerce_float(row.get("hv180d") or row.get("orHv180d")),
                "hv_360d": _coerce_float(row.get("hv360d") or row.get("orHv360d")),
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_ivrank(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": _str_or_empty(row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "iv_rank": _coerce_float(row.get("ivRank") or row.get("rank")),
                "iv_pct": _coerce_float(row.get("ivPct") or row.get("ivPctile1y")),
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_divs(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    records = []
    for row in rows:
        records.append(
            {
                "ex_date": _str_or_empty(row.get("exDate") or row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "dividend": _coerce_float(row.get("dividend") or row.get("amount")),
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_earnings(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    records = []
    for row in rows:
        records.append(
            {
                "report_date": _str_or_empty(row.get("announceDate") or row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "am_pm": _str_or_empty(row.get("announceTime") or row.get("amPm") or "Unspecified"),
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_splits(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    records = []
    for row in rows:
        records.append(
            {
                "ex_date": _str_or_empty(row.get("exDate") or row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "ratio_num": _coerce_float(row.get("ratioNum") or row.get("ratio")),
                "ratio_den": _coerce_float(row.get("ratioDen") or 1.0),
            }
        )
    return pd.DataFrame.from_records(records)


_PARSERS: dict[str, Callable[[list[dict[str, Any]], str], pd.DataFrame]] = {
    "cores": _parse_cores,
    "strikes": _parse_strikes,
    "dailies": _parse_dailies,
    "monies_implied": _parse_monies_implied,
    "monies_forecast": _parse_monies_forecast,
    "summaries": _parse_summaries,
    "hvs": _parse_hvs,
    "ivrank": _parse_ivrank,
    "divs": _parse_divs,
    "earnings": _parse_earnings,
    "splits": _parse_splits,
}


# ---------------------------------------------------------------------------
# Public puller — one entry point per (source, ticker, year, month)
# ---------------------------------------------------------------------------


def fetch_month(
    source: str,
    ticker: str,
    year: int,
    month: int,
    *,
    token: str,
    http_client: Any | None = None,
    max_retries: int = MAX_RETRIES,
    base_seconds: float = RETRY_BASE_SECONDS,
) -> pd.DataFrame:
    """Fetch one (source, ticker, year, month) partition from ORATS.

    Query semantics vary by source (PR-Q.2.5):

    * ``range`` (dailies only) — single GET with comma-range
      ``tradeDate=YYYY-MM-DD,YYYY-MM-DD``.  ORATS only supports this on
      ``/hist/dailies``; all other endpoints return 404 for range queries.

    * ``per_day`` (cores, strikes, summaries, monies/*, hvs, ivrank) —
      one GET per business day in the month, fanned out via
      ``ThreadPoolExecutor(max_workers=PER_DAY_WORKERS=8)``.  The rate
      limiter is the caller's responsibility (``_process_partition_inner``
      in ``backfill_orats.py`` calls ``limiter.acquire()`` before
      invoking ``fetch_fn``, which covers the outer partition budget).
      Individual day-level requests inside the fan-out are not separately
      rate-limited — the eight-worker cap acts as a concurrency ceiling
      that keeps aggregate throughput well below the 30 RPS account limit
      for any realistic month size (<=23 business days x 8 workers).

    * ``ticker_only`` (divs, earnings, splits) — single GET with no
      ``tradeDate`` param; the full ticker history is returned and sliced
      to the month bounds using the source-specific date column
      (``_DATE_COL``).

    ``strikes`` (``per_day``) redirects to a presigned S3 URL; the
    client must be constructed with ``follow_redirects=True`` (set on
    the shared client in ``backfill_orats.py:main`` and on the fallback
    client below).

    Args:
        source: One of ``RAW_SOURCES`` (derived sources are rejected).
        ticker: ORATS ticker symbol (e.g. ``"SPY"``).
        year: 4-digit calendar year.
        month: 1-12.
        token: Resolved ORATS token (caller resolves via
            ``_orats_base.resolve_orats_token``).
        http_client: Optional ``httpx.Client`` (tests inject mocks).
            If omitted, the function opens a short-lived client.
        max_retries: Forwarded to ``_get_with_retry``.
        base_seconds: Forwarded to ``_get_with_retry``.

    Returns:
        Parsed DataFrame matching ``get_schema(source)``. May be empty
        for sparse sources (divs/earnings/splits) in months with no
        events.

    Raises:
        ValueError: ``source`` is unknown or a derived source.
    """
    schema = get_schema(source)
    if schema.derived:
        raise ValueError(
            f"refusing to fetch derived source {source!r}: gex_real / vix_slope "
            f"are written by Lead-C feature pipelines, not the ORATS backfill"
        )
    if source not in _PARSERS:
        raise ValueError(f"no puller registered for source {source!r}")

    parser = _PARSERS[source]

    def _do(params: dict[str, str], http: Any) -> list[dict[str, Any]]:
        payload = _get_with_retry(
            http,
            schema.endpoint,
            params,
            max_retries=max_retries,
            base_seconds=base_seconds,
        )
        return payload.get("data", []) if payload else []

    def _run(http: Any) -> pd.DataFrame:
        if schema.query_mode == "range":
            start, end = month_bounds(year, month)
            params: dict[str, str] = {
                "token": token,
                "ticker": ticker,
                "tradeDate": f"{start.isoformat()},{end.isoformat()}",
            }
            rows = _do(params, http)
            logger.debug(
                "ORATS %s range: ticker=%s %04d-%02d returned %d rows",
                schema.endpoint,
                ticker,
                year,
                month,
                len(rows),
            )
            return parser(rows, ticker)

        if schema.query_mode == "ticker_only":
            # Single fetch for the full ticker history; slice to month bounds.
            # Cached at (ticker, source) level via S3 skip-if-exists — writing
            # the same sparse DataFrame into 120 monthly partitions is acceptable
            # because these sources are tiny (divs/earnings/splits).
            params = {"token": token, "ticker": ticker}
            rows = _do(params, http)
            df = parser(rows, ticker)
            start, end = month_bounds(year, month)
            date_col = _DATE_COL[source]
            if date_col in df.columns and not df.empty:
                mask = (df[date_col] >= start.isoformat()) & (df[date_col] <= end.isoformat())
                df = df.loc[mask].reset_index(drop=True)
            logger.debug(
                "ORATS %s ticker_only: ticker=%s %04d-%02d returned %d rows",
                schema.endpoint,
                ticker,
                year,
                month,
                len(df),
            )
            return df

        # query_mode == "per_day"
        start, end = month_bounds(year, month)
        days = list(_business_days(start, end))
        frames: list[pd.DataFrame] = []
        with ThreadPoolExecutor(max_workers=PER_DAY_WORKERS) as pool:
            futures = {
                pool.submit(
                    _do,
                    {"token": token, "ticker": ticker, "tradeDate": d.isoformat()},
                    http,
                ): d
                for d in days
            }
            for fut in as_completed(futures):
                try:
                    rows = fut.result()
                except Exception as exc:
                    # Holidays/non-trading days return 404 from ORATS, which
                    # `_get_with_retry` raises as OratsHistHTTPError. Swallow
                    # per-day failures so a single holiday inside the month
                    # does not classify the whole (ticker, month) as stub.
                    # The day is simply absent from the resulting frame.
                    logger.debug(
                        "per_day sub-fetch failed (likely holiday 404): %s",
                        exc,
                    )
                    continue
                if rows:
                    frames.append(parser(rows, ticker))
        logger.debug(
            "ORATS %s per_day: ticker=%s %04d-%02d queried %d days, got %d frames",
            schema.endpoint,
            ticker,
            year,
            month,
            len(days),
            len(frames),
        )
        if not frames:
            return parser([], ticker)
        return pd.concat(frames, ignore_index=True)

    if http_client is None:
        import httpx

        with httpx.Client(
            base_url=ORATS_BASE_URL,
            timeout=HTTP_TIMEOUT_S,
            follow_redirects=True,
            headers={"Accept": "application/json"},
            limits=httpx.Limits(
                max_connections=20,
                max_keepalive_connections=20,
                keepalive_expiry=300.0,
            ),
        ) as http:
            return _run(http)
    return _run(http_client)


__all__ = ["PER_DAY_WORKERS", "fetch_month", "month_bounds", "RAW_SOURCES"]
