"""H1 — the 2-4 day book (1-4 day expected hold). LOCK-034 D1 layout.

Fixed system roster (roster changes only via a LOCK citing LOCK-034):
``Layups``, ``Monster-MOMO``, ``RAF-fast``, ``Mean-Reversion``
(docs/sleeves/catalog.md; Monster-MOMO is blocked-on-source pending the
operator's ThinkScript upload).

Each system lives in its own subpackage (e.g. ``H1/layups/``) added by its
own system PR: a causal score function registered as a literal entry in
``optionsr.sleeves.registry.SYSTEM_SCORES``, a validated ``spec.yaml``
(``sleeves/_spec.py``), and an etched charter under
``feature_registry/strategy_charter_v2/H1/``.
"""
