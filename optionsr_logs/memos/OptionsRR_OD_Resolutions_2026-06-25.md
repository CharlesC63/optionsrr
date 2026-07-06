# OptionsRR — Operator Decisions OD-A through OD-D — Resolution Memo

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Date:** 2026-06-25 (EDT)
**Operator:** Charles Lyding
**Repo HEAD:** `ba6e973` (Wave α merged)
**Context:** Post-ORATS-bulk-landed (175 GB Strikes; 2007-01-03 → 2026-06-24) operator-decision round gating M1.x Lead prompts.

---

## Summary

All four open operator decisions are now **LOCKED**. M1.x Lead prompts unblocked.

| ID | Decision | Resolution |
|----|----------|------------|
| **OD-A** | ORATS analytic-layer gap | **Drop earnings-aware features for v1** |
| **OD-B** | S3 research-lake architecture | **Two-tier: S3-truth + Mac-mini-cache** |
| **OD-C** | Upload format | **Raw zips + transcoded Parquet** |
| **OD-D** | Bucket layout | **Single bucket + `query_lake.py` facade** |

---

## OD-A — ORATS analytic-layer gap → **DROP earnings-aware features for v1**

### What this means
- v1 quant hypothesis space is **earnings-agnostic**. No `wksNextErn` filtering, no `exErnIv30d` decomposition, no `impliedEarningsMove` features, no earnings-month adders.
- `query_lake.py` derives **only** the earnings-independent analytic layer from Strikes:
  - `iv30d`, `iv60d`, `iv90d` — ATM √τ interpolation of `smoothSmvVol`
  - `orFcst20d` — `extVol` interpolated at 20d ATM tenor (per ORATS spec, `extVol` IS the forecast surface)
  - `slope`, `deriv` — per-expiry SMV-smile fit using ORATS formula
  - `contango` — derived `iv30d/iv1y` ratio
  - `ivRank1y`, `ivPct1y` — computed from rolling year of derived `iv30d`
  - HV (any window) — from Massive close history
- **No earnings calendar service** is built in M1.x.

### What's deferred (NOT cancelled)
Earnings-aware features become a **v2 backlog item** under a future LOCK. The substrate (`extVol` bakes the earnings effect implicitly) means a future v2 can layer in:
- Earnings-calendar ingest (free Massive/Finnhub endpoint OR ORATS Summaries bulk)
- `exErnIv30d` decomposition
- Earnings-vol-crush, post-earnings-drift, dispersion hypothesis families

The Strikes substrate is **forward-compatible** — v2 quants can mine the same 175 GB once an earnings calendar is layered on.

### Quant impact
- **Q-A / Q-B / Q-C hypothesis seeding for M3.2** must be earnings-agnostic. Acceptable hypothesis families for v1:
  - IV term-structure (contango/backwardation)
  - IV rank/percentile mean reversion
  - Realized-vs-implied (`iv30d` vs `orFcst20d`)
  - Skew (25-delta risk reversal from SMV-fit smile)
  - Gamma/dealer-positioning (delta-weighted OI from Strikes)
  - Cross-sectional dispersion (within UNIVERSE_134)
- **Banned for v1:** any feature whose generating process requires knowledge of next/last earnings date.

### Cascade
- **M1.4 (PR-ORATS-LIB-001)** Lead prompt simplifies: no earnings-calendar service. `query_lake.py` ships with the 6 derived analytic helpers above + golden-record CI fixture validating against one-time `delayed-cores` snapshots.
- **§14.5 status-log** new entry: `OD-A: earnings-aware features deferred to v2; v1 ships analytic-layer-without-earnings`.
- **Master plan deltas:** new Δ18 `OD-A resolution` added.

---

## OD-B — S3 research-lake architecture → **Two-tier: S3-truth + Mac-mini-cache**

### Topology

```
┌─────────────────────────────────────────────────────────────────┐
│                    S3 (us-east-1, source of truth)              │
│  s3://optionsrr-research-lake/                                  │
│    massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet             │
│    massive-indices/by-symbol/{SYM}/{YYYY}.parquet               │
│    orats-strikes/raw/ORATS_SMV_Strikes_{YYYYMMDD}.zip           │
│    orats-strikes/by-ticker/{TICKER}/{YYYY}.parquet              │
│  Storage: S3 Intelligent-Tiering (auto-cold past 90d)           │
│  IAM:                                                            │
│    MacBook (dev surface) — s3:* (RW)                            │
│    Mac mini (execution host) — s3:GetObject + ListBucket (R)    │
└─────────────────────────────────────────────────────────────────┘
                  ▲                                  │
                  │ writes (one-shot bulk +          │ AM cache sync
                  │ daily ingest from MacBook)       │ (delta GETs)
                  │                                  ▼
   ┌──────────────────────────┐    ┌────────────────────────────────┐
   │ MacBook Pro M3 Max       │    │ Mac mini M4                    │
   │ (dev + ingest writer)    │    │ (autonomous-fund execution)    │
   │ /Users/.../optionsrr/    │    │ ~/.optionsrr/lake-cache/       │
   │                          │    │   UNIVERSE_134 × last 2y       │
   │ MacBook owns:            │    │   ~10-15 GB hot slice          │
   │  - bulk upload           │    │ Refreshed each AM via launchd  │
   │  - daily ingest          │    │ sync_lake_cache.py daemon      │
   │  - PR development        │    │ Pre-market-open guaranteed     │
   └──────────────────────────┘    └────────────────────────────────┘
```

