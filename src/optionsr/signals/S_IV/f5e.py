"""f5e — ``contango_signed`` — signed short-term ATM IV contango (ex-earnings).

Manual references:
    * §12 row f5e: ``/cores contango field (signed)``.
    * Appendix E ``/cores``: ``contango`` (signed short-term contango of
      ATM IV ex-earnings).
    * Card: ``feature_registry/cards/f5e.yaml``.

Pitfall mapping (§13):
    * #1 (never IV alone)   APPLIES.
    * #7 (never mix horizons) APPLIES — this is by construction a
      short-term ATM contango field; ORATS owns the tenor definition
      internally.

Relationship to f5a:
    f5a (``term_slope_30_90``) is a raw 90d-30d spread.  f5e takes
    ORATS's *ex-earnings* short-end contango — same family, but with the
    earnings-event volatility filtered out.  They are not duplicates;
    SHAP / MDA in Phase 9 decides whether both survive promotion.
"""

from __future__ import annotations

from typing import Any

from optionsr.signals.S_IV._common import field_or_raise, first_row

__all__ = ["compute"]


def compute(cores_payload: dict[str, Any]) -> float:
    """Return ORATS's ``contango`` field from /cores (signed)."""
    row = first_row(cores_payload)
    return field_or_raise(row, "contango")
