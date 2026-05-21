"""MarketState v1.1.0 producer — live ORATS + UW feeds (PR-P.2.3.b, LOCK-010).

This module owns ``build_market_state``, the single public function that
constructs a fully-populated ``MarketState`` v1.1.0 from live data feeds.
Until this module existed, every runtime ``MarketState`` carried ``None``
for the four LOCK-006 numeric fields and the regime classifier zero-imputed
5 of 7 features.

LOCK-007 compliance: this module is at ``data/`` level.  It imports only
from ``data/`` and below (``lib/``, stdlib, third-party).  It does NOT import
from ``agents/``, ``sleeves/``, ``signals/``, ``indicators/``, or
``validation/``.  The UW GEX read uses ``UwClient`` from ``data/uw.py``
directly — not ``SGexClient`` from ``signals/S_GEX/``.

Field sources (operators read this when feeds break):

    | MarketState field    | Source                                                    |
    |----------------------|-----------------------------------------------------------|
    | as_of                | caller-supplied (UTC datetime)                            |
    | session              | _classify_session(as_of) — US/Eastern, holiday-aware      |
    | spx_last             | ORATS live /tickers endpoint (Decimal)                    |
    | vix_last             | ORATS live /tickers endpoint (Decimal; raises if 0)       |
    | realized_vol_5d      | rolling 5d realized vol from ORATS /hist/dailies bars     |
    | is_holiday           | _NYSE_HOLIDAYS_2026_2030 lookup (bool)                    |
    | spy_logret_lag1      | log(close_t / close_t-1) from ORATS /hist/dailies bars    |
    | vix_slope            | (iv90d - iv30d) / iv30d from ORATS live /cores endpoint   |
    | gex_total            | UW /api/stock/{ticker}/spot-exposures/strike via UwClient  |
    | gex_cp_ratio         | call gamma / total |gamma| from same UW payload           |
    | gex_available        | True iff gex_total + gex_cp_ratio both populated           |
    | vix_slope_available  | True iff vix_slope populated                              |

ORATS endpoints used:
    * ``/tickers``     — live quote (stockPrice, ticker)
    * ``/cores``       — live IV fields (iv30d, iv90d, ivPctile1y)
    * ``/hist/dailies`` — SPY/SPX close-price history (last 7 calendar days)

UW endpoints used:
    * ``/api/stock/{ticker}/spot-exposures/strike`` — per-strike GEX
      (on the skill allow-list under "Options, Greeks & IV → Spot GEX by
      Strike"; reused endpoint — no new allow-list addition).

References: LOCK-001, LOCK-006, LOCK-007, LOCK-010.
"""

from __future__ import annotations

import logging
import math
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx

from optionsr.contracts import MarketState
from optionsr.data.historical._orats_base import (
    ORATS_BASE_URL,
    OratsHistHTTPError,
    _get_with_retry,
    resolve_orats_token,
)
from optionsr.data.uw import UwAuthError, UwClient, UwRateLimitError, resolve_uw_token

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# NYSE holiday calendar 2026-2030.
#
# Source: https://www.nyse.com/markets/hours-calendars (full-closure dates
# only; early-close days are NOT encoded — session classification uses the
# RTH window 09:30-16:00 ET regardless).
#
# Sat/Sun roll-forward convention: if a holiday falls on Sat, the prior Fri
# is the closure; if it falls on Sun, the following Mon is the closure.
# This list encodes the ACTUAL market closure date (already rolled).
#
# Revisit when carry-forward queue item #2 (pyproject.toml ownership)
# resolves and a real exchange-calendar dep can be authorized.  Tracked as
# a MASTER_LOG follow-up by PR-P.2.3.b's closeout entry.
#
# If ``as_of`` falls outside 2026-2030, ``_is_nyse_holiday`` returns False
# with a WARNING (degraded fallback — acceptable for v0.1.0 testing).
# ---------------------------------------------------------------------------

_NYSE_HOLIDAY_RANGE_START = date(2026, 1, 1)
_NYSE_HOLIDAY_RANGE_END = date(2030, 12, 31)

