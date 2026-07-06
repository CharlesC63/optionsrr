# LOCK-009 v2 — OptionsRR Phase 9 Universe Redesign

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Status:** LOCKED
**Locked date:** 2026-05-21
**Supersedes:** LOCK-009 v1 (113-ticker design, partial Phase 8 backfill, 79 tickers landed)
**Owner:** Charles Lyding + Lead-AI
**Related locks:** LOCK-010 (MarketState schema — amended), LOCK-012 (S3 canonical bucket — unchanged), LOCK-014 (proposed: Massive carve-out)

---

## 1. Summary

LOCK-009 v1 selected 113 tickers by liquidity heuristics with limited tier justification. Partial Phase 8 backfill landed 79 of 113 tickers (3-source schema only) before the project pivoted. v2 redesigns the universe around principled AFML breadth requirements (purged k-fold, MDA, PBO, CPCV) and expands the ORATS source set from 3 to 13 endpoints, adds ~25 Massive indices across 3 tiers, and commits to a clean-slate backfill into a nuked `optionsrr-orats-569016464204` bucket.

**Net change vs v1:**
- Universe: 113 → ~143 tickers (+27%), tier-justified
- ORATS sources: 3 → 13 endpoints (cores, strikes, dailies, monies/implied, monies/forecast, summaries, hvs, ivrank, gex_real†, vix_slope†, divs, earnings, splits)
- Indices: 0 → ~25 (^SPX, ^VIX family, sector + rates + specialty)
- Vendor split: ORATS (options + corp actions) + Massive (equity OHLCV + indices)
- Storage: ORATS bucket nuked + reused; Massive lands under `optionsrr-data-569016464204/historical/massive/...` (LOCK-012 carve-out)
- Timeframe: **daily only** for v2; intraday deferred to v3
- Retrain: full Regime HMM retrain (Option A) — MarketState v1.2.0 → MODEL v0.2.0 → NODE v0.2.0

† `gex_real` and `vix_slope` are derived feature pipelines, not raw ORATS endpoints. Stored under the same bucket prefix for consistency, written by Lead-C's feature engineering layer (not the raw backfill).

---

## 2. Why redesign (vs. continue v1 backfill)

### 2.1 v1 limitations
- **No tier justification:** ticker list was liquidity-sorted, not designed around regime spine + sector breadth + vol regime breadth.
- **3-source schema undersized for AFML:** missing implied surfaces, forecasts, IV rank, HV term structure, divs/earnings/splits — all required for meta-labeling and structural break features (AFML Ch. 3, Ch. 17).
- **No index data:** regime classification was relying on SPY/UVXY proxies only; ^VIX9D, ^VIX3M, ^VIX6M, ^SKEW, ^MOVE, ^TNX-^IRX spread all unavailable.
- **Survivorship-blind:** v1 was implicitly survivorship-biased (chose 2026 high-liquidity names). v2 documents this and roadmaps a v3 PIT (point-in-time) upgrade.
- **Incomplete:** only 79 of 113 tickers backfilled before pivot.

### 2.2 AFML breadth math
For purged k-fold + CPCV + PBO to produce statistically meaningful results:
- **Min tickers:** ~140 for cross-sectional MDA to separate signal from noise (López de Prado, AFML Ch. 8, Ch. 11)
- **Min sources per ticker:** strikes + dailies + monies enable IV surface features; summaries + hvs enable HV term structure; ivrank enables percentile features; divs/earnings/splits enable event-aware purging
- **Min indices:** ^VIX family + ^SKEW + ^MOVE + rates curve (^IRX/^FVX/^TNX/^TYX) for regime classification per Ch. 17 (structural breaks)

v1's 113 × 3 sources + 0 indices fails all three.

### 2.3 Why nuke vs. incrementally extend
- v1's 79-ticker partial backfill mixes schemas — adding 10 new ORATS sources to 79 partial tickers + a fresh 13-source backfill to 64 new tickers creates a versioning nightmare.
- Bucket has S3 versioning enabled — pre-nuke snapshot of 79 ticker prefixes saved to `optionsr_logs/snapshots/orats_bucket_pre_v2_nuke_20260521_024226.txt`. Nuke executed 2026-05-21 ~03:18 EDT: 54,110 object versions deleted, 0 delete markers, bucket verified empty, versioning re-enabled.
- Clean-slate backfill is ~15-25 hr wall-clock; estimated cost dominated by `strikes` (~95% of storage) regardless of incremental vs. clean.

---

## 3. Universe composition (~143 tickers)

Full ticker list in `config/universe_v2.yaml`. Summary:

