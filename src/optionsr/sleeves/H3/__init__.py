"""H3 — the position book (2-8 week expected hold). LOCK-034 D1 layout.

Fixed system roster (roster changes only via a LOCK citing LOCK-034):
``Squeeze-Ultra``, ``True-Momentum``, ``VRP-Condors``,
``Trend-Continuation`` + ``Macro-Overlay`` (docs/sleeves/catalog.md;
VRP-Condors inherits the EDGE-01 cemetery moratorium until 2027-05-27).

Each system lives in its own subpackage (e.g. ``H3/squeeze_ultra/``) added by
its own system PR: a causal score function registered as a literal entry in
``optionsr.sleeves.registry.SYSTEM_SCORES``, a validated ``spec.yaml``
(``sleeves/_spec.py``), and an etched charter under
``feature_registry/strategy_charter_v2/H3/``.
"""