_NYSE_HOLIDAYS_2026_2030: frozenset[date] = frozenset(
    {
        # --- 2026 ---
        date(2026, 1, 1),    # New Year's Day
        date(2026, 1, 19),   # Martin Luther King Jr. Day
        date(2026, 2, 16),   # Washington's Birthday (Presidents' Day)
        date(2026, 4, 3),    # Good Friday
        date(2026, 5, 25),   # Memorial Day
        date(2026, 6, 19),   # Juneteenth National Independence Day
        date(2026, 7, 3),    # Independence Day (observed; Jul 4 is Sat)
        date(2026, 9, 7),    # Labor Day
        date(2026, 11, 26),  # Thanksgiving Day
        date(2026, 12, 25),  # Christmas Day
        # --- 2027 ---
        date(2027, 1, 1),    # New Year's Day
        date(2027, 1, 18),   # Martin Luther King Jr. Day
        date(2027, 2, 15),   # Washington's Birthday
        date(2027, 3, 26),   # Good Friday
        date(2027, 5, 31),   # Memorial Day
        date(2027, 6, 18),   # Juneteenth (observed; Jun 19 is Sat)
        date(2027, 7, 5),    # Independence Day (observed; Jul 4 is Sun)
        date(2027, 9, 6),    # Labor Day
        date(2027, 11, 25),  # Thanksgiving Day
        date(2027, 12, 24),  # Christmas Day (observed; Dec 25 is Sat)
        # --- 2028 ---
        date(2028, 1, 17),   # Martin Luther King Jr. Day
        date(2028, 2, 21),   # Washington's Birthday
        date(2028, 4, 14),   # Good Friday
        date(2028, 5, 29),   # Memorial Day
        date(2028, 6, 19),   # Juneteenth
        date(2028, 7, 4),    # Independence Day
        date(2028, 9, 4),    # Labor Day
        date(2028, 11, 23),  # Thanksgiving Day
        date(2028, 12, 25),  # Christmas Day
        # 2028: New Year's Day (Jan 1) is a Saturday; observed Fri Dec 30, 2027
        date(2027, 12, 31),  # New Year's Day 2028 observed (Dec 31, 2027 Fri)
        # --- 2029 ---
        date(2029, 1, 1),    # New Year's Day
        date(2029, 1, 15),   # Martin Luther King Jr. Day
        date(2029, 2, 19),   # Washington's Birthday
        date(2029, 3, 30),   # Good Friday
        date(2029, 5, 28),   # Memorial Day
        date(2029, 6, 19),   # Juneteenth
        date(2029, 7, 4),    # Independence Day
        date(2029, 9, 3),    # Labor Day
        date(2029, 11, 22),  # Thanksgiving Day
        date(2029, 12, 25),  # Christmas Day
        # --- 2030 ---
        date(2030, 1, 1),    # New Year's Day
        date(2030, 1, 21),   # Martin Luther King Jr. Day
        date(2030, 2, 18),   # Washington's Birthday
        date(2030, 4, 19),   # Good Friday
        date(2030, 5, 27),   # Memorial Day
        date(2030, 6, 19),   # Juneteenth
        date(2030, 7, 4),    # Independence Day
        date(2030, 9, 2),    # Labor Day
        date(2030, 11, 28),  # Thanksgiving Day
        date(2030, 12, 25),  # Christmas Day
    }
)

# Assertion: constant covers the declared range (catch copy-paste truncation).
assert len(_NYSE_HOLIDAYS_2026_2030) >= 48, (
    f"_NYSE_HOLIDAYS_2026_2030 has only {len(_NYSE_HOLIDAYS_2026_2030)} entries — "
    "expected ~50; check for truncation"
)

# ---------------------------------------------------------------------------
# ORATS live endpoint constants
# ---------------------------------------------------------------------------

_LIVE_TICKERS_ENDPOINT = "tickers"
_LIVE_CORES_ENDPOINT = "cores"
_HIST_DAILIES_ENDPOINT = "hist/dailies"

# Number of calendar days to look back when fetching SPY closes for vol/logret.
_DAILIES_LOOKBACK_CALENDAR_DAYS = 12  # 12 cal days covers 7+ trading days


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


