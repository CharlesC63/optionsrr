# GATE 3 PLAN — single-name cores/summaries transcode (STAGED, not executed)

**Written:** 2026-07-10 ~13:05 EDT (post-cycle staging session).
**REVISED 2026-07-10 ~13:20 EDT per operator ruling:** *"we are using S3
optionsrr-703-research-569016464204 for all research loops. we are not making
api calls to Massive and ORATS."* — the REST path (former Option A) is
REMOVED; the sole ingress is operator-mirrored ORATS bulk files under
`orats/` on the research bucket (the smv_strikes pattern). The dead ORATS
API token is therefore NOT a blocker for anything in this plan.
**Status:** STAGED — every execution unit below waits on the operator's
`proceed GATE 3` (+ the mirror item). Nothing in this plan re-arms the
research loop (R6 stands; cycle re-arm is a separate, future operator gate).

## Why

The one authorized zero-seed cycle's only admitted hypothesis
(`H-42dc821f` / `GEN-h3-elevated-iv-downdrift-pdv`) blocked on:

```
trigger column cores.atm_iv_30d not in the lake for any ticker in
['AAPL', 'MSFT', ... 25 liquid single names]: blocked-on-data
```

LOCK-048 D2 expanded **strikes** to the full optionable market; the
**cores/summaries** IV datasets were never expanded. This plan closes that
seam. Landing it flips the admitted hypothesis (and the whole `vol_pricing`
trigger family) from blocked to runnable, verbatim.

## Recon findings (2026-07-10, all machine-verified this session)

1. **The S3 lake has NO cores/summaries partitions at all — for any ticker.**
   `aws s3 ls .../historical/SPY/` → only `PRE strikes/` (same for QQQ, XLK).
   The legacy 23-ETF cores/summaries/dailies/hvs/ivrank/monies partitions,
   REST-built by `scripts/backfill_orats.py` (MASTER_LOG.md:948: 2026-05-23
   hydration, ok=16351), lived on the old bucket — which no longer exists:

   ```
   $ aws s3 ls s3://optionsrr-orats-569016464204/
   An error occurred (NoSuchBucket) ...
   ```

   They were never migrated to the successor bucket (LOCK-045 am-003);
   only strikes were rebuilt (O-2, from the SMV vendor mirror). This is the
   same loss class as the bars lake rediscovered on 2026-07-10 (WORKLOG 03:55).

2. **Two local survivors provide full recovery ground truth:**
   - `data/cache/orats/hist-eod-{cores,summaries}/` — RAW vendor-shaped REST
     cache (dashboard/sleeve-A consumer): **23 ETFs × 1,123 trade dates
     (2021-12-01→2026-05-22)**, one parquet per (ticker,date), 340 cols
     (cores) / 128 cols (summaries), camelCase vendor names. 5.5 GB + 2.2 GB.
   - `data/cache/orats_lake/historical/SPY/{cores,summaries}/` — LAKE-shaped
     MonthPartitions (SPY only, partial: cores 2023-01→2024-06, summaries
     2023-01→2025-04). These pin the projection: lake cores =
     **7 columns** (`ticker, trade_date, atm_iv_30d, atm_iv_60d, atm_iv_90d,
     iv_pctile_1y, skew_30d`), lake summaries = 7 columns (`ticker,
     trade_date, iv_30d_smv, iv_60d_smv, iv_90d_smv, dlt25Iv30d, dlt75Iv30d`).
   - Mapping verified on overlap: SPY 2024-01-05 lake `atm_iv_30d` = 11.72
     (vendor pct points) == raw cores `iv30d` = 11.72. Reader normalizes ÷100
     at load (`orats_lake.py:131,:521-522`; `data_dictionary.md:118,173-174`).

3. **The read path is zero-code.** `load_iv` serves all 8 datasets from
   `historical/{ticker}/{dataset}/yyyy=/mm=/{ticker}_{dataset}_{YYYY-MM}.parquet`
   with NO universe guard on non-strikes datasets (`orats_lake.py:475-487` —
   `NonChainTickerError` is strikes-only); missing partitions fail soft to an
   empty frame. New partitions become readable the moment they land. The
   campaign runner probes coverage live per (dataset, column, ticker)
   (`campaign_runner.py:696-705`) — blocked→runnable flips automatically.

4. **The quant-visibility path is NOT fully zero-code** (three ops/code touchpoints):
   - The cycle inventory samples **SPY only** (`run_loop_cycle.py:320-343`) —
     SPY cores/summaries partitions must exist on the lake (C-1 restores them),
     else cores/summaries never enumerate for quants.
   - The inventory stats cache `optionsr_logs/research/column_stats.json` is
     **frozen once written** (`run_loop_cycle.py:90,383-391`) — it must be
     rebuilt after expansion (C-3), else new coverage never appears.
   - `config/data_coverage.yaml` should record the new coverage: unknown
     datasets are fail-safe for admission but **fail closed** for retest-queue
     lifts (`data_coverage.py:249-257` vs `:292-296`).

