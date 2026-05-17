"""S-NETP signal sleeve (PR-B).

Net Premium / Put-Call sentiment derived from Unusual Whales
``/api/stock/{ticker}/net-prem-ticks``.

Feature roster (Manual §12):
    * f10 — ``net_premium_z`` (rolling z-score)
    * f11 — ``pcr_change``    (daily PCR delta)

LOCK-007: signal sleeve.  Imports from ``optionsr.data.uw`` only.  No
``sleeves.*`` import.  No broker / execution import.
"""

from __future__ import annotations

from optionsr.signals.S_NETP.client import ENDPOINTS, SNetpClient
from optionsr.signals.S_NETP.features import net_premium_z, pcr_change

__all__ = ["SNetpClient", "ENDPOINTS", "net_premium_z", "pcr_change"]
