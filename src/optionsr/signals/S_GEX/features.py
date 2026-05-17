"""S-GEX feature aggregator (Manual §12 f6, f7).

This module re-exports each feature's ``compute`` under a friendly name
so callers can write::

    from optionsr.signals.S_GEX.features import gex_sign, gex_distance

Feature cards on main (``feature_registry/cards/f6.yaml``,
``f7.yaml``) point at ``src/optionsr/signals/S_GEX/f<N>.py::compute``,
which this PR populates.  The aliases here are convenience names; the
``implementation_uri`` contract is enforced against the per-feature
modules directly.
"""

from __future__ import annotations

from optionsr.signals.S_GEX.f6 import compute as gex_sign
from optionsr.signals.S_GEX.f7 import compute as gex_distance

__all__ = ["gex_sign", "gex_distance"]
