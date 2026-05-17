"""f11 — ``pcr_change`` — daily change in put/call volume ratio.

Manual references:
  * §12 row f11: ``UW /net-prem-ticks put/call ratio daily delta``.
  * Appendix E ``/net-prem-ticks`` fields ``put_volume``, ``call_volume``.
  * Card: ``feature_registry/cards/f11.yaml`` (stationarity=stationary,
    timeframe=5m).

Pitfall mapping (§13):
  * #2 (retail vs institutional flow)  N/A — the ratio is computed at
    the ticker-day level; flow filtering belongs at the strategy layer.
  * #6 (ignore decay)                  APPLIES at promotion (walk-forward).
  * #7 (never mix horizons)            APPLIES.  We use exactly two
    sessions — today and the prior session — and the caller passes
    them in via ``today`` / ``prior`` payloads.  No silent blending.

Inputs:
  today_payload: A UW ``/net-prem-ticks`` payload covering today's
    session (or whichever session you treat as "current").
  prior_payload: A UW ``/net-prem-ticks`` payload covering the prior
    session.  Required.
  trade_date / prior_date: optional explicit date filters.  If omitted,
    the helpers default to the *most recent* date in each payload.

Output:
  float — today PCR minus prior PCR.  NaN if either PCR is undefined
  (e.g. zero call volume in either session).
"""

from __future__ import annotations

import math
from typing import Any

from optionsr.signals.S_NETP._common import pcr_session, rows_to_frame

__all__ = ["compute"]


def _latest_date(frame: Any) -> Any:
    from optionsr.signals.S_NETP._common import F_DATE

    return frame[F_DATE].max()


def compute(
    today_payload: dict[str, Any],
    prior_payload: dict[str, Any],
    *,
    trade_date: Any = None,
    prior_date: Any = None,
) -> float:
    """Return ``pcr(today) - pcr(prior)``.

    Each PCR is computed within a single trading session.  Missing or
    undefined ratios yield NaN.
    """
    today_frame = rows_to_frame(today_payload)
    prior_frame = rows_to_frame(prior_payload)

    td = trade_date if trade_date is not None else _latest_date(today_frame)
    pd_ = prior_date if prior_date is not None else _latest_date(prior_frame)

    today = pcr_session(today_frame, trade_date=td)
    prior = pcr_session(prior_frame, trade_date=pd_)
    if math.isnan(today) or math.isnan(prior):
        return math.nan
    return today - prior