def _is_nyse_holiday(d: date) -> bool:
    """Return True if ``d`` is a NYSE full-closure holiday.

    If ``d`` falls outside 2026-2030 (the range covered by
    ``_NYSE_HOLIDAYS_2026_2030``), returns False and logs a WARNING.
    This is a degraded fallback — acceptable for v0.1.0 testing; revisit
    once a real exchange-calendar dep is authorized (see module header).
    """
    if d < _NYSE_HOLIDAY_RANGE_START or d > _NYSE_HOLIDAY_RANGE_END:
        logger.warning(
            "_is_nyse_holiday: date %s is outside the 2026-2030 hardcoded range; "
            "returning False (degraded fallback — calendar not authoritative)",
            d,
        )
        return False
    return d in _NYSE_HOLIDAYS_2026_2030


def _classify_session(
    as_of: datetime,
) -> str:
    """Classify ``as_of`` into a US-equities session label.

    Labels: ``"pre"`` | ``"rth"`` | ``"post"`` | ``"closed"``.

    Session windows (US/Eastern), holidays return ``"closed"``:
        pre    04:00 - 09:30 ET
        rth    09:30 - 16:00 ET
        post   16:00 - 20:00 ET
        closed all other times (nights, weekends, holidays)

    ``as_of`` must be UTC-aware; we convert to US/Eastern via a fixed
    UTC-offset table for the two DST transitions.  This avoids a
    ``pytz`` / ``zoneinfo`` dep assumption.  The ET offset is:
        EST (UTC-5): first Sun of Nov to second Sun of Mar
        EDT (UTC-4): otherwise

    For v0.1.0 the fixed-offset approximation is sufficient; replace
    with ``zoneinfo.ZoneInfo("America/New_York")`` once the pyproject.toml
    dep conversation resolves.
    """
    # Ensure UTC
    if as_of.tzinfo is None:
        raise ValueError("as_of must be timezone-aware (UTC)")
    as_of_utc = as_of.astimezone(UTC)

    # Determine ET offset (DST approximation).
    # DST starts: 2nd Sunday of March at 02:00 local → spring forward.
    # DST ends:   1st Sunday of November at 02:00 local → fall back.
    # We use the UTC equivalents: these are close enough for session labelling.
    year = as_of_utc.year
    # DST start: 2nd Sunday of March → UTC 07:00 (EDT begins)
    # DST end:   1st Sunday of November → UTC 06:00 (EST begins)
    # Approximate ET as UTC-4 (EDT) between mid-Mar and early-Nov, else UTC-5 (EST).
    dst_start = _nth_weekday_of_month(year, 3, 6, 2)  # 2nd Sunday of March
    dst_end = _nth_weekday_of_month(year, 11, 6, 1)   # 1st Sunday of November

    dst_start_utc = datetime(year, dst_start.month, dst_start.day, 7, 0, 0, tzinfo=UTC)
    dst_end_utc = datetime(year, dst_end.month, dst_end.day, 6, 0, 0, tzinfo=UTC)

    if dst_start_utc <= as_of_utc < dst_end_utc:
        # EDT: UTC-4
        et_offset_hours = -4
    else:
        # EST: UTC-5
        et_offset_hours = -5

    et_hour = as_of_utc.hour + et_offset_hours
    et_minute = as_of_utc.minute
    # Adjust for day crossing (go negative or positive)
    et_day_offset = 0
    if et_hour < 0:
        et_hour += 24
        et_day_offset = -1
    elif et_hour >= 24:
        et_hour -= 24
        et_day_offset = 1

    # Build the ET date
    et_date = (as_of_utc + timedelta(days=et_day_offset)).date()
    et_time_minutes = et_hour * 60 + et_minute

    # Weekends → closed
    if et_date.weekday() >= 5:  # 5=Sat, 6=Sun
        return "closed"

    # Holidays → closed
    if _is_nyse_holiday(et_date):
        return "closed"

    # Session windows (in minutes from midnight ET)
    pre_start = 4 * 60       # 04:00
    rth_start = 9 * 60 + 30  # 09:30
    rth_end = 16 * 60        # 16:00
    post_end = 20 * 60       # 20:00

    if pre_start <= et_time_minutes < rth_start:
        return "pre"
    if rth_start <= et_time_minutes < rth_end:
        return "rth"
    if rth_end <= et_time_minutes < post_end:
        return "post"
    return "closed"


