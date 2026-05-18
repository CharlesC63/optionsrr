"""S-FLOW signal sleeve (PR-E).

Aggressive-flow signal sleeve over Unusual Whales
``/api/option-trades/flow-alerts`` (rule-aggregated alerts, NOT raw
trades) and ``/api/stock/{ticker}/spot-exposures`` (per-minute spot
price).

Feature roster (Manual §12; PR-E redefinitions):
    * f8 - ``aggressive_flow`` (alert-weighted signed-premium
                                imbalance over a 30-min lookback)
    * f9 - ``vwks``            (Kyle's-lambda slope of underlying
                                mid-quote change vs signed alert
                                premium, regressed on 1-min buckets)

LOCK-007: signal sleeve.  Imports from ``optionsr.data.uw`` and
``optionsr.io.per_ticker_writer`` only.  No ``sleeves.*`` import; no
other signal sleeve import; no broker / execution import.

§13 pitfall mapping (sleeve level):
  * #1 lookahead         APPLIES_HARD_GUARD via ``created_at`` cutoff.
  * #2 flow filters      APPLIES (premium > 0 guard).
  * #5 market-tide calm  APPLIES_AT_STRATEGY (regime sensitivity is a
                         strategy-layer concern).
  * #7 mix horizons      APPLIES (single ``as_of`` snapshot).
"""

from __future__ import annotations

from optionsr.signals.S_FLOW.client import ENDPOINTS, SFlowClient
from optionsr.signals.S_FLOW.features import (
    aggressive_flow,
    compute_and_write_aggressive_flow,
    compute_and_write_vwks,
    vwks,
)

__all__ = [
    "SFlowClient",
    "ENDPOINTS",
    "aggressive_flow",
    "vwks",
    "compute_and_write_aggressive_flow",
    "compute_and_write_vwks",
]
