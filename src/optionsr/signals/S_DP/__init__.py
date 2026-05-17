"""S-DP signal sleeve (PR-C).

Dark-pool directional imbalance derived from Unusual Whales
``/api/darkpool/{ticker}``.

Feature roster (Manual §12):
    * f12 - ``dp_imbalance`` (NBBO-edge inferred buy/sell ratio)

LOCK-007: signal sleeve.  Imports from ``optionsr.data.uw`` only.  No
``sleeves.*`` import.  No broker / execution import.

§13 pitfall 4 (dark-pool as primary trigger) APPLIES at the strategy
layer - this sleeve emits a feature only; never wire it to a trade
trigger without an independent confirming signal.
"""

from __future__ import annotations

from optionsr.signals.S_DP.client import ENDPOINTS, SDpClient
from optionsr.signals.S_DP.features import dp_imbalance

__all__ = ["SDpClient", "ENDPOINTS", "dp_imbalance"]
