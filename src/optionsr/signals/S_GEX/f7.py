"""f7 - ``gex_distance`` - normalised distance from spot to zero-gamma flip.

Manual references:
  * §12 row f7: ``UW /spot-exposures/strike + ORATS /summaries iv30d
    gex_distance``.
  * Appendix E ``/spot-exposures/strike`` fields ``strike``,
    ``call_gamma_oi``, ``put_gamma_oi``, ``price``.
  * Appendix E ``/summaries`` field ``iv30d`` (forward-looking 30d ATM
    IV).  Re-used here for the 1-sigma normalisation - the same iv30d
    that S-IV / f5c already consumes.
  * Card: ``feature_registry/cards/f7.yaml``
    (stationarity=stationary, timeframe=15m, scope=ALL_40_UNIVERSE).

Pitfall mapping (§13):
  * #1 (never trade IV alone)      N/A here - IV is used only as a
    normalisation denominator, not as a directional signal.
  * #5 (market-tide on calm days)  APPLIES AT STRATEGY.  Distance to
    the flip level matters most when the dealer book is stressed;
    strategy gating is the strategy sleeve's job.
  * #7 (never mix horizons)        APPLIES.  Both inputs are 30d-
    aligned: ``iv30d`` is a forward 30 calendar-day vol, and the
    sigma_dollar normalisation uses ``horizon_days=30``.

Sign convention:
  * Positive value -> spot is *above* the flip (typically positive-GEX
    side; price-dampening).
  * Negative value -> spot is *below* the flip (typically negative-GEX
    side; price-accelerating).
  * Magnitude is in units of "ATM 30d sigmas" so the feature is
    cross-ticker comparable.

Inputs:
  payload: A dict from ``SGexClient.spot_exposures(ticker)``.
  summaries_payload: An ORATS ``/summaries`` payload for the same
    ticker (carrying ``iv30d``).  Passed in by the caller so this
    module never instantiates an ORATS client - LOCK-007 compliance.

Output:
  float - ``(spot - flip_strike) / sigma_dollar``.  NaN if the flip is
  undefined for this snapshot (no sign change in the payload range),
  or if iv30d is missing / non-positive.
"""

from __future__ import annotations

import math
from typing import Any

from optionsr.signals.S_GEX._common import (
    atm_sigma_dollar,
    rows_to_frame,
    spot_from_payload,
    zero_gamma_flip,
)

__all__ = ["compute"]


def _first_row(summaries_payload: dict[str, Any]) -> dict[str, Any]:
    """Return the first row of an ORATS ``/summaries`` payload."""
    if "data" not in summaries_payload:
        raise ValueError(
            "ORATS summaries payload missing 'data' key; got keys="
            f"{sorted(summaries_payload)}"
        )
    rows = summaries_payload["data"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("ORATS summaries payload['data'] is empty or not a list")
    first = rows[0]
    if not isinstance(first, dict):
        raise ValueError(
            "ORATS summaries payload['data'][0] must be a dict, got "
            f"{type(first).__name__}"
        )
    return first


def compute(
    payload: dict[str, Any],
    summaries_payload: dict[str, Any],
    *,
    horizon_days: int = 30,
) -> float:
    """Return ``(spot - flip_strike) / atm_sigma_dollar(spot, iv30d)``.

    ``horizon_days`` defaults to 30 to match ``iv30d``.  Override only
    if the caller is intentionally mixing in a different summaries
    field; doing so violates §13 pitfall 7 and is on them.
    """
    frame = rows_to_frame(payload)
    spot = spot_from_payload(payload, frame)
    flip = zero_gamma_flip(frame)
    if math.isnan(flip):
        return math.nan

    summ = _first_row(summaries_payload)
    if "iv30d" not in summ:
        raise KeyError("ORATS summaries row missing required field 'iv30d'")
    iv30d = float(summ["iv30d"])
    sigma = atm_sigma_dollar(spot, iv30d, horizon_days=horizon_days)
    if math.isnan(sigma) or sigma == 0.0:
        return math.nan

    return (spot - flip) / sigma
