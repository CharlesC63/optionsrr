# GATE 3 PLAN — single-name cores/summaries transcode (STAGED, not executed)

**Written:** 2026-07-10 ~13:05 EDT (post-cycle staging session).
**Status:** STAGED — every execution unit below waits on the operator's
`proceed GATE 3` (+ the token repair item). Nothing in this plan re-arms the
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

5. **ORATS REST is currently dead — operator repair item.** Token present
   (36 chars) but:

   ```
   $ curl .../datav2/hist/cores?token=***&tradeDate=2024-01-02   → 403
   $ curl .../datav2/hist/dailies?token=***&ticker=SPY&...       → 403
   ```

6. **Existing ingest machinery reusable:** `backfill_orats.py` is
   manifest-resumable but per-(ticker,day) REST — **13.2M GETs for the wide
   universe: not viable**. The viable shape is bulk per-trade-date pulls
   (`hist/cores?tradeDate=D` returns the full ~5,800-name universe — the
   endpoint accepts trade-date-only queries) transposed to MonthPartitions,
   exactly the O-2 transcoder pattern. `strikes_transcode.py` provides the
   rails to reuse: `S3Budget` (R4), `TranscodeSidecar` days_staged/days_failed
   resume (R3), atomic tmp→replace writes, coverage-manifest merge, and
   `manifest.py::build_manifest` sidecars.

7. **Vendor mirror carries no cores files:** `orats/` has only `smv_strikes/`.
   A file-based path (Option B) needs a NEW ORATS file entitlement + mirror sync.

## Execution units (all gated on `proceed GATE 3`)

- **C-0 — Projection contract + REST smoke** (`C0_CORES_SCHEMA_CONTRACT.md`):
  derive the raw→lake column projection from the dual-source SPY overlap
  (2023-01→2024-06): `iv30d/iv60d/iv90d → atm_iv_30d/60d/90d` (pct points,
  stored unscaled), `ivPctile1y → iv_pctile_1y`, **`skew_30d` source field
  pinned empirically** (candidate raw fields validated value-for-value against
  the surviving lake partitions; no guessing), summaries mapping likewise
  (`dlt25Iv30d`/`dlt75Iv30d` pass through). Parity gate: transformed raw ==
  surviving lake partitions bit-for-bit (float tolerance 1e-12) over the full
  overlap. After token renewal: ONE bulk-date REST smoke
  (`hist/cores?tradeDate=2024-01-02&fields=<7-col projection>`) to pin
  rows/day, pagination, bytes/day, and plan entitlement — measured numbers
  posted before C-2 launches.
- **C-1 — ETF restore (zero ORATS dependency):** transcode the local RAW cache
  → lake MonthPartitions for the 23 ETFs, cores+summaries, 2021-12→2026-05-22.
  ~23 × ~54 months × 2 datasets ≈ 2.5k partitions (+manifest sidecars) ≈
  **5k PUTs, <1 GB up — negligible cost**. Restores SPY so the inventory
  sampler works. Skip-if-clean vs the surviving SPY partitions (byte-stability
  rule: never overwrite an existing clean partition — O-2 precedent).
- **C-2 — Wide-universe backfill (REST bulk, 2022-01→current):** new
  `cores_summaries_transcode.py` (strikes_transcode rails): per-trade-date
  bulk GET with fields projection → buffer by (ticker, month) → atomic
  MonthPartition publish + coverage manifest
  `orats/_manifests/cores_universe.parquet` (strikes-manifest pattern).
  **Budget projection:** ~1,135 trading days × 2 datasets × ~1–3 paginated
  GETs ≈ **2.3–7k REST GETs** (limit 1,000/min — trivial); download with
  7-col projection ≈ **1–3 GB**; ~5,800 tickers × 55 months × 2 datasets ×
  2 objects ≈ **1.28M S3 PUTs (≈ $6.4)**; storage ≈ **5–15 GB**
  (INTELLIGENT_TIERING); runtime a few hours, resumable, nohup background.
  Proposed ceilings: **2M S3 requests / 50 GB; 10k REST GETs**. Point-in-time
  honest: each date stores exactly the names ORATS served that date.
- **C-3 — Loop visibility wiring:** delete/rebuild
  `optionsr_logs/research/column_stats.json`; record cores/summaries coverage
  in `config/data_coverage.yaml`; (recommended, small PR) generalize the
  SPY-only inventory sampler noted in finding 4.
- **C-4 — Evidence:** post-run verify that
  `campaign_runner._blocked_reason` returns None for the CAMP-54e484f5a8b54505
  spec (eligibility flip proven WITHOUT running any cycle — R6 firewall), +
  coverage counts + sha256 evidence file, GATE-2-style.

## Source options

- **Option A (RECOMMENDED): REST bulk per trade-date** — needs only the token
  repair; data is API-shaped (same provenance as the legacy lake); fields
  projection keeps transfer tiny. Risk: plan entitlement for trade-date-only
  bulk queries — pinned by the C-0 smoke before any budget is spent.
- **Option B: ORATS bulk daily files** mirrored to `orats/` (smv_strikes
  pattern). Zero REST; but requires operator to confirm/purchase file
  entitlement + new mirror sync. Keep as fallback if A's entitlement fails.

## Governance (staged amendment)

`historical/` writes are LOCK-012-restricted (backfill_orats.py sole legal
writer; strikes_transcode was authorized by LOCK-048). The staged draft
`optionsr_logs/decisions/_staging/LOCK-048_amendment_001_DRAFT_cores_summaries_universe.md`
extends LOCK-048 D2's predicate-derived universe doctrine to cores/summaries
and authorizes the C-1/C-2 transcoder as an additional legal writer (rails
mandatory). Operator hand-commits it at GATE 3 (D40/D55 seam, LOCK-048
precedent).

## Operator items for GATE 3

1. **Renew the ORATS API token** (403 on all datav2 endpoints — probe above).
2. Ratify the staged amendment (hand-commit + lock_manifest.txt).
3. Reply **`proceed GATE 3`** to authorize C-0→C-4 under the posted ceilings.
   (Option B instead requires your entitlement decision first.)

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
