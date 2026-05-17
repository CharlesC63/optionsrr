"""f5a — ``term_slope_30_90`` — 90d IV minus 30d IV (term-structure slope).

Manual references:
    * §12 row f5a: ``/summaries iv90d - iv30d``.
    * Appendix E ``/summaries``: ``iv30d``, ``iv90d``.
    * Card: ``feature_registry/cards/f5a.yaml``.

Pitfall mapping (§13):
    * #1 (never IV alone)   APPLIES.
    * #7 (never mix horizons) The *feature itself* spans 30d↔90d, but it
      is a single feature on a single tenor pair.  Consumers must not
      combine the term-slope value with non-30d/90d signals as if they
      were the same horizon.

Sign convention:
    Positive => contango (90d > 30d) => longer-dated vol is richer.
    Negative => backwardation (30d > 90d) => short-dated stress.
"""

from __future__ import annotations

from typing import Any

from optionsr.signals.S_IV._common import field_or_raise, first_row

__all__ = ["compute"]


def compute(summaries_payload: dict[str, Any]) -> float:
    """Return ``iv90d - iv30d`` from an ORATS /summaries payload."""
    row = first_row(summaries_payload)
    iv_30 = field_or_raise(row, "iv30d")
    iv_90 = field_or_raise(row, "iv90d")
    return iv_90 - iv_30
