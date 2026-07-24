# LOCK-045 — Research Lake: Substrate Topology, Facade Contract, and Cache Freshness

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Status:** ACTIVE — ratified by the operator 2026-06-26 at `81bc4fe` ("lock: ratify LOCK-045 research lake substrate and facade"); recorded ACTIVE in the master-plan §6.3 data-substrate ledger (the LOCK-045 row). The DRAFT header was a ratification-ceremony omission; corrected 2026-07-23 under LOCK-050 D2 (Fable-5 audit G6 / R7). Manifest hash re-pinned in the same commit. No other byte of this record changed.
**Date:** 2026-06-25 (EDT)
**Author:** Computer (with operator OD-A/B/C/D resolutions baked)
**Supersedes / amends:** none (greenfield substrate lock)
**Companion artifacts:**
- `OptionsRR_OD_Resolutions_2026-06-25.md` (decision provenance)
- `OptionsRR_BuildCampaign_RESCOPE_v2.md` (campaign-level scope)
- `OptionsRR_MasterPlan_v2_S07_substrate` (§7 substrate doctrine — to be amended per Δ19/Δ20/Δ21)
- `OptionsRR_MasterPlan_v2_S14_decisions_debt` (§14.5 to receive PM entry)

**Authority:** Operator-write-only on `optionsr_logs/decisions/**` and `LOCK-*.md`. CODEOWNERS + branch protection enforces (per Q3 reconciliation answer).

---

## §1. Purpose

LOCK-045 inscribes the **substrate topology** for OptionsRR's research lake and the **facade contract** all quant + agent code MUST use to access it. It is the canonical authority for:

1. **Where** market data lives (S3 truth + Mac-mini cache)
2. **How** data is laid out (single bucket, prefix-isolated substrates, dual-format upload)
3. **Who** can read/write it (IAM split: MacBook RW / Mac mini R-only)
4. **What API** quant code uses to query it (`src/optionsr/data/query_lake.py` facade)
5. **When** the Mac-mini cache is refreshed (pre-market-open SLA)
6. **What's NOT in v1** (earnings-aware analytic layer — per OD-A; deferred to v2)

LOCK-045 is the precondition for M1.0 through M1.5.5 Lead prompts. No M1.x PR may merge without referencing this LOCK.

---

## §2. Decision Provenance

LOCK-045 is the codification of four operator decisions taken 2026-06-25 PM:

| OD | Decision | Inscribed in |
|----|----------|--------------|
| **OD-A** | Drop earnings-aware features for v1 | §6 (facade public API), §10 (v2 backlog) |
| **OD-B** | Two-tier S3-truth + Mac-mini-cache | §3 (topology), §7 (cache SLA) |
| **OD-C** | Raw zips + transcoded Parquet | §4 (layout), §5 (transcode contract) |
| **OD-D** | Single bucket + facade | §3 (bucket), §6 (facade), §8 (CI guardrails) |

Full reasoning + alternatives considered → `OptionsRR_OD_Resolutions_2026-06-25.md`.

---

## §3. Substrate Topology (OD-B + OD-D)

### §3.1 Source of truth: S3

**Bucket:** `s3://optionsrr-research-lake/`
**Region:** `us-east-1`
**Storage class:** S3 Intelligent-Tiering (auto-tier to Infrequent Access after 30d no-access, Archive Instant Access after 90d)
**Versioning:** ENABLED on the bucket (cheap forensic recovery)
**Object Lock:** NOT enabled (v1 does not require WORM)
**Encryption:** SSE-S3 (AES-256) bucket default
**Public access:** ALL public access blocked
**Lifecycle:**
- `orats-strikes/raw/**` → transition to Glacier Instant Retrieval after 180d (audit-only after Parquet exists)
- All `**/by-ticker/**` and `**/by-symbol/**` Parquet → stays in Intelligent-Tiering (hot query path)

### §3.2 Hot-slice cache: Mac mini M4

**Host:** Mac mini M4 (device id `DDB455B5-0A29-5D4E-A1CE-A6264832D5D4`)
**Role:** Autonomous-fund execution host (NOT a dev surface)
**Cache path:** `~/.optionsrr/lake-cache/`
**Cache scope:** UNIVERSE_134 tickers × last 2 trading years × all substrates (Parquet only — raw zips never cached)
**Estimated size:** ~10-15 GB
**Refresh mechanism:** `scripts/sync_lake_cache.py` daemon, managed by `launchd` plist `com.optionsrr.lake-cache-sync.plist`
**Refresh SLA:** Cache MUST be current as of yesterday's EOD by **08:30 ET** each weekday (one hour before market open)
**Fall-through:** Cache miss → `query_lake.py` transparently fetches from S3 (no quant code change)

