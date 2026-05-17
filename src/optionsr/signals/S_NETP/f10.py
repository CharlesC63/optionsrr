"""f10 — ``net_premium_z`` — rolling z-score of net premium ticks.

Manual references:
  * §12 row f10: ``UW /net-prem-ticks net_premium_z over rolling window``.
  * Appendix E ``/net-prem-ticks`` fields ``net_call_premium``,
    ``net_put_premium`` (both decimal strings).
  * Card: ``feature_registry/cards/f10.yaml`` (stationarity=stationary,
    timeframe=5m).

Pitfall mapping (§13):
  * #2 (retail vs institutional flow)  N/A — UW already classifies
    side at the tick level; this feature is a directional aggregation,
    not a flow filter.
  * #5 (market-tide in calm regimes)   APPLIES at the strategy layer.
    A z-score near zero is a "calm" reading and must not be traded as
    a signal.
  * #7 (never mix horizons)            APPLIES.  We z-score the latest
    tick against the previous ``WINDOW`` ticks of *the same payload*
    only — never blend across pulls.

Inputs:
  payload: A dict from ``SNetpClient.net_prem_ticks(ticker)``.  Must
    have at least ``WINDOW`` tick rows.

Output:
  float — z-score of the most recent tick's net premium against the
  trailing window.  NaN if window is too short or std is zero.
"""

from __future__ import annotations

from typing import Any

from optionsr.signals.S_NETP._common import net_premium_series, rows_to_frame

__all__ = ["compute"]

WINDOW = 30  # ~5 minutes of 10s ticks; aligns with the f10 card timeframe.


def compute(payload: dict[str, Any], *, window: int = WINDOW) -> float:
    """Return ``zscore(np[-1] vs np[-window:])`` where np = call_prem - put_prem.

    The window is the trailing N ticks within the payload.  Callers
    requesting a different horizon should pull a payload long enough
    to cover it and pass ``window=`` explicitly — the function never
    decides the horizon for them.
    """
    import math

    frame = rows_to_frame(payload)
    series = net_premium_series(frame)
    if len(series) < window:
        return math.nan
    tail = series.iloc[-window:]
    mean = float(tail.mean())
    std = float(tail.std(ddof=1))
    if std == 0.0 or math.isnan(std):
        return math.nan
    return (float(series.iloc[-1]) - mean) / std
