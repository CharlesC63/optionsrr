# OptionsRR Master Plan v2 — Δ Patch Document (2026-06-26)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Target:** `docs/master_plan/MASTER_PLAN_v2.md` @ `19b4a95` on `main`
**Authority:** Operator commits each Δ as a separate signed commit. No PR; operator-only-write scope on `docs/master_plan/**` is being moved under CODEOWNERS in Δ8.
**Format:** Each Δ specifies (a) the surface, (b) the line range to patch (one-based, post-pull), (c) the `pc files edit --old-text / --new-text` block, (d) the commit message. Commits are listed in dependency order — apply top-to-bottom.

**Sequencing rule:** Commit chunks 1-3 first (Δ14/Δ11/Δ6 — substrate facts), then 4-7 (Δ7/Δ8/Δ15/Δ18-21 — new D-rows + OD-resolution), then 8-10 (Δ9/Δ12/Δ13/Δ22 — K-debt + YAML owners + fugu-dispatch), then 11 (Δ17 — calendar), then 12 (Δ10 — §14.5 status-log entry, last so it captures all prior commits in evidence column).

**Out of scope here (deferred to PR-CLEAN-002 §2-§6):** Δ1 (3-Massive-writer), Δ2 (market_state_producer PARK), Δ3 (doctrine path desync), Δ5 (K32 closeout — supplanted by Δ9 reorg), Δ16 (ORATS field-surface clarification — resolved by OD-A).

---

## Δ14 — ORATS bulk DELIVERED (substrate state change)

**Surfaces:**
- §7 substrate table §9.1 row `Options data` and `ORATS bucket`
- §7.10 status-summary paragraph
- §7.11 (new subsection §7.12 for ORATS bulk substrate)

### Δ14.a — §9.1 substrate table refresh (line 1828-1842)

**old-text:**
```
| Active bars lake | `s3://optionsrr-massive-bars-569016464204` (us-east-1) |
| Tickers | 24,897 |
| Floor date | 2016-06-20 |
| Partitions | 127,485 |
| Total bars | ~24.4M (≈1.98 GB) |
| Writer (sole) | `scripts/backfill_massive.py` (LOCK-014) |
| Layout | `bars/{TICKER}/year=YYYY/{TICKER}_bars_YYYY.parquet` |
| Config | `config/massive_bars_lake.yaml` |
| Options data | **none** (Massive options not purchased yet) |
| Index data | **none** (SPX/NDX/RUT not yet ingested) |
| ORATS bucket | `s3://optionsrr-orats-569016464204/` — **dormant** (subscription canceled) |
```

**new-text:**
```
| Active bars lake | `s3://optionsrr-massive-bars-569016464204` (us-east-1; legacy — to be migrated to research lake under M1.1) |
| Tickers | 24,897 |
| Floor date | 2016-06-20 |
| Partitions | 127,485 |
| Total bars | ~24.4M (≈1.98 GB) |
| Writer (sole) | `scripts/backfill_massive_bars.py` (LOCK-014 — `backfill_massive.py` legacy retained for hash-pin continuity) |
| Layout | `bars/{TICKER}/year=YYYY/{TICKER}_bars_YYYY.parquet` |
| Config | `config/massive_bars_lake.yaml` |
| Options data | **ORATS bulk EOD Strikes DELIVERED 2026-06-25** — 175 GB, 4,905 zips, 2007-01-03 → 2026-06-24, 39 fields incl. smoothSmvVol/extVol/full Greeks; staged at `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/`; M1.0 uploads to research lake (LOCK-045). |
| Index data | Massive indices PENDING (M1.2 — `backfill_massive_indices.py` sole-writer to `s3://optionsrr-research-lake/massive-indices/by-symbol/`). |
| Research lake (M1.x) | `s3://optionsrr-research-lake/` (us-east-1, Intelligent-Tiering, versioning ON) — substrate-prefix layout under LOCK-045: `orats-strikes/{raw,by-ticker}/`, `massive-stocks/by-ticker/`, `massive-indices/by-symbol/`. |
| ORATS legacy bucket | `s3://optionsrr-orats-569016464204/` — **dormant** (LOCK-012 historical artifact; superseded by ORATS bulk + research lake under LOCK-045) |
```

### Δ14.b — §7.10 status-summary rewrite (line 1644-1654)

**old-text:**
```
**Massive bars lake operational; ORATS bucket dormant; options + indices
pending operator acquisition post-OptionsRR-build; LOCK-043 queued to
restate the substrate when that data lands.**

*Restatement applied under LOCK-043 ratification (`2e9732e`) and LOCK-043
amendment-001 ratification (`26582f0`). Intrinio substrate is the
research-time canonical: stocks, options, indices, security master,
fundamentals (selective), plus the platform regime classifier service.
Massive bars lake and ORATS bucket dormant under symmetric LOCK-043
dormancy doctrine.*
```

**new-text:**
```
**Massive bars lake operational (legacy bucket pending M1.1 migration);
ORATS bulk EOD Strikes DELIVERED 2026-06-25 and staged for M1.0 upload;
Massive indices PENDING M1.2 ingest; Intrinio substrate HALTED 2026-06-24
(LOCK-043 PAUSED indefinitely); research lake substrate locked under LOCK-045.**

