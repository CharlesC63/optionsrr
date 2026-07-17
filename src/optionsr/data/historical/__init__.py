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
S3 historical bucket: ``optionsrr-703-research-569016464204`` — the single
consolidated research lake (LOCK-045 am-003 folded the former per-vendor
``optionsrr-orats-*`` / ``optionsrr-data-*`` buckets into one; all readers and
writers resolve it via ``optionsr.lib.buckets.OPTIONSRR_RESEARCH_BUCKET``).

LOCK references:
  - LOCK-001: three-group invariants — Devs-Infra owns data plumbing.
  - LOCK-006: regime validation gates — backfill makes them satisfiable.
  - LOCK-007: S_IV live-only client is untouched; this is a parallel client.
  - LOCK-012: original ORATS backfill charter (its per-vendor bucket since
    consolidated — see LOCK-045 am-003).
"""
