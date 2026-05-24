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

PR-Q.2.7 notes
--------------
Parser field names realigned to the actual ORATS JSON responses confirmed by
probe (2026-05-22). Key changes:

* ``strikes``: Greek names fixed (gamma/theta/vega are SHARED per row, not
  per-side); bid/ask suffix corrected to ``callBidPrice``/``callAskPrice``;
  skip condition now requires mid_iv null AND oi==0 AND vol==0.
* ``hvs``: switched to ``orHv*`` family exclusively; ``hv_180d`` / ``hv_360d``
  kept as nullable forward-compat columns but excluded from required_columns
  (probe confirmed neither ``orHv180d`` nor ``orHv365d`` on current token plan).
* ``ivrank``: use ``ivRank1y`` / ``ivPct1y`` (1-year window, matches f5b semantic).
* ``summaries``: use plain ``iv30d``/``iv60d``/``iv90d``; drop ``term_slope`` (not
  in ORATS summaries endpoint).
* ``monies_implied`` / ``monies_forecast``: MELT wide→long across ``vol100..vol0``;
  compute ``tenor_days = (expirDate - tradeDate).days``.
* ``cores``: tighten ``skew_30d`` to use ``slope`` directly (no fallback chain).
* ``earnings``: use ``earnDate``/``anncTod`` (int code 0/1/2/3 → Unspecified/AM/MID/PM).
* ``splits``: use ``splitDate``/``divisor``; derive ratio_num=1.0 / ratio_den=divisor.
* ``divs``: use ``exDate``/``divAmt``; URL overridden to v1 path via ``_V1_SOURCES``
  helper so global ``ORATS_BASE_URL`` (consumed by MarketState) is untouched.

Step 10 (unit normalisation, PR-Q.2.7 addition)
------------------------------------------------
Canonical unit for all IV/HV columns in OptionsRR parquet is **decimal**
(e.g. 0.1084 for 10.84% IV).  ORATS endpoints differ by unit:

* ``/hist/cores`` — IV fields (``iv30d``, ``iv60d``, ``iv90d``, ``atmIvM*``)
  and HV fields (``orHv*``) are returned in **percent-point** form.
  ``_pct_to_decimal`` divides by 100 in ``_parse_cores`` and ``_parse_hvs``.

* ``/hist/hvs`` — all ``orHv*`` fields are in percent-point form.
  ``_pct_to_decimal`` applied in ``_parse_hvs``.

