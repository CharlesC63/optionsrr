"""Shared helpers for S-NETP feature compute functions (f10, f11).

UW returns numeric premium fields as decimal strings (per the
``/api/stock/{ticker}/net-prem-ticks`` schema).  These helpers normalise
the payload into a sorted, typed pandas DataFrame ready for rolling
computations.

§13 pitfall mapping for the compute layer:
  * #2 (retail vs institutional flow): N/A here - the endpoint is the
    Net Premium Tick aggregation, which is already a side-classified
    series (call/put x ask/bid).  Filtering is the caller's job.
  * #7 (never mix horizons): APPLIES.  Every helper takes an explicit
    window or a single trading date - no cross-day blending.

Manual citations:
  * §12 (the 18 OptionsRR Signal Features)
  * Appendix E (UW field-name → feature mapping for f10, f11)
"""

from __future__ import annotations

from typing import Any

import pandas as pd

__all__ = [
    "extract_rows",
    "rows_to_frame",
    "net_premium_series",
    "pcr_session",
    "F_DATE",
    "F_TIME",
    "F_NCP",
    "F_NPP",
    "F_CV",
    "F_PV",
]

# Field names from the UW /net-prem-ticks docs (verified live, May 17 2026).
F_DATE = "date"
F_TIME = "tape_time"
F_NCP = "net_call_premium"
F_NPP = "net_put_premium"
F_CV = "call_volume"
F_PV = "put_volume"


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


def rows_to_frame(payload: dict[str, Any]) -> pd.DataFrame:
    """Return a typed, time-sorted DataFrame from ``payload['data']``.

    Columns:
        * ``tape_time`` (datetime64[ns, UTC])
        * ``date``      (date)
        * ``net_call_premium``, ``net_put_premium`` (float)
        * ``call_volume``, ``put_volume``           (Int64)

    Missing rows raise ValueError; missing fields within a row raise
    KeyError - that signals an upstream schema drift, not data
    sparsity, and the caller must decide what to do about it.
    """
    rows = extract_rows(payload)
    if not rows:
        raise ValueError("UW payload['data'] is empty - no ticks to read")

    frame = pd.DataFrame(rows)

    required = {F_TIME, F_DATE, F_NCP, F_NPP, F_CV, F_PV}
    missing = required - set(frame.columns)
    if missing:
        raise KeyError(
            f"UW /net-prem-ticks rows missing fields: {sorted(missing)}; "
            f"got={sorted(frame.columns)[:20]}"
        )

    frame[F_TIME] = pd.to_datetime(frame[F_TIME], utc=True)
    frame[F_DATE] = pd.to_datetime(frame[F_DATE]).dt.date
    for col in (F_NCP, F_NPP):
        frame[col] = frame[col].astype(float)
    for col in (F_CV, F_PV):
        frame[col] = frame[col].astype("Int64")

    return frame.sort_values(F_TIME).reset_index(drop=True)


def net_premium_series(frame: pd.DataFrame) -> pd.Series:
    """Return per-tick net premium: ``net_call_premium - net_put_premium``.

    Indexed by tick (positional); aligned with the input frame's order.
    """
    return frame[F_NCP] - frame[F_NPP]


def pcr_session(frame: pd.DataFrame, *, trade_date: Any) -> float:
    """Return the session-cumulative put/call volume ratio for ``trade_date``.

    PCR = sum(put_volume) / sum(call_volume) over the ticks whose ``date``
    equals ``trade_date``.  Returns NaN if the call sum is zero (no calls
    traded) or if no ticks for that date exist.
    """
    import math

    mask = frame[F_DATE] == trade_date
    sub = frame.loc[mask]
    if sub.empty:
        return math.nan
    call_sum = float(sub[F_CV].sum())
    put_sum = float(sub[F_PV].sum())
    if call_sum == 0.0:
        return math.nan
    return put_sum / call_sum
