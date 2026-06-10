"""H0 — the 0DTE book (intraday expected hold). LOCK-034 D1 layout.

Fixed system roster (roster changes only via a LOCK citing LOCK-034):
``0DTE-Dir``, ``0DTE-PC``, ``MOMO-intraday``, ``TM-expert`` — all currently
blocked-on-data until intraday options data lands (docs/sleeves/catalog.md).

Each system lives in its own subpackage (e.g. ``H0/0dte_dir/``) added by its
own system PR: a causal score function registered as a literal entry in
``optionsr.sleeves.registry.SYSTEM_SCORES``, a validated ``spec.yaml``
(``sleeves/_spec.py``), and an etched charter under
``feature_registry/strategy_charter_v2/H0/``.
"""