def _nth_weekday_of_month(year: int, month: int, weekday: int, n: int) -> date:
    """Return the nth occurrence of weekday (0=Mon…6=Sun) in (year, month)."""
    first = date(year, month, 1)
    # Days until the first target weekday
    days_ahead = (weekday - first.weekday()) % 7
    first_occurrence = first + timedelta(days=days_ahead)
    return first_occurrence + timedelta(weeks=n - 1)


def _realized_vol_5d(closes: list[float]) -> float:
    """Compute 5-day rolling realised vol (annualised) from close prices.

    Uses the last 6 closes to compute 5 log returns, then annualises:
        sigma_ann = std(log_returns) * sqrt(252)

    Args:
        closes: List of at least 6 closing prices, sorted oldest-first.
            If fewer than 6 are available, uses what is available (minimum 2).

    Returns:
        Annualised realised vol as a decimal (e.g. 0.15 = 15% vol).
        Returns NaN if fewer than 2 closes are provided.
    """
    if len(closes) < 2:
        return float("nan")
    # Take the last 6 (giving 5 returns)
    tail = closes[-6:]
    log_rets = [
        math.log(tail[i] / tail[i - 1])
        for i in range(1, len(tail))
        if tail[i - 1] > 0 and tail[i] > 0
    ]
    if len(log_rets) < 1:
        return float("nan")
    n = len(log_rets)
    mean = sum(log_rets) / n
    variance = sum((r - mean) ** 2 for r in log_rets) / n  # population variance
    if variance <= 0.0:
        return 0.0
    return math.sqrt(variance) * math.sqrt(252)


def _spy_logret_lag1(closes: list[float]) -> float | None:
    """Compute lag-1 SPY log return: log(close_t / close_t-1).

    Args:
        closes: List of at least 2 closing prices, sorted oldest-first.

    Returns:
        Float log return, or None if fewer than 2 closes are available or
        if the prior close is non-positive.
    """
    if len(closes) < 2:
        return None
    prev = closes[-2]
    curr = closes[-1]
    if prev <= 0 or curr <= 0:
        return None
    return math.log(curr / prev)


def _pull_vix_slope(iv30d: float | None, iv90d: float | None) -> float | None:
    """Compute VIX term-structure slope from live ORATS /cores fields.

    Formula (mirrors vix_slope.py fallback path):
        slope = (iv90d - iv30d) / iv30d

    Positive slope = contango; negative = backwardation.

    Returns None if either input is None, NaN, or iv30d is zero.
    """
    if iv30d is None or iv90d is None:
        return None
    if not math.isfinite(iv30d) or not math.isfinite(iv90d):
        return None
    if iv30d == 0.0:
        return None
    return (iv90d - iv30d) / iv30d


def _pull_gex(
    uw_client: UwClient,
    ticker: str = "SPY",
) -> tuple[float | None, float | None]:
    """Fetch per-strike GEX from UW and return (gex_total, gex_cp_ratio).

    GEX sign convention (Manual Appendix E + _common.py docstring):
        net_gex(strike) = call_gamma_oi + put_gamma_oi
    where put_gamma_oi is ALREADY SIGNED NEGATIVE by UW's aggregator.
    Summing across all strikes gives the directional dealer gamma posture.

    gex_cp_ratio = sum(call_gamma_oi) / (sum(|call_gamma_oi|) + sum(|put_gamma_oi|))
    Range [0, 1].  Returns None if denominator is zero.

    NOTE: This function uses UwClient directly from data/uw.py (LOCK-007
    compliant).  It does NOT import SGexClient from signals/S_GEX/.
    The GEX aggregation mirrors net_gex_total() from S_GEX/_common.py.

    Returns:
        Tuple (gex_total, gex_cp_ratio).  Both None on any fetch/parse
        failure; the caller sets gex_available=False in that case.
    """
    endpoint = "/api/stock/{ticker}/spot-exposures/strike"
    try:
        payload = uw_client.fetch(endpoint, ticker=ticker)
    except (UwAuthError, UwRateLimitError, Exception) as exc:
        logger.warning("UW GEX fetch failed for %s: %s — gex_available=False", ticker, exc)
        return None, None

    rows: list[dict[str, Any]] | None = None
    try:
        raw = payload.get("data")
        if not isinstance(raw, list) or len(raw) == 0:
            logger.warning(
                "UW GEX payload for %s has empty or missing 'data' — gex_available=False", ticker
            )
            return None, None
        rows = raw
    except Exception as exc:
        logger.warning("UW GEX payload parse error for %s: %s — gex_available=False", ticker, exc)
        return None, None

    call_total = 0.0
    put_total = 0.0
    valid_rows = 0

    for row in rows:
        try:
            call_oi = float(row["call_gamma_oi"])
            put_oi = float(row["put_gamma_oi"])
        except (KeyError, TypeError, ValueError):
            continue
        if math.isfinite(call_oi) and math.isfinite(put_oi):
            call_total += call_oi
            put_total += put_oi
            valid_rows += 1

    if valid_rows == 0:
        logger.warning("UW GEX: no valid rows for %s — gex_available=False", ticker)
        return None, None

    gex_total = call_total + put_total  # put_oi already signed negative by UW

    # gex_cp_ratio: call gamma / total |gamma|
    abs_call = abs(call_total)
    abs_put = abs(put_total)
    denom = abs_call + abs_put
    if denom == 0.0:
        gex_cp_ratio: float | None = None
    else:
        gex_cp_ratio = abs_call / denom

    return gex_total, gex_cp_ratio


