"""Discretionary dashboard/scanner — recommendations only (LOCK-034 D7).

This package is the discretionary-support branch chartered by LOCK-034 D7
(`docs/architecture/discretionary_support.md`): read-only against the lakes
and the clean-room indicator layer, no broker credentials, no order entry,
and no write path into the registry / research loop / cemetery / trial
manifest. The import-linter contract "Dashboard is read-only" (pyproject)
enforces the boundary structurally: ``optionsr.dashboard`` may never import
``optionsr.agents``, ``optionsr.promotion``, or ``optionsr.io.labels_writer``.

Serving posture: localhost only (127.0.0.1:8765), no auth surface, no
external exposure. Data: Massive canonical bars + ORATS lake caches only,
cache-only — a lake/cache miss renders as "no data", never a vendor call.
"""
