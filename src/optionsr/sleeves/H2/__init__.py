"""H2 — the weekly book (~1-2 week expected hold). LOCK-034 D1 layout.

Fixed system roster (roster changes only via a LOCK citing LOCK-034):
``Weekly-Wires-L1L2``, ``RAF-full``, ``Dip-Buy`` (docs/sleeves/catalog.md).

Each system lives in its own subpackage (e.g. ``H2/weekly_wires/``) added by
its own system PR: a causal score function registered as a literal entry in
``optionsr.sleeves.registry.SYSTEM_SCORES``, a validated ``spec.yaml``
(``sleeves/_spec.py``), and an etched charter under
``feature_registry/strategy_charter_v2/H2/``.
"""