def _fetch_orats_live(
    ticker: str,
    *,
    token: str,
) -> dict[str, Any]:
    """Fetch a live ORATS /tickers quote for ``ticker``.

    Returns the first row of the ``data`` list from the response.
    Raises OratsHistHTTPError if the request fails or data is absent.

    Token is passed as a query parameter (ORATS convention — NOT a header).
    """
    with httpx.Client(
        base_url=ORATS_BASE_URL,
        timeout=10.0,
        headers={"Accept": "application/json"},
    ) as http:
        payload = _get_with_retry(
            http,
            _LIVE_TICKERS_ENDPOINT,
            {"token": token, "ticker": ticker},
        )
    rows: list[dict[str, Any]] = payload.get("data", [])
    if not rows:
        raise OratsHistHTTPError(
            f"ORATS /tickers returned empty data for {ticker}"
        )
    return dict(rows[0])


def _fetch_orats_cores_live(
    ticker: str,
    *,
    token: str,
) -> dict[str, Any]:
    """Fetch live ORATS /cores record for ``ticker``.

    Returns the first row of the ``data`` list.
    Raises OratsHistHTTPError on failure or absent data.
    """
    with httpx.Client(
        base_url=ORATS_BASE_URL,
        timeout=10.0,
        headers={"Accept": "application/json"},
    ) as http:
        payload = _get_with_retry(
            http,
            _LIVE_CORES_ENDPOINT,
            {"token": token, "ticker": ticker},
        )
    rows: list[dict[str, Any]] = payload.get("data", [])
    if not rows:
        raise OratsHistHTTPError(
            f"ORATS /cores returned empty data for {ticker}"
        )
    return dict(rows[0])


