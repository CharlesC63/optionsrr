# OptionsRR — Complete Project Ledger

**As of:** 2026-06-30 21:02 EDT
**HEAD:** `186b699a` on `main` (post PR #185 merge)
**Grounded in:** `docs/master_plan/MASTER_PLAN_v2.md` §6.1 + §12.8 + §14.1 + §14.5 (canonical) + Delta Patch 2026-06-30 (staged, not yet applied)
**Source of truth for "first complete build":** Master Plan v2 §12.4 Phase D exit criterion — *"One multi-leg options strategy completes 30 consecutive trading days of cert-sandbox operation with L5 reconciliation drift = 0"*

---

## PART I — COMPLETED (what we shipped from project start → 2026-06-30)

### A. Ratified LOCKs (46 total — 44 active + 2 reserved)

Every LOCK below is inscribed in `optionsr_logs/decisions/lock_manifest.txt` and represents a constitutional decision that cannot be reversed without a new LOCK or v3 master plan.

| # | LOCK | Title | Ratified |
|---|---|---|---|
| 1 | LOCK-001 | Three-Group Architecture (Quants / Devs / Runtime / Board) | 2026-05-16+ |
| 2 | LOCK-002 | `models/registry.yaml` A→B firewall; only `promote.py` writes | ↑ |
| 3 | LOCK-003 | `@stable_contract` requires explicit LOCK reference | ↑ |
| 4 | LOCK-004 | Hypothesis Agent has zero trading authority | ↑ |
| 5 | LOCK-005 | `config/costs.yaml` = single source of execution costs | ↑ |
| 6 | LOCK-006 | Regime Agent validation path (HMM + LightGBM) | ↑ |
| 7 | LOCK-007 | 12 strategy sleeves consume 6 signal sleeves | ↑ |
| 8 | LOCK-008 | Indicator-Discovery Swarm; 5 new indicators/week ceiling | ↑ |
| 9 | LOCK-009 | `config/universe.yaml` pinned by SHA256 | ↑ |
| 10 | LOCK-009-v2 | Phase 9 universe redesign (supersedes v1) | ↑ |
| 11 | LOCK-010 | `MarketState` extended to v1.1.0 additive | ↑ |
| 12 | LOCK-011 | `trial_manifest.json` sole writer = `log_trial.py` | ↑ |
| 13 | LOCK-012 | ORATS historical bucket = `optionsrr-orats-569016464204` | ↑ |
| 14 | LOCK-013 | `fit_per_ticker_d.py` sole writer to `frac_diff:` blocks | ↑ |
| 15 | LOCK-014 | Massive vendor-prefix carve-out under LOCK-012 | ↑ |
| 16 | LOCK-015 | MarketState v1.2.0 additive (`provider_mode` + `as_of_source`) | ↑ |
| 17 | LOCK-016 | Visual-Only Demotion List | ↑ |
| 18 | LOCK-017 | Confluence-Score Primary-Model Architecture | ↑ |
| 19 | LOCK-018 | Confluence-Grade Promotion Gate | ↑ |
| 20 | LOCK-019 | TS-VRP Indicator | ↑ |
| 21 | LOCK-020 | S-SKEW Indicator | ↑ |
| 22 | *LOCK-021* | *(reserved — sequence note)* | — |
| 23 | LOCK-022 | DISP Indicator | ↑ |
| 24 | LOCK-023 | Strategy Charter Immutability (+ am 1/3/4) | ↑ |
| 25 | LOCK-024 | Strategy 005 universe narrowed to indices | ↑ |
| 26 | LOCK-025 | Advancement-gate hardening (DSR σ_SR fix + PBO + Harvey-Liu) | ↑ |
| 27 | LOCK-026 | Strategy 005 DEPRECATED (double-red under deflation) | ↑ |
| 28 | LOCK-027 | Validation-stack recalibration | ↑ |
| 29 | LOCK-028 | Broker = tastytrade (sandbox-enforced; IB retired) | ↑ |
| 30 | LOCK-029 | Runtime Trading Stack Charter (umbrella + L3/L4/L5/L6) | 2026-06-14 |
| 31 | LOCK-030 | Autonomous research loop (self-promote to paper) | ↑ |
| 32 | LOCK-031 | Trigger-row dedup for campaign runner | ↑ |
| 33 | LOCK-032 | Fable 5 model routing (behind flags) | ↑ |
| 34 | *LOCK-033* | *(reserved — sequence note)* | — |
| 35 | LOCK-034 | Charter v2 (mission + holding-period books + Alpaca paper venue) | ↑ |
| 36 | LOCK-035 | Generated-family multiplicity must deflate gate | ↑ |
| 37 | LOCK-036 | Generated-family counter git-durable, monotonic, fail-closed | ↑ |
| 38 | LOCK-037 | *(not yet listed in §6.1 — pre Delta Patch drift)* | ↑ |
| 39 | LOCK-038 | LLM authority boundary (folded into LOCK-040 per D09) | ↑ |
| 40 | LOCK-040 | Per-quant charter (folds LOCK-038) + am-1 research governance | `e181fae` → `5b23016` |
| 41 | LOCK-041 | Quant Army infrastructure | `0fe55d2` |
| 42 | LOCK-042 | Retire guild-authored research constraints | `28eb789` |
| 43 | LOCK-043 | Intrinio substrate + regime service + dormancy (+ am-1) — **PAUSED 2026-06-24** | `2e9732e` → `26582f0` |
| 44 | LOCK-045 | Research lake substrate + `query_lake.py` facade | `81bc4fe` (2026-06-26) |
| 45 | LOCK-046 | EOD Regime Feature Surface (two-role reconciliation) | `8eecc31` (2026-06-26) |

**Note:** §6.1 of the master plan currently lists only through LOCK-036; the additional 10 LOCKs are recorded in §14.5 status log and are captured in the Delta Patch Δ1/Δ6 refresh. This is the primary drift Delta Patch 2026-06-30 corrects.

### B. Merged PRs (Phase C + M-track substrate)

| PR | Title | Merge SHA | Merged |
|---|---|---|---|
| #165 | Massive bars lake | `8ab2ceb` | 2026-06-20 |
| #167 | L4 Alpaca paper broker adapter | `abaf3da` | 2026-06-21 |
| #170 | L5 state.db (schema + sole-writer + reader) | `06d2be7` | 2026-06-23 |
| #168 | L1 Intent node + strategy allowlist | `8b930d4` | 2026-06-23 |
| #169 | L2 Sizing node + canonical sizing rules | `535539e` | 2026-06-23 |
| #172 | PR-CI-BASELINE-001 (4 workflows restored; M0 complete) | `19b4a95b` | 2026-06-25 |
| #174 | **M1.0** — ORATS bulk upload infra | `011aacd` | 2026-06-26 |
| #175 | **M1.1** — Massive equities daily-bars sole-writer | `0258670` | 2026-06-26 |
| #176 | **M1.2** — Massive indices sole-writer | `4a5cfd8` | 2026-06-26 |
| #177 | **M1.3** — EOD Regime Feature Surface (LOCK-046) | `8eecc31` | 2026-06-26 |
| — | PR-CLEAN-002 (K36 `market_state_producer.py` park) | `5cef57c` | 2026-06-26 |
| — | PR-HYGIENE-001 | *staged* | 2026-06-27 |
| — | PR-DOC-001 (LOCK-045 + LOCK-046 formal ratification) | *series* | 2026-06-26+ |
| #185 | **PR-ORATS-PROBE-001** (discovery-first schema probe) | `186b699a` | 2026-07-01 |

**Total ratified LOCKs:** 46 · **Manifest entries:** 153 · **Wave α ladder rungs merged:** L1 · L2 · L4 · L5 (4-of-6)

### C. Milestone completions

| Milestone | State | Evidence |
|---|---|---|
| **Phase A** — Authority foundation | ✅ DONE | LOCK-040/041/042 ratified; first LOCK-040 am-1 memo `82ee25a` |
| **Phase B** — Deterministic stack ratification | ✅ DONE | LOCK-029 + amendment-1 cover L1–L6 |
| **Phase C** — First equity trip (Wave α) | 🟡 IN PROGRESS | 4-of-6 rungs merged; Wave β (L3 + L6) remains |
| **M0** — CI baseline restoration | ✅ DONE | PR #172 (2026-06-25) |
| **M1.0** — ORATS bulk upload infra + operator data upload | ✅ DONE | PR #174 + 4,903 zips (169 GiB) uploaded to `s3://optionsrr-research-lake/orats-strikes/raw/` |
| **M1.1** — Massive equities top-up | ✅ DONE | PR #175 + 13,543 partitions / 1.4M rows landed |
| **M1.2** — Massive indices backfill | ✅ DONE (Path A ratified 2026-06-30) | PR #176 + 75 partitions / 15,523 rows / **19-of-26 symbols** (7 vendor-scope gaps documented) / 2023+ floor |
| **M1.3** — EOD Regime Feature Surface | ✅ DONE | PR #177 under LOCK-046; four locked contracts (`RegimeAxis`/`RegimeFeatures`/`RegimeCalendar`/`RegimeSnapshot`); `regime-state.json` writing to `optionsr_logs/runtime/` |
| **M1.5 (probe leg)** — ORATS discovery-first schema probe | ✅ DONE | PR #185 (`186b699a`); INGEST-001 PIVOTED → PROBE-001 substituted |

### D. Constitutional decisions (§14.1 D01 → D48)

**48 decisions ratified.** Highlights:
- **D01–D08**: architecture, agent populations, LOCK-029 umbrella shape
- **D09**: LOCK-038 folded into LOCK-040
- **D15–D19**: L1–L6 ladder rung semantics (L3 approve-or-reject only; L5 = position source of truth; L6 HARD-tier exits only)
- **D20**: no live-order path in codebase (invariant)
- **D24**: four-phase roadmap A→B→C→D
- **D25**: Phase C/D exit = 30 consecutive trading days with L5 drift = 0
- **D38**: research substrate v1 = ORATS bulk + Massive bars + Massive indices in `s3://optionsrr-research-lake/`
- **D39**: LOCK-043 PAUSED indefinitely (Intrinio dropped for ORATS bulk)
- **D40**: `optionsr_logs/decisions/**` + `LOCK-*.md` operator-only-write per CODEOWNERS + branch protection
- **D41**: OD-A — earnings-aware features DROPPED for v1
- **D42–D44**: OD-B/C/D — two-tier storage, dual-format upload, single bucket + facade
- **D45–D48**: M1.0 / M1.1 / M1.2 / M1.3 milestone commits ratified

**Pending in Delta Patch 2026-06-30 (not yet applied):** D49–D53 (M1.0/M1.1/M1.2 operator-data, M1.5 PIVOT, L32/L33 cures)

### E. Known Debt inscribed (§14.2)

**44 K-debt rows** (K01 → K44). Highlights of what's ACTIVELY carried:
- **K01–K13**: substrate + LOCK gaps recognized at Master Plan v2 sign-off
- **K34**: K19–K29 Intrinio K-debt PAUSED with LOCK-043
- **K36**: `market_state_producer.py` obsolete Intrinio reference — PARKED under PR-CLEAN-002
- **K38**: doctrine-path desync (D33 + LOCK-040-am-1 cite wrong repo paths)
- **K39**: `query_lake.py` golden-record CI fixture not yet inscribed (deferred to M1.5 post-lake-populate)
- **K40**: LOCK-009 / LOCK-014 owner-field amendment DEFERRED
- **K41**: Secrets Manager rotation for lake IAM DEFERRED
- **K42–K44**: canonical Path A tier assignment + partition shape

### F. Lessons banked (`docs/lessons.md`)

- **L01–L05**: earliest lessons committed
- **L06–L19**: batched for PR-DOC-002 sweep (not yet in `lessons.md`)
- **L20–L34**: staged in Delta Patch 2026-06-30 Δ11 (includes L32 iCloud sync guard + L33 UF_HIDDEN cure + L34 master-plan-drift discipline)

### G. Substrate landed on disk

| Layer | Where | Size / Coverage |
|---|---|---|
| ORATS bulk raw | `s3://optionsrr-research-lake/orats-strikes/raw/` | 4,903 zips / 169 GiB / 2007-01-03 → 2026-06-24 |
| Massive equities Parquet | `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet` | 13,543 partitions / 1.4M rows |
| Massive indices Parquet | `s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet` | 75 partitions / 15,523 rows / 19 symbols / 2023+ |
| Manifests | `s3://optionsrr-research-lake/_manifests/` | 3 sha256 manifests + `_docs/` |
| Regime state | `optionsr_logs/runtime/regime-state.json` (LOCK-046 Role 2) | live-writing |

---

## PART II — REMAINING (what stands between us and first complete build)

**Target:** Master Plan v2 EXIT (§12.4) — *One multi-leg options strategy completes 30 consecutive trading days of cert-sandbox operation with L5 reconciliation drift = 0.*

### GATE 1: Master Plan reconciliation (blocks all downstream work)

| # | Task | Owner | Blocking |
|---|---|---|---|
| R1 | **Review + approve Delta Patch 2026-06-30** (shared today; 12 Δ items reconciling 9 days of drift) | Operator | Everything |
| R2 | Apply Δ1–Δ11 to `docs/master_plan/MASTER_PLAN_v2.md` via `pc files edit` | Computer (on approval) | R3 |
| R3 | Operator commits Δ1–Δ11 as separate signed commits (`-c commit.gpgSign=false`) | Operator | R4 |
| R4 | Append L20–L34 (or at minimum L32/L33/L34) to `docs/lessons.md` | Operator commit | R5 |
| R5 | Create `optionsr_logs/audits/drift_register_2026-06-30.md` (Δ12 companion file) | Operator commit | — |

### GATE 2: M1.5 ORATS parquet ingest (blocks Phase D substrate)

| # | Task | Blocks |
|---|---|---|
| M1.5-A | Full real-bulk ORATS probe scan against merged main: `uv run --no-sync python scripts/probe_orats_bulk.py --workers 4 --output-dir optionsr_logs/probes/` | M1.5-C |
| M1.5-B | Draft **LOCK-045 amendment-002** for M1.5 PIVOT rationale (DRF-005) | M1.5-D |
| M1.5-C | Update **LOCK-045 §5.2 transcode contract** to reflect probe-discovered 37↔39 col non-monotonic schema reality (DRF-007) | M1.5-D |
| M1.5-D | Draft **PR-ORATS-INGEST-002 Lead prompt** against probe findings, dispatch fugu, merge | M1.5.5 |
| M1.5.5 | PR-MINI-CACHE-001 cache substrate optimization | M1.6 |
| M1.6 | LOCK-045 §6.2 — derive **8 facade helpers** (`iv30d` / `iv60d` / `iv90d` / `or_fcst_20d` / `slope` / `deriv` / `contango` / `iv_rank_1y`) + `regime` + expiry-calendar + strikes + underliers + fundamentals + calendar + universe + provenance | Phase D substrate |

### GATE 3: Wave β completion (Phase C rungs 5-and-6)

| # | Task | Notes |
|---|---|---|
| β1 | **PR-L3-Risk-001** — approve-or-reject only (D17) | Parallel-eligible per LOCK-029 am-1 §A11 |
| β2 | **PR-L6-Monitor-001** — HARD-tier exits only (D19) | Parallel-eligible with β1 |

### GATE 4: Phase C exit (first equity trip)

| # | Task | Exit criterion |
|---|---|---|
| C1 | Charter + gate-approve one equity-only strategy | Passes §5 gate (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, Sharpe > 1.0, ADVANCE) |
| C2 | Wire into ladder allow-list; trip end-to-end against tastytrade cert sandbox | L1→L2→L3→L4→L5→L6 executes on real cert account |
| C3 | Run **30 consecutive trading days** | **L5 reconciliation drift = 0** AND L6 HARD-tier behaving per charter |

### GATE 5: Phase D entry (options ingestion path)

| # | Task | Notes |
|---|---|---|
| D-entry1 | Confirm ORATS strikes substrate is queryable via LOCK-045 §6.2 facade helpers | Depends on M1.6 |
| D-entry2 | Decide LOCK-043 restatement or successor LOCK for Phase D options | Master Plan §12.4 says "Ratify LOCK-043 (data substrate restatement only)"; superseded by LOCK-045 — needs formal disposition |

### GATE 6: Phase D — first multi-leg options strategy (THE FINISH LINE)

| # | Task | Exit criterion |
|---|---|---|
| D1 | Charter + gate-approve first multi-leg options strategy | Passes §5 gate |
| D2 | Trip through L1–L6 with multi-leg `OrderSpec` | LOCK-029 was options-aware from day 1; no ladder code changes |
| D3 | **30 consecutive trading days** of cert-sandbox operation | **L5 reconciliation drift = 0** — **END OF MASTER PLAN v2 SCOPE** |

### PARALLEL TRACKS (do not block first complete build)

**Unattended fund track** (Mac mini autonomous nightly loop):
- Phase B: wire `mirror_research_artifacts.py` to schedule for evidence durability
- Phase C: DEPLOY-MINI-033 — Mac mini bootstrap + nightly launchd plist + rsync mirror to MBP + mini env
- Phase D: load launchd plist + set enable/generative flags on mini; nightly loop runs autonomously

**Tech debt (urgent per L32/L33):**
- Move repo out of `~/Documents/` (iCloud sync root) — L32 + L33 both root-cause this
- `forbidden_imports.yaml` enforcement of LOCK-007 layer boundaries (before M2.x)
- CODEOWNERS + branch protection on `optionsr_logs/decisions/**` + `LOCK-*.md` (D40 enforcement)

**Hygiene sweeps:**
- PR-DOC-002: L32 `.gitignore` guard (`stash@{0}`), 175→169 GB drift fix, K36/K37 disposition, LOCK-043 unpause status, `m15_halt_report.md` archival, LOCK-042 DRAFT disposition
- Fable 5 switchover (OptionsRR ONLY; KB4 stays on Opus) — pending Fable 5 return

### POST-BUILD (out of scope for Master Plan v2, will be v3)

- **Live capital LOCK** — currently unwritten; tastytrade adapter hard-asserts `cert` until then; permanent human gate
- Multi-strategy concurrency + portfolio-level risk rung (cross-strategy correlation, factor exposure caps)
- Paper trading → live cutover: multi-strategy / Alpaca paper / live-conversion era

---

## PART III — Standing Discipline (forever, no exceptions)

**After EVERY:** pivot · milestone completion · lesson banked · drift item found · PR merged
→ **Update `docs/master_plan/MASTER_PLAN_v2.md` via a Delta Patch memo in `optionsr_logs/memos/`**

**Sections that require active maintenance:**
- §6.1 (LOCK ledger — currently drifted from 34 → 46)
- §7.10 (substrate status)
- §7.12 (ORATS bulk substrate)
- §9 (System State Today)
- §10 (Right Now dispatch)
- §12.8 (Roadmap live status)
- §14.1 D-rows (decisions ledger)
- §14.5 status log (append-only)

**Lessons go in `docs/lessons.md`.**

**No exceptions. This drift will not happen again.**

---

**END LEDGER 2026-06-30**
