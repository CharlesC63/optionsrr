"""S_FLOW_meta sleeve — Phase-8 proof-of-concept meta-labeler (PR-M).

The "meta" in S_FLOW_meta refers to **meta-features** — f8 and f9 are
already sleeve-level summary statistics over raw UW alerts.  It is
NOT AFML §3.5 meta-labeling (deferred to a phase-9 ticket; see
PR-M.md §13.1 lock).

Phase-8 PoC consumers (re-exports populated as each step of PR-M
lands; see PR-M.md §4 build order):
  * step 3 (this commit): :func:`resolve_all_s_flow_eligible`
  * step 4 (next): :class:`SFlowMetaModel`

Imports from ``optionsr.pipeline`` are permitted for this sleeve and
this sleeve only (Contract 5's ignore in ``pyproject.toml``).
"""

from optionsr.sleeves.S_FLOW_meta.universe import resolve_all_s_flow_eligible

__all__ = ["resolve_all_s_flow_eligible"]
