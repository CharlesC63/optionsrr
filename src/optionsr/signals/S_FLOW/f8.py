"""f8 - ``aggressive_flow`` - alert-weighted signed-premium imbalance.

Manual references:
  * §12 row f8: ``UW /option-trades/flow-alerts aggressive_flow``.
  * Appendix E ``/api/option-trades/flow-alerts`` fields
    ``created_at``, ``ticker``, ``total_premium``,
    ``total_ask_side_prem``, ``total_bid_side_prem``.
  * Card: ``feature_registry/cards/f8.yaml``.
  * Handoff: ``docs/handoffs/PR-E.md`` Part 1 (redefinition section).

Pitfall mapping (§13):
  * #1 (look-ahead) APPLIES_HARD_GUARD via ``created_at`` cutoff in
    :func:`filter_alerts`.  We index by alert publication time, not by
    constituent-trade ``end_time`` - the latter would leak future info
    when an alert clusters trades that fired 30+ min before publication.
  * #2 (flow filters) APPLIES.  ``total_premium > 0`` drops zero-premium
    rule firings.
  * #7 (never mix horizons) APPLIES.  Single ``as_of`` snapshot, single
    ticker, single ``lookback`` window.

Definition::

    f8(ticker, as_of) =
        sum_a (a.total_ask_side_prem - a.total_bid_side_prem)
        / sum_a a.total_premium

over alerts ``a`` satisfying:
  * ``a.ticker == ticker``                                  (case-insens)
  * ``as_of - lookback <= a.created_at <= as_of``           (both INCLUSIVE)
  * ``a.total_premium > 0``

The numerator is algebraically equivalent to
``sum_a (ask_perc_a - bid_perc_a) * premium_a`` but avoids the divide
by computing the pre-split premium difference directly (UW returns
``total_ask_side_prem`` and ``total_bid_side_prem`` already in dollars).

Output:
  ``float`` - bounded in ``[-1.0, +1.0]``.  Returns ``0.0`` when no
  qualifying alert exists (empty payload, all alerts outside window,
  all alerts filtered by ``total_premium > 0``) - that is the natural
  neutral reading, distinct from ``nan`` which would indicate a data
  failure.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from optionsr.signals.S_FLOW._common import (
    DEFAULT_LOOKBACK,
    extract_rows,
    filter_alerts,
)

__all__ = ["compute"]


def compute(
    payload: dict[str, Any],
    *,
    ticker: str,
    as_of: dt.datetime,
    lookback: dt.timedelta = DEFAULT_LOOKBACK,
) -> float:
    """Return f8 for ``ticker`` evaluated at ``as_of``.

    See module docstring for the definition.  ``as_of`` must be tz-aware
    (``ValueError`` otherwise).
    """
    rows = extract_rows(payload)
    alerts = filter_alerts(rows, ticker=ticker, as_of=as_of, lookback=lookback)
    if not alerts:
        return 0.0
    num = sum(a["signed_imbalance"] for a in alerts)
    den = sum(a["total_premium"] for a in alerts)
    if den <= 0.0:
        return 0.0
    return float(num / den)
