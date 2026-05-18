"""f9 - ``vwks`` - volume-weighted Kyle's-lambda slope on 1-min buckets.

Manual references:
  * §12 row f9: ``UW vwks``.
  * Appendix E ``/api/option-trades/flow-alerts`` and
    ``/api/stock/{ticker}/spot-exposures`` (the per-minute spot feed -
    each row carries ``start_time``, ``ticker``, and ``price``).
  * Card: ``feature_registry/cards/f9.yaml``.
  * Handoff: ``docs/handoffs/PR-E.md`` Part 1 (redefinition section).

Pitfall mapping (§13):
  * #1 (look-ahead)        APPLIES_HARD_GUARD via ``created_at`` cutoff.
  * #2 (flow filters)      APPLIES (premium > 0 guard).
  * #5 (market-tide calm)  APPLIES_AT_STRATEGY.  ``vwks`` is most
    informative in stress regimes; this module's job is to emit a
    stationary scalar, not to gate trading.
  * #7 (never mix horizons) APPLIES.  Single ``as_of`` snapshot.

Definition.  Bucket the same ``flow-alerts`` payload into 1-min
buckets by flooring ``created_at`` to the minute.  For each bucket
``b``::

    signed_flow[b] = Σ_{a in b} (a.total_ask_side_prem - a.total_bid_side_prem)
    dP[b]          = spot[b + 1min] - spot[b]

Then::

    f9 = cov(dP, signed_flow) / var(signed_flow)

using sample (``ddof=1``) statistics throughout (``numpy.cov`` default).
Note ``cov/var`` is ``ddof``-invariant; the choice only affects
intermediate numerics.

Buckets missing either ``spot[b]`` or ``spot[b + 1min]`` are SKIPPED -
they are not zero-filled and they do not count toward N or the
denominator.

Returns ``math.nan`` if:
  * fewer than 5 buckets survive the spot-availability filter, OR
  * ``var(signed_flow, ddof=1) < 1e-6``.

A ``nan`` here is a genuine "undefined" - unlike f8 there is no
natural neutral value for a regression slope with insufficient or
collinear inputs.
"""

from __future__ import annotations

import datetime as dt
import math
from typing import Any

import numpy as np
import numpy.typing as npt

from optionsr.signals.S_FLOW._common import (
    BUCKET_SIZE,
    DEFAULT_LOOKBACK,
    aggregate_buckets,
    extract_rows,
    filter_alerts,
    parse_spot_series,
)

__all__ = ["compute", "MIN_BUCKETS", "MIN_VARIANCE"]

# Minimum bucket count to evaluate a slope (handoff PR-E spec).
MIN_BUCKETS: int = 5

# Variance floor below which the regression is considered degenerate
# (handoff PR-E spec).
MIN_VARIANCE: float = 1e-6


def compute(
    alerts_payload: dict[str, Any],
    spot_payload: dict[str, Any],
    *,
    ticker: str,
    as_of: dt.datetime,
    lookback: dt.timedelta = DEFAULT_LOOKBACK,
) -> float:
    """Return f9 for ``ticker`` evaluated at ``as_of``.

    ``alerts_payload`` is the ``/api/option-trades/flow-alerts`` JSON;
    ``spot_payload`` is the ``/api/stock/{ticker}/spot-exposures`` JSON.
    Both must be passed - this keeps ``compute`` pure (no I/O).  ``as_of``
    must be tz-aware.

    See module docstring for the definition and the nan contract.
    """
    rows = extract_rows(alerts_payload)
    alerts = filter_alerts(rows, ticker=ticker, as_of=as_of, lookback=lookback)
    buckets = aggregate_buckets(alerts)
    spot = parse_spot_series(spot_payload, ticker=ticker)

    signed: list[float] = []
    deltas: list[float] = []
    for bucket_start, (sf, _tp) in sorted(buckets.items()):
        bucket_end = bucket_start + BUCKET_SIZE
        s_start = spot.get(bucket_start)
        s_end = spot.get(bucket_end)
        if s_start is None or s_end is None:
            continue
        signed.append(float(sf))
        deltas.append(float(s_end - s_start))

    if len(signed) < MIN_BUCKETS:
        return math.nan

    sf_arr: npt.NDArray[np.float64] = np.asarray(signed, dtype=np.float64)
    dp_arr: npt.NDArray[np.float64] = np.asarray(deltas, dtype=np.float64)

    var_sf = float(np.var(sf_arr, ddof=1))
    if var_sf < MIN_VARIANCE:
        return math.nan

    # np.cov returns the 2x2 covariance matrix with ddof=1 by default;
    # element [0, 1] is the sample covariance of signed_flow and dP.
    cov_xy = float(np.cov(sf_arr, dp_arr, ddof=1)[0, 1])
    return cov_xy / var_sf
