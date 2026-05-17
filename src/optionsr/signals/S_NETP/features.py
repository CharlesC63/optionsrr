"""S-NETP feature aggregator (Manual §12 f10, f11).

This module re-exports each feature's ``compute`` under a friendly name
so callers can write::

    from optionsr.signals.S_NETP.features import net_premium_z, pcr_change

Feature cards on main (``feature_registry/cards/f10.yaml``,
``f11.yaml``) point at ``src/optionsr/signals/S_NETP/f<N>.py::compute``,
which this PR populates.  The aliases here are convenience names; the
``implementation_uri`` contract is enforced against the per-feature
modules directly.
"""

from __future__ import annotations

from optionsr.signals.S_NETP.f10 import compute as net_premium_z
from optionsr.signals.S_NETP.f11 import compute as pcr_change

__all__ = ["net_premium_z", "pcr_change"]
