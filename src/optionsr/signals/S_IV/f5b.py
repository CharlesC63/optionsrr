"""f5b — ``iv_rank_1y`` — 1-year IV percentile / rank, bounded [0, 1].

Manual references:
    * §12 row f5b: ``/ivrank ivPct1y OR /cores ivPctile1y``.
    * Appendix E ``/ivrank``: ``iv``, ``ivRank1m``, ``ivPct1m``,
      ``ivRank1y``, ``ivPct1y``.
    * Appendix E ``/cores``: ``ivPctile1y`` (preferred when both are
      present — ORATS Cores is computed once-per-day and is the canonical
      EOD source).
    * Card: ``feature_registry/cards/f5b.yaml`` (stationarity=bounded).

Pitfall mapping (§13):
    * #1 (never IV alone)   APPLIES — bounded percentiles especially are
      seductive ("IV rank > 0.8 = sell vol") and that's exactly the
      mistake pitfall #1 warns against.  Treat as a state variable.
    * #7 (never mix horizons) APPLIES — strictly 1-year window.

Source preference:
    1. ``cores_payload.ivPctile1y``   (canonical EOD percentile)
    2. ``ivrank_payload.ivPct1y``     (intraday fallback)

Bounded contract:
    The card declares ``stationarity: bounded``.  We clamp to [0, 1] on
    return — ORATS very occasionally emits values slightly outside that
    interval due to rounding (e.g., 1.0001).
"""

from __future__ import annotations

import math
from typing import Any

from optionsr.signals.S_IV._common import first_row

__all__ = ["compute"]


def _clamp(x: float) -> float:
    if math.isnan(x):
        return x
    return max(0.0, min(1.0, x))


def compute(
    cores_payload: dict[str, Any] | None = None,
    ivrank_payload: dict[str, Any] | None = None,
) -> float:
    """Return the 1-year IV percentile, preferring /cores.ivPctile1y.

    At least one of ``cores_payload`` or ``ivrank_payload`` must be
    provided.  If both are None, raises ValueError.

    ORATS sometimes reports the percentile as a 0-100 number and
    sometimes as 0-1; we detect the former (max > 1) and normalise.
    """
    if cores_payload is None and ivrank_payload is None:
        raise ValueError(
            "f5b.compute requires at least one of cores_payload or "
            "ivrank_payload"
        )

    candidates: list[float] = []
    if cores_payload is not None:
        try:
            row = first_row(cores_payload)
            raw = row.get("ivPctile1y")
            if raw is not None:
                candidates.append(float(raw))
        except (ValueError, KeyError):
            pass

    if not candidates and ivrank_payload is not None:
        try:
            row = first_row(ivrank_payload)
            raw = row.get("ivPct1y")
            if raw is not None:
                candidates.append(float(raw))
        except (ValueError, KeyError):
            pass

    if not candidates:
        return math.nan

    value = candidates[0]
    # ORATS sometimes reports the percentile as 0-100 instead of 0-1.
    # Use a threshold strictly above 1 to allow for rounding noise around
    # the upper bound (e.g. 1.0001) before deciding the value is on the
    # 0-100 scale.  Values in [1.0, 1.5] are treated as 0-1-scale outliers
    # and clamped down to 1.0; anything beyond is normalised.
    if value > 1.5:
        value = value / 100.0
    return _clamp(value)
