# OptionsRR — Consolidated Operational Plan
**Date:** 2026-06-10  ·  **Status:** Gate fixed, autonomy loop closed, 6 PRs landed, universe widened to 134 tickers, data lake harvest in flight, broker + nightly host still pending

> Refresh of `OptionsRR_MasterPlan_2026-06-09.md`. Phases A-C complete; Phase D promoted to active; Phase E added (data lake); Phase F added (live paper trading).
>
> **Charter v2 update (2026-06-10, later same day):** `LOCK-034_charter_v2.md` (PROPOSED,
> branch `pr/charter-v2-034`) re-charters the fund: 4 holding-period books replace the 12
> chart-timeframe sleeves; deck systems become rule-based primaries; **Phase F's paper
> venue is now ALPACA** (LOCK-034 D4 — tastytrade stays the live charter behind reserved
> LOCK-029); discretionary-support branch + alpha mining chartered. The phased build for
> all of that lives in `optionsr_logs/RESTRUCTURE_PLAN_2026-06-09.md` (Phase G below).
> Correction: **PR-FABLE5-FULLAUDIT-037 is MERGED (#145, `ffe86b7`)**, not paused — the
> audit report is at `optionsr_logs/audits/FABLE5_FULL_AUDIT_2026-06-09.md`; its Phase-0
> hygiene PRs (PERSIST-034 etc.) gate unattended autonomy.

---

## Where we are right now

**What works (vs. yesterday's plan):**
- ✅ Full research cycle runs unattended — hypothesis → prereg → campaign → gate → 3-Opus Board → outcome routing → report.
- ✅ Headless dev swarm — 6 PRs merged autonomously this campaign (#141 GATE-FIX-031, #142 SIM-01, #143 AUTOROUTE-032, #144 REPORT-UPGRADE-036, plus earlier merges).
- ✅ Governance proven — Board unanimous block on the per-row events bug; LOCK-031 enforces dedup.
- ✅ Gate math believable — n_events in hundreds-to-thousands, Sharpe single digits, DSR no longer pegs, AUC + hit-rate honest at ~0.58.
- ✅ Structural coverage 7 sims live (PR-SIM-01 shipped: long_call, long_put, put_debit_vertical, call_credit_vertical, put_credit_vertical + the original two).
- ✅ Board-audit → Lead-prompt autorouter live (LOCK-032 routing, Fable 5 fallback, safeguard classifier).
- ✅ Reports upgraded — memo writer + charts + Board-every-cycle + minBTL N/A fix shipped in PR #144.
- ✅ **Massive flat-files lake materialized on Mac** — 134 tickers × 23 years × day_aggs, 122 MB at `data/cache/massive_lake/`, finished 2026-06-09 22:04 in 10.5 min.
- 🟢 **ORATS S3 harvest running** — all 141 universe tickers × 11 sources × 10 years via `scripts/backfill_orats.py --max-rps 5`; 0 errors at last poll (23:36), ETA ~5-7 AM EDT.

**What's missing:**
- **Mac mini M4 not yet the operational node** — research loop still runs on MacBook Pro by hand.
- **Tastytrade broker pipeline** — cert sandbox configured, paper trader skeleton exists, broker → bar feed not wired.
- **Universe widening features** — the 134-ticker lake exists but `edge_backlog` still defaults to PILOT_UNIVERSE_23. Need tier markers (T1/T2/T3) wired and lake reader unified.
- **Local monies derivation (Q1=b from yesterday)** — possibly obsolete now that ORATS is delivering `monies_implied` + `monies_forecast` directly. Decision deferred until probe v2 confirms.
- **Smoke #4 on full universe** — not run.
- **Live paper trading** — not in scope before mini + broker done.

---

## The plan — phases A → F

### ✅ Phase A — Restore gate trust  [DONE]

- **PR-GATE-FIX-031 (#141, `0327990`)** — dedup + AFML uniqueness + min_btl_events fix + regression test. LOCK-031 written.
- Smoke #2 + #3 validated metric believability.

### ✅ Phase B — Close the autonomy loop  [DONE]

- **PR-AUTOROUTE-032 (#143, `d031e52`)** — Board audit → Lead prompt auto-dispatch. LOCK-032 written for Fable 5 routing.

### ✅ Phase C — Expand surface area (sims)  [DONE]

- **PR-SIM-01 (#142, `6c2a54d`)** — 5 new sims + dispatch refactor (structural coverage 2 → 7).

**Follow-up sim queue (still open, not currently blocking):**
- PR-SIM-02 long/short strangle
- PR-SIM-03 long/short butterfly (0DTE pin trades)
- PR-SIM-04 calendar (unblocks EDGE-03 term-structure)
- PR-SIM-05 diagonal
- PR-SIM-06 TOS-indicator confirmation overlay

### 🟢 Phase D — Nightly host (Mac mini M4)  [ACTIVE — top priority after data lake settles]

#### PR-DEPLOY-MINI-033 — Mac mini as operational node
**Status:** Prompt staged at `optionsr_logs/handoffs/PR-DEPLOY-MINI-033_Lead_prompt.md` (10.7 KB, ready to dispatch)
**Effort:** ~2-3h (mostly config)
**Depends on:** Phase E Step 5 (lake reader unified — mini needs same `orats_lake.py` contract MBP has)

Why mini first (not AWS): cost zero, no cold start, debugability via SSH, ORATS IP known good, recovery instant. AWS lift only after 2 weeks of green nights.

**Scope (carried from prior plan):**
1. `git clone` on mini + `uv sync`
2. `~/.optionsrr/.env` copied
3. Shared ORATS cache strategy — **REVISED:** mini reads from S3 directly via the new `orats_lake.py` S3-first reader (no rsync, no NAS, no syncthing needed since lake is canonically in S3). Local cache becomes ephemeral.
4. launchd plist daily 18:00 ET wrapped in `caffeinate`, `ENABLED=0` initially
5. Activity log mirror back to MBP via 5-min `rsync` cron
6. Daily 19:00 ET health check post (slack_direct or local file)
7. `pc device use DDB455B5-0A29-5D4E-A1CE-A6264832D5D4` switches my poll target

### 🟢 Phase E — Data lake harvest + universe widening  [IN FLIGHT TONIGHT — LOCK-033 candidate]

Tonight's pivot. New phase added to master plan. Decisions locked (Q1=c, Q2=a, Q3=12-name T2 list, Q4=c).

**Decisions:**
| Q | Choice | Meaning |
|---|---|---|
| Q1 | **c** | Full ORATS harvest for all 134 tickers across 11 sources (cores, summaries, strikes, dailies, monies_implied, monies_forecast, hvs, ivrank, divs, earnings, splits) — local monies derivation no longer needed |
| Q2 | **a** | Massive + ORATS run in parallel tmux sessions tonight |
| Q3 | T2 list | Mag7 + AVGO/COIN/PLTR/NFLX/AMD — 12 high-vol single names (deprioritized after Q1=c; everyone now gets full coverage) |
| Q4 | **c** | Massive = canonical bars feed for all 134; ORATS = IV-surface only; ORATS dailies become redundant fallback |

**Verified ground truth (probes 2026-06-09):**
- ORATS S3: 134 ticker prefixes, 78,298 objects, 4.79 GB, **0 ERRORS in 100 min of harvest** — much healthier than initial probe suggested once correct table names (`monies_implied`/`monies_forecast`) were used.
- Massive flat-files: `https://files.massive.com/flatfiles`, all asset classes; stocks 2003-09 → present, indices 2023-02 → present.

#### Step 1 — Massive bars lake  ✅ DONE
- `scripts/backfill_massive_lake.py` (newly written, 283 lines, idempotent, resumable)
- Output: `data/cache/massive_lake/historical/{TICKER}/day_aggs/yyyy=YYYY/mm=MM/*.parquet`
- 5,702 day-files, 122 MB, all 134 tickers, 10.5 min wall clock
- Schema: ticker, date (NY tz), OHLC, volume, transactions, window_start_ns

#### Step 2 — ORATS S3 harvest  🟢 RUNNING
- `scripts/backfill_orats.py --years 10 --source cores,strikes,dailies,monies_implied,monies_forecast,summaries,hvs,ivrank,divs,earnings,splits --max-rps 5`
- 141 tickers × 11 sources × ~120 months; verified months skip-instantly via sha256 manifest
- ETA ~5-7 AM EDT 2026-06-10
- 0 ERROR / 0 Exception / 0 Traceback at 23:36 (419 actual `ok` fetches, rest verifying)
- Output: `s3://optionsrr-orats-569016464204/historical/{TICKER}/{source}/yyyy=YYYY/mm=MM/`

#### Step 3 — Local monies derivation  ⚠️ LIKELY OBSOLETE
- Original Q1=b plan: derive `monies` from `cores+strikes` via constant-maturity interp in `orats_lake.py`
- Q1=c supersedes: ORATS shipped `monies_implied` + `monies_forecast` directly
- Decision: confirm via probe v2 after harvest finishes. If both monies tables filled ≥95%, skip derivation.

#### Step 4 — Lake reader unification
- Update `src/optionsr/data/orats_lake.py` to standardize the read contract
- Add `src/optionsr/data/massive_lake.py` reader
- Contract:
  - `read_dailies(ticker)` → Massive lake (canonical bars)
  - `read_cores / summaries / strikes / monies_implied / monies_forecast / hvs / ivrank(ticker)` → ORATS S3
  - `read_divs / earnings / splits(ticker)` → ORATS S3
  - Apply split/dividend adjustments at read time (Massive bars are unadjusted)
- Expose `T1_TICKERS` (24 PARTIAL), `T2_TICKERS` (12 Mag7+high-vol), `T3_TICKERS` (remaining ~98), `UNIVERSE_134` constants in `edge_backlog.py`

#### Step 5 — Universe yaml refresh
- `config/universe_v2.yaml` already has 141 tickers — add `tier: T1 | T2 | T3` to each entry
- Decide on BRK.B (empty prefix tonight; let harvest attempt it, drop if it still fails)
- Decide on the 7 historically-failed ADRs (AFRM, BABA, CCL, DKNG, NIO, NU, ROKU) — harvest will retry; drop tickers that fail again

#### Step 6 — LOCK-033 record
- `docs/locks/LOCK-033-universe-expansion.md`
- Decisions Q1=c, Q2=a, Q3=12, Q4=c
- Tier contract: T1/T2 may run full IV-surface features; T3 limited to bar-based features (vol_realized, trend, momentum) **only if any tickers end up bars-only post-harvest** — Q1=c targets uniform full coverage
- Massive = canonical bars source policy
- ORATS API for IV surface only, never for bars

#### Step 7 — Smoke #4 on full universe
- Edge campaign across 134 tickers
- Verify edge_backlog handles per-tier feature availability cleanly
- Verify Massive bars + ORATS IV tables join correctly
- Gate + Board cycle must produce believable metrics at universe scale

### 🟡 Phase F — Paper trading on ALPACA  [QUEUED — re-scoped by LOCK-034 D4]

#### PR-ALPACA-PAPER-040 — Alpaca paper venue behind the BrokerAdapter contract
**Status:** Not drafted yet (replaces the tastytrade-cert paper plan; cert stays
order-plumbing verification only per LOCK-028 D4)
**Effort:** ~6-10h
**Depends on:** Phases D + E + LOCK-034 ratified

**Scope:**
1. `agents/broker/alpaca_adapter.py` implementing the LOCK-028 `BrokerAdapter`
   `@stable_contract` (second impl, no contract change); **paper keys + paper-endpoint
   hard-assert only**, no flag/env bypass (mirror of the cert hard-assert pattern)
2. Pre-build verification: multi-leg options (condors/verticals) on Alpaca paper at the
   account's options level
3. End-to-end paper trade lifecycle: signal → order → fill → P&L → activity log
4. Risk gate before every order (position size, max loss, daily DD)
5. Paper-protocol records (LOCK-027 §5 Wilson-kill counters) sourced ONLY from Alpaca
   paper fills

#### PR-PAPER-RUN-041 — First live paper week
- Run paper-only on mini for 5 trading days (Alpaca)
- All trades land in `optionsr_logs/paper_trades/`
- Daily report + Board review
- Live cutover stays behind LOCK-029 + human signatures + operator merge, only after
  2 consecutive green paper weeks

### 🟡 Phase G — Charter v2 build-out  [QUEUED — plan at `RESTRUCTURE_PLAN_2026-06-09.md`]

Sequenced there in full: Phase-0 hygiene (PERSIST-034, AUDIT-DURABILITY, CEMETERY-CAL,
LAKE-COVERAGE, CYCLE-TOMBSTONE — gates unattended autonomy) → LOCK-034 ratification →
indicator gap closure (QuantPivots W/M/Q, channel-% indicator, MOMO source port,
EmaFibStack presets) → system-primary sleeves (first wave: Weekly-Wires, Squeeze-Ultra,
RAF) → options-conditioning research → trader agents (paper) → discretionary dashboard +
scanner (SpotGamma/UW hybrid with trade cards) → alpha mining (needs
`optionspro-tradestation` repo access).

---

## Critical-path timeline (revised)

```
Tonight (2026-06-09 → 06-10)
  ✅ Massive lake materialized (122 MB local)
  🟢 ORATS harvest running (ETA 5-7 AM)

Day 1 (2026-06-10 daytime)
  → Verify completeness via probe_orats_tables.py v2
  → Decide on monies derivation (skip if both monies tables ≥95% filled)
  → Draft & dispatch PR-UNIVERSE-EXPAND-038 (lake reader unification + universe yaml refresh)
  → Write LOCK-033

Day 2-3
  → Dispatch PR-DEPLOY-MINI-033 (now unblocked: lake reader = S3-first, no rsync needed)
  → First manual smoke cycle on mini, validate env parity
  → Smoke #4 on full 134-ticker universe (run on MBP first, then mini)

Day 4-5
  → mini nightly ENABLED=1, first overnight cycle
  → activity rsync MBP ← mini working
  → Draft PR-FABLE5-FULLAUDIT-037 (was paused; safe to resume now)

Week 2
  → Draft & dispatch PR-BROKER-WIRE-040 (Tastytrade)
  → 2-3 sim follow-ups from Phase C queue as research signals demand

Week 3-4
  → First paper-only trading week on mini
  → Daily Board reviews of paper P&L

Week 5+
  → Decide AWS lift based on actual operational pain (probably not needed)
  → Decide real-money cutover based on 2 green paper weeks
```

---

## Active campaigns / paused work

| Item | Status | Notes |
|---|---|---|
| Smoke #3 (CAMP-1787a8f15e3d40d7) | ✅ Closed clean | Audit done, no findings beyond gate dedup which #141 fixed |
| PR-FABLE5-FULLAUDIT-037 | ⏸️ Paused | 25 KB draft on Mac. Re-fire after Phase E + D done. Was paused to avoid distraction from data harvest. |
| PR-UNIVERSE-EXPAND-038 plan | ⏸️ Plan v1 on Mac | Will be rewritten as Phase E Step 4 implementation prompt after harvest data confirms what gets cut |

---

## Open governance + hygiene items (don't block plan)

- **Security debt:** `SWARM_GH_TOKEN`, `ORATS_TOKEN`, `UNUSUAL_WHALES_TOKEN`, `MASSIVE_S3_*`, `ANTHROPIC_API_KEY` exposed in earlier session. User said forget rotation for now. Revisit before AWS lift.
- **AWS hygiene:** stale EC2, idle secrets — defer to post-mini-validation.
- **ORATS + Unusual Whales subscriptions PAUSED** in budget sense — UW is paused; ORATS is *active right now during the harvest*. After harvest done, ORATS can lapse and the lake stays canonical.
- **Tastytrade cert sandbox** is the only broker (LOCK-028; IB/ib_async retired).
- **Clean editable reinstall (.pth bug):** documented follow-up, low priority.
- **Massive subscription** newly active — keep it (replaces ORATS dailies as canonical bars source).

---

## Decision points for you, right now (or first thing tomorrow)

1. **Probe v2 inventory** — kick off `probe_orats_tables.py` (corrected) once harvest finishes to confirm per-source completeness; then decide if Step 3 (local monies derivation) is needed or skipped.
2. **PR-UNIVERSE-EXPAND-038 implementation prompt** — should I draft it pre-emptively tonight against the planned reader contract, or wait until harvest confirms shape?
3. **Mac mini readiness** — confirm it's plugged in, on network, and `pc device use DDB455B5-...` works. Step 4-5 of Phase E unblock Phase D.
4. **PR-FABLE5-FULLAUDIT-037 resume timing** — after Phase E lands? Or run it in parallel once mini is up?

---

## File index (updated)

**Active handoffs (on Mac):**
- `optionsr_logs/handoffs/PR-DEPLOY-MINI-033_Lead_prompt.md` — staged, awaits Phase E
- `optionsr_logs/handoffs/PR-FABLE5-FULLAUDIT-037_Lead_prompt.md` — paused
- `optionsr_logs/handoffs/PR-UNIVERSE-EXPAND-038_Lead_prompt.md` — v1 plan, will be rewritten as implementation prompt

**Merged this campaign:**
- PR #141 GATE-FIX-031 (`0327990`)
- PR #142 SIM-01 (`6c2a54d`)
- PR #143 AUTOROUTE-032 (`d031e52`)
- PR #144 REPORT-UPGRADE-036 (`13c08fc`)

**Backfill artifacts (tonight):**
- `scripts/backfill_massive_lake.py` — new, idempotent, resumable
- `scripts/probe_massive_flatfiles.py` — layout probe
- `scripts/probe_orats_s3.py` — bucket inventory probe
- `scripts/probe_orats_tables.py` — per-source coverage probe (corrected to 11-source list)
- `data/cache/massive_lake/` — 122 MB, all 134 tickers, 2003-09 → 2026-06
- `/tmp/massive_backfill.log` — Massive completion log
- `/tmp/orats_backfill.log` — ORATS in-flight log (verbose; ~500 MB by morning)
- `/tmp/orats_backfill_report.json` — ORATS final report (when done)

**Locks active:**
- LOCK-009-v2 (universe yaml)
- LOCK-012 (backfill_orats sole-writer)
- LOCK-027 (validation thresholds)
- LOCK-028 (tastytrade live-execution charter; cert = plumbing only)
- LOCK-031 (trigger-row dedup)
- LOCK-032 (Fable 5 routing)
- LOCK-033 (pending — universe expansion + Massive canonical bars; number RESERVED)
- LOCK-034 (PROPOSED — Charter v2: 4 books, system primaries, Alpaca paper venue,
  discretionary branch + alpha mining; branch `pr/charter-v2-034`, operator merge ratifies)

---

*Plan author: Computer · Reviewed by: Charles · Last updated: 2026-06-10 00:22 EDT*