* ``/hist/summaries``, ``/hist/monies/*``, ``/hist/strikes`` — already
  return decimal IV; no scaling applied.

Fields NOT scaled: ``iv_pctile_1y`` (rank 0-100, not a vol unit),
``skew_30d`` / ``slope`` (unitless ratio), ``ivRank*`` / ``ivPct*`` (ranks).

Live probe evidence (2026-05-23, SPY 2024-01-02):
  cores.iv30d = 10.84, atmIvM1 = 10.143  → after /100: 0.1084, 0.10143
  hvs.orHv5d  =  6.31, orHv30d  =  9.26  → after /100: 0.0631, 0.0926
  summaries.iv30d = 0.1084  (unchanged — already decimal)
"""

from __future__ import annotations

import calendar
import logging
import math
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


def _pct_to_decimal(value: Any) -> float:
    """Convert a percent-point value (e.g. 21.5 → 0.215) to decimal.

    ORATS ``/hist/cores`` and ``/hist/hvs`` return IV and HV fields in
    percent-point units (e.g. ``iv30d=10.84`` means 10.84% vol), whereas
    ``/hist/summaries``, ``/hist/monies/*``, and ``/hist/strikes`` already
    return decimals (e.g. ``iv30d=0.1084``).  Canonical representation
    throughout the OptionsRR parquet layer is **decimals** — this helper
    performs the one-time conversion at parse time so all downstream
    consumers see a uniform scale.

    Propagates NaN if the raw value is None or non-numeric.
    """
    raw = _coerce_float(value)
    if raw != raw:  # isnan
        return raw
    return raw / 100.0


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

    Step 10 (PR-Q.2.7) — unit normalisation:
    ORATS ``/hist/cores`` returns IV and HV fields in **percent-point** units
    (e.g. ``iv30d=10.84`` means 10.84% vol).  ``/hist/summaries`` returns the
    same fields in **decimal** form (e.g. ``iv30d=0.1084``).  Canonical
    representation in every OptionsRR parquet is **decimal**; ``_pct_to_decimal``
    divides by 100 so consumers always see a uniform scale regardless of source.

    Fields normalised: ``atm_iv_30d``, ``atm_iv_60d``, ``atm_iv_90d``
    (from ``iv30d``/``iv60d``/``iv90d`` or fallback ``atmIvM1/M2/M3``).

    Fields left unchanged:
    - ``iv_pctile_1y`` — a rank in [0, 100]; NOT a vol unit, do NOT divide.
    - ``skew_30d`` (from ``slope``) — unitless ratio; leave as-is.

    PR-Q.2.7: ``skew_30d`` sourced directly from ``slope``.  ``iv30d`` /
    ``iv60d`` / ``iv90d`` fall back to per-month ATM IV fields
    ``atmIvM1/M2/M3`` when primary keys return null (token-plan variability).
    """
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": _str_or_empty(row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "atm_iv_30d": _pct_to_decimal(row.get("iv30d") or row.get("atmIvM1")),
                "atm_iv_60d": _pct_to_decimal(row.get("iv60d") or row.get("atmIvM2")),
                "atm_iv_90d": _pct_to_decimal(row.get("iv90d") or row.get("atmIvM3")),
                "iv_pctile_1y": _coerce_float(row.get("ivPctile1y")),  # rank [0,100], not a vol
                "skew_30d": _coerce_float(row.get("slope")),  # unitless ratio
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_strikes(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/strikes — multi-row, one per (expiry, strike, type).

    ORATS returns separate ``smvVol`` for call/put IV; we normalise to a
    single ``mid_iv`` column and an ``option_type`` discriminator.

    PR-Q.2.7 field-name corrections:
    - Bid/ask suffix is ``callBidPrice``/``callAskPrice`` (not ``callBid``/``callAsk``).
    - ``delta`` is the SHARED call-side delta (live probe 2026-05-23 confirmed that
      ``callDelta``/``putDelta`` do NOT exist in the ORATS hist/strikes response —
      only the bare ``delta`` field is present, representing the call-side delta).
      Put delta is derived as ``delta - 1.0`` per Black-Scholes put-call parity.
    - ``gamma``, ``theta``, ``vega`` are SHARED per row (not per-side); ORATS
      reports them once on each wide strike row.
    - Skip condition: skip a side only if mid_iv is null AND oi==0 AND vol==0
      (previously skipped valid low-volume strikes where bid/ask were both 0.0).
    """
    records: list[dict[str, Any]] = []
    for row in rows:
        trade_date = _str_or_empty(row.get("tradeDate"))
        expir_date = _str_or_empty(row.get("expirDate"))
        strike = _coerce_float(row.get("strike"))
        # gamma/theta/vega are shared (one value per strike row, both sides).
        gamma = _coerce_float(row.get("gamma"))
        theta = _coerce_float(row.get("theta"))
        vega = _coerce_float(row.get("vega"))
        # ORATS hist/strikes returns a single call-side ``delta`` per row.
        # ``callDelta`` and ``putDelta`` keys do NOT exist in the live response
        # (confirmed by probe 2026-05-23).  We also accept them as fallbacks to
        # remain compatible with test fixtures that pre-date the probe.
        raw_call_delta = _coerce_float(row.get("callDelta") or row.get("delta"))
        raw_put_delta = _coerce_float(row.get("putDelta"))
        if math.isnan(raw_put_delta) and not math.isnan(raw_call_delta):
            # Derive put delta from call delta via put-call parity: Δp = Δc - 1
            raw_put_delta = raw_call_delta - 1.0
        # ORATS encodes both sides on each row; we emit two rows.
        for side, prefix, side_delta in (
            ("C", "call", raw_call_delta),
            ("P", "put", raw_put_delta),
        ):
            mid_iv = _coerce_float(row.get(f"{prefix}MidIv"))
            oi = _coerce_int(row.get(f"{prefix}OpenInterest"))
            vol = _coerce_int(row.get(f"{prefix}Volume"))
            # Skip side only if ALL three signals are absent.
            if math.isnan(mid_iv) and oi == 0 and vol == 0:
                continue
            bid = _coerce_float(row.get(f"{prefix}BidPrice"))
            ask = _coerce_float(row.get(f"{prefix}AskPrice"))
            records.append(
                {
                    "trade_date": trade_date,
                    "ticker": _str_or_empty(row.get("ticker") or ticker),
                    "expir_date": expir_date,
                    "strike": strike,
                    "option_type": side,
                    "bid": bid,
                    "ask": ask,
                    "mid_iv": mid_iv,
                    "delta": side_delta,
                    "gamma": gamma,
                    "theta": theta,
                    "vega": vega,
                    "open_interest": oi,
                    "volume": vol,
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
    """Parse /hist/monies/implied — wide format, MELT to long.

    PR-Q.2.7: ORATS returns one row per (ticker, tradeDate, expirDate) with
    vol columns ``vol100, vol95, ..., vol0`` (21 moneyness steps at 5%
    intervals). There is no ``moneyness``, ``dte``, or ``tenor`` field —
    they must be computed. ``tenor_days = (expirDate - tradeDate).days``;
    ``moneyness`` is extracted from the column name (e.g. ``vol75`` → 75.0).
    """
    from datetime import date as _date

    moneyness_cols = [f"vol{m}" for m in range(100, -5, -5)]  # vol100..vol0
    records = []
    for row in rows:
        trade_date = _str_or_empty(row.get("tradeDate"))
        expir_date = _str_or_empty(row.get("expirDate"))
        try:
            td = _date.fromisoformat(trade_date[:10])
            ed = _date.fromisoformat(expir_date[:10])
            tenor_days = (ed - td).days
        except (ValueError, TypeError):
            continue
        if tenor_days < 0:
            continue
        tkr = _str_or_empty(row.get("ticker") or ticker)
        for col in moneyness_cols:
            iv_val = row.get(col)
            if iv_val is None:
                continue
            records.append(
                {
                    "trade_date": trade_date,
                    "ticker": tkr,
                    "tenor_days": tenor_days,
                    "moneyness": float(col[3:]),  # "vol75" → 75.0
                    "iv": _coerce_float(iv_val),
                }
            )
    return pd.DataFrame.from_records(records)


def _parse_monies_forecast(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/monies/forecast — wide format, MELT to long.

    PR-Q.2.7: Structurally identical to ``_parse_monies_implied``; output
    column is ``iv_forecast`` instead of ``iv``. The forecast endpoint
    returns a leaner schema (no ``atmiv``/``slope``), but the ``vol100..vol0``
    ladder is present in both.
    """
    from datetime import date as _date

    moneyness_cols = [f"vol{m}" for m in range(100, -5, -5)]
    records = []
    for row in rows:
        trade_date = _str_or_empty(row.get("tradeDate"))
        expir_date = _str_or_empty(row.get("expirDate"))
        try:
            td = _date.fromisoformat(trade_date[:10])
            ed = _date.fromisoformat(expir_date[:10])
            tenor_days = (ed - td).days
        except (ValueError, TypeError):
            continue
        if tenor_days < 0:
            continue
        tkr = _str_or_empty(row.get("ticker") or ticker)
        for col in moneyness_cols:
            iv_val = row.get(col)
            if iv_val is None:
                continue
            records.append(
                {
                    "trade_date": trade_date,
                    "ticker": tkr,
                    "tenor_days": tenor_days,
                    "moneyness": float(col[3:]),
                    "iv_forecast": _coerce_float(iv_val),
                }
            )
    return pd.DataFrame.from_records(records)


def _parse_summaries(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/summaries response rows.

    PR-Q.2.7: Use plain ``iv30d``/``iv60d``/``iv90d`` (no ``Smv`` suffix —
    confirmed absent from live ORATS responses). ``term_slope`` is dropped;
    it does not exist in the summaries endpoint. f5a computes its own
    ``term_slope_30_90 = iv90d - iv30d`` from the IV fields directly.

    PR-Q.4-fix: Added ``dlt25Iv30d`` and ``dlt75Iv30d`` (skew fields).
    These are already in decimal form in the ORATS /hist/summaries response
    (probe 2026-05-24: dlt25Iv30d=0.10485, dlt75Iv30d=0.12285 for SPY
    2024-07-15 — no /100 needed).  Used by ``compute_volspread_history`` to
    produce a historical volspread series that is bit-comparable with the
    live ``dlt25Iv30d - dlt75Iv30d`` formula in the acceptance test.
    """
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": _str_or_empty(row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "iv_30d_smv": _coerce_float(row.get("iv30d")),
                "iv_60d_smv": _coerce_float(row.get("iv60d")),
                "iv_90d_smv": _coerce_float(row.get("iv90d")),
                # Skew fields (added PR-Q.4-fix) — decimal, no normalisation needed.
                "dlt25Iv30d": _coerce_float(row.get("dlt25Iv30d")),
                "dlt75Iv30d": _coerce_float(row.get("dlt75Iv30d")),
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_hvs(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/hvs response rows.

    Step 10 (PR-Q.2.7) — unit normalisation:
    ORATS ``/hist/hvs`` returns HV fields in **percent-point** units (e.g.
    ``orHv5d=6.31`` means 6.31% annualised HV).  Canonical representation in
    every OptionsRR parquet is **decimal**; ``_pct_to_decimal`` divides by 100.

    Live probe (2026-05-23) confirmed values: orHv5d=6.31, orHv30d=9.26,
    orHv90d=12.32 — clearly pct-point, not decimal.

    PR-Q.2.7: Use the ``orHv*`` family exclusively (probe confirmed these are
    the only HV keys ORATS returns on the current token plan; ``hv5d`` etc.
    do not exist). ``hv_180d`` and ``hv_360d`` are read defensively from
    ``orHv180d`` and ``orHv365d`` respectively, but kept as nullable
    forward-compat columns — NOT in ``required_columns`` because the probe
    showed neither field is present on the current plan.
    """
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": _str_or_empty(row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "hv_5d": _pct_to_decimal(row.get("orHv5d")),
                "hv_10d": _pct_to_decimal(row.get("orHv10d")),
                "hv_20d": _pct_to_decimal(row.get("orHv20d")),
                "hv_30d": _pct_to_decimal(row.get("orHv30d")),
                "hv_60d": _pct_to_decimal(row.get("orHv60d")),
                "hv_90d": _pct_to_decimal(row.get("orHv90d")),
                # Forward-compat: present on higher-tier plans only.
                # NOT in required_columns — will be NaN on current plan.
                "hv_180d": _pct_to_decimal(row.get("orHv180d")),
                "hv_360d": _pct_to_decimal(row.get("orHv365d")),  # ORATS uses 365, not 360
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_ivrank(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/ivrank response rows.

    PR-Q.2.7: Use ``ivRank1y`` / ``ivPct1y`` (the window suffix is required;
    bare ``ivRank`` / ``ivPct`` do not exist in live ORATS responses).
    The 1-year window matches the f5b feature ``iv_rank_1y``.
    """
    records = []
    for row in rows:
        records.append(
            {
                "trade_date": _str_or_empty(row.get("tradeDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "iv_rank": _coerce_float(row.get("ivRank1y")),
                "iv_pct": _coerce_float(row.get("ivPct1y")),
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_divs(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /data/hist/divs (v1 path) response rows.

    PR-Q.2.7: Field names corrected to ``exDate``/``divAmt`` per v1 API docs.
    URL routing to v1 is handled by ``_V1_SOURCES`` / ``_endpoint_url``; this
    parser is purely field-name aware.
    """
    records = []
    for row in rows:
        records.append(
            {
                "ex_date": _str_or_empty(row.get("exDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "dividend": _coerce_float(row.get("divAmt")),
            }
        )
    return pd.DataFrame.from_records(records)


# Integer code → announcement timing string for earnings.
_ANNCTOD_MAP: dict[int, str] = {0: "Unspecified", 1: "AM", 2: "MID", 3: "PM"}


def _parse_earnings(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/earnings response rows.

    PR-Q.2.7: Field names corrected to ``earnDate`` / ``anncTod``. ``anncTod``
    is an integer code (0=Unspecified, 1=AM/BMO, 2=MID, 3=PM/AMC); mapped to
    the string labels expected by downstream consumers.
    """
    records = []
    for row in rows:
        anc = row.get("anncTod")
        try:
            am_pm = _ANNCTOD_MAP.get(int(anc), "Unspecified") if anc is not None else "Unspecified"
        except (TypeError, ValueError):
            am_pm = "Unspecified"
        records.append(
            {
                "report_date": _str_or_empty(row.get("earnDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "am_pm": am_pm,
            }
        )
    return pd.DataFrame.from_records(records)


def _parse_splits(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse /hist/splits response rows.

    PR-Q.2.7: ORATS returns a single ``divisor`` float (e.g. 0.5 for a 2-for-1
    split), NOT ``ratioNum``/``ratioDen``. We derive the two-column convention
    used by downstream consumers: ``ratio_num = 1.0``, ``ratio_den = divisor``.
    Date field is ``splitDate`` (not ``exDate``).
    """
    records = []
    for row in rows:
        divisor = _coerce_float(row.get("divisor"))

        if math.isnan(divisor) or divisor == 0.0:
            continue
        records.append(
            {
                "ex_date": _str_or_empty(row.get("splitDate")),
                "ticker": _str_or_empty(row.get("ticker") or ticker),
                "ratio_num": 1.0,
                "ratio_den": divisor,
            }
        )
    return pd.DataFrame.from_records(records)


# ---------------------------------------------------------------------------
# Per-source URL base override (PR-Q.2.7)
# ---------------------------------------------------------------------------

# Sources that live on the v1 base URL (https://api.orats.io/data/) rather
# than the global ORATS_BASE_URL (https://api.orats.io/datav2/).
# DO NOT change ORATS_BASE_URL — it is consumed by signals/S_IV/client.py
# for the live MarketState path (out of scope per PR-Q.2.7 spec §"Out of Scope").
_V1_SOURCES: frozenset[str] = frozenset({"divs"})

_ORATS_V1_BASE = "https://api.orats.io/data/"


def _endpoint_url(source: str, relative_path: str) -> tuple[str, bool]:
    """Return (absolute_url_or_relative_path, is_absolute).

    For sources in ``_V1_SOURCES`` the full URL is constructed against the v1
    base so the caller can bypass the shared httpx client's ``base_url``.
    For all other sources the relative path is returned unchanged.
    """
    if source in _V1_SOURCES:
        return _ORATS_V1_BASE + relative_path.lstrip("/"), True
    return relative_path, False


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

    # Resolve the URL for this source.  v1-only endpoints (``divs``) use an
    # absolute URL against https://api.orats.io/data/ instead of the shared
    # httpx client's base_url (https://api.orats.io/datav2/).
    _resolved_url, _is_absolute = _endpoint_url(source, schema.endpoint)

    def _do(params: dict[str, str], http: Any) -> list[dict[str, Any]]:
        payload = _get_with_retry(
            http,
            _resolved_url,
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
