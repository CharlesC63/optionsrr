"""Historical data backfill package (Phase 8 Stage 1 prerequisite).

Provides ORATS + Unusual Whales historical data clients for materialising
the 2010-2023 SPY+VIX training dataset required by the Regime model
(LOCK-006).

Clients:
  - :mod:`orats_cores`  — ORATS /hist/dailies Cores + Summaries fields.
  - :mod:`uw_gex`       — UW Greek-Exposure historical endpoint.
  - :mod:`uw_darkpool`  — UW Dark-Pool historical prints.

CLI:
  - :mod:`cli`          — ``python -m optionsr.data.historical backfill``
                         and ``verify`` subcommands.

Data vendors: ORATS + Unusual Whales only.
AWS profile: ``optionsrr`` (account 569016464204, region us-east-1).
S3 ORATS historical bucket: ``optionsrr-orats-569016464204`` (LOCK-012).
S3 other data bucket: ``optionsrr-data-569016464204`` (IBKR equity bars, etc.).

LOCK references:
  - LOCK-001: three-group invariants — Devs-Infra owns data plumbing.
  - LOCK-006: regime validation gates — backfill makes them satisfiable.
  - LOCK-007: S_IV live-only client is untouched; this is a parallel client.
  - LOCK-012: canonical ORATS bucket = ``optionsrr-orats-569016464204``.
"""
