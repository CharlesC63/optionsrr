# LOCK-048 amendment 001 — cores/summaries universe expansion + writer authorization (DRAFT)

**Status:** DRAFT — staged by the build session 2026-07-10 (D55 seam, LOCK-048
precedent); awaiting operator review, hand-commit into
`optionsr_logs/decisions/`, lock_manifest.txt append, and `proceed GATE 3`.

**Amends:** LOCK-048 (RATIFIED 2026-07-10, b11201e). Additive; no LOCK-048
decision is modified or retracted.

---

## Decision A1 — Predicate-derived universe doctrine extends to `cores` and `summaries`

1. LOCK-048 D2's predicate-derived membership doctrine (chain-bearing =
   ≥1 transcoded partition per coverage manifest; research membership
   additionally `liquid_priced`) is extended from the `strikes` dataset to the
   `cores` and `summaries` datasets of the research lake.
2. Coverage manifest: `orats/_manifests/cores_universe.parquet` (and the
   per-month transcode manifests), written by the transcoder in the
   strikes-manifest pattern (one row per ticker/yyyy/mm with day/row counts).
3. Non-strikes reads remain unguarded fail-soft (empty frame on missing
   partitions) exactly as today (`orats_lake.py:475-487` strikes-only guard) —
   this amendment adds coverage *data*, not membership *gates*.

## Decision A2 — Writer authorization (LOCK-012 carve-out)

1. A new transcoder `src/optionsr/ingest/orats/cores_summaries_transcode.py`
   (+ driver `scripts/ingest/transcode_orats_cores_summaries.py`) is
   authorized as an additional legal writer to
   `historical/{ticker}/{cores,summaries}/**` on the research bucket —
   the same carve-out shape LOCK-048 granted `strikes_transcode.py`.
2. Rails are MANDATORY: R3 atomic immutable writes + sidecar-only resume with
   `days_failed` retry; R4 `S3Budget` + a REST-request budget, HALT-never-
   degrade; byte-stability (never overwrite an existing clean partition —
   the surviving SPY partitions are listed and skipped).
3. Sources authorized, in order: (a) the local legacy REST cache
   `data/cache/orats/hist-eod-{cores,summaries}` for the 23-ETF restore
   (C-1); (b) ORATS REST bulk per-trade-date pulls with fields projection for
   the wide universe (C-2), under the GATE 3 ceilings; or (c) an ORATS bulk
   daily-file mirror under `orats/` if the operator selects Option B.

## Decision A3 — Schema is the pinned 7-column projections (no widening)

1. Lake `cores` = `ticker, trade_date, atm_iv_30d, atm_iv_60d, atm_iv_90d,
   iv_pctile_1y, skew_30d` (IV columns stored in vendor percent points,
   normalized ÷100 at read — `orats_lake.py:131`, `data_dictionary.md:118`).
   Lake `summaries` = `ticker, trade_date, iv_30d_smv, iv_60d_smv, iv_90d_smv,
   dlt25Iv30d, dlt75Iv30d` (decimals).
2. The raw→lake mapping is pinned by C-0 from the dual-source SPY overlap
   (parity vs the surviving lake partitions, 1e-12 tolerance); `skew_30d`'s
   raw source field is determined empirically there, never assumed.
3. Widening the projection (new columns) requires a further amendment — column
   additions change the quant-facing trigger vocabulary and therefore the
   effective hypothesis space.

## Decision A4 — Provenance record (bucket-loss finding)

The legacy 23-ETF cores/summaries/dailies/hvs/ivrank/monies S3 partitions
(REST-hydrated 2026-05-23, MASTER_LOG.md:948) were lost with the
`optionsrr-orats-569016464204` bucket (NoSuchBucket verified 2026-07-10) and
were never migrated to the successor bucket — only `strikes` was rebuilt
(LOCK-048 / O-2). The local caches named in A2.3(a) are recognized as the
recovery source of record for the ETF window 2021-12-01→2026-05-22.

## Conditions

1. No research-cycle arming authority is granted or implied. R6 of the
   2026-07-10 build stands; any future cycle requires its own operator gate.
2. No paper/live authority (LOCK-029 remains reserved).
3. Gate constants, book rosters, liquid_priced thresholds unchanged.
4. Ceilings for C-2 (from GATE 3): 2M S3 requests / 50 GB transfer;
   10k ORATS REST GETs. Overrun → HALT + operator re-confirmation
   (§7 >50% rule).

## Signatures

- Operator: ____________ (hand-commit ratifies; GATE 3)
- Drafted by: build session 2026-07-10 (Claude, D55 seam), staged only.
