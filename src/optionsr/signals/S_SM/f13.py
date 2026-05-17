"""f13 - ``congress_leader_signal`` - lagged aggregate of top-N leader trades.

Manual references:
  * §12 row f13: ``UW /congress/recent-trades congress_leader_signal``.
  * Appendix E ``/api/congress/recent-trades`` fields
    ``transaction_date``, ``reported_date``, ``ticker``,
    ``transaction_type``, ``amount`` / ``amounts``, ``member_name``.
  * Card: ``feature_registry/cards/f13.yaml``
    (stationarity=non_stationary, timeframe=1d, scope=ALL_40_UNIVERSE).

Pitfall mapping (§13):
  * #3 (politician trades as entry triggers)   APPLIES.  We refuse to
    consume any trade whose ``reported_date`` is within
    ``STOCK_ACT_LAG_DAYS`` (45) calendar days of ``as_of``.  The
    feature is then **confirmation-only** at the strategy layer; the
    strategy sleeve must not use it as a primary trigger (the manual
    classifies S-SM as a "fundamental quality filter" / confirmation
    signal).
  * #7 (never mix horizons)                    APPLIES.  Single
    ``as_of`` snapshot, single ticker, single ``window_days`` window.

Definition::

    f13(ticker, as_of) =
        sum_{trade in window}  ( txn_sign(trade) * amount_dollars(trade) )

where the window is the most recent ``window_days`` of *lag-respecting*
trades (i.e. ``reported_date <= as_of - 45 days``) by the top-N most
active members in the payload, filtered to ``ticker``.

Sign convention:
  * Positive -> net lagged buying by top members (bullish confirmation).
  * Negative -> net lagged selling by top members (bearish confirmation).
  * Zero     -> no qualifying trades in the window.

Output:
  float - net signed dollar notional.  Returns ``0.0`` when no
  qualifying trades exist (the absence of leader interest is a real,
  stationary reading, distinct from "data was missing").  Returns NaN
  only if the payload itself is malformed.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from optionsr.signals.S_SM._common import (
    F_DOLLARS,
    F_REPORTED_DATE,
    F_SIGN,
    F_TICKER,
    STOCK_ACT_LAG_DAYS,
    apply_stock_act_lag,
    normalise_as_of,
    rows_to_frame,
    select_top_leaders,
)

__all__ = ["compute"]

DEFAULT_WINDOW_DAYS = 90
DEFAULT_TOP_N = 10


def compute(
    payload: dict[str, Any],
    *,
    ticker: str,
    as_of: date | datetime | str,
    window_days: int = DEFAULT_WINDOW_DAYS,
    top_n: int = DEFAULT_TOP_N,
    lag_days: int = STOCK_ACT_LAG_DAYS,
) -> float:
    """Return f13 for ``ticker`` evaluated at ``as_of``.

    ``as_of``      - the date the feature is being read on.
    ``window_days``- look-back window for qualifying trades.
    ``top_n``      - aggregate over the top-N most active members in
                     the payload (measured by raw count).
    ``lag_days``   - STOCK Act floor; default 45 per pitfall #3.

    See module docstring for the definition.
    """
    as_of_d = normalise_as_of(as_of)
    frame = rows_to_frame(payload)
    if frame.empty:
        return 0.0

    # Pitfall #3: drop any trade whose reported_date is too recent.
    frame = apply_stock_act_lag(frame, as_of=as_of_d, lag_days=lag_days)
    if frame.empty:
        return 0.0

    # Restrict to the requested look-back window using reported_date,
    # which is the field we lagged against.  This keeps the horizon
    # explicit and consistent with the pitfall-#3 cut.
    from datetime import timedelta

    earliest = as_of_d - timedelta(days=window_days + lag_days)
    frame = frame.loc[frame[F_REPORTED_DATE] >= earliest].reset_index(drop=True)
    if frame.empty:
        return 0.0

    frame = select_top_leaders(frame, top_n=top_n)
    if frame.empty:
        return 0.0

    frame = frame.loc[frame[F_TICKER] == str(ticker).upper()].reset_index(drop=True)
    if frame.empty:
        return 0.0

    signed = frame[F_SIGN].astype(float) * frame[F_DOLLARS].fillna(0.0).astype(float)
    return float(signed.sum())