*ORATS bulk delivery 2026-06-25 supersedes the LOCK-043 Intrinio-options pivot.
Operator halted Intrinio buildout on 2026-06-24 (`OptionsRR_PivotLog_2026-06-24_INTRINIO_HALT.md`);
LOCK-043 enters PAUSED state with no concrete reactivation trigger (see D39).
The research substrate for OptionsRR v1 is: ORATS bulk for options, Massive bars
for stocks, Massive indices for index series — all hosted in
`s3://optionsrr-research-lake/` under LOCK-045 substrate topology and accessed
exclusively through the `src/optionsr/data/query_lake.py` facade (no direct
boto3 calls outside the LOCK-045 §8 allowlist).*
```

### Δ14.c — new §7.12 ORATS bulk substrate (insert after line 1745, end of §7.11.e)

**old-text:**
```
**Ratification commits:** `67d843f` (ratify LOCK + YAML + manifest) →
`69dc88d` (YAML self-pin) → `26582f0` (manifest format fix — basename-only
two-column sha256sum convention restored mid-ratification).

---

# §8 — Per-Strategy Live Ladder (L1–L6)
```

**new-text:**
```
**Ratification commits:** `67d843f` (ratify LOCK + YAML + manifest) →
`69dc88d` (YAML self-pin) → `26582f0` (manifest format fix — basename-only
two-column sha256sum convention restored mid-ratification).

---

### 7.12 — ORATS bulk EOD Strikes substrate (DELIVERED 2026-06-25, locked under LOCK-045)

**Status:** ORATS bulk historical Strikes DELIVERED to operator local
staging on 2026-06-25. LOCK-045 inscribes the substrate topology, facade
contract, and cache freshness SLA. Upload to S3 is the M1.0 milestone.

**Delivery facts:**

| Property | Value |
|---|---|
| Staging path | `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/` (MacBook Pro M3 Max) |
| Size | 175 GB |
| File count | 4,905 zips (`ORATS_SMV_Strikes_YYYYMMDD.zip`, one CSV per trading day) |
| Coverage | 2007-01-03 → 2026-06-24 (~19.5 years) |
| Refresh cadence | Next-day delivery (2026-06-24 file delivered 2026-06-25 09:04 ET) |
| Schema | 39 fields per row (one row per option contract per trading day): smoothSmvVol, extVol, full Greeks (delta/gamma/theta/vega/rho/phi), bid/ask/mid prices, OI, volume, spot price, expiration metadata. See `ORATS Strikes Description 1.1.docx` for full field list. |
| Companion doc | `ORATS Strikes Description 1.1.docx` (39-field schema with units, signs, and SMV-vs-extVol semantic distinction) |

**Substrate topology under LOCK-045:**

| Layer | Location | Format | Writer | Reader |
|---|---|---|---|---|
| Raw archive | `s3://optionsrr-research-lake/orats-strikes/raw/` | Original zip (immutable, idempotent provenance manifest) | `scripts/upload_orats_bulk.py` (one-shot M1.0); daily `scripts/orats_daily_ingest.py` (M1.5) | Audit only — never read by quant code |
| Transcoded | `s3://optionsrr-research-lake/orats-strikes/by-ticker/{TICKER}/year=YYYY/{TICKER}_strikes_YYYY.parquet` | Per-ticker per-year Snappy Parquet, sorted by (trade_date, expiration, strike, call_put) | `scripts/transcode_orats_to_parquet.py` (M1.5, idempotent) | `src/optionsr/data/query_lake.py` facade |
| Mac mini cache | `~/.optionsrr/lake-cache/orats-strikes/by-ticker/` (UNIVERSE_134 × last 2y) | Same per-ticker per-year Parquet (delta-synced from S3) | `scripts/sync_lake_cache.py` daemon via launchd `com.optionsrr.lake-cache-sync.plist` | `query_lake.py` falls through cache → S3 on miss |

**Provenance:** Each Parquet file's metadata carries SHA256 of the source zip
(`source_zip_sha256`) and `transcoder_version` to allow forensic reconstruction
from raw if needed.

**Authority:** ORATS bulk supersedes the LOCK-043 Intrinio-options substrate.
LOCK-043 is PAUSED indefinitely (D39); reactivation requires a new LOCK
amendment with a concrete trigger. ORATS bulk is the v1 options-research
canonical for all chartered quants under LOCK-040 + LOCK-042.

---
```

**Commit message:**
```
docs(master-plan): Δ14 ORATS bulk DELIVERED 2026-06-25 (§7.10 / §7.12 / §9.1)

- Add §7.12 ORATS bulk substrate (175GB, 4905 zips, 2007-2026, 39 fields)
- Rewrite §7.10 one-line status: ORATS bulk + research lake under LOCK-045;
  Intrinio HALTED; LOCK-043 PAUSED indefinitely
- Refresh §9.1 substrate table: options=ORATS bulk DELIVERED; indices=PENDING M1.2;
  research lake substrate documented; ORATS legacy bucket marked superseded

Substrate-state change only. No code, no LOCK ratification yet (LOCK-045 lands
separately under Δ-pkg). Companion artifacts:
- LOCK-045_research_lake_substrate_and_facade.md (DRAFT at repo root)
- OptionsRR_OD_Resolutions_2026-06-25.md
- OptionsRR_BuildCampaign_RESCOPE_v2.md
```

---

## Δ11 — LOCK-043 status reconcile to PAUSED

**Surface:** §6 LOCK ledger row for LOCK-043 (line 1284).

**old-text:**
```
| **LOCK-043** | **Data substrate authority restatement.** Post-Massive-options + indices arrival, restate canonical bucket / subdir convention / single writer. Supersedes LOCK-012 (ORATS bucket) and LOCK-014 (Massive carve-out) which currently coexist; also retires references to ORATS as live source if it remains canceled. Adds `query_options_chain` deterministic tool to the army's toolkit and renames universe `liquid_priced` → `optionable_liquid` (Charter v1.1 §6). | Massive options + indices land in lake | Candidate, unwritten |
```

**new-text:**
```
| **LOCK-043** | **Intrinio research substrate + regime service** — ratified 2026-06-23 at `2e9732e` (amendment-001 at `26582f0`). **PAUSED 2026-06-24 indefinitely** following ORATS bulk acquisition: Intrinio-options substrate dropped in favor of ORATS bulk EOD Strikes (see LOCK-045 + Δ14 + D39). Stocks/security-master/fundamentals work under LOCK-043 am-1 is preserved in-place but does not advance further until a new amendment with a concrete reactivation trigger is filed. | n/a (PAUSED — see D39) | PAUSED |
```

**Commit message:**
```
docs(master-plan): Δ11 reconcile LOCK-043 status to PAUSED (§6 ledger)