def _fetch_orats_dailies(
    ticker: str,
    *,
    token: str,
    lookback_days: int = _DAILIES_LOOKBACK_CALENDAR_DAYS,
    as_of: date,
) -> list[float]:
    """Fetch recent ORATS /hist/dailies closes for ``ticker``.

    Returns a list of closing prices sorted oldest-first.  Used to compute
    realized_vol_5d and spy_logret_lag1.

    Args:
        ticker: Ticker symbol (e.g. "SPY").
        token: ORATS API token.
        lookback_days: Number of calendar days to look back.
        as_of: The reference date (typically today's date in ET).

    Returns:
        List of floats (close prices), oldest first.  May be empty if ORATS
        returns no data (e.g. on a holiday weekend with no recent bars).
    """
    end_dt = as_of
    start_dt = as_of - timedelta(days=lookback_days)

    with httpx.Client(
        base_url=ORATS_BASE_URL,
        timeout=15.0,
        headers={"Accept": "application/json"},
    ) as http:
        payload = _get_with_retry(
            http,
            _HIST_DAILIES_ENDPOINT,
            {
                "token": token,
                "ticker": ticker,
                "startDate": start_dt.isoformat(),
                "endDate": end_dt.isoformat(),
            },
        )

    rows: list[dict[str, Any]] = payload.get("data", [])
    closes: list[float] = []
    for row in sorted(rows, key=lambda r: str(r.get("tradeDate", ""))):
        raw = row.get("clsPx")
        if raw is not None:
            try:
                v = float(raw)
                if v > 0:
                    closes.append(v)
            except (ValueError, TypeError):
                pass
    return closes


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def build_market_state(
    as_of: datetime,
    *,
    orats_client: Any | None = None,
    uw_client: UwClient | None = None,
    aws_profile: str | None = "optionsrr",
) -> MarketState:
    """Construct a MarketState v1.1.0 snapshot from live ORATS + UW feeds.

    Field sources (operators read this when feeds break):

        | MarketState field    | Source                                                    |
        |----------------------|-----------------------------------------------------------|
        | as_of                | caller-supplied (UTC datetime)                            |
        | session              | _classify_session(as_of) — US/Eastern, holiday-aware      |
        | spx_last             | ORATS live /tickers (stockPrice for "SPX" index)          |
        | vix_last             | ORATS live /tickers (stockPrice for "VIX" index)          |
        | realized_vol_5d      | rolling 5d realized vol from ORATS /hist/dailies (SPY)    |
        | is_holiday           | _NYSE_HOLIDAYS_2026_2030 lookup                           |
        | spy_logret_lag1      | log(close_t/close_t-1) from ORATS /hist/dailies (SPY)     |
        | vix_slope            | (iv90d - iv30d) / iv30d from ORATS live /cores (VIX)      |
        | gex_total            | UW /api/stock/{ticker}/spot-exposures/strike (SPY)        |
        | gex_cp_ratio         | call gamma / total |gamma| from same UW payload            |
        | gex_available        | True iff gex_total + gex_cp_ratio both populated           |
        | vix_slope_available  | True iff vix_slope populated                              |

    Args:
        as_of: UTC-aware snapshot timestamp.
        orats_client: Optional ORATS client override for dependency injection
            in tests.  If None, fresh HTTP calls are made using the token
            resolved via the standard hybrid order (AWS SM → env → .env).
        uw_client: Optional UW client override for dependency injection.
            If None, a UwClient is constructed lazily with the GEX endpoint
            allow-listed.
        aws_profile: AWS profile name for token resolution.  Defaults to
            ``"optionsrr"``.

    Returns:
        A frozen MarketState v1.1.0 instance.

    Raises:
        ValueError: if VIX is zero or missing (mandatory field).
    """
    if as_of.tzinfo is None:
        raise ValueError("as_of must be timezone-aware (UTC)")

    # --- resolve session + holiday -------------------------------------------
    as_of_utc = as_of.astimezone(UTC)
    as_of_et_date = _et_date(as_of_utc)

    is_holiday = _is_nyse_holiday(as_of_et_date)
    session_label = _classify_session(as_of_utc)

    # Resolve ORATS token only when the live HTTP path is needed.
    # Tests inject orats_client directly and must not require a real token.
    orats_token: str = resolve_orats_token() if orats_client is None else ""

    # --- SPX / VIX last (ORATS /tickers) ------------------------------------
    spx_last: Decimal
    vix_last: Decimal

    if orats_client is not None:
        # Test injection path: orats_client is a mock with .tickers_quote(ticker).
        spx_row = orats_client.tickers_quote("SPX")
        vix_row = orats_client.tickers_quote("VIX")
    else:
        spx_row = _fetch_orats_live("SPX", token=orats_token)
        vix_row = _fetch_orats_live("VIX", token=orats_token)

    spx_price_raw = spx_row.get("stockPrice")
    if spx_price_raw is None:
        spx_price_raw = spx_row.get("spotPrice")
    vix_price_raw = vix_row.get("stockPrice")
    if vix_price_raw is None:
        vix_price_raw = vix_row.get("spotPrice")

    if spx_price_raw is None:
        raise ValueError("ORATS /tickers returned no stockPrice for SPX")
    spx_last = Decimal(str(spx_price_raw))

    if vix_price_raw is None:
        raise ValueError("ORATS /tickers returned no stockPrice for VIX")
    vix_val = Decimal(str(vix_price_raw))
    if vix_val == 0:
        raise ValueError(
            f"ORATS /tickers returned VIX=0 — VIX is mandatory; "
            f"check ORATS feed health (raw={vix_price_raw!r})"
        )
    vix_last = vix_val

    # --- SPY daily bars: realized_vol_5d + spy_logret_lag1 ------------------
    if orats_client is not None:
        spy_closes = orats_client.dailies_closes("SPY")
    else:
        spy_closes = _fetch_orats_dailies(
            "SPY", token=orats_token, as_of=as_of_et_date
        )

    realized_vol_5d = _realized_vol_5d(spy_closes)
    if not math.isfinite(realized_vol_5d):
        logger.warning(
            "realized_vol_5d is non-finite (closes=%d available) — using 0.0 fallback",
            len(spy_closes),
        )
        realized_vol_5d = 0.0

    lag1 = _spy_logret_lag1(spy_closes)

    # --- VIX slope (ORATS /cores) -------------------------------------------
    vix_slope: float | None = None
    vix_slope_available: bool = False

    try:
        if orats_client is not None:
            cores_row = orats_client.cores_quote("VIX")
        else:
            cores_row = _fetch_orats_cores_live("VIX", token=orats_token)

        # ORATS /cores returns iv30d and iv90d in percent units (0-100).
        # Divide by 100 to get decimal IV for the slope formula.
        iv30d_raw = cores_row.get("iv30d")
        iv90d_raw = cores_row.get("iv90d")

        iv30d: float | None = float(iv30d_raw) / 100.0 if iv30d_raw is not None else None
        iv90d: float | None = float(iv90d_raw) / 100.0 if iv90d_raw is not None else None

        slope = _pull_vix_slope(iv30d, iv90d)
        if slope is not None and math.isfinite(slope):
            vix_slope = slope
            vix_slope_available = True
        else:
            logger.warning(
                "VIX slope not finite (iv30d=%s iv90d=%s) — vix_slope_available=False",
                iv30d,
                iv90d,
            )
    except Exception as exc:
        logger.warning(
            "ORATS /cores fetch failed for VIX slope: %s — vix_slope_available=False", exc
        )

    # --- GEX from UW --------------------------------------------------------
    gex_total: float | None = None
    gex_cp_ratio: float | None = None
    gex_available: bool = False

    try:
        if uw_client is None:
            uw_token = resolve_uw_token()
            uw_client = UwClient(
                token=uw_token,
                allowed_endpoints=["/api/stock/{ticker}/spot-exposures/strike"],
                sleeve="market_state_producer",
            )
        gt, gcr = _pull_gex(uw_client)
        if gt is not None and gcr is not None:
            gex_total = gt
            gex_cp_ratio = gcr
            gex_available = True
        else:
            logger.warning("GEX degraded (None returned) — gex_available=False")
    except Exception as exc:
        logger.warning("UW GEX fetch raised: %s — gex_available=False", exc)

    return MarketState(
        as_of=as_of_utc,
        session=session_label,  # type: ignore[arg-type]
        spx_last=spx_last,
        vix_last=vix_last,
        realized_vol_5d=realized_vol_5d,
        is_holiday=is_holiday,
        spy_logret_lag1=lag1,
        vix_slope=vix_slope,
        gex_total=gex_total,
        gex_cp_ratio=gex_cp_ratio,
        vix_slope_available=vix_slope_available,
        gex_available=gex_available,
    )


def _et_date(as_of_utc: datetime) -> date:
    """Return the US/Eastern calendar date for ``as_of_utc``.

    Uses the same DST approximation as ``_classify_session``.
    """
    year = as_of_utc.year
    dst_start = _nth_weekday_of_month(year, 3, 6, 2)
    dst_end = _nth_weekday_of_month(year, 11, 6, 1)
    dst_start_utc = datetime(year, dst_start.month, dst_start.day, 7, 0, 0, tzinfo=UTC)
    dst_end_utc = datetime(year, dst_end.month, dst_end.day, 6, 0, 0, tzinfo=UTC)

    if dst_start_utc <= as_of_utc < dst_end_utc:
        offset_hours = -4
    else:
        offset_hours = -5

    et_naive = as_of_utc.replace(tzinfo=None) + timedelta(hours=offset_hours)
    return et_naive.date()