### Why two-tier (vs S3-only or local-only)
- **S3-only:** every quant query hits network → latency kills iteration; egress costs grow with backtest volume
- **Mac-mini-only:** no source-of-truth backup; loses Q-A/Q-B/Q-C reproducibility across machines; can't onboard new dev surface
- **Two-tier (chosen):** S3 = truth + backup + cross-machine reproducibility; Mac-mini-cache = hot-slice for live execution + intraday quant iteration. Cache miss falls through to S3.

### Cost estimate
- Storage: ~225 GB × $0.023/GB/mo Intelligent-Tiering frequent tier → **~$5/mo**, dropping to ~$2/mo after 90d auto-tier
- Requests: ~1000 GET/mo for cache sync + ad-hoc quant pulls → **<$1/mo**
- Egress: Mac-mini sync stays under 50 GB/mo (deltas only) → **~$4/mo** at $0.09/GB
- **Total: ~$5-10/mo**

### Cascade
- **M1.0 (NEW)** task: MacBook → S3 bulk upload of 175 GB ORATS
- **M1.1 / M1.2:** Massive writers target `optionsrr-research-lake` bucket (NOT legacy `optionsrr-data-*`)
- **M1.5.5 (NEW)** task: `sync_lake_cache.py` daemon on Mac mini via launchd
- **LOCK-045 draft** authored after OD-B/C/D resolution; covers IAM split, facade contract, cache freshness SLA

---

## OD-C — Upload format → **Raw zips + transcoded Parquet**

### What gets uploaded
For each daily ORATS Strikes file (`ORATS_SMV_Strikes_YYYYMMDD.zip`):
1. **Raw zip** → `s3://optionsrr-research-lake/orats-strikes/raw/ORATS_SMV_Strikes_YYYYMMDD.zip`
   - Immutable forensic copy; verbatim ORATS bytes
   - Audit trail for "did we transcode correctly?"
2. **Per-ticker per-year Parquet** → `s3://optionsrr-research-lake/orats-strikes/by-ticker/{TICKER}/{YYYY}.parquet`
   - Query-optimized for quant workflows
   - Snappy compression, sorted by `trade_date`, partitioned by ticker

### Why both (vs Parquet-only or raw-only)
- **Raw-only:** every quant query incurs unzip+CSV-parse cost; 175 GB → ~1.2 TB unpacked CSV → slow
- **Parquet-only:** loses forensic audit; can't re-derive if transcode logic has a bug
- **Both (chosen):** raw is cheap insurance (Intelligent-Tiering pushes it cold after 90d → ~$0.50/mo for the raw tier); Parquet is the hot query path

### Transcode contract
- `scripts/transcode_orats_to_parquet.py` (M1.5):
  - Reads raw zip
  - Validates 39-field schema
  - Sorts by `(ticker, trade_date, expirDate, strike)`
  - Writes per-ticker per-year Parquet with Snappy
  - SHA256 manifest of source zip embedded in Parquet metadata for traceability
- **Idempotent:** re-running on same source produces byte-identical Parquet output

### Cascade
- **M1.5 (PR-ORATS-INGEST-001)** Lead prompt scope expands to include `transcode_orats_to_parquet.py` + daily ingest service
- **Storage doubling:** 175 GB raw + ~80-120 GB Parquet (Parquet typically 0.5-0.7× of raw zip due to columnar compression on top of zip)
- Updated total lake size estimate: **~280-300 GB**

---

## OD-D — Bucket layout → **Single bucket + `query_lake.py` facade**

### Layout
```
s3://optionsrr-research-lake/
  massive-stocks/
    raw/                                      (Massive source bytes if any)
    by-ticker/{TICKER}/{YYYY}.parquet
  massive-indices/
    raw/
    by-symbol/{SYM}/{YYYY}.parquet
  orats-strikes/
    raw/ORATS_SMV_Strikes_{YYYYMMDD}.zip
    by-ticker/{TICKER}/{YYYY}.parquet
```

### Why single (vs three substrate buckets)
- **Three buckets:** triples IAM policy surface; CloudTrail/lifecycle policy management triples; no concrete benefit since access pattern is uniform across substrates
- **Single (chosen):** one IAM policy, one bucket policy, one lifecycle rule; substrate isolation enforced by **prefix**, not bucket boundary

### Facade contract — `src/optionsr/data/query_lake.py`
Matches existing `query_orats.py` doctrine. Single entry point for all substrate reads:

