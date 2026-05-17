"""S-SM signal sleeve (PR-F).

Smart-money signal derived from Unusual Whales
``/api/congress/recent-trades`` (politician / congressional trades).

Feature roster (Manual §12):
    * f13 - ``congress_leader_signal`` (aggregate signed dollar
                                        notional from top-N leader
                                        trades, lagged 45 calendar
                                        days per STOCK Act disclosure)

LOCK-007: signal sleeve.  Imports from ``optionsr.data.uw`` only.  No
``sleeves.*`` import.  No broker / execution import.

§13 pitfall 3 (politician trades as entry trigger) APPLIES AT STRATEGY
- congress data has a 45-calendar-day STOCK Act lag *plus* an
  unbounded reporting tail; f13 is therefore a confirmation-only
  feature.  The strategy sleeve must enforce the "never primary
  trigger" rule; this sleeve's job is to emit the lagged aggregate
  cleanly.
"""

from __future__ import annotations

from optionsr.signals.S_SM.client import ENDPOINTS, SSmClient
from optionsr.signals.S_SM.features import congress_leader_signal

__all__ = ["SSmClient", "ENDPOINTS", "congress_leader_signal"]
