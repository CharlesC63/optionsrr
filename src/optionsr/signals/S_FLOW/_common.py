"""Shared helpers for the S-FLOW feature compute functions (f8, f9).

UW returns ``/api/option-trades/flow-alerts`` as a list of rule-based
**aggregated alerts** (not a raw trade tape).  Each alert row carries:

  * ``created_at`` - ISO 8601 UTC timestamp at which the alert was
    published.  This is the only field that satisfies the look-ahead
    contract (the alert's constituent trades may have happened minutes
    earlier; ``end_time`` is the *trade* timestamp and would leak
    future info into a backtest).
  * ``ticker`` - underlying symbol.
  * ``total_premium``        - decimal-string dollar premium of the alert.
  * ``total_ask_side_prem``  - dollar premium of constituent fills near
    the offer (aggressive-buy lean).
  * ``total_bid_side_prem``  - dollar premium of constituent fills near
    the bid (aggressive-sell lean).

The redefinition (PR-E) collapses the original ``ask_perc - bid_perc``
per-trade weight to the difference of the pre-split premium totals::

    (ask_perc - bid_perc) * premium
        == (total_ask_side_prem / total_premium
            - total_bid_side_prem / total_premium) * total_premium
        == total_ask_side_prem - total_bid_side_prem

which is what :func:`filter_alerts` computes as ``signed_imbalance``.

UW returns ``/api/stock/{ticker}/spot-exposures`` as one row per minute
with fields ``start_time`` (minute-aligned ISO 8601 UTC), ``ticker``,
``price`` (decimal string), and the various greek exposures.
:func:`parse_spot_series` keeps only the minute -> price mapping for
f9's dP regression.

Bucket-edge convention (locked in PR-E):

  * Alert retained iff ``as_of - lookback <= created_at <= as_of``
    (both edges INCLUSIVE).
  * Alert is bucketed to ``floor(created_at, '1min')`` UTC.
  * For f9 a bucket needs BOTH ``spot[b]`` and ``spot[b + 1min]``
    present; buckets missing either spot are SKIPPED (not zero-filled,
    not counted toward N or var/cov).

Timezone discipline: every timestamp is parsed via
:func:`_parse_iso_utc` which raises on naive datetimes; ``as_of`` is
checked via :func:`require_tz_aware`.

§13 pitfall mapping for the compute layer:

  * #1 (no look-ahead): APPLIES_HARD_GUARD via ``created_at`` cutoff.
  * #2 (flow filters):  APPLIES.  The ``total_premium > 0`` filter
    drops zero-premium alert rows (which UW occasionally emits when a
    rule clusters a chain that nets to zero) so they do not contribute
    a bogus 1-min bucket to f9.
  * #7 (never mix horizons): APPLIES.  Single ``as_of`` snapshot;
    f8/f9 do not stitch across as_of windows.
"""

from __future__ import annotations

import datetime as dt
import math
from typing import Any

__all__ = [
    "ALERT_TS_FIELD",
    "ALERT_TICKER_FIELD",
    "ALERT_TOTAL_PREMIUM_FIELD",
    "ALERT_ASK_SIDE_PREM_FIELD",
    "ALERT_BID_SIDE_PREM_FIELD",
    "SPOT_START_TIME_FIELD",
    "SPOT_TICKER_FIELD",
    "SPOT_PRICE_FIELD",
    "DEFAULT_LOOKBACK",
    "BUCKET_SIZE",
    "extract_rows",
    "parse_iso_utc",
    "require_tz_aware",
    "floor_to_minute",
    "filter_alerts",
    "aggregate_buckets",
    "parse_spot_series",
]

# --- field names ----------------------------------------------------------
ALERT_TS_FIELD = "created_at"
ALERT_TICKER_FIELD = "ticker"
ALERT_TOTAL_PREMIUM_FIELD = "total_premium"
ALERT_ASK_SIDE_PREM_FIELD = "total_ask_side_prem"
ALERT_BID_SIDE_PREM_FIELD = "total_bid_side_prem"

SPOT_START_TIME_FIELD = "start_time"
SPOT_TICKER_FIELD = "ticker"
SPOT_PRICE_FIELD = "price"

# --- defaults -------------------------------------------------------------
DEFAULT_LOOKBACK: dt.timedelta = dt.timedelta(minutes=30)
BUCKET_SIZE: dt.timedelta = dt.timedelta(minutes=1)


def extract_rows(payload: dict[str, Any], key: str = "data") -> list[dict[str, Any]]:
    """Return ``payload[key]`` as a list, or raise ValueError."""
    if key not in payload:
        raise ValueError(f"UW payload missing {key!r} key; got keys={sorted(payload)}")
    rows = payload[key]
    if not isinstance(rows, list):
        raise ValueError(f"UW payload[{key!r}] must be a list, got {type(rows).__name__}")
    return rows


def parse_iso_utc(value: str) -> dt.datetime:
    """Parse an ISO 8601 string to a tz-aware UTC datetime.

    Accepts both trailing ``Z`` and explicit ``+HH:MM`` offsets.  Raises
    ``ValueError`` on naive input - this is the timezone-discipline
    guarantee the rest of the sleeve relies on.
    """
    if not isinstance(value, str):
        raise TypeError(f"expected ISO 8601 string, got {type(value).__name__}: {value!r}")
    normalised = value.replace("Z", "+00:00")
    parsed = dt.datetime.fromisoformat(normalised)
    if parsed.tzinfo is None or parsed.tzinfo.utcoffset(parsed) is None:
        raise ValueError(f"timestamp must be tz-aware: {value!r}")
    return parsed.astimezone(dt.UTC)


