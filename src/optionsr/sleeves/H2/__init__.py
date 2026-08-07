"""H2 — the weekly book (~1-2 week expected hold). LOCK-034 D1 layout.

Fixed system roster (roster changes only via a LOCK citing LOCK-034):
``Weekly-Wires-L1L2``, ``RAF-full``, ``Dip-Buy`` (docs/sleeves/catalog.md).
``tenx`` (10x Trade Formula) is additionally encoded here on the operator's
RULING 2 (2026-08-02, PROGRESS SESSION-26 addendum 11 — 10x is a TRIGGER
SYSTEM, superseding the "shared filter, not a sleeve" doctrine); its roster
formalization (a decision record citing LOCK-034 + the catalog row) is
OPERATOR-PENDING (see ``H2/tenx/spec.yaml`` header items 6-7).
``squeeze_anticipation`` (system #8) is additionally encoded here on the
operator's 2026-08-07 testimony (PROGRESS SESSION-26 addenda 40/40a); the
H2 book itself is a PROPOSAL (OPERATOR-CONFIRM vs H3) and its roster
formalization is OPERATOR-PENDING (see
``H2/squeeze_anticipation/spec.yaml`` header items 2 and 15).

Each system lives in its own subpackage (e.g. ``H2/weekly_wires/``) added by
its own system PR: a causal score function registered as a literal entry in
``optionsr.sleeves.registry.SYSTEM_SCORES``, a validated ``spec.yaml``
(``sleeves/_spec.py``), and an etched charter under
``feature_registry/strategy_charter_v2/H2/``.
"""
