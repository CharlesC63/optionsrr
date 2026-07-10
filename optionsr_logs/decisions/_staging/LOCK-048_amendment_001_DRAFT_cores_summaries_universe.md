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
3. Source authorized: the operator-managed ORATS bulk daily-file mirror
   under `orats/` on the research bucket (smv_strikes pattern) — the SOLE
   ingress, per Decision A5. The local legacy caches
   (`data/cache/orats/hist-eod-{cores,summaries}`, the surviving SPY lake
   partitions) are VALIDATION ground truth for the C-0 contract only, never
   an ingress path.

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

## Decision A5 — Research-loop data-ingress doctrine (operator ruling 2026-07-10)

1. All research loops consume `s3://optionsrr-703-research-569016464204`
   exclusively. **No Massive or ORATS API calls on the research path** —
   vendor data enters only via (a) operator-managed bulk-file mirrors under
   the research bucket (`orats/…`, the smv_strikes pattern) or (b) the
   Massive vendor flatfile store already chartered for ingest
   (LOCK-045 am-002). Operator ruling verbatim: *"we are using S3
   optionsrr-703-research-569016464204 for all research loops. we are not
   making api calls to Massive and ORATS."*
2. Vendor API usage (Massive, ORATS, Unusual Whales) is reserved for the
   **paper/live trading phase only** — which is not yet reached (live remains
   behind reserved LOCK-029). Operator ruling verbatim: *"The only time we
   would make api calls to Massive, Orats, unusual whales is during paper and
   live trading. which I am not ready for yet. I do not have unusual whales,
   ORATS live api's yet."* No ORATS or UW live API subscription currently
   exists; the observed ORATS datav2 403 is EXPECTED state, not a fault to
   repair.
3. Consequently `scripts/backfill_orats.py` (the LOCK-012 REST driver) is
   RETIRED from the research path; its LOCK-012 sole-writer role is
   superseded by the transcoder writers authorized by LOCK-048 and this
   amendment. The legacy REST caches under `data/cache/orats/hist-eod-*`
   are frozen historical artifacts (validation ground truth per A2.3);
   no consumer refreshes them until the operator provisions live APIs at
   the paper/live stage.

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