| Tier | Count | Role | Examples |
|---|---|---|---|
| 1 — Broad ETFs | 4 | Beta benchmark, regime anchor | SPY, QQQ, IWM, DIA |
| 2 — SPDR sectors | 11 | Sector dispersion, rotation signals | XLK, XLF, XLE, XLV, XLI, XLC, XLU, XLY, XLP, XLRE, XLB |
| 3 — Industry ETFs | 8 | Sub-sector dispersion | SMH, XBI, KRE, ITB, IYR, XOP, GDX, ARKK |
| 4 — Vol proxies | 3 | ^VIX-family ETF proxies | UVXY, VXX, SVXY |
| 5 — MAG7 | 7 | Mega-cap idiosyncratic vol | AAPL, MSFT, GOOGL, AMZN, META, NVDA, TSLA |
| 6 — S&P 100 spine | ~95 | Cross-sectional breadth (ex-MAG7) | Current OEX constituents minus MAG7 |
| 7 — High-vol singles | ~15 | Tail-risk + retail-driven names | COIN, SMCI, MARA, RIOT, RIVN, SOFI, HOOD, AFRM, BABA, NIO, NU, CCL, DKNG, ROKU, PLTR |
| **Total** | **~143** | | |

### 3.1 Survivorship bias acknowledgment
S&P 100 spine uses **current (2026-05-21) OEX constituents**, not point-in-time historical membership. This is a known limitation:
- Mitigation: tiers 1-4 are ETF-based (not single-stock survivorship-biased)
- Mitigation: Tier 7 explicitly includes recent IPOs / volatile names (RIVN, COIN, SOFI, AFRM, HOOD, NU) to dilute spine bias
- v3 upgrade: ingest CRSP or Compustat PIT constituent history; rerun backfill with point-in-time membership masks
- **Documented in feature card metadata** so downstream models can apply backtest discounts

### 3.2 PLTR placement
PLTR is in Tier 7 (high-vol singles), not Tier 6 (S&P 100 spine), despite OEX membership. Rationale: retail-driven vol profile clusters with Tier 7 names for HRP (AFML Ch. 16) and regime work.

---

## 4. ORATS source set (13 endpoints)

| # | Source | Purpose | AFML use |
|---|---|---|---|
| 1 | `cores` | EOD options snapshot | Baseline IV, term structure |
| 2 | `strikes` | Full strike-level chain | Surface features, skew (~95% of storage) |
| 3 | `dailies` | Daily summary stats | OHLC, volume, OI per ticker |
| 4 | `monies/implied` | Implied moneyness | Surface across moneyness buckets |
| 5 | `monies/forecast` | Forecast moneyness | Ch. 3 meta-labeling targets |
| 6 | `summaries` | Aggregated EOD | Term structure aggregation |
| 7 | `hvs` | Historical volatility | HV/IV spread, Ch. 17 structural breaks |
| 8 | `ivrank` | IV rank/percentile | Percentile features, regime |
| 9 | `gex_real` † | Gamma exposure (derived) | GEX features, dealer positioning |
| 10 | `vix_slope` † | VIX term slope (derived, SPY partition) | Vol regime classifier input |
| 11 | `divs` | Dividend events | Event-aware purging (Ch. 7) |
| 12 | `earnings` | Earnings events | Event-aware purging (Ch. 7) |
| 13 | `splits` | Split/corp actions | Corp action adjustment |