LOCK-043 was ratified 2026-06-23 then PAUSED 2026-06-24 per operator pivot
log (OptionsRR_PivotLog_2026-06-24_INTRINIO_HALT.md). The §6 ledger row had
stale "Candidate, unwritten" language; this updates it to PAUSED with cross-
reference to D39 + LOCK-045.

No ledger removal — LOCK-043 ratification commits (2e9732e, 67d843f, 69dc88d,
26582f0) remain in manifest entries 148 + 149 for historical integrity.
```

---

## Δ6 — D38 rewrite (substrate locked under LOCK-045)

**Surface:** §14.1 D-row table. D38 currently does not exist as binding (carryover from §14.6 pre-staged area). Insert as new D38 row after D37.

**Locate insertion point:** after the last D-row in §14.1 (currently D37). Grep `^| D37` to find line.

**old-text:** (the blank line and start of §14.2 header immediately following the last D-row — find with grep `## 14.2 Known Debt`)
```
| D37 | US Fundamentals sanctioned in *limited scope* at `s3://optionsrr-intrinio-…/fundamentals/`: standardized income/BS/CF statements, 130+ calculated ratios & metrics, company metadata (SIC, sector, industry, employees), IPO history. As-reported, insider, 13F, raw filing text, XBRL searchable notes, aggregate-by-SIC, FRED series, news, and press releases are explicitly **out of scope** under am-1; future inclusion requires a chartered hypothesis cite. Sole writer: `scripts/backfill_intrinio_fundamentals.py`. | LOCK-043 am-1 §I.fundamentals | new (LOCK-043 am-1) |

---
```

**new-text:**
```
| D37 | US Fundamentals sanctioned in *limited scope* at `s3://optionsrr-intrinio-…/fundamentals/`: standardized income/BS/CF statements, 130+ calculated ratios & metrics, company metadata (SIC, sector, industry, employees), IPO history. As-reported, insider, 13F, raw filing text, XBRL searchable notes, aggregate-by-SIC, FRED series, news, and press releases are explicitly **out of scope** under am-1; future inclusion requires a chartered hypothesis cite. Sole writer: `scripts/backfill_intrinio_fundamentals.py`. | LOCK-043 am-1 §I.fundamentals | new (LOCK-043 am-1) |
| D38 | **Research substrate v1 is locked to ORATS bulk + Massive bars + Massive indices**, hosted in single bucket `s3://optionsrr-research-lake/` (us-east-1, Intelligent-Tiering, versioning ON), accessed exclusively through `src/optionsr/data/query_lake.py` facade. Topology: S3 truth + Mac mini R-only Parquet cache (UNIVERSE_134 × last 2y) refreshed by `scripts/sync_lake_cache.py` launchd daemon to be current by 08:30 ET each weekday. No direct `boto3.client('s3')` calls permitted outside the LOCK-045 §8 allowlist. | §7.12, LOCK-045 | new (LOCK-045) |
| D39 | **LOCK-043 is PAUSED indefinitely as of 2026-06-24.** Intrinio-options substrate dropped in favor of ORATS bulk delivery (2026-06-25). LOCK-043 ratification commits remain in manifest for historical integrity; stocks/security-master/fundamentals scripts written under LOCK-043 am-1 are not deleted but do not advance further. Reactivation requires a new LOCK amendment citing a concrete trigger (operator-named, not pre-committed). D31, D32, D33, D34, D35, D36, D37 status: **carried-but-superseded by D38 for v1 substrate purposes**. | LOCK-043 PAUSED notice; PivotLog 2026-06-24; ORATS bulk delivery 2026-06-25 | new (operator pivot) |
| D40 | **`optionsr_logs/decisions/**` and `LOCK-*.md` at repo root are operator-only-write under CODEOWNERS + GitHub branch protection.** No fugu / Claude Code / agent write-access to ratified LOCK files. Operator commits all LOCK inscriptions at terminal. Branch protection requires CODEOWNERS approval on any PR touching these paths. | operator reconciliation Q3 (2026-06-25) | new (governance) |

---
```

**Commit message:**
```
docs(master-plan): Δ6/Δ7/Δ8 add D38/D39/D40 (§14.1 decision log)

D38: research substrate v1 locked to ORATS bulk + Massive bars + Massive indices
     under single research-lake bucket via query_lake.py facade (LOCK-045).
D39: LOCK-043 PAUSED indefinitely (Intrinio pivot 2026-06-24); ratification
     commits preserved; D31-D37 carried-but-superseded by D38 for v1.