### §3.3 Dev surface: MacBook Pro M3 Max

**Host:** MacBook Pro M3 Max (device id `2DA9DD60-BEA5-5E0B-ADCE-7F08517BAAC7`)
**Role:** Operator development surface; bulk upload writer; daily ORATS ingest writer
**Local working copy:** `/Users/charleslyding/Documents/Projects/optionsrr/`
**Bulk staging area:** `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/` (post-upload, moved to permanent local path)
**No cache required:** MacBook reads directly from S3 during dev iteration (latency tolerable; no live-execution constraint)

### §3.4 Topology diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    S3 (us-east-1, source of truth)              │
│                  s3://optionsrr-research-lake/                  │
│                  Intelligent-Tiering + versioning               │
└─────────────────────────────────────────────────────────────────┘
              ▲ writes                          │ R-only sync
              │ (one-shot bulk + daily ingest)  │ (delta GETs)
              │                                 ▼
   ┌──────────────────────────┐    ┌────────────────────────────────┐
   │ MacBook Pro M3 Max       │    │ Mac mini M4                    │
   │ (dev + writer)           │    │ (autonomous-fund execution)    │
   │ IAM: full s3:* on bucket │    │ IAM: s3:GetObject + ListBucket │
   │ optionsrr-research-lake  │    │ optionsrr-research-lake        │
   └──────────────────────────┘    └────────────────────────────────┘
```

---

## §4. Layout (OD-C + OD-D)

### §4.1 Prefix structure

```
s3://optionsrr-research-lake/
│
├── massive-stocks/
│   ├── raw/                                       (reserved; empty in v1)
│   └── by-ticker/{TICKER}/{YYYY}.parquet          (top-up writer target)
│
├── massive-indices/
│   ├── raw/                                       (reserved; empty in v1)
│   └── by-symbol/{SYM}/{YYYY}.parquet             (sole-writer target)
│
├── orats-strikes/
│   ├── raw/                                       (175 GB bulk + daily zips)
│   │   └── ORATS_SMV_Strikes_{YYYYMMDD}.zip
│   └── by-ticker/{TICKER}/{YYYY}.parquet          (transcode output)
│
└── _manifests/                                    (SHA256 manifests per substrate)
    ├── orats-strikes-raw.sha256
    ├── orats-strikes-parquet.sha256
    ├── massive-stocks.sha256
    └── massive-indices.sha256
```

### §4.2 Substrate isolation by prefix (NOT bucket)

Substrate boundaries are enforced by **S3 prefix**, not bucket boundary. Single-bucket layout chosen per OD-D to minimize IAM/lifecycle/CloudTrail surface area.

### §4.3 Partitioning rationale

- **By ticker + year:** matches dominant quant access pattern (single ticker, multi-year backtest window)
- **Parquet row groups:** sorted by `(trade_date, expirDate, strike)` for fast date-range scans
- **Compression:** Snappy (CPU/size trade-off favorable for daily-EOD cadence)

### §4.4 File naming

- ORATS raw: verbatim ORATS filename (`ORATS_SMV_Strikes_YYYYMMDD.zip`)
- All Parquet: `{YYYY}.parquet` under per-ticker/per-symbol prefix
- Manifests: SHA256 two-column format `<64-hex>  <basename>` (TWO spaces, per operator manifest doctrine)

---

## §5. Transcode Contract (OD-C)

### §5.1 Tool

`scripts/transcode_orats_to_parquet.py` (to be authored in M1.5; PR-ORATS-INGEST-001)

### §5.2 Contract

**Input:** One `ORATS_SMV_Strikes_YYYYMMDD.zip` from `s3://optionsrr-research-lake/orats-strikes/raw/`

**Output:** For each ticker present in input, append/replace year-partition Parquet at `s3://optionsrr-research-lake/orats-strikes/by-ticker/{TICKER}/{YYYY}.parquet`