5. **ORATS datav2 returns 403 — EXPECTED state, not a fault.** Per the
   operator ruling there is no live ORATS (or UW) API subscription today;
   vendor APIs are reserved for the future paper/live phase (behind
   LOCK-029). The research path never calls them, so this blocks nothing.
   (`backfill_orats.py`, the legacy REST driver, is retired from the research
   path by the same ruling.)

6. **The O-2 transcoder rails are the template:** `strikes_transcode.py`
   provides everything the cores/summaries job reuses: budget-charged mirror
   listing (`list_smv_zip_keys` — new prefix/regex only), zip→frame with a
   pinned header + `SchemaDriftError` hard-fail, `S3Budget` (R4),
   `TranscodeSidecar` days_staged/days_failed resume (R3), atomic
   tmp→replace writes, per-partition `build_manifest` sidecars, and the
   coverage-manifest merge.

7. **The vendor mirror carries no cores/summaries files yet:** `orats/` has
   only `smv_strikes/`. The operator mirrors the ORATS daily cores/summaries
   bulk files (same delivery pipeline as smv_strikes) — this is the one new
   operator-side dependency of this plan.

## Execution units (all gated on `proceed GATE 3`)

- **C-0 — Projection contract from the mirrored files**
  (`C0_CORES_SCHEMA_CONTRACT.md`): once the operator mirrors at least ONE
  day's cores/summaries files, pin the file header (SMV_HEADER-style literal
  pin + `SchemaDriftError` hard-fail) and derive the file→lake 7-column
  projection. Validation is triple-source on the SPY overlap: mirrored-file
  values == local RAW REST cache values (e.g. iv30d 11.72) == surviving lake
  partitions (`atm_iv_30d` 11.72), float tolerance 1e-12. **`skew_30d`'s
  source field is pinned empirically** against the surviving lake partitions
  — no guessing. Both local caches serve as VALIDATION ground truth only
  (per the operator ruling they are not an ingress path).
- **C-1 — Working-window transcode (2022-01→current, cores+summaries):** new
  `cores_summaries_transcode.py` on the O-2 rails: budget-charged mirror
  listing (`orats/smv_cores/{YYYY}/`, `orats/smv_summaries/{YYYY}/` — final
  prefixes match whatever the operator's mirror job writes) → per-day file →
  7-col projection → buffer by (ticker, month) → atomic MonthPartition
  publish + coverage manifest `orats/_manifests/cores_universe.parquet`
  (strikes-manifest pattern). Full market including the 23 ETFs — the ETF
  restore is subsumed (no separate unit); byte-stability rule: the surviving
  SPY partitions are listed and skipped, never overwritten (O-2 precedent).
  **Budget projection:** ~1,135 day-files × 2 datasets ≈ **2.3k mirror GETs**;
  download ≈ **10–45 GB** (day-file size pinned at C-0); ~5,800 tickers ×
  55 months × 2 datasets × 2 objects ≈ **1.28M S3 PUTs (≈ $6.4)**; storage ≈
  **5–15 GB** (INTELLIGENT_TIERING); runtime a few hours, resumable
  (days_failed retry on truncated mirror days — the O-2 lesson), nohup
  background. Proposed ceilings: **2M S3 requests / 100 GB**. Point-in-time
  honest: each date stores exactly the names in that day's file.
- **C-2 — Deep window (2007→2021):** same transcoder, forbid-window guarded
  (cannot write 2022+), chained behind C-1 — mirrors the O-2→O-3 pattern.
  Requires the operator to mirror the deep-window files; ~3,760 day-files ×
  2 datasets GETs, ~4M PUTs (≈$20). Runs only under GATE 3's proceed (or a
  later one if the operator prefers to mirror deep files later); lifting the
  survivorship caveat for IV triggers needs this plus the already-running O-3
  strikes deep backfill.
- **C-3 — Loop visibility wiring:** delete/rebuild
  `optionsr_logs/research/column_stats.json`; record cores/summaries coverage
  in `config/data_coverage.yaml`; (recommended, small PR) generalize the
  SPY-only inventory sampler noted in finding 4.
- **C-4 — Evidence:** post-run verify that
  `campaign_runner._blocked_reason` returns None for the CAMP-54e484f5a8b54505
  spec (eligibility flip proven WITHOUT running any cycle — R6 firewall), +
  coverage counts + sha256 evidence file, GATE-2-style.

## Ingress doctrine (operator ruling, 2026-07-10 — inscribed in amendment A5)

All research loops consume `s3://optionsrr-703-research-569016464204` only.
No Massive or ORATS API calls on the research path. Vendor data enters solely
via operator-managed bulk-file mirrors under the research bucket (`orats/`)
or vendor flatfile stores already chartered for ingest (Massive flatfiles per
LOCK-045 am-002). The legacy REST driver `scripts/backfill_orats.py` is
retired from the research path.

