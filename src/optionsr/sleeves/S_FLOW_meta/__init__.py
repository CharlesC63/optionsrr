"""S_FLOW_meta sleeve — Phase-8 proof-of-concept meta-labeler (PR-M).

The "meta" in S_FLOW_meta refers to **meta-features** — f8 and f9 are
already sleeve-level summary statistics over raw UW alerts.  It is
NOT AFML §3.5 meta-labeling (deferred to a phase-9 ticket; see
PR-M.md §13.1 lock).

Phase-8 PoC consumers:
  * :class:`SFlowMetaModel` — XGBoost wrapper with frozen hyperparams.
  * :func:`resolve_all_s_flow_eligible` — non-caching universe resolver
    for ``ALL_S_FLOW_ELIGIBLE`` per phase8.md §10:593.

Imports from ``optionsr.pipeline`` are permitted for this sleeve and
this sleeve only (Contract 5's ignore in ``pyproject.toml``).
"""

from optionsr.sleeves.S_FLOW_meta.model import SFlowMetaModel
from optionsr.sleeves.S_FLOW_meta.universe import resolve_all_s_flow_eligible

__all__ = [
    "SFlowMetaModel",
    "resolve_all_s_flow_eligible",
]