† Derived pipelines, written by Lead-C, not raw vendor pulls. Stored at `historical/{ticker}/{gex_real|vix_slope}/...` for path consistency. `vix_slope` is SPY-partitioned only (not per-ticker — it's a market-wide feature).

ORATS endpoint catalog confirmed against [datav2 docs](https://docs.orats.io/datav2-api-guide/data.html) on 2026-05-21.

---

## 5. Massive indices (~25 across 3 tiers)

| Tier | Count | Role | Tickers |
|---|---|---|---|
| I-1 — Core + vol | 10 | Benchmark + ^VIX family | ^SPX, ^NDX, ^DJI, ^RUT, ^VIX, ^VVIX, ^VIX9D, ^VIX3M, ^VIX6M, ^SKEW |
| I-2 — Sector + rates | 9 | Breadth + curve | ^OEX, ^MID, ^SML, ^XSP, ^TNX, ^TYX, ^FVX, ^IRX, ^DXY |
| I-3 — Specialty | 7 | Cross-asset vol + breadth | ^RVX, ^GVZ, ^OVX, ^MOVE, ^TICK, ^TRIN, ^ADD |

Source: Massive Index endpoint (user holds entitlement). Daily OHLCV only for v2.

Massive equity OHLCV ingestion for the 143 tickers is a separate workstream — covered in PR-Q.2.

---

## 6. Storage layout

### 6.1 ORATS (canonical bucket per LOCK-012, unchanged)
```
s3://optionsrr-orats-569016464204/historical/{ticker}/{source}/yyyy=YYYY/mm=MM/...
```
- Sole writer: `scripts/backfill_orats.py` (extended in PR-Q.1)
- Sole reader contract: feature card readers in `optionsrr/features/` (per LOCK-006)

### 6.2 Massive (new carve-out — PROPOSED LOCK-014)
```
s3://optionsrr-data-569016464204/historical/massive/indices/{^TICKER}/yyyy=YYYY/mm=MM/...
s3://optionsrr-data-569016464204/historical/massive/equities/{TICKER}/yyyy=YYYY/mm=MM/...
```
- Sole writer: `scripts/backfill_massive.py` (new, PR-Q.2)
- Reuses `optionsrr-data-569016464204` (already holds SPY/VIX regime data — coexists peacefully)
- LOCK-012 amended (not violated) via vendor-prefix carve-out: `historical/massive/...` is reserved for Massive-sourced data; raw ORATS never writes here.

---

## 7. Regime retrain decision — Option A

**Chosen:** Full Regime HMM retrain via MarketState schema bump.

**Rationale:** Adding ^VIX9D, ^VIX3M, ^SKEW, ^MOVE, rates curve to the feature set changes the input space dimensionality. Continuing with MarketState v1.1.0 would either (a) ignore the new features (waste) or (b) require ad-hoc concatenation (schema chaos).

**Chain:**
1. **MarketState v1.2.0** (Lead-Platform, PR-Q.4) — schema bump, new fields populated from real Massive feeds
2. **Regime MODEL v0.2.0** (Lead-C, PR-Q.5) — retrain HMM on extended feature set, supersedes PR-P.1
3. **Regime NODE v0.2.0** (Lead-Runtime, PR-Q.6) — wire new model into pipeline, supersedes PR-P.2
4. **MarketState population** (Lead-Runtime, PR-Q.7) — replace stub feeds with real Massive data, subsumes scope of P.2.3.b

**LOCK-010 amendment:** field list extended; semver bump 1.1.0 → 1.2.0 with explicit migration notes in `optionsr_logs/decisions/LOCK-010-amendment-v2.md` (to be drafted in PR-Q.4 by Lead-Platform).

---

## 8. Backfill scale + execution

- **ORATS:** ~143 tickers × ~10yr × 13 sources ≈ 85-135 GB, 15-25 hr wall-clock (strikes dominates)
- **Massive indices:** ~25 indices × ~10yr × 1 source ≈ ~100 MB, ~5 min wall-clock
- **Execution:** OOB run by Charles (PR-Q.3), not in CI (rate limits + cost)

---

## 9. Rollback

If v2 backfill fails or universe needs adjustment:
- Pre-nuke snapshot: `optionsr_logs/snapshots/orats_bucket_pre_v2_nuke_20260521_024226.txt` (79 v1 tickers, recoverable from S3 versioning until Lifecycle expiry)
- Revert path: re-run v1 `backfill_orats.py` against snapshot ticker list; rollback `config/universe.yaml` to v1 sha256 `71b269818da540590fd9b3147d3fce6b41876b6a3740c336503aad28067783e1`
- Regime fallback: MODEL v0.1.0 + NODE v0.1.0 remain tagged and runnable

---

## 10. Open items (tracked separately)

- IAM key `AKIAYI7AGGNGG3KFYCSF` rotation after v2 validates (exposed in workspace setup files)
- v3 PIT constituent history upgrade (CRSP/Compustat)
- v3 intraday timeframe (currently deferred — daily only)
- KB4 buckets (`kalshibot4-*`) — separate project, user decision
- Predecessor `optionsr-*` buckets — separate cleanup workstream (deletion-by 2026-06-21 per MASTER_LOG)

---

## 11. PR chain (Phase 9 v2 — see Phase9_v2_plan.md for full detail)

```
PR-Q.1 (Lead-Infra) — extend backfill_orats.py to 13 sources
   └─ PR-Q.2 (Lead-Infra) — new backfill_massive.py for ~25 indices + 143 equities
       └─ PR-Q.3 (Charles OOB) — execute 15-25hr backfill
           └─ PR-Q.4 (Lead-Platform) — MarketState v1.2.0 schema bump
               └─ PR-Q.5 (Lead-C) — Regime MODEL v0.2.0
                   └─ PR-Q.6 (Lead-Runtime) — Regime NODE v0.2.0
                       └─ PR-Q.7 (Lead-Runtime) — MarketState real-feed wiring
                           └─ Phase 9 Sleeve A v0.1.0 lift
```

---

**Signed:** Charles Lyding, Lead-AI
**Locked:** 2026-05-21
