"""f3 — ``volspread`` — 25Δ put IV minus 25Δ call IV at the 30d tenor.

Manual references:
    * §12 row f3: ``/summaries dlt25Iv30d - dlt75Iv30d``.
    * Appendix E ``/summaries``: ``dlt25Iv30d`` (25Δ put IV at 30d) and
      ``dlt75Iv30d`` (25Δ call IV at 30d — note ORATS labels by put-delta,
      so the 75-delta put strike = 25-delta call strike).
    * Card: ``feature_registry/cards/f3.yaml``.

Pitfall mapping (§13):
    * #1 (never IV alone)   APPLIES — caller combines with flow/GEX.
    * #7 (never mix horizons) APPLIES — strictly 30d tenor.

Input:
    summaries_payload: An ORATS ``/summaries`` response dict.  Must contain
        a single ``data`` row (one row per ticker on this endpoint).

Output:
    A single ``float`` — ``dlt25Iv30d - dlt75Iv30d`` (unitless, IV in
    decimal form per ORATS convention).
"""

from __future__ import annotations

from typing import Any

from optionsr.signals.S_IV._common import field_or_raise, first_row

__all__ = ["compute"]


def compute(summaries_payload: dict[str, Any]) -> float:
    """Return ``dlt25Iv30d - dlt75Iv30d`` from an ORATS /summaries payload."""
    row = first_row(summaries_payload)
    put_25d = field_or_raise(row, "dlt25Iv30d")
    call_25d = field_or_raise(row, "dlt75Iv30d")
    return put_25d - call_25d