```python
# query_lake.py public API (sketch — to be detailed in M1.4 Lead prompt)
class QueryLake:
    def stocks(ticker: str, start: date, end: date) -> pd.DataFrame: ...
    def indices(symbol: str, start: date, end: date) -> pd.DataFrame: ...
    def strikes(ticker: str, trade_date: date, dte: tuple[int, int] | None = None,
                delta: tuple[float, float] | None = None) -> pd.DataFrame: ...
    def iv30d(ticker: str, trade_date: date) -> float: ...           # derived
    def iv60d(ticker: str, trade_date: date) -> float: ...           # derived
    def iv90d(ticker: str, trade_date: date) -> float: ...           # derived
    def or_fcst_20d(ticker: str, trade_date: date) -> float: ...     # derived from extVol
    def slope(ticker: str, trade_date: date, dte: int) -> float: ... # derived
    def deriv(ticker: str, trade_date: date, dte: int) -> float: ... # derived
    def contango(ticker: str, trade_date: date) -> float: ...        # derived
    def iv_rank_1y(ticker: str, trade_date: date) -> float: ...      # derived

    # NB: NO earnings-aware methods in v1 per OD-A.
    # Transparent fall-through: cache (Mac mini) → S3 (truth).
```

### Cascade
- **M1.4 (PR-ORATS-LIB-001)** Lead prompt is the canonical home for `query_lake.py` + all 7 derived helpers + golden-record CI fixture
- **LOCK-045** §3 inscribes the facade contract; any future substrate (or v2 earnings layer) MUST extend the facade, not bypass it
- **CI guardrail:** allowlist test rejects any new `boto3.client('s3').get_object` outside `query_lake.py`

---

## §14.5 Status-Log Entry (to append v3)

```
2026-06-25 (PM): OD-A through OD-D all locked.

OD-A (ORATS analytic-layer gap): DROP earnings-aware features for v1. Earnings
calendar deferred to v2 backlog. query_lake.py derives 7 analytic-layer fields
from Strikes (iv30d/60d/90d, orFcst20d, slope, deriv, contango, ivRank1y) —
all earnings-independent. Strikes substrate remains forward-compatible for
future v2 earnings-aware layer.

OD-B (S3 architecture): Two-tier S3-truth + Mac-mini-cache. S3 single source
of truth in us-east-1 with Intelligent-Tiering. Mac mini holds UNIVERSE_134
last-2-years hot slice (~10-15 GB) via launchd-managed sync_lake_cache.py
daemon refreshing pre-market-open. IAM: MacBook RW, Mac mini R-only.

OD-C (Upload format): Raw zips + transcoded per-ticker per-year Parquet.
Raw for forensic audit (cold-tier after 90d ~$0.50/mo). Parquet for quant
queries. Idempotent transcode with SHA256 manifest embedded in Parquet
metadata for traceability.

OD-D (Bucket layout): Single bucket s3://optionsrr-research-lake with
substrate isolation by prefix. query_lake.py facade is the sole entry point;
CI allowlist rejects boto3 S3 access outside the facade.

Cascade: M1.0 (S3 upload) + M1.5.5 (Mac mini sync daemon) added to campaign.
M1.4 simplifies (no earnings-calendar service). LOCK-045 to be authored
covering IAM/facade/cache-freshness. Total calendar: 55-80 working days.
```

---

## Master Plan Deltas — Δ18 through Δ21 (NEW)

| Δ | Section | Change |
|---|---------|--------|
| Δ18 | §14.5 + LOCK-045 | OD-A resolution: drop earnings-aware features for v1; defer to v2 |
| Δ19 | §7 + LOCK-045 | OD-B resolution: two-tier S3 + Mac-mini-cache topology |
| Δ20 | §7 + LOCK-045 | OD-C resolution: dual-format upload (raw + Parquet) |
| Δ21 | §7 + LOCK-045 | OD-D resolution: single bucket + query_lake.py facade |

---

## Next Actions

1. **Operator commit batch** (Δ11/Δ10/Δ4/Δ12/Δ13/Δ9/Δ7/Δ8/Δ6/Δ14/Δ15 + new Δ18/Δ19/Δ20/Δ21)
2. Write **LOCK-045 draft** — covers IAM split, facade contract, cache freshness SLA, single-bucket layout
3. **M0.3** — PR-CI-BASELINE-001 Lead prompt (4 workflows green)
4. **M1.0** — S3 bulk upload runbook
5. **M1.1** / **M1.2** — Massive top-up + Massive indices Lead prompts
6. **M1.3** — Regime service Lead prompt
7. **M1.4** — query_lake.py Lead prompt (simplified per OD-A)
8. **M1.5** — ORATS ingest + transcode Lead prompt
9. **M1.5.5** — Mac mini sync daemon Lead prompt

---

**STATUS: All open operator decisions locked. M1.x Lead-prompt chain unblocked.**
