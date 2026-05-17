"""f5d — ``earn_effect_norm`` — implied earnings move normalised by realised.

Manual references:
    * §12 row f5d: ``/summaries + /cores impliedEarningsMove /
      absAvgErnMv``.
    * Appendix E ``/summaries``: ``impliedEarningsMove``.
    * Appendix E ``/cores``: ``absAvgErnMv`` (average absolute earnings
      move from ``ernMv1..ernMv12``).
    * Card: ``feature_registry/cards/f5d.yaml``.

Pitfall mapping (§13):
    * #1 (never IV alone)   APPLIES.
    * #7 (never mix horizons) APPLIES — ``impliedEarningsMove`` is by
      construction the *next-earnings* move, and ``absAvgErnMv`` averages
      historical earnings moves on the same earnings-event horizon.
      Calling this on a non-earnings ticker (or far from earnings) yields
      NaN — that is correct behaviour.

Output semantics:
    1.0  => implied move = average realised move (priced fairly)
    >1.0 => implied richer than history (premium dear)
    <1.0 => implied cheaper than history (premium cheap)
    NaN  => no earnings within the implied window (off-cycle ticker)

NaN handling rationale:
    Outside an earnings window, ORATS returns ``impliedEarningsMove =
    None`` or ``0``.  The card declares this feature as ``stationary`` —
    NaN must not be silently coerced to a number.  Caller (the strategy
    sleeve) decides whether NaN means "no earnings signal" (default) or
    "treat as 1.0" (rare).
"""

from __future__ import annotations

import math
from typing import Any

from optionsr.signals.S_IV._common import first_row

__all__ = ["compute"]


def compute(
    summaries_payload: dict[str, Any],
    cores_payload: dict[str, Any],
) -> float:
    """Return ``impliedEarningsMove / absAvgErnMv``.

    Returns NaN when either field is missing/None/zero — see module
    docstring on NaN semantics.
    """
    summ = first_row(summaries_payload)
    core = first_row(cores_payload)

    implied = summ.get("impliedEarningsMove")
    realised = core.get("absAvgErnMv")
    if implied is None or realised is None:
        return math.nan
    try:
        implied_f = float(implied)
        realised_f = float(realised)
    except (TypeError, ValueError):
        return math.nan
    if realised_f == 0.0:
        return math.nan
    return implied_f / realised_f