def require_tz_aware(t: dt.datetime, name: str = "as_of") -> dt.datetime:
    """Return ``t`` converted to UTC, or raise if naive."""
    if t.tzinfo is None or t.tzinfo.utcoffset(t) is None:
        raise ValueError(f"{name} must be tz-aware; got naive datetime {t!r}")
    return t.astimezone(dt.UTC)


def floor_to_minute(t: dt.datetime) -> dt.datetime:
    """Return ``t`` rounded down to the start of its minute."""
    return t.replace(second=0, microsecond=0)


def _coerce_float(value: Any) -> float | None:
    """Parse UW's decimal-string money fields to float.  Returns None on failure."""
    if value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(out):
        return None
    return out


def filter_alerts(
    rows: list[dict[str, Any]],
    *,
    ticker: str,
    as_of: dt.datetime,
    lookback: dt.timedelta = DEFAULT_LOOKBACK,
) -> list[dict[str, Any]]:
    """Return alerts retained for f8/f9 with normalised fields.

    Each retained dict has:
        * ``created_at``         (tz-aware UTC datetime)
        * ``ticker``             (uppercased str)
        * ``total_premium``      (float)
        * ``total_ask_side_prem``(float)
        * ``total_bid_side_prem``(float)
        * ``signed_imbalance``   (= ask - bid; float)

    Filters applied (in order):
        1. ``row[ticker] == ticker`` (case-insensitive).
        2. ``created_at`` parses to a tz-aware UTC datetime.
        3. ``as_of - lookback <= created_at <= as_of`` (both INCLUSIVE).
        4. ``total_premium > 0`` (drops zero-premium alerts).
    """
    as_of_utc = require_tz_aware(as_of, "as_of")
    earliest = as_of_utc - lookback
    ticker_u = str(ticker).upper()

    retained: list[dict[str, Any]] = []
    for row in rows:
        row_ticker = row.get(ALERT_TICKER_FIELD)
        if row_ticker is None or str(row_ticker).upper() != ticker_u:
            continue

        ts_raw = row.get(ALERT_TS_FIELD)
        if ts_raw is None:
            continue
        try:
            created = parse_iso_utc(ts_raw)
        except (TypeError, ValueError):
            continue

        if created < earliest or created > as_of_utc:
            continue

        prem = _coerce_float(row.get(ALERT_TOTAL_PREMIUM_FIELD))
        if prem is None or prem <= 0.0:
            continue
        ask = _coerce_float(row.get(ALERT_ASK_SIDE_PREM_FIELD)) or 0.0
        bid = _coerce_float(row.get(ALERT_BID_SIDE_PREM_FIELD)) or 0.0

        retained.append(
            {
                "created_at": created,
                "ticker": ticker_u,
                "total_premium": prem,
                "total_ask_side_prem": ask,
                "total_bid_side_prem": bid,
                "signed_imbalance": ask - bid,
            }
        )
    return retained


def aggregate_buckets(
    alerts: list[dict[str, Any]],
) -> dict[dt.datetime, tuple[float, float]]:
    """Sum (signed_imbalance, total_premium) into 1-min buckets.

    Returns ``{bucket_start_dt -> (signed_flow_sum, total_premium_sum)}``
    keyed by the UTC minute floor.
    """
    buckets: dict[dt.datetime, tuple[float, float]] = {}
    for a in alerts:
        key = floor_to_minute(a["created_at"])
        sf, tp = buckets.get(key, (0.0, 0.0))
        buckets[key] = (
            sf + float(a["signed_imbalance"]),
            tp + float(a["total_premium"]),
        )
    return buckets


def parse_spot_series(payload: dict[str, Any], *, ticker: str) -> dict[dt.datetime, float]:
    """Return ``{minute_start_dt -> price}`` from a spot-exposures payload.

    Rows whose ``ticker`` mismatches are dropped (defensive; the UW
    endpoint is keyed by ticker but the payload still echoes it).  Rows
    whose ``start_time`` is unparseable or whose ``price`` does not
    coerce to float are silently skipped - we never want a single
    malformed minute to break the whole f9 compute.

    Sub-cent precision (e.g. ``"599.5001"``) is preserved by the
    ``float`` parse; this is exercised by a dedicated unit test.
    """
    rows = extract_rows(payload)
    ticker_u = str(ticker).upper()
    out: dict[dt.datetime, float] = {}
    for row in rows:
        row_ticker = row.get(SPOT_TICKER_FIELD)
        if row_ticker is not None and str(row_ticker).upper() != ticker_u:
            continue
        ts_raw = row.get(SPOT_START_TIME_FIELD)
        if ts_raw is None:
            continue
        try:
            t = parse_iso_utc(ts_raw)
        except (TypeError, ValueError):
            continue
        price = _coerce_float(row.get(SPOT_PRICE_FIELD))
        if price is None:
            continue
        out[floor_to_minute(t)] = price
    return out
