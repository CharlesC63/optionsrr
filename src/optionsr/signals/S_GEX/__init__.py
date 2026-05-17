"""S-GEX signal sleeve (PR-D).

Dealer gamma exposure (GEX) features derived from Unusual Whales
``/api/stock/{ticker}/spot-exposures/strike``.

Feature roster (Manual §12):
    * f6 - ``gex_sign``     (categorical {-1, +1} sign of net dealer gamma)
    * f7 - ``gex_distance`` (stationary distance to zero-gamma flip,
                             normalised by ATM 1-sigma using ORATS iv30d)

LOCK-007: signal sleeve.  Imports from ``optionsr.data.uw`` and the
ORATS path is consumed via *payloads passed in by the caller* - this
module never instantiates an ORATS client.  No ``sleeves.*`` import.
No broker / execution import.

§13 pitfall 5 (market-tide on calm days) APPLIES AT STRATEGY - GEX
features carry the most signal in stress regimes; strategy sleeves
must avoid trading them in low-vol calm tape.
"""

from __future__ import annotations

from optionsr.signals.S_GEX.client import ENDPOINTS, SGexClient
from optionsr.signals.S_GEX.features import gex_distance, gex_sign

__all__ = ["SGexClient", "ENDPOINTS", "gex_sign", "gex_distance"]
