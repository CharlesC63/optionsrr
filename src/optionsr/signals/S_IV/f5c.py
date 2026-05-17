"""f5c — ``vrp_30d`` — 30-day variance risk premium proxy.

Manual references:
    * §12 row f5c: ``/summaries + /hist/hv iv30d - orHv30d``.
    * Appendix E ``/summaries``: ``iv30d`` (forward-looking 30d IV).
    * Appendix E ``/hist/hv``: ``orHv30d`` (realised HV, ORATS open-to-open
      30-day close-to-close window).
    * Card: ``feature_registry/cards/f5c.yaml``.

Pitfall mapping (§13):
    * #1 (never IV alone)   APPLIES — VRP is *less* susceptible to #1
      because it is already a vol-vs-vol spread, but it still does not
      directly imply a trade.
    * #7 (never mix horizons) APPLIES — strictly 30d ↔ 30d.  The implied
      side uses ``iv30d`` (30 calendar days forward) and the realised
      side uses ``orHv30d`` (30 trading days back).  Both are nominally
      "30d" — that's the canonical pairing in the AFML / Bollerslev VRP
      literature and matches the manual's Appendix E mapping.

Sign convention:
    Positive VRP ⇒ implied richer than realised ⇒ vol-seller's regime.
    Negative VRP ⇒ realised richer than implied ⇒ vol-buyer's regime
    (rare, usually post-shock).
"""

from __future__ import annotations

from typing import Any

from optionsr.signals.S_IV._common import field_or_raise, first_row

__all__ = ["compute"]


def compute(
    summaries_payload: dict[str, Any],
    hist_hv_payload: dict[str, Any],
) -> float:
    """Return ``iv30d - orHv30d`` (implied minus realised, 30d tenor)."""
    summ = first_row(summaries_payload)
    hv = first_row(hist_hv_payload)
    iv_30 = field_or_raise(summ, "iv30d")
    hv_30 = field_or_raise(hv, "orHv30d")
    return iv_30 - hv_30