**Required properties:**
1. **Idempotent.** Re-running on the same source zip produces byte-identical Parquet output. (Pinned compression level, deterministic row ordering, no timestamp metadata in Parquet footer.)
2. **Schema-validated.** 39-field schema enforced; any deviation → CI red, no merge.
3. **Sorted.** Rows sorted by `(ticker, trade_date, expirDate, strike)` for predictable row-group pruning.
4. **Provenance-stamped.** Source-zip SHA256 embedded in Parquet key-value metadata under `orats_source_sha256`.
5. **Snappy-compressed.** Per OD-C.

### §5.3 Storage doubling

Raw zips (~175 GB) + Parquet (~80-120 GB) = ~280-300 GB total in v1. Raw is the cold tier (Glacier Instant Retrieval after 180d). Parquet stays hot.

---

## §6. Facade Contract — `src/optionsr/data/query_lake.py` (OD-A + OD-D)

### §6.1 Sole entry point

`query_lake.py` is the **only** code path that reads from the research lake. All quant code, all agent code, all backtesting code reads through this facade. CI allowlist (§8) rejects any new `boto3.client('s3').get_object` call outside `query_lake.py`.

### §6.2 Public API (v1 — earnings-agnostic per OD-A)

```python
# src/optionsr/data/query_lake.py

class QueryLake:
    """Sole entry point for research-lake reads. Fall-through cache → S3."""

    # --- Raw substrate access ---
    def stocks(self, ticker: str, start: date, end: date) -> pd.DataFrame: ...
    def indices(self, symbol: str, start: date, end: date) -> pd.DataFrame: ...
    def strikes(
        self,
        ticker: str,
        trade_date: date,
        dte: tuple[int, int] | None = None,
        delta: tuple[float, float] | None = None,
    ) -> pd.DataFrame: ...

    # --- Derived analytic layer (ALL earnings-independent per OD-A) ---
    def iv30d(self, ticker: str, trade_date: date) -> float: ...
    def iv60d(self, ticker: str, trade_date: date) -> float: ...
    def iv90d(self, ticker: str, trade_date: date) -> float: ...
    def or_fcst_20d(self, ticker: str, trade_date: date) -> float: ...
    def slope(self, ticker: str, trade_date: date, dte: int) -> float: ...
    def deriv(self, ticker: str, trade_date: date, dte: int) -> float: ...
    def contango(self, ticker: str, trade_date: date) -> float: ...
    def iv_rank_1y(self, ticker: str, trade_date: date) -> float: ...

    # --- Provenance (REQUIRED by L1 OrderSpec metadata) ---
    def vol_surface_freshness(self, ticker: str, trade_date: date) -> datetime: ...
    def chain_provenance(self, ticker: str, trade_date: date) -> dict: ...
```

### §6.3 Explicitly BANNED in v1 (per OD-A)

The following MUST NOT appear in `query_lake.py` v1:
- `next_earnings_date`, `weeks_to_next_earnings`, `next_earnings_tod`
- `ex_earnings_iv30d` (`exErnIv30d` decomposition)
- `implied_earnings_move`, `impErnMv*`
- Any feature whose generating process requires knowledge of earnings calendar

Deferred to v2 (see §10).

### §6.4 Derivation methodology

All 7 derived analytic-layer fields use ORATS-documented formulas from the `orats-api` skill:

| Derived field | Method | ORATS reference |
|---|---|---|
| `iv30d`, `iv60d`, `iv90d` | ATM √τ interpolation of `smoothSmvVol` across term structure | skill methodology.md "Interpolation" |
| `or_fcst_20d` | `extVol` interpolated at 20d ATM tenor | spec doc §extVol; skill "orFcst20d derivation" |
| `slope`, `deriv` | Per-expiry SMV-smile fit via `IV = atmIv * (1 + (slope/1000 + deriv/1000*(δ·100−50)/2) * (δ·100−50))` | skill "Key formula — IV at any strike" |
| `contango` | Derived `iv30d / iv1y` ratio | skill "contango" |
| `iv_rank_1y` | Range-rank of derived `iv30d` over trailing 252 trading days | skill "IV rank ≠ percentile" |

### §6.5 Golden-record CI fixture

Per M1.4 scope, `query_lake.py` ships with a golden-record CI test:

- **Fixture:** ~20 (ticker, date) pairs with one-time `delayed-cores`/`hist-eod-cores` snapshots of native ORATS values
- **Test:** Each derived helper MUST match native ORATS within tolerance:
  - `iv30d`/`iv60d`/`iv90d`: within 0.5 vol points
  - `or_fcst_20d`: within 0.75 vol points (extVol interpolation has more degrees of freedom)
  - `slope`/`deriv`: within 5% relative
  - `contango`/`iv_rank_1y`: within 0.02 absolute

Tolerance exceeded → CI red, no merge.

### §6.6 Cache fall-through semantics

```python
def strikes(self, ticker, trade_date, ...) -> pd.DataFrame:
    # 1. Check Mac-mini local cache (~/.optionsrr/lake-cache/)
    # 2. On cache miss: fetch from S3 by-ticker prefix
    # 3. NEVER read from S3 raw/ prefix at query time (only the daily ingest does)
    # 4. Returned DataFrame is identical whether served from cache or S3
```

The facade hides cache-presence from callers. Quant code does NOT branch on cache hit/miss.

---

## §7. Cache Freshness SLA (OD-B)

### §7.1 Daemon

`scripts/sync_lake_cache.py`, managed by `launchd` plist `~/Library/LaunchAgents/com.optionsrr.lake-cache-sync.plist` on Mac mini.

### §7.2 Schedule

- **Primary run:** 07:30 ET each weekday (US/Eastern, with DST awareness)
- **Catch-up window:** retry every 15 minutes until 08:25 ET if primary run fails
- **Hard SLA:** Cache MUST contain yesterday's EOD data by **08:30 ET**

### §7.3 Sync scope

- UNIVERSE_134 tickers (canonical list from `config/universe.yaml`, pinned by hash)
- Last 2 trading years (rolling window)
- Parquet-only (raw zips never cached on Mac mini)
- Substrates: `massive-stocks`, `massive-indices`, `orats-strikes` (Parquet partitions only)

### §7.4 Failure modes

- **SLA breach (cache stale past 08:30 ET):** `query_lake.py` raises `LakeFreshnessError` on `strikes(trade_date=yesterday)` calls. Agents (L6 monitor) MUST refuse to arm. Operator alert via Slack.
- **Daemon crash:** launchd auto-restarts (`KeepAlive: true` in plist).
- **Partial sync:** atomic per-file replacement; cache never observes a half-written Parquet.

### §7.5 Cache invalidation

`sync_lake_cache.py` writes a `_cache_metadata.json` with per-substrate `last_sync_at` + `s3_etag` map. `query_lake.py` consults this on cold open to determine freshness.

---

## §8. IAM & Security

### §8.1 IAM principal split

| Principal | Bucket | Permissions |
|-----------|--------|-------------|
| MacBook Pro (operator dev) | `optionsrr-research-lake` | `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject`, `s3:ListBucket` |
| Mac mini (execution host) | `optionsrr-research-lake` | `s3:GetObject`, `s3:ListBucket` ONLY |

### §8.2 Credentials

- AWS credentials stored in AWS Secrets Manager
- IAM policies inlined into per-host roles (no shared credential)
- Mac-mini role tagged `OptionsRR-ExecutionHost`; MacBook role tagged `OptionsRR-DevSurface`

### §8.3 CI allowlist guardrail

A new CI test (added in M1.4) enforces:

```python
# tests/test_lake_access_allowlist.py
# Scans all .py files in src/ and scripts/.
# Greps for boto3.client('s3') or boto3.resource('s3').
# ALLOWS only:
#   - src/optionsr/data/query_lake.py
#   - scripts/sync_lake_cache.py
#   - scripts/backfill_massive_bars.py
#   - scripts/backfill_massive_indices.py
#   - scripts/transcode_orats_to_parquet.py
#   - scripts/upload_orats_bulk.py
# Any other file with S3 client access → test red → no merge.
```

### §8.4 Bucket policy

- Block all public access
- Deny non-TLS access (`aws:SecureTransport: false` → deny)
- Deny non-SSE-S3 PUTs

---

## §9. M1.x Lead-Prompt Anchor

Every M1.x Lead prompt MUST cite this LOCK in its "Authority" section:

| Milestone | Lead prompt | LOCK-045 sections cited |
|-----------|-------------|--------------------------|
| M1.0 | Bulk upload runbook | §3.1, §4.1, §8.1 |
| M1.1 | PR-MASSIVE-TOPUP-001 | §4.1 (`massive-stocks/by-ticker/`), §8.3 |
| M1.2 | PR-MASSIVE-INDICES-001 | §4.1 (`massive-indices/by-symbol/`), §8.3 |
| M1.3 | PR-REGIME-001 | §6.2 (facade for regime inputs) |
| M1.4 | PR-ORATS-LIB-001 | §6 (facade), §8.3 (CI allowlist) |
| M1.5 | PR-ORATS-INGEST-001 | §5 (transcode), §4 (layout) |
| M1.5.5 | PR-MINI-CACHE-001 | §3.2, §7 (SLA) |
| M1.6 | D35 wires ORATS coverage | §6 (facade) |

---

## §10. v2 Backlog (Earnings-Aware Layer — Deferred per OD-A)

Recorded here so v2 has a starting point:

**v2 candidate scope:**
1. **Earnings-calendar ingest service.** Source options:
   - Massive `/v1/reference/earnings` (free; verify endpoint exists and coverage matches UNIVERSE_134)
   - ORATS Summaries bulk (paid; gets `wksNextErn`/`nextErnTod` natively)
   - Finnhub / NASDAQ DataLink (free tier)
2. **`exErnIv30d` decomposition.** Once earnings calendar is layered, derive ex-earnings IV from Strikes by subtracting earnings vol adder (ORATS methodology in skill).
3. **`implied_earnings_move` derivation.** Term-structure adder method.
4. **Earnings-aware hypothesis families** unlock for v2 quants:
   - Earnings vol crush (post-event IV mean reversion)
   - Post-earnings drift (directional follow-through)
   - Dispersion (index vol vs constituent vol, earnings-weighted)
   - Pre-earnings IV ramp

**v2 substrate compatibility:** The 175 GB Strikes lake is forward-compatible. `extVol` already bakes the earnings effect — v2 can extract it once a calendar is layered, without re-purchasing data.

---

## §11. Cost Estimate

| Line item | Monthly cost |
|-----------|--------------|
| Storage (~280-300 GB, Intelligent-Tiering frequent tier) | ~$6-7 |
| Storage (after 90d auto-tier to Infrequent Access) | drops to ~$3-4 |
| Storage (raw zips after 180d to Glacier Instant Retrieval) | ~$0.50 |
| GET requests (cache sync + dev iteration, ~10K/mo) | <$1 |
| Egress (Mac-mini sync ~30 GB/mo deltas) | ~$2.70 @ $0.09/GB |
| **Total v1** | **~$10-12/mo** |

---

## §12. Acceptance Criteria

LOCK-045 is **active** when ALL of the following are true:

1. Operator commits this file under `optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md`
2. CODEOWNERS includes `optionsr_logs/decisions/** @CharlesC63` (per Q3)
3. Branch protection on `main` requires CODEOWNERS review on `optionsr_logs/decisions/**` + `LOCK-*.md`
4. §14.5 status log entry committed with cross-reference to LOCK-045
5. §7 substrate doctrine in master plan amended per Δ19/Δ20/Δ21
6. M1.0 bulk upload completes successfully (S3 bucket exists, IAM roles created, 175 GB uploaded with manifest verification)
7. CI allowlist test (§8.3) merged and green
8. `query_lake.py` golden-record fixture green (M1.4 acceptance)
9. Mac-mini cache daemon healthy with 5 consecutive successful pre-market syncs (M1.5.5 acceptance)

Items 1-5 are operator commit work. Items 6-9 follow from M1.x merges.

---

## §13. Authority & Write Scope

**Owner:** Operator (Charles Lyding)
**Write scope:** `optionsr_logs/decisions/LOCK-045_*.md` — operator-only
**Edit policy:** Amendments via numbered amendment files (`LOCK-045_amendment_NNN_*.md`), never in-place edits except for typo fixes.
**Retraction policy:** A future LOCK-N with N > 45 MAY supersede; until then, LOCK-045 is the authoritative substrate doctrine.

---

**END LOCK-045 DRAFT.**

**Next operator actions:**
1. Review draft for correctness against intent
2. Approve / request edits
3. On approval: agent finalizes, operator commits under `optionsr_logs/decisions/`
4. Branch-protection + CODEOWNERS PR (separate, parallel)
5. §14.5 status log entry + master-plan §7 amendments committed in same operator batch