D40: operator-only-write enforcement on optionsr_logs/decisions/** and LOCK-*.md
     via CODEOWNERS + branch protection.
```

(Δ6, Δ7, Δ8 are folded into one commit since they're three adjacent D-rows in the same table.)

---

## Δ15 — Storage architecture decision (LOCK-045 cross-reference)

LOCK-045 is the inscription. The master-plan-side change is the cross-reference in §7.12 (folded into Δ14.c above) and a one-line addition to §6 ledger for LOCK-045 itself.

**Surface:** §6 LOCK ledger, immediately after LOCK-043 row (post-Δ11 state).

**old-text:** (Δ11 already updated the LOCK-043 row; locate the row immediately following)
```
| **LOCK-043** | **Intrinio research substrate + regime service** — ratified 2026-06-23 at `2e9732e` (amendment-001 at `26582f0`). **PAUSED 2026-06-24 indefinitely** following ORATS bulk acquisition: Intrinio-options substrate dropped in favor of ORATS bulk EOD Strikes (see LOCK-045 + Δ14 + D39). Stocks/security-master/fundamentals work under LOCK-043 am-1 is preserved in-place but does not advance further until a new amendment with a concrete reactivation trigger is filed. | n/a (PAUSED — see D39) | PAUSED |
```

**new-text:**
```
| **LOCK-043** | **Intrinio research substrate + regime service** — ratified 2026-06-23 at `2e9732e` (amendment-001 at `26582f0`). **PAUSED 2026-06-24 indefinitely** following ORATS bulk acquisition: Intrinio-options substrate dropped in favor of ORATS bulk EOD Strikes (see LOCK-045 + Δ14 + D39). Stocks/security-master/fundamentals work under LOCK-043 am-1 is preserved in-place but does not advance further until a new amendment with a concrete reactivation trigger is filed. | n/a (PAUSED — see D39) | PAUSED |
| **LOCK-045** | **Research Lake substrate topology, facade contract, and cache freshness SLA.** Single bucket `s3://optionsrr-research-lake/` (us-east-1, Intelligent-Tiering, versioning ON, SSE-S3); IAM split (MacBook RW / Mac mini R-only); `src/optionsr/data/query_lake.py` facade is the only permitted reader; Mac mini Parquet cache (UNIVERSE_134 × last 2y) refreshed by launchd daemon, current by 08:30 ET each weekday; raw zips + transcoded per-ticker Parquet (Snappy, sorted, idempotent); earnings-aware features dropped from v1 facade (OD-A — deferred to v2 backlog). Supersedes LOCK-012 ORATS-bucket and LOCK-014 Massive-carve-out for the research-lake substrate. | ORATS bulk delivered 2026-06-25 + OD-A/B/C/D resolutions | DRAFT (pre-operator-commit) |
```

**Commit message:**
```
docs(master-plan): Δ15 add LOCK-045 row to §6 ledger (research lake substrate)

LOCK-045 is the substrate topology + facade contract + cache SLA lock for the
research lake. Inscribed in workspace (LOCK-045_research_lake_substrate_and_facade.md);
formal ratification follows operator commit of the LOCK file to
optionsr_logs/decisions/ + manifest append.
```

---

## Δ18/Δ19/Δ20/Δ21 — OD-A/B/C/D resolutions (§14.1 D-row continuation)

Each OD-resolution gets its own D-row (D41-D44) inserted after D40 (post-Δ6 state).

**Surface:** §14.1, immediately after D40.

**old-text:**
```
| D40 | **`optionsr_logs/decisions/**` and `LOCK-*.md` at repo root are operator-only-write under CODEOWNERS + GitHub branch protection.** No fugu / Claude Code / agent write-access to ratified LOCK files. Operator commits all LOCK inscriptions at terminal. Branch protection requires CODEOWNERS approval on any PR touching these paths. | operator reconciliation Q3 (2026-06-25) | new (governance) |

---
```

**new-text:**
```
| D40 | **`optionsr_logs/decisions/**` and `LOCK-*.md` at repo root are operator-only-write under CODEOWNERS + GitHub branch protection.** No fugu / Claude Code / agent write-access to ratified LOCK files. Operator commits all LOCK inscriptions at terminal. Branch protection requires CODEOWNERS approval on any PR touching these paths. | operator reconciliation Q3 (2026-06-25) | new (governance) |
| D41 | **OD-A: Earnings-aware features DROPPED for v1.** `next_earnings_date`, `weeks_to_next_earnings`, `ex_earnings_iv30d`, `implied_earnings_move` are NOT in the v1 facade public API. Deferred to v2 backlog with chartered-hypothesis-cite + new LOCK amendment as activation requirements. v1 hypotheses must be earnings-agnostic (term-structure / IV rank MR / RV-vs-IV / skew / gamma-dealer / cross-sectional dispersion families). | LOCK-045 §6, §10; OD Resolution Memo 2026-06-25 | new (LOCK-045) |
| D42 | **OD-B: Two-tier storage** — S3 (`us-east-1`, Intelligent-Tiering) is single source of truth; Mac mini Parquet cache is the hot-slice query surface. No third tier. Cache is reconstructible from S3 truth; S3 is reconstructible from raw zips. | LOCK-045 §3 | new (LOCK-045) |
| D43 | **OD-C: Dual-format upload** — raw zips at `orats-strikes/raw/` (immutable, audit-only, lifecycle → Glacier Instant Retrieval after 180d) + transcoded per-ticker per-year Parquet at `orats-strikes/by-ticker/{TICKER}/year=YYYY/` (Snappy, sorted by trade_date/expiration/strike/call_put, idempotent, SHA256 source-zip provenance in metadata). Quant code reads Parquet only; raw is forensic-only. | LOCK-045 §4, §5 | new (LOCK-045) |
| D44 | **OD-D: Single bucket + facade** — one S3 bucket `optionsrr-research-lake` (substrate-prefix isolation, not bucket-per-substrate); single `src/optionsr/data/query_lake.py` Python facade is the only permitted access path. No direct `boto3.client('s3')` outside LOCK-045 §8 allowlist (`query_lake.py`, `sync_lake_cache.py`, `backfill_massive_bars.py`, `backfill_massive_indices.py`, `transcode_orats_to_parquet.py`, `upload_orats_bulk.py`). CI guardrail enforces. | LOCK-045 §3, §6, §8 | new (LOCK-045) |

---
```

**Commit message:**
```
docs(master-plan): Δ18-21 D41-D44 OD-A/B/C/D resolutions (§14.1)

D41 (OD-A): earnings-aware features dropped from v1 facade; deferred to v2.
D42 (OD-B): two-tier S3 truth + Mac mini Parquet cache.
D43 (OD-C): raw zips + transcoded per-ticker Parquet (dual-format upload).
D44 (OD-D): single bucket + query_lake.py facade + CI-enforced boto3 allowlist.

Provenance: OptionsRR_OD_Resolutions_2026-06-25.md (workspace).
```

---

## Δ9 — K30-K39 K-debt reorganization

**Surface:** §14.2 known-debt table. Current state: K30, K32, K33 inscribed under LOCK-043 am-1. ORATS pivot adds K34-K39 (LOCK-045-derived debt). K31 was cleared at am-1 drafting and remains uninscribed.

**Locate insertion point:** after the last K-row (currently K33 — line 2434).

**old-text:**
```
| K33 | Intrinio classification-vintage cutover date is unknown. The `legacy_sector`/`legacy_industry_category`/`legacy_industry_group` fields prove a reclassification cutover happened; the date is not documented in the API response. | A backtest whose `as_of_date` predates the cutover should join on legacy labels; without the cutover date the `classification_vintage='legacy'` argument is operator-judgment. | Operator confirms cutover date from Intrinio documentation or support and records it in §14.5; the sole writer's snapshot rows carry both current and legacy labels until then so no data is lost in the interim. |

---

## 14.3 Sign-off
```

**new-text:**
```
| K33 | Intrinio classification-vintage cutover date is unknown. The `legacy_sector`/`legacy_industry_category`/`legacy_industry_group` fields prove a reclassification cutover happened; the date is not documented in the API response. | A backtest whose `as_of_date` predates the cutover should join on legacy labels; without the cutover date the `classification_vintage='legacy'` argument is operator-judgment. | Operator confirms cutover date from Intrinio documentation or support and records it in §14.5; the sole writer's snapshot rows carry both current and legacy labels until then so no data is lost in the interim. |
| K34 | **K19-K29 status: carried-but-deferred under LOCK-043 PAUSED.** Intrinio-substrate K-debt rows remain inscribed for ledger continuity but are not addressed in v1. Each is reactivated only if LOCK-043 reactivation amendment is filed. | LOCK-043 PAUSED (D39); preserve ledger continuity. | LOCK-043 reactivation amendment with concrete trigger. |
| K35 | **Earnings calendar service deferred to v2 backlog.** OD-A drops earnings-aware features from v1 facade. Activation requires a chartered hypothesis citing earnings dependence + new LOCK amendment registering the earnings service. | Earnings dependence is research-population debt, not substrate debt; defer to keep v1 narrow. | A chartered hypothesis cites `next_earnings_date` or `implied_earnings_move`; new LOCK amendment registers the service + writer + facade extension. |
| K36 | **`market_state_producer.py` carries an obsolete reference to the LOCK-043 Intrinio regime state contract.** The file is scheduled for PARK under PR-CLEAN-002 §4 (not deleted — preserve for ledger continuity). | Avoid in-place modification of LOCK-referenced code without a new LOCK; PARK leaves the file untouched but marked. | PR-CLEAN-002 §4 dispatches; renames to `market_state_producer.py.PARKED` and adds a `_PARKED.md` sidecar citing D39. |
| K37 | **Three Massive writers coexist on Mac local: `backfill_massive.py`, `backfill_massive_bars.py`, `backfill_massive_lake.py`.** PR-CLEAN-002 §2-§3 dispatches to retire `backfill_massive.py` (LOCK-014 carve-out — preserve in `legacy/` for hash-pin) and `backfill_massive_lake.py` (orphan), elevating `backfill_massive_bars.py` to sole-writer status against the research lake. | Three writers cause ambiguity in M1.1 dispatch; consolidation is hygiene, not substrate. | PR-CLEAN-002 merges to main with three-file resolution + universe.yaml owner: field. |
| K38 | **Doctrine-path desync in three places.** D33 cites `src/optionsr/ladder/` (actual: `src/optionsr/agents/broker/`); LOCK-040-am-1 cites `src/optionsr/research/indicators/` (actual: `src/optionsr/indicators/`) and `src/optionsr/agents/strategies/` (actual: `src/optionsr/strategies/`). | Repo layout has drifted from doctrine text; corrections must be operator-committed under PR-CLEAN-002 §5 (D-row text update — not in this Δ batch). | PR-CLEAN-002 §5 commits D33 + LOCK-040-am-1 text corrections under operator authority on `optionsr_logs/decisions/**`. |
| K39 | **`query_lake.py` golden-record CI fixture not yet inscribed.** LOCK-045 §6 mandates a CI fixture pinning iv30d/iv60d/iv90d/orFcst20d/slope/deriv/contango/iv_rank_1y for a fixed (ticker, trade_date) tuple against ORATS-reference values with documented tolerances. Fixture must land in M1.4 (PR-ORATS-LIB-001). | Without the fixture, facade drift is undetectable. | M1.4 PR-ORATS-LIB-001 merges with golden-record fixture in `tests/golden/query_lake_reference.parquet` + `tests/test_query_lake_golden_record.py`. |

---

## 14.3 Sign-off
```

**Commit message:**
```
docs(master-plan): Δ9 add K34-K39 K-debt rows (§14.2)

K34: K19-K29 carried-but-deferred under LOCK-043 PAUSED.
K35: earnings-calendar service deferred to v2 backlog (OD-A).
K36: market_state_producer.py PARK debt (PR-CLEAN-002 §4).
K37: three Massive-writer consolidation debt (PR-CLEAN-002 §2-§3).
K38: doctrine-path desync (D33 / LOCK-040-am-1 — PR-CLEAN-002 §5).
K39: query_lake.py golden-record CI fixture (M1.4 — PR-ORATS-LIB-001).
```

---

## Δ12 — `config/universe.yaml` `owner:` field

**Surface:** `config/universe.yaml` — top-level metadata block. (Not a master-plan edit; YAML file at repo root.)

**old-text (read first to verify exact current header):** Run `pc files read /Users/charleslyding/Documents/Projects/optionsrr/config/universe.yaml --max-bytes-per-file 8192` and patch the metadata header to add `owner: operator-only` immediately after the `lock_pin:` line (or wherever the existing metadata block ends).

**Operator action:** Once contents read, add line:
```yaml
owner: operator-only  # LOCK-009 v1; hash-pinned ledger artifact; no automated writes
```

**Commit message:**
```
chore(config): Δ12 add owner: operator-only to universe.yaml metadata

Marks LOCK-009-v1 universe as operator-only-write artifact (matches D40
governance scope). Hash-pin unchanged; semantic clarification only.
```

---

## Δ13 — `config/massive_bars_lake.yaml` `owner:` field

**Surface:** `config/massive_bars_lake.yaml` — analogous to Δ12.

**Operator action:** Add line:
```yaml
owner: operator-only  # LOCK-014 carve-out; sole-writer = scripts/backfill_massive_bars.py
```

**Commit message:**
```
chore(config): Δ13 add owner: operator-only to massive_bars_lake.yaml metadata

Marks LOCK-014 massive-bars-lake config as operator-only-write artifact.
Sole-writer pin updated to backfill_massive_bars.py (post-PR-CLEAN-002 §2-§3
consolidation).
```

---

## Δ22 — fugu dispatch reference (§11 operator runbook)

**Surface:** §11 Operator Runbook — agent-dispatch references currently mention "Claude Code" only. Update to reflect the operator now uses fugu via codex CLI.

**Locate:** grep `Claude Code` in master plan, choose the operator-runbook reference (likely in §11.x or §10 dispatch).

**Operator action:** Find any line referencing "Claude Code" as the agent-execution surface and amend to:
```
sakana fugu (via `codex` CLI) — the lead-runtime / lead-platform agent surface for PR execution. Claude Code retired as primary agent surface 2026-06-XX; fugu inherits agent role with identical Lead-prompt contract.
```

**Note:** If no `Claude Code` reference exists in `MASTER_PLAN_v2.md` (grep returns empty), Δ22 is a no-op against master plan and instead lands as a §14.5 status-log line in Δ10 below.

**Commit message (if applicable):**
```
docs(master-plan): Δ22 update agent-surface reference to sakana fugu via codex CLI

Operator's primary agent surface is fugu (codex CLI), not Claude Code.
Lead-prompt contract unchanged.
```

---

## Δ17 — M1 calendar adjustment (55-80 working days)

**Surface:** §12 Roadmap — Phase C/D calendar references.

**Locate:** grep `Phase C` or `working days` in §12 (line 2111-2238 range).

**Operator action:** Find the Phase C / M1 calendar reference and rewrite to:
```
Full M0 → M4 calendar: 55-80 working days (M1.0 ORATS bulk upload + M1.5.5 Mac
mini cache daemon are baked in; full L1-L6 ladder dispatch + first paper trade
at M3.4).
```

**Commit message:**
```
docs(master-plan): Δ17 update M0-M4 calendar to 55-80 working days (§12)

Reflects post-ORATS-bulk + LOCK-045 + M1.5.5 cache daemon additions.
Prior calendar omitted M1.0/M1.5.5; corrected to 55-80wd full M0-M4.
```

---

## Δ10 — §14.5 status-log entry (FINAL — commit LAST)

**Surface:** §14.5 status log (append-only). Add ONE row capturing all prior Δ commits in this batch as a single binding event.

**Locate:** insert immediately before the closing `---` of the §14.5 table (line ~2474).

**old-text:**
```
| 2026-06-23 | LOCK-043 amendment-001 ratified (US Security Master + US Fundamentals selective scope + sector-allowlist YAML self-pin). Three commits on top of `2e9732e`: `67d843f` (ratify LOCK + YAML + manifest), `69dc88d` (YAML self-pin `pinned_at_commit: 67d843f`), `26582f0` (manifest format fix — basename-only two-column sha256sum convention restored by fugu mid-ratification). Manifest entry 149. LOCK sha256 `9af5a52cb9085431ca1b7b85a306e37cb850024465abe3acb8e592e198d44c98`. YAML sha256 `96009a05b48aee0c9c46de8d93556868efd244c9e709827f0e40c0af9c3fb9b3`. K31 cleared at drafting (Intrinio MCP probe `get_standardized_financials("AAPL-income_statement-2023-FY")` returned HTTP 200; active US Fundamentals subscription confirmed; K31 not migrated to §14.2). K32 allowlists pinned in `data/static/intrinio_sector_allowlist.yml` `taxonomy_version: 1`. D36, D37 → §14.1. K30, K32 (re-scoped), K33 → §14.2. | `26582f0` on `main`. |

---

## 14.6 — Pre-staged entries awaiting LOCK ratification (draft scratch)
```

**new-text:**
```
| 2026-06-23 | LOCK-043 amendment-001 ratified (US Security Master + US Fundamentals selective scope + sector-allowlist YAML self-pin). Three commits on top of `2e9732e`: `67d843f` (ratify LOCK + YAML + manifest), `69dc88d` (YAML self-pin `pinned_at_commit: 67d843f`), `26582f0` (manifest format fix — basename-only two-column sha256sum convention restored by fugu mid-ratification). Manifest entry 149. LOCK sha256 `9af5a52cb9085431ca1b7b85a306e37cb850024465abe3acb8e592e198d44c98`. YAML sha256 `96009a05b48aee0c9c46de8d93556868efd244c9e709827f0e40c0af9c3fb9b3`. K31 cleared at drafting (Intrinio MCP probe `get_standardized_financials("AAPL-income_statement-2023-FY")` returned HTTP 200; active US Fundamentals subscription confirmed; K31 not migrated to §14.2). K32 allowlists pinned in `data/static/intrinio_sector_allowlist.yml` `taxonomy_version: 1`. D36, D37 → §14.1. K30, K32 (re-scoped), K33 → §14.2. | `26582f0` on `main`. |
| 2026-06-24 | **Intrinio buildout HALTED by operator.** ORATS bulk acquisition decision taken; Intrinio-options substrate dropped from v1. LOCK-043 enters PAUSED state. Substrate-state captured in `OptionsRR_PivotLog_2026-06-24_INTRINIO_HALT.md` (workspace; promotion to `docs/master_plan/` pending under future cleanup PR). No commit; binding event recorded here. | `OptionsRR_PivotLog_2026-06-24_INTRINIO_HALT.md` |
| 2026-06-25 | **ORATS bulk EOD Strikes DELIVERED.** 175 GB, 4,905 zips (`ORATS_SMV_Strikes_YYYYMMDD.zip`), coverage 2007-01-03 → 2026-06-24, 39 fields per row incl. smoothSmvVol/extVol/full Greeks. Staged at `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/` on MacBook Pro M3 Max. Next-day delivery cadence verified (2026-06-24 file delivered 09:04 ET 2026-06-25). Companion spec doc `ORATS Strikes Description 1.1.docx` delivered alongside. M1.0 upload to `s3://optionsrr-research-lake/orats-strikes/raw/` pending under LOCK-045 inscription. | ORATS delivery email 2026-06-25 09:04 ET |
| 2026-06-25 | **Three-way reconciliation memo + OD-A/B/C/D resolutions locked.** Round 1 + Round 2 expert audits + operator reconciliation produced 5 governance answers (LOCK-043 PAUSED / market_state_producer PARK / CODEOWNERS+branch-protection / ONE CI PR / full M0→M4 50-75d) + 4 OD resolutions (OD-A drop earnings-aware v1 / OD-B two-tier S3+Mac-mini-cache / OD-C raw+Parquet / OD-D single bucket+facade). Provenance: `OptionsRR_OD_Resolutions_2026-06-25.md`, `OptionsRR_3Way_Reconciliation_RESCOPE_ORATS.md`, `OptionsRR_BuildCampaign_RESCOPE_v2.md`. | OD Resolution memo 2026-06-25 |
| 2026-06-25 | **LOCK-045 drafted** (`LOCK-045_research_lake_substrate_and_facade.md` at repo root, SHA256 `cb469f32…`). Inscribes substrate topology (single bucket + IAM split + Intelligent-Tiering), facade contract (`query_lake.py` public API v1 + 7 derived helpers + boto3 allowlist), and cache freshness SLA (Mac mini Parquet cache current by 08:30 ET via launchd). Formal ratification commit pending under §29 operator-commit batch. | LOCK-045 draft @ repo root |
| 2026-06-25 | **PR-CI-BASELINE-001 merged as PR #172 → main@`19b4a95b`.** Restores 4 broken CI workflows (lock_integrity / universe_lock / guild_hook / pytest) via 3 commits: `a688ed4` RC-1 manifest append (PR-CI-BASELINE-001_Lead prompt sha256 line), `8038c34` RC-2 universe.yaml revert (drop pr-ci-baseline-001 ticker drift), `71b44f4` RC-3 CLAUDE.md guild allowlist section. All 15 workflows GREEN on PR; all 8 workflows GREEN on main post-merge. fugu-executed (sakana fugu via codex CLI; 47m25s wall). M0 phase complete. | PR #172 merge commit `19b4a95b` on `main`. |
| 2026-06-26 | **Δ batch landed: Δ14 (ORATS bulk substrate §7.10/§7.12/§9.1) + Δ11 (LOCK-043 → PAUSED §6) + Δ6/Δ7/Δ8 (D38/D39/D40 §14.1) + Δ15 (LOCK-045 row §6) + Δ18-21 (D41-D44 OD-A/B/C/D §14.1) + Δ9 (K34-K39 §14.2) + Δ12/Δ13 (universe.yaml + massive_bars_lake.yaml `owner:` fields) + Δ17 (M1 calendar 55-80wd §12) + Δ22 (fugu agent-surface reference §11).** Sequencing: 14 operator commits applied to main in dependency order; LOCK-045 inscription separately committed to `optionsr_logs/decisions/` + manifest append (post-batch). | this section + Δ commits on main |

---

## 14.6 — Pre-staged entries awaiting LOCK ratification (draft scratch)
```

**Commit message:**
```
docs(master-plan): Δ10 §14.5 status-log v2 (5 binding events 2026-06-24..06-26)

Appends 5 append-only status-log rows capturing the segment between LOCK-043
am-1 ratification (2026-06-23) and the M0-complete Δ batch landing (2026-06-26):

  - 2026-06-24 Intrinio buildout HALTED (LOCK-043 PAUSED)
  - 2026-06-25 ORATS bulk EOD Strikes DELIVERED (175GB, 4905 zips, 2007-2026)
  - 2026-06-25 3-way reconciliation memo + OD-A/B/C/D locked
  - 2026-06-25 LOCK-045 drafted (substrate topology + facade + cache SLA)
  - 2026-06-25 PR-CI-BASELINE-001 merged as PR #172 → main@19b4a95b
  - 2026-06-26 Δ batch landed (Δ14/Δ11/Δ6/Δ7/Δ8/Δ15/Δ18-21/Δ9/Δ12/Δ13/Δ17/Δ22)

Append-only by §14.5 contract; no edits/deletes.
```

---

## Apply order (operator terminal sequence)

```bash
cd ~/Documents/Projects/optionsrr

# Working branch (optional — operator may commit directly to main since these
# are master-plan-only edits and main has been the operator-commit surface for
# all LOCK-043 ratifications). If working-branch:
git checkout -b doctrine-sync-2026-06-26

# Apply each Δ via pc files edit (Computer applies on operator approval).
# Operator commits each Δ as its own signed commit:

# Commit 1: Δ14 (3 edits in one commit — §7.10, §7.12, §9.1)
git add docs/master_plan/MASTER_PLAN_v2.md
git commit -S -m "docs(master-plan): Δ14 ORATS bulk DELIVERED 2026-06-25 (§7.10 / §7.12 / §9.1)" -m "<full body from Δ14>"

# Commit 2: Δ11 (LOCK-043 → PAUSED §6 ledger)
git add docs/master_plan/MASTER_PLAN_v2.md
git commit -S -m "docs(master-plan): Δ11 reconcile LOCK-043 status to PAUSED (§6 ledger)" -m "<body>"

# Commit 3: Δ6/Δ7/Δ8 (D38/D39/D40 §14.1)
git add docs/master_plan/MASTER_PLAN_v2.md
git commit -S -m "docs(master-plan): Δ6/Δ7/Δ8 add D38/D39/D40 (§14.1 decision log)" -m "<body>"

# Commit 4: Δ15 (LOCK-045 row §6 ledger)
git add docs/master_plan/MASTER_PLAN_v2.md
git commit -S -m "docs(master-plan): Δ15 add LOCK-045 row to §6 ledger (research lake substrate)" -m "<body>"

# Commit 5: Δ18-21 (D41-D44 OD-A/B/C/D §14.1)
git add docs/master_plan/MASTER_PLAN_v2.md
git commit -S -m "docs(master-plan): Δ18-21 D41-D44 OD-A/B/C/D resolutions (§14.1)" -m "<body>"

# Commit 6: Δ9 (K34-K39 §14.2)
git add docs/master_plan/MASTER_PLAN_v2.md
git commit -S -m "docs(master-plan): Δ9 add K34-K39 K-debt rows (§14.2)" -m "<body>"

# Commit 7: Δ12 (universe.yaml owner)
git add config/universe.yaml
git commit -S -m "chore(config): Δ12 add owner: operator-only to universe.yaml metadata" -m "<body>"

# Commit 8: Δ13 (massive_bars_lake.yaml owner)
git add config/massive_bars_lake.yaml
git commit -S -m "chore(config): Δ13 add owner: operator-only to massive_bars_lake.yaml metadata" -m "<body>"

# Commit 9: Δ17 (M1 calendar 55-80wd §12)
git add docs/master_plan/MASTER_PLAN_v2.md
git commit -S -m "docs(master-plan): Δ17 update M0-M4 calendar to 55-80 working days (§12)" -m "<body>"

# Commit 10: Δ22 (fugu agent-surface §11) — IF master plan has Claude Code reference
git add docs/master_plan/MASTER_PLAN_v2.md
git commit -S -m "docs(master-plan): Δ22 update agent-surface reference to sakana fugu via codex CLI" -m "<body>"

# Commit 11 (FINAL): Δ10 §14.5 status-log entry (5 binding events)
git add docs/master_plan/MASTER_PLAN_v2.md
git commit -S -m "docs(master-plan): Δ10 §14.5 status-log v2 (5 binding events 2026-06-24..06-26)" -m "<body>"

# Push and watch CI (lock_integrity / universe_lock / guild_hook / pytest must stay green)
git push origin doctrine-sync-2026-06-26    # if working-branch
# OR
git push origin main                          # if direct-to-main
```

**Then P4 — LOCK-045 inscription:**
```bash
# Move LOCK-045 from repo root to optionsr_logs/decisions/
git mv LOCK-045_research_lake_substrate_and_facade.md optionsr_logs/decisions/

# Append manifest line (basename-only two-column sha256sum)
sha256sum optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md | \
  awk '{printf "%s  %s\n", $1, "LOCK-045_research_lake_substrate_and_facade.md"}' \
  >> optionsr_logs/decisions/lock_manifest.txt

git add optionsr_logs/decisions/
git commit -S -m "lock: ratify LOCK-045 research lake substrate and facade" \
                -m "Inscribes substrate topology (single bucket + IAM split + Intelligent-Tiering)," \
                -m "facade contract (query_lake.py public API v1 + 7 derived helpers + boto3 allowlist)," \
                -m "and cache freshness SLA (Mac mini Parquet cache current by 08:30 ET via launchd)." \
                -m "" \
                -m "Supersedes LOCK-012 ORATS-bucket and LOCK-014 Massive-carve-out for the research-lake substrate." \
                -m "Manifest entry: 150."

git push
```

---

## Total commits in this batch

- **9 doctrine edits** (Δ14, Δ11, Δ6+Δ7+Δ8, Δ15, Δ18-21, Δ9, Δ17, Δ22) — all touch `docs/master_plan/MASTER_PLAN_v2.md`
- **2 config edits** (Δ12 universe.yaml, Δ13 massive_bars_lake.yaml)
- **1 final §14.5 status-log commit** (Δ10 — must be LAST to reference prior commits)
- **1 LOCK-045 inscription commit** (separate from Δ batch — operator-only-write on `optionsr_logs/decisions/`)

= **13 commits total**

CI must stay green throughout. Lock-integrity workflow will require LOCK-045 manifest line to be the LAST line (newline-terminated) — operator's terminal post-PR-CI-BASELINE-001 already enforces this.

---

**End of Δ Patch Document.**