## Governance (staged amendment)

`historical/` writes are LOCK-012-restricted (backfill_orats.py sole legal
writer; strikes_transcode was authorized by LOCK-048). The staged draft
`optionsr_logs/decisions/_staging/LOCK-048_amendment_001_DRAFT_cores_summaries_universe.md`
extends LOCK-048 D2's predicate-derived universe doctrine to cores/summaries
and authorizes the C-1/C-2 transcoder as an additional legal writer (rails
mandatory). Operator hand-commits it at GATE 3 (D40/D55 seam, LOCK-048
precedent).

## Operator items for GATE 3

1. **Mirror the ORATS daily cores/summaries bulk files** into `orats/` on the
   research bucket (same delivery pipeline as `smv_strikes/`): working window
   2022-01→current for C-1; 2007→2021 whenever you want C-2. Even one sample
   day unblocks C-0's contract pinning.
2. Ratify the staged amendment (hand-commit + lock_manifest.txt) — it now
   also inscribes your no-vendor-API ingress ruling (A5).
3. Reply **`proceed GATE 3`** to authorize C-0→C-4 under the posted ceilings.

## Explicit non-goals / firewalls

- **No research-cycle re-arm.** R6 stands; C-4 proves eligibility with a dry
  probe only. A future cycle needs its own operator gate.
- dailies/hvs/ivrank/monies_implied/monies_forecast were ALSO lost from S3
  (same deletion). They are NOT in this plan's scope (cores/summaries only,
  per the operator ask) — logged as follow-on candidates; note the local RAW
  cache only covers cores/summaries/strikes, so the others need REST or the
  old per-day driver once the token is renewed.
- No change to gate constants, rosters, liquid_priced thresholds, or the
  QueryLake (LOCK-045) facade.

---

# v3 REVISION (2026-07-10 ~13:50 EDT) — strikes-derived IV surface

**Operator ruling:** *"the summaries daily are only available on the live
orats api. we have to make do with what we have."* No cores/summaries mirror
will exist. Everything above about mirroring/transcoding vendor
cores/summaries is SUPERSEDED; the recon findings stand.

**What we have is enough:** the strikes lake (full market, 2022-01→2026-07
COMPLETE as of 13:11 today; 2007→2021 in flight via O-3) carries the whole
chain — per-strike IV, greeks, bid/ask. Every IV feature the blocked
hypothesis family needs is derivable from it. LOCK-046 §6 already charters
strikes-derived IV-surface axes.

## Revised units (gated on `proceed GATE 3`)

- **C-0 — `iv_surface` derivation spec:** pin the estimators (ATM IV per
  expiry from near-ATM rows → sqrt-time interpolation to 30/60/90d constant
  maturity; 25Δ skew at ~30d; term slope; trailing-1y percentile). Golden
  check: derived SPY/QQQ values vs the frozen 23-ETF vendor caches
  (2021-12→2026-05 overlap) — publish per-column agreement stats (median/95p
  abs diff, correlation). Honest labeling: chain-derived, never written into
  `cores`/`summaries`.
- **C-1 — Derivation job (working window 2022-01→current, full market):**
  reads the LOCAL strikes mirror (55 GB, 8,008 tickers on disk — **zero S3
  GETs, zero vendor traffic**); computes per (ticker, trade_date); publishes
  `historical/{ticker}/iv_surface/yyyy=/mm=/` MonthPartitions + coverage
  manifest. Budget: ~5,800 × 55 × 2 objects ≈ **640k PUTs (≈$3.2)**, ~2–5 GB
  up, compute a few hours local. Ceiling: 1.5M S3 requests / 30 GB.
- **C-2 — Deep window (2007→2021):** same job after O-3 finishes (and after
  O-3b heals the 37-col vintage days). Separate launch, same ceilings ×3.
- **C-3 — Loop visibility wiring (small PR):** `iv_surface` into
  `orats_lake.DATASETS` + data_dictionary.md + `config/data_coverage.yaml`;
  delete/rebuild `optionsr_logs/research/column_stats.json`; (recommended)
  generalize the SPY-only inventory sampler.
- **C-4 — Evidence:** coverage counts + validation stats + sha256, and the
  dry probe: a re-specified `iv_surface.atm_iv_30d` trigger over the 25-name
  universe passes `_blocked_reason` (NO cycle re-arm — that is GATE 4).
  Note: CAMP-54e484f5a8b54505 as written triggers on `cores.atm_iv_30d`; the
  cores dataset stays frozen, so the hypothesis re-enters via a future
  cycle's fresh proposal against the `iv_surface` vocabulary — honest
  provenance beats verbatim unblocking.

## Revised operator items

1. Hand-commit the staged amendment (now v3: ingress doctrine + frozen
   cores/summaries + `iv_surface` authorization).
2. Reply `proceed GATE 3`. (No mirror item, no token item — nothing external
   is needed anymore.)
