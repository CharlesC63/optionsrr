# OptionsRR Pre-Compaction Checkpoint — 2026-06-25 v2

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Supersedes:** OptionsRR_Checkpoint_2026-06-25.md (early-day version)
**Reason for v2:** ORATS bulk delivery (175 GB) + storage architecture surfaced + Mac-mini autonomous-fund topology re-confirmed. Pre-compaction snapshot ensures no divergence across session boundaries.

---

## §1 — One-paragraph state of the world

OptionsRR sits at HEAD `ba6e973a12966ec8468096a8039a7f8816c0a267` on `main` (Wave α merged: PR #168/169/170/171). The Intrinio integration was halted and reversed in full; LOCK-043 is PAUSED indefinitely with D32/D33 preserved as dormant doctrine. Substrate is reconciled to Massive (stocks + indices, historical EOD) + ORATS (bulk EOD Strikes — **delivered today, 175 GB on the MacBook Desktop, 2007-01-03 → 2026-06-24, 4,905 files**). No live data anywhere; backtest-only system. The five operator decisions from the 3-way reconciliation memo are locked. Two new operator-decision blocks have surfaced: (a) ORATS analytic-layer gap (Strikes is the foundational edge but earnings-calendar fields are non-derivable) and (b) S3 research-lake architecture (single vs multi-bucket, raw-vs-parquet, MacBook-RW vs Mac-mini-R IAM split). M0.1 audit phase is complete; M0.2 PR-CLEAN-002 Lead prompt is on Mac awaiting operator commit; M0.3 PR-CI-BASELINE-001 prompt is held pending storage architecture decisions because the M1 calendar reorders around them.

---

## §2 — Devices and authority surfaces (operator-facing)

| Device | Role | Authority over data lake |
|---|---|---|
| **MacBook Pro M3 Max** (`2DA9DD60-…`) | Development surface | RW — operator commits, hypothesis iteration, lake uploads, audit/reconciliation work |
| **Mac mini M4** (`DDB455B5-…`) | **Autonomous-fund execution host** | R-only (proposed) — quant loops, L1-L6 ladder, paper trades, regime service, daily ingest cron |

Authority split intent: Mac mini cannot rewrite substrate history. Autonomous bug ≠ corrupted lake. Matches the existing `optionsr_logs/decisions/**` operator-only write doctrine, extended to S3.

---

## §3 — Substrate inventory (verified 2026-06-25 21:12 EDT)

### ORATS bulk (just delivered)

| Property | Value |
|---|---|
| **Location** | `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/` (MacBook) |
| **Size** | 175 GB |
| **File count** | 4,905 (`ORATS_SMV_Strikes_YYYYMMDD.zip`) |
| **Coverage** | 2007-01-03 → 2026-06-24, ~252 trading days per year × 20 years |
| **Format** | One CSV per trading day, gzipped in zip archive |
| **Companion** | `ORATS Strikes Description 1.1.docx` (39-field spec) |

**Field inventory (39 columns) — directly present in Strikes bulk:**

```
ticker, cOpra, pOpra, stkPx, expirDate, yte, strike,
cVolu, cOi, pVolu, pOi,
cBidPx, cValue, cAskPx, pBidPx, pValue, pAskPx,
cBidIv, cMidIv, cAskIv, smoothSmvVol, pBidIv, pMidIv, pAskIv,
iRate, divRate, residualRateData,
delta, gamma, theta, vega, rho, phi, driftlessTheta,
extVol, extCTheo, extPTheo,
spot_px, trade_date
```

**Critical re-read of the spec (corrects an undersell from earlier this session):**
- `smoothSmvVol` per strike = ORATS SMV surface (the proprietary smoothed-market-value layer that is ORATS's primary edge)
- `extVol` per strike = full forecast surface composed of underlying-vol forecast + long-term IV + slope + kurtosis + earnings adjustment (per spec doc verbatim)
- Full Greeks **including rho and phi** (not present in Intrinio or Massive)

**Derivable from Strikes (compute once per ticker per day in M1.4 ingest):**
- `iv30d`, `iv60d`, `iv90d` — interpolate `smoothSmvVol` on √τ at ATM strike
- `orFcst20d` — interpolate `extVol` at 20-day tenor at ATM (the 5-factor forecast is already baked into `extVol`)
- `ivRank1y` — derived from a year of computed `iv30d` history
- `contango` — `iv60d / iv30d` ratio (or equivalent term-structure measure)

**NOT derivable from Strikes (these are the real gaps):**
- `wksNextErn`, `nextErnTod` — earnings-calendar metadata; not in options data; needs separate earnings calendar source
- `exErnIv30d` — ex-earnings IV scrub; requires earnings calendar to identify the windows to scrub
- `mktWidthVol`, `mwAdj30`, `mwAdj2y` — proprietary ORATS liquidity construct, not derivable from raw bid/ask alone

**Operational freshness (verified):** 2026-06-24 file delivered 2026-06-25 09:04 = next-day delivery. Acceptable for EOD-only system.

### Massive substrate (pre-existing)

| Surface | Status |
|---|---|
| Stocks (legacy carve-out) | `s3://optionsrr-data-569016464204/historical/massive/` — written by `scripts/backfill_massive.py`; archive-only after PR-CLEAN-002 §3 banner |
| Stocks (bars-lake) | operator-gated bucket per `config/massive_bars_lake.yaml` — written by `scripts/backfill_massive_bars.py`; **the M1.1 top-up tool** |
| Stocks (local) | `data/cache/massive_lake/historical/` — written by `scripts/backfill_massive_lake.py`; runtime-deprecated by PR-CLEAN-002 §2 |
| Indices | not built yet — sole writer is M1.2 |

### Intrinio

PARKED INDEFINITELY (operator decision D1 from rescope-v2). LOCK-043 = PAUSED; LOCK-043-am-1 = PAUSED. No code on `main`. No keys active. Doctrine paths D32/D33 dormant.

---

## §4 — Operator decisions locked (rescope-v2, 2026-06-25 AM)

| # | Decision | Source |
|---|---|---|
| **D1** | LOCK-043 → PAUSED indefinitely; Intrinio parked; D32/D33 dormant | User confirmation 2026-06-25 |
| **D2** | `src/optionsr/data/market_state_producer.py` → PARK (rename `_dormant_…`) | User confirmation 2026-06-25 |
| **D3** | CODEOWNERS + branch protection enforcement on `optionsr_logs/decisions/**` + `LOCK-*.md` | User accepted agent recommendation 2026-06-25 |
| **D4** | PR-CI-BASELINE-001 → ONE PR covering 3 root causes / 4 red workflows | User confirmation 2026-06-25 |
| **D5** | Calendar → Full M0→M4 (50-75 working days; now 55-80 with M1.0/M1.5.5 additions) | User confirmation 2026-06-25 |

---

## §5 — Operator decisions OPEN (require answer before next PR work)

| # | Decision | Blocks |
|---|---|---|
| **OD-A** | ORATS analytic-layer gap path: (a) buy ORATS Summaries bulk / (b) free earnings calendar + derive / (c) drop earnings-aware for v1 | M1.4 Lead prompt; LOCK-044 §(g.2)(3) registered-field list; Q-A first-hypothesis structure (task #50) |
| **OD-B** | S3 research-lake architecture: (a) two-tier S3-truth + Mac-mini-cache (rec) / (b) S3-only / (c) Mac-mini-local-only | M1.0, M1.1, M1.2, M1.5, M1.5.5 prompts |
| **OD-C** | ORATS upload format: (a) raw zip + transcoded Parquet (rec) / (b) Parquet only / (c) raw only | M1.5 prompt; lake storage cost; recovery risk |
| **OD-D** | Single-bucket vs three-bucket S3 layout: (a) single `optionsrr-research-lake` + `query_lake.py` facade (rec) / (b) three substrate buckets + facade / (c) no facade | M1.0-M1.5 prompts; IAM scope; cost-attribution surface |

**Sequencing note:** OD-A is independent of OD-B/C/D and can be answered separately. OD-B/C/D are interrelated and best answered together. Per operator-direction this session: a checkpoint is being written *before* OD-A through OD-D are answered, so that post-compaction the agent is bound to the same options menu rather than re-deriving from memory.

---

## §6 — Artifacts on Mac (full inventory at `/Users/charleslyding/Documents/Projects/optionsrr/`)

| File | Bytes | Lines | Purpose |
|---|---|---|---|
| `OptionsRR_3Way_Reconciliation_RESCOPE_ORATS.md` | 23,886 | 298 | RED reconciled verdict, 14-action GREEN path, 5 operator questions |
| `OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-25.md` | 7,408 | 105 | Master Plan §14.5 status-log entry v2 |
| `OptionsRR_MasterPlan_Deltas_2026-06-25.md` | 14,347 | 257 | 13 deltas across Master Plan v2 |
| `OptionsRR_BuildCampaign_RESCOPE_v2.md` | 22,664 | 331 | Patched rescope memo with all 5 operator decisions baked |
| `LOCK-042_advancement_gate_carve_out_DRAFT.md` | 14,705 | 141 | LOCK-044 §(g) carve-out text (5 subsections) |
| `PR-CLEAN-002_Lead_prompt.md` | 21,253 | 327 | M0.2 Lead prompt (3-Massive disposition + market_state_producer PARK + doctrine path desync) |
| **THIS FILE (`OptionsRR_Checkpoint_2026-06-25_v2.md`)** | (pushed at end) | — | Pre-compaction state snapshot |

(Prior session artifacts — Intrinio probe / fugu audit / Claude Code audit / earlier checkpoints — remain on Mac unchanged; not repeated here for brevity but are part of the doctrine record.)

---

## §7 — User instructions (verbatim, MUST persist through compaction)

These are project-standing rules the user has stated and that must survive across compaction. They are repeated here so the post-compaction agent has them as a single source.

1. **NO `Co-Authored-By: Claude` AND NO `🤖 Generated with Claude Code`** — no AI attribution anywhere
2. **`.claude/hooks/ship-rule-check.sh` BLOCKS the 8-letter word starting with "promo"** — use "advancement gate" / "LOCK-N gate"
3. **GitHub URLs → use `gh` CLI with `api_credentials=["github"]`**, NEVER `browser_task`
4. **"youre writing too much"** — concise, lead with status displays
5. **Always display campaign progress at end of every response**
6. **ORATS for options analytics; NEVER Polygon/ThetaData**
7. **IB/ib_async retired (LOCK-028); broker = tastytrade cert sandbox + Alpaca paper**
8. **`pc bash` has NO write access to `~/Documents/Projects/optionsrr/`** — use `pc files write` or `pc push`; `--cwd` flag works on `pc bash`
9. **"accuracy is the most important thing"**
10. **Section by section, sign-off per section**
11. **All commits done by user at terminal**
12. **`optionsr_logs/decisions/**` is operator-only write scope**
13. **Repo manifest uses strict sha256sum two-column format:** `<64-hex>  <basename>` (TWO spaces)
14. **Paraphrase banned-word in commit messages**
15. **User uses sakana fugu via codex CLI**, NOT Claude Code
16. **fugu is connected to Intrinio through MCP** (now dormant per OD-A pending)
17. **MOS permanently dead**
18. **"make sure task list is updated and make sure master plan is updated and everything is tracked properly"** — full traceability required
19. **Mac mini = autonomous-fund execution host; MacBook Pro = development surface** (new this session, explicit)
20. **ORATS bulk on Desktop is intermediate; needs permanent storage decision** (OD-B/C/D pending)

---

## §8 — Post-compaction agent instructions

Post-compaction agent reads this checkpoint first. Required actions before doing anything else:

1. Re-load skills: `intrinio-api` (user scope), `personal-computer-cli` (builtin)
2. Read the current 56-item task list (it is in the conversation summary)
3. Re-read §7 user instructions above (verbatim)
4. If the user's next message is `proceed` or similar, the agent must NOT begin M0.3 / M1.x work until OD-A through OD-D in §5 are answered. The currently-open architecture questions take precedence.
5. If OD-B/C/D have been answered between now and resume: the agent writes the S3 research-lake architecture doc + LOCK-045 draft (task #30) before any M1 PR Lead prompt.
6. If OD-A has been answered: the agent updates LOCK-042 carve-out §(g.2)(3) registered-field list and the M1.4 Lead prompt scope accordingly.

The 5-question operator menu from this session, verbatim, for the agent to re-present if the user has not answered:

> **OD-A (ORATS analytic layer):** (a) Buy ORATS Summaries bulk to restore exErnIv30d/wksNextErn/nextErnTod/mktWidthVol natively. (b) Use a free earnings calendar + derive ex-earnings IV in-house. (c) Drop earnings-aware features for v1; rewrite Q-A first hypothesis around orFcst20d/iv30d ratio + regime filter.
>
> **OD-B (lake topology):** (a) Two-tier — S3 single source of truth (MacBook RW, Mac mini R-only) + Mac-mini-local hot-slice Parquet cache synced from S3 daily before market open. (b) S3 only; Mac mini reads S3 direct (50-500ms per query). (c) Mac-mini-local only; MacBook syncs over SSH (rejected during this session).
>
> **OD-C (ORATS upload format):** (a) Raw zip at `/raw/` + transcoded per-ticker per-year Parquet at `/by-ticker/`. (b) Parquet only; delete local zips post-transcode. (c) Raw zips only; transcode on read.
>
> **OD-D (bucket layout):** (a) Single `s3://optionsrr-research-lake/` with `{massive-stocks,massive-indices,orats-strikes}/` prefixes + `src/optionsr/data/query_lake.py` facade. (b) Three substrate buckets + facade. (c) Single bucket, no facade.

---

## §9 — Master Plan delta tracking (additions from this session)

These are appended to `OptionsRR_MasterPlan_Deltas_2026-06-25.md` (on Mac) at next operator commit batch (task #29):

- **Δ14** — ORATS bulk landed 2026-06-25; 175 GB; 2007-01-03 → 2026-06-24; 4,905 files; ORATS_SMV_Strikes (per-strike per-day with smoothSmvVol + extVol + full Greeks). Master Plan v2 §7 substrate table updates to reflect IN-FLIGHT → DELIVERED for ORATS.
- **Δ15** — Storage architecture decision pending (OD-B/C/D); S3 research-lake + Mac-mini cache topology proposed; LOCK-045 will inscribe outcome.
- **Δ16** — ORATS field-surface clarification: Strikes carries SMV + forecast surface natively; analytic-layer fields (iv30d/60d/90d/orFcst20d/ivRank/contango) are derivable; earnings-calendar fields (wksNextErn/nextErnTod/exErnIv30d) require separate source. Updates LOCK-042 carve-out §(g.2)(3) and M1.4 PR-ORATS-LIB-001 scope.
- **Δ17** — M1 calendar +3-5 working days for M1.0 (S3 upload) + M1.5.5 (Mac mini sync daemon). New reconciled range: 55-80 working days full M0→M4.

---

## §10 — Final state for the post-compaction agent to verify

A single command the post-compaction agent can run to confirm checkpoint validity:

```bash
pc bash 'cd /Users/charleslyding/Documents/Projects/optionsrr && \
  ls -la OptionsRR_Checkpoint_2026-06-25_v2.md OptionsRR_BuildCampaign_RESCOPE_v2.md \
         LOCK-042_advancement_gate_carve_out_DRAFT.md PR-CLEAN-002_Lead_prompt.md \
         OptionsRR_3Way_Reconciliation_RESCOPE_ORATS.md OptionsRR_MasterPlan_Deltas_2026-06-25.md \
         OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-25.md && \
  ls /Users/charleslyding/Desktop/ORATS_Historical_Bulk/ | head -5 && \
  git log --oneline -1'
```

Expected: 7 artifact files present on Mac, ORATS bulk directory listing starts with 2007/, git log shows `ba6e973`.

---

**End of checkpoint v2.**
