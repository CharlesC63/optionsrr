"""f6 - ``gex_sign`` - categorical sign of total dealer gamma exposure.

Manual references:
  * §12 row f6: ``UW /spot-exposures/strike gex_sign``.
  * Appendix E ``/spot-exposures/strike`` fields ``strike``,
    ``call_gamma_oi``, ``put_gamma_oi`` (UW pre-signs the put leg).
  * Card: ``feature_registry/cards/f6.yaml``
    (stationarity=categorical, timeframe=15m, scope=ALL_40_UNIVERSE).

Pitfall mapping (§13):
  * #5 (market-tide on calm days)  APPLIES AT STRATEGY.  GEX sign is
    most informative when dealer positioning is stressed; the strategy
    sleeve must gate trades by regime, not this module.
  * #7 (never mix horizons)        APPLIES.  Each call consumes a
    single payload snapshot.  Caller chooses the pull cadence (15m
    aligns with the f6 card).

Sign convention:
  * +1 -> total net GEX > 0  (price-dampening: dealers long gamma)
  * -1 -> total net GEX < 0  (price-accelerating: dealers short gamma)
  *  0 -> exactly zero net GEX (rare in practice; treated as a
                                stationary boundary, not a signal)

Inputs:
  payload: A dict from ``SGexClient.spot_exposures(ticker)``.  Must
    have at least one strike row.

Output:
  int - sign of total net GEX across all strikes in the payload.
"""

from __future__ import annotations

from typing import Any

from optionsr.signals.S_GEX._common import net_gex_total, rows_to_frame

__all__ = ["compute"]


def compute(payload: dict[str, Any]) -> int:
    """Return ``sign(sum(call_gamma_oi + put_gamma_oi))``.

    Returns ``1`` for positive, ``-1`` for negative, ``0`` for exactly
    zero.  Raises ValueError on empty payload, KeyError on schema
    drift - both surface through ``rows_to_frame``.
    """
    frame = rows_to_frame(payload)
    total = net_gex_total(frame)
    if total > 0.0:
        return 1
    if total < 0.0:
        return -1
    return 0
