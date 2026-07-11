# LOCK-048 amendment 001 — strikes-derived IV surface + data-ingress doctrine (v3)

**Status:** RATIFIED — operator hand-commit 2026-07-11 (`ae49d36`: moved from
`_staging/`, manifest hash appended — GATE 3 part a). This status line was
mechanically updated from the staged DRAFT header in the same PR that ships
the authorized P1.3 work (operator merge ratifies the byte change; manifest
hash re-pinned in the same commit — the LOCK-046/grid-amendment precedent).

**Amends:** LOCK-048 (RATIFIED 2026-07-10, b11201e). Additive; no LOCK-048
decision is modified or retracted.

**v3 note:** v1/v2 of this draft proposed transcoding vendor cores/summaries
(REST, then mirror files). Both are superseded by the operator rulings below:
the summaries daily product exists only on the live ORATS API, which we do not
have and do not call. We make do with what we have — the full-market strikes
lake — and derive the IV-surface features from it.

---

## Decision A1 — Research-loop data-ingress doctrine (operator rulings, 2026-07-10)

1. All research loops consume `s3://optionsrr-703-research-569016464204`
   exclusively. **No Massive or ORATS API calls on the research path** —
   vendor data enters only via (a) operator-managed bulk-file mirrors under
   the research bucket (`orats/…`, the smv_strikes pattern) or (b) the
   Massive vendor flat-file share already chartered for ingest
   (LOCK-045 am-002). Operator ruling verbatim: *"we are using S3
   optionsrr-703-research-569016464204 for all research loops. we are not
   making api calls to Massive and ORATS."*
2. Vendor API usage (Massive, ORATS, Unusual Whales) is reserved for the
   **paper/live trading phase only** — not yet reached (live remains behind
   reserved LOCK-029). Operator ruling verbatim: *"The only time we would
   make api calls to Massive, Orats, unusual whales is during paper and live
   trading. which I am not ready for yet. I do not have unusual whales, ORATS
   live api's yet."* The observed ORATS datav2 403 is EXPECTED state.
3. **ORATS summaries (and cores) daily data is a live-API-only product in our
   entitlement — no bulk-file mirror of it will exist.** Operator ruling
   verbatim: *"the summaries daily are only available on the live orats api.
   we have to make do with what we have."*
4. Consequently `scripts/backfill_orats.py` (the LOCK-012 REST driver) is
   RETIRED from the research path. The legacy REST caches under
   `data/cache/orats/hist-eod-*` are frozen historical artifacts, kept as
   validation ground truth (A3.3); no consumer refreshes them until the
   operator provisions live APIs at the paper/live stage.

## Decision A2 — cores/summaries lake datasets: FROZEN at surviving footprint

1. The lake `cores` and `summaries` datasets are frozen at their surviving
   footprint (the partial SPY partitions in the local mirror; nothing on S3 —
   the legacy 23-ETF partitions died with the old bucket, Decision A4).
   No wide-universe expansion of these vendor datasets is planned or possible
   without the live API.
2. The wide-universe IV-feature surface for the research loop is instead the
   **derived dataset of Decision A3**.

## Decision A3 — `iv_surface`: strikes-derived IV features (the make-do surface)

1. A new lake dataset **`iv_surface`** is authorized, DERIVED per
   (ticker, trade_date) from the transcoded strikes lake (full optionable
   market, 2022-01→current now; 2007→2021 after O-3 lands). Same
   MonthPartition shape: `historical/{ticker}/iv_surface/yyyy=/mm=/…`.
   Precedent: LOCK-046 §6 already charters strikes-derived upgrades of
   IV-surface axes ("skew: ^SKEW proxy → ORATS-strikes-derived… no contract
   change").
2. Columns (v1, decimals throughout — deliberately avoiding the cores
   percent-points foot-gun): `atm_iv_30d`, `atm_iv_60d`, `atm_iv_90d`
   (per-expiry ATM IV from near-ATM chain rows, interpolated in sqrt-time to
   constant maturities), `skew_30d` (25Δ put/call IV structure at ~30d),
   `term_slope_30_90` (atm_iv_90d − atm_iv_30d), `iv_pctile_1y`
   (trailing-252-trading-day percentile of atm_iv_30d, min_periods=63 — the
   established percentile shape). Exact estimator formulas are pinned by the
   C-0 spec before any partition is written.
3. **Provenance honesty is BINDING:** `iv_surface` is chain-derived, NOT the
   vendor's smoothed surface. It is never written into the `cores`/`summaries`
   dataset names. Validation: derived values are compared against the frozen
   23-ETF vendor caches on the 2021-12→2026-05 overlap and the agreement
   stats (per-column median/95p absolute difference, correlation) are
   published in the evidence file — measured, not claimed.
4. Writer: `src/optionsr/ingest/orats/iv_surface_derive.py` (+ driver) under
   the same rails as every lake writer: R3 atomic immutable writes +
   sidecar-only resume; R4 `S3Budget` HALT-never-degrade; byte-stability
   (never overwrite a clean partition); coverage manifest
   `orats/_manifests/iv_surface_universe.parquet`.
5. Reader/code touchpoints authorized: add `iv_surface` to
   `orats_lake.DATASETS`, document in `docs/architecture/data_dictionary.md`,
   record coverage in `config/data_coverage.yaml`, rebuild the inventory
   stats cache. No gate constants, rosters, or liquid_priced thresholds
   change.

## Decision A4 — Provenance record (bucket-loss finding)

The legacy 23-ETF cores/summaries/dailies/hvs/ivrank/monies S3 partitions
(REST-hydrated 2026-05-23, MASTER_LOG.md:948) were lost with the
`optionsrr-orats-569016464204` bucket (NoSuchBucket verified 2026-07-10) and
were never migrated to the successor bucket — only `strikes` was rebuilt
(LOCK-048 / O-2). The local caches (`data/cache/orats/hist-eod-*`,
`data/cache/orats_lake/historical/SPY/*`) are recognized as frozen validation
ground truth.

## Conditions

1. No research-cycle arming authority is granted or implied (that is GATE 4).
   No paper/live authority (LOCK-029 remains reserved).
2. Gate constants, book rosters, liquid_priced thresholds unchanged.
3. Ceilings for the derivation job (from GATE 3): compute runs against the
   LOCAL strikes mirror (55 GB on disk; zero S3 GETs); S3 spend is publish
   PUTs only — ceiling 1.5M S3 requests / 30 GB up. Overrun → HALT +
   operator re-confirmation (§7 >50% rule).
4. Any column addition to `iv_surface` (widening the quant trigger
   vocabulary) requires a further amendment.

## Signatures

- Operator: ____________ (hand-commit ratifies; GATE 3)
- Drafted by: build session 2026-07-10 (Claude, D55 seam), staged only.
