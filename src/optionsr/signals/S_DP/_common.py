"""Shared helpers for S-DP feature compute functions.

UW returns ``/api/darkpool/{ticker}`` prints with numeric fields as
decimal strings (``price``, ``premium``, ``nbbo_ask``, ``nbbo_bid``)
and counts as ints (``size``, ``volume``, ``nbbo_ask_quantity``,
``nbbo_bid_quantity``).  Notably the payload has NO buy/sell flag -
side is inferred here from the print price relative to the NBBO at the
time of execution.

Side inference rule (NBBO-edge classification):
    * ``price >= nbbo_ask``  -> buyer-initiated  (label "buy")
    * ``price <= nbbo_bid``  -> seller-initiated (label "sell")
    * otherwise              -> at the mid       (label "mid")

This is the standard Lee-Ready-style classifier specialised to dark
prints, where there is no exchange tape direction to fall back on.
Cancelled prints are dropped.

§13 pitfall mapping for the compute layer:
  * #2 (retail vs institutional flow): N/A - dark prints are typically
    institutional by venue; sleeve does not segment further.
  * #4 (dark pool as a primary signal): APPLIES AT STRATEGY.  The
    feature here is a stationary ratio in [-1, 1]; using it as a
    standalone trigger without confirmation is the antipattern, not
    the computation.
  * #7 (never mix horizons): APPLIES.  Each helper consumes a single
    payload (one pull = one window) - no cross-day blending.

Manual citations:
  * §12 (the 18 OptionsRR Signal Features)
  * Appendix E (UW field-name -> feature mapping for f12)
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

__all__ = [
    "extract_rows",
    "rows_to_frame",
    "infer_side",
    "imbalance_ratio",
    "F_TIME",
    "F_PRICE",
    "F_SIZE",
    "F_PREMIUM",
    "F_NBBO_BID",
    "F_NBBO_ASK",
    "F_CANCELED",
    "F_SIDE",
]

# Field names from the live UW /api/darkpool/{ticker} response
# (verified live, May 17 2026).
F_TIME = "executed_at"
F_PRICE = "price"
F_SIZE = "size"
F_PREMIUM = "premium"
F_NBBO_BID = "nbbo_bid"
F_NBBO_ASK = "nbbo_ask"
F_CANCELED = "canceled"
# Derived column inserted by rows_to_frame.
F_SIDE = "side"


def extract_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the list under ``payload['data']`` or raise ValueError."""
    if "data" not in payload:
        raise ValueError(
            f"UW payload missing 'data' key; got keys={sorted(payload)}"
        )
    rows = payload["data"]
    if not isinstance(rows, list):
        raise ValueError(
            f"UW payload['data'] must be a list, got {type(rows).__name__}"
        )
    return rows


def infer_side(price: float, nbbo_bid: float, nbbo_ask: float) -> str:
    """Classify a single print as ``"buy"``, ``"sell"``, or ``"mid"``.

    NaN NBBO bounds collapse the print to ``"mid"`` - we cannot make a
    directional call without a quote.
    """
    if math.isnan(price) or math.isnan(nbbo_bid) or math.isnan(nbbo_ask):
        return "mid"
    if price >= nbbo_ask:
        return "buy"
    if price <= nbbo_bid:
        return "sell"
    return "mid"


def rows_to_frame(payload: dict[str, Any]) -> pd.DataFrame:
    """Return a typed, time-sorted DataFrame of dark-pool prints.

    Filters out cancelled prints up front.  Adds a derived ``side``
    column (``"buy"`` / ``"sell"`` / ``"mid"``) using
    :func:`infer_side`.

    Columns:
        * ``executed_at`` (datetime64[ns, UTC])
        * ``price``, ``premium``, ``nbbo_bid``, ``nbbo_ask`` (float)
        * ``size`` (Int64)
        * ``canceled`` (bool)
        * ``side`` (str)

    Missing rows raise ValueError; missing fields within a row raise
    KeyError.
    """
    rows = extract_rows(payload)
    if not rows:
        raise ValueError("UW payload['data'] is empty - no prints to read")

    frame = pd.DataFrame(rows)

    required = {F_TIME, F_PRICE, F_SIZE, F_PREMIUM, F_NBBO_BID, F_NBBO_ASK}
    missing = required - set(frame.columns)
    if missing:
        raise KeyError(
            f"UW /api/darkpool/{{ticker}} rows missing fields: {sorted(missing)}; "
            f"got={sorted(frame.columns)[:20]}"
        )

    # ``canceled`` is optional in older payloads; default to False.
    if F_CANCELED not in frame.columns:
        frame[F_CANCELED] = False
    else:
        frame[F_CANCELED] = frame[F_CANCELED].astype(bool)

    frame[F_TIME] = pd.to_datetime(frame[F_TIME], utc=True)
    for col in (F_PRICE, F_PREMIUM, F_NBBO_BID, F_NBBO_ASK):
        frame[col] = frame[col].astype(float)
    frame[F_SIZE] = frame[F_SIZE].astype("Int64")

    # Drop cancelled prints - they did not actually clear.
    frame = frame.loc[~frame[F_CANCELED]].copy()

    frame[F_SIDE] = [
        infer_side(p, b, a)
        for p, b, a in zip(
            frame[F_PRICE].tolist(),
            frame[F_NBBO_BID].tolist(),
            frame[F_NBBO_ASK].tolist(),
            strict=True,
        )
    ]

    return frame.sort_values(F_TIME).reset_index(drop=True)


def imbalance_ratio(frame: pd.DataFrame) -> float:
    """Return ``(buy_volume - sell_volume) / total_volume`` over a frame.

    Volume is the ``size`` field summed by inferred ``side``.  Returns
    NaN when total volume is zero (e.g. an entire frame of cancelled
    prints, or an empty post-filter frame).

    The ratio lies in ``[-1, 1]``:
        * +1 -> all volume printed at or above the ask (pure buying)
        * -1 -> all volume printed at or below the bid (pure selling)
        *  0 -> equal buy- and sell-classified volume (or all at mid)
    """
    if frame.empty:
        return math.nan

    # Pandas sum-on-Int64 returns Int64; cast to plain float for math.
    sizes = frame[F_SIZE].astype("Int64")
    buy = float(sizes.loc[frame[F_SIDE] == "buy"].sum())
    sell = float(sizes.loc[frame[F_SIDE] == "sell"].sum())
    total = float(sizes.sum())
    if total == 0.0:
        return math.nan
    return (buy - sell) / total
