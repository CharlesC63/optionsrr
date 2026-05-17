"""f12 - ``dp_imbalance`` - dark-pool directional imbalance ratio.

Manual references:
  * §12 row f12: ``UW /api/darkpool/{ticker} dp_imbalance ratio``.
  * Appendix E ``/api/darkpool/{ticker}`` fields ``price``, ``size``,
    ``nbbo_bid``, ``nbbo_ask``, ``canceled``.
  * Card: ``feature_registry/cards/f12.yaml``
    (stationarity=bounded, timeframe=1d, scope=ALL_40_UNIVERSE).

Pitfall mapping (§13):
  * #2 (retail vs institutional flow)  N/A - dark prints are venue-
    classified institutional flow by construction.
  * #4 (dark pool as a primary signal) APPLIES AT STRATEGY.  The
    feature is bounded and well-defined; the antipattern is wiring it
    to a trade trigger without independent confirmation.  The strategy
    sleeve - not this signal sleeve - must enforce that.
  * #7 (never mix horizons)            APPLIES.  Each call consumes a
    single payload; the caller chooses the pull window (typically the
    current trading day to align with the f12 card timeframe=1d).

Inputs:
  payload: A dict from ``SDpClient.darkpool(ticker)``.

Output:
  float - the ratio ``(buy_vol - sell_vol) / total_vol`` over all
  non-cancelled prints in the payload.  Range ``[-1, 1]``.  NaN if no
  prints remain after dropping cancelled rows, or if total volume is
  zero.
"""

from __future__ import annotations

from typing import Any

from optionsr.signals.S_DP._common import imbalance_ratio, rows_to_frame

__all__ = ["compute"]


def compute(payload: dict[str, Any]) -> float:
    """Return ``dp_imbalance`` over the prints in ``payload``.

    See module docstring for the side-inference rule and edge cases.
    """
    frame = rows_to_frame(payload)
    return imbalance_ratio(frame)
