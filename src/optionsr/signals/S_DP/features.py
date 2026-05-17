"""S-DP feature aggregator (Manual §12 f12).

This module re-exports each feature's ``compute`` under a friendly name
so callers can write::

    from optionsr.signals.S_DP.features import dp_imbalance

Feature cards on main (``feature_registry/cards/f12.yaml``) point at
``src/optionsr/signals/S_DP/f12.py::compute``, which this PR populates.
The alias here is a convenience name; the ``implementation_uri``
contract is enforced against the per-feature module directly.
"""

from __future__ import annotations

from optionsr.signals.S_DP.f12 import compute as dp_imbalance

__all__ = ["dp_imbalance"]
