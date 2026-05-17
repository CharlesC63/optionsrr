"""S-SM feature aggregator (Manual §12 f13).

This module re-exports each feature's ``compute`` under a friendly name
so callers can write::

    from optionsr.signals.S_SM.features import congress_leader_signal

The feature card on main (``feature_registry/cards/f13.yaml``) points
at ``src/optionsr/signals/S_SM/f13.py::compute``, which this PR
populates.  The alias here is a convenience name; the
``implementation_uri`` contract is enforced against the per-feature
module directly.
"""

from __future__ import annotations

from optionsr.signals.S_SM.f13 import compute as congress_leader_signal

__all__ = ["congress_leader_signal"]
