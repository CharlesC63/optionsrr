"""Shared helpers for S-GEX feature compute functions (f6, f7).

UW returns ``/api/stock/{ticker}/spot-exposures/strike`` rows with one
record per strike, each carrying the dealer gamma exposure split by
side (call vs put) and trade aggressor (bid vs ask vs OI-implied).
Numeric fields come back as decimal strings; this module parses them
to floats and assembles a typed, strike-sorted DataFrame.

GEX sign convention (Manual Appendix E and the GEX literature):

    net_gex(strike) = call_gamma_oi + put_gamma_oi

where the put leg is *already* signed negative by UW's aggregator
(short-put dealer exposure flips sign).  So the sum across calls + puts
is the directional dealer gamma at that strike; the *total* across all
strikes near spot is the net market-maker gamma posture - positive
means MMs dampen moves, negative means they accelerate them.

Zero-gamma flip = the strike at which cumulative net GEX, traversed
from low to high strikes, crosses through zero (the "flip level").
For f7 we compute the *nearest* such crossing to current spot.

§13 pitfall mapping for the compute layer:
  * #5 (market-tide on calm days): APPLIES AT STRATEGY.  GEX features
    are most informative in stress regimes; this module's job is to
    produce a stationary number, not to gate trading.
  * #7 (never mix horizons): APPLIES.  Each helper consumes a single
    payload (one pull = one snapshot of dealer positioning).

Manual citations:
  * §12 (the 18 OptionsRR Signal Features)
  * Appendix E (UW spot-exposures field-name -> feature mapping)
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

__all__ = [
    "extract_rows",
    "rows_to_frame",
    "net_gex_per_strike",
    "net_gex_total",
    "zero_gamma_flip",
    "spot_from_payload",
    "atm_sigma_dollar",
    "F_STRIKE",
    "F_CALL_OI",
    "F_PUT_OI",
    "F_PRICE",
]

# Field names from the live UW /api/stock/{ticker}/spot-exposures/strike
# response (per Appendix E + the unusual-whales-api skill Example 5).
F_STRIKE = "strike"
F_CALL_OI = "call_gamma_oi"  # dealer call gamma from OI
F_PUT_OI = "put_gamma_oi"    # dealer put gamma from OI (UW pre-signs to negative)
F_PRICE = "price"            # current spot price (UW packs this on each row)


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
    """Return a typed, strike-sorted DataFrame from ``payload['data']``.

    Columns:
        * ``strike``         (float)
        * ``call_gamma_oi``  (float)
        * ``put_gamma_oi``   (float)
        * ``price``          (float, if present)

    Missing rows raise ValueError; missing required fields raise
    KeyError - that signals an upstream schema drift, not data
    sparsity.
    """
    rows = extract_rows(payload)
    if not rows:
        raise ValueError("UW payload['data'] is empty - no strikes to read")

    frame = pd.DataFrame(rows)

    required = {F_STRIKE, F_CALL_OI, F_PUT_OI}
    missing = required - set(frame.columns)
    if missing:
        raise KeyError(
            f"UW /spot-exposures/strike rows missing fields: {sorted(missing)}; "
            f"got={sorted(frame.columns)[:20]}"
        )

    for col in (F_STRIKE, F_CALL_OI, F_PUT_OI):
        frame[col] = frame[col].astype(float)
    if F_PRICE in frame.columns:
        frame[F_PRICE] = frame[F_PRICE].astype(float)

    return frame.sort_values(F_STRIKE).reset_index(drop=True)


def net_gex_per_strike(frame: pd.DataFrame) -> pd.Series:
    """Return ``call_gamma_oi + put_gamma_oi`` per strike, indexed by strike."""
    series = frame[F_CALL_OI] + frame[F_PUT_OI]
    series.index = frame[F_STRIKE].to_numpy()
    series.name = "net_gex"
    return series


def net_gex_total(frame: pd.DataFrame) -> float:
    """Return total net GEX across all strikes in ``frame``."""
    return float((frame[F_CALL_OI] + frame[F_PUT_OI]).sum())


def spot_from_payload(payload: dict[str, Any], frame: pd.DataFrame) -> float:
    """Return current spot price.

    Preference order:
      1. ``payload['price']`` (top-level convenience field if present)
      2. ``frame['price'].iloc[0]`` (UW packs the spot on each row)

    Raises KeyError if neither is available.
    """
    if isinstance(payload, dict) and "price" in payload:
        return float(payload["price"])
    if F_PRICE in frame.columns and not frame.empty:
        return float(frame[F_PRICE].iloc[0])
    raise KeyError(
        "UW /spot-exposures/strike payload has no 'price' field at the "
        "top level or in any row - cannot determine current spot"
    )


def zero_gamma_flip(frame: pd.DataFrame) -> float:
    """Return the strike at which cumulative net GEX crosses zero.

    Walks the strikes in ascending order, accumulating ``call_gamma_oi
    + put_gamma_oi``.  Returns the *first* strike where the running sum
    changes sign (interpolated linearly between the bracketing
    strikes).  If no crossing exists in the payload range, returns NaN.
    """
    if frame.empty:
        return math.nan

    strikes = frame[F_STRIKE].to_numpy()
    delta = (frame[F_CALL_OI] + frame[F_PUT_OI]).to_numpy()
    cumulative = delta.cumsum()

    for i in range(1, len(cumulative)):
        prev = cumulative[i - 1]
        curr = cumulative[i]
        if prev == 0.0:
            return float(strikes[i - 1])
        # Sign change between i-1 and i.
        if (prev < 0.0 < curr) or (curr < 0.0 < prev):
            # Linear interpolation: strike where cumulative would be 0.
            span = curr - prev
            if span == 0.0:
                return float(strikes[i])
            frac = -prev / span
            return float(strikes[i - 1] + frac * (strikes[i] - strikes[i - 1]))
        if curr == 0.0:
            return float(strikes[i])

    return math.nan


def atm_sigma_dollar(spot: float, iv_annual: float, horizon_days: int = 30) -> float:
    """Return the ATM 1-sigma dollar move over ``horizon_days``.

    Standard Black-Scholes ATM-move formula::

        sigma_$ = spot * iv_annual * sqrt(horizon_days / 365)

    Uses calendar days (consistent with ORATS ``iv30d`` quoting), which
    matches the f7 card's normalisation convention.  Returns NaN if any
    input is non-positive or NaN.
    """
    if (
        not math.isfinite(spot)
        or not math.isfinite(iv_annual)
        or spot <= 0.0
        or iv_annual <= 0.0
        or horizon_days <= 0
    ):
        return math.nan
    return spot * iv_annual * math.sqrt(horizon_days / 365.0)
