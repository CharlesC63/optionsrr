# OptionsRR — Whole-Project Completion Plan & Status (2026-07-17)

> **⚠️ SUPERSEDED (2026-07-18, SESSION-13).** Folded into the single living master plan
> **`optionsr_logs/INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md`** (repo-state-audited + expert-verified). Read the master plan for
> current state and the forward plan; this document is retained for history/traceability only.

**Purpose.** The `CONSOLIDATED_PLAN_2026-07-16.md` is the *research-side* forward
plan (Phases 0/A/B/C/D/E/F, ending at GATE 5 = "research side DONE"). This
document is the level above it: the **entire-project** map — research → paper
execution → live → the discretionary branch — so every session keeps the full
mission in view, not just the research loop. Read this alongside the
consolidated plan.

**Mission (CLAUDE.md).** An autonomous quantitative options hedge fund:
research → hypothesis → prereg → backtest → deterministic gate → Board →
paper trading (Alpaca) → live trading (tastytrade, human-gated behind reserved
LOCK-029) — plus a chartered discretionary-support branch (dashboard + scanner
+ alpha mining, recommendations-only).

---

## 1. Honest completion assessment (as of GATE 4 arming, 2026-07-17)

**The machine is ~built and just went live; the fund does not exist yet.** We
armed the hardest, most novel part — the research/validation/governance engine
— but it has produced **zero shippable strategies** (the registry's only
`current_paper` entry is `regime_v0_1_0`, a *classifier*, not a tradeable
system), and the entire execution half is scaffolded, not running. Roughly
**halfway to a working *paper* fund; well short of live.** Critically, the
remaining distance is gated on an **empirical unknown** (does the frozen 19-year
panel hold a survivable edge?), not just more engineering.

Completion percentages are calibrated ranges, not false precision:

| Arc | State | Read |
|---|---|---|
| Governance / constitution / infra (3 groups, LOCKs, contracts, CI, data lake, audit) | **~90%** | Institutional-grade per the audit; the foundation is essentially done. |
| Data substrate (strikes 2007–26, bars, iv_surface v2, derived features, free mirrors) | **~85%** | Audited PASS; still filling (jobs running; some backfills pending). |
| Research/discovery engine (quant army, campaign runner, AFML gates, Board, prereg, promotion bridge, **arming**) | **~90% built, LIVE 2026-07-17** | The centerpiece. Armed. **Unproven** — never produced a survivor. |
| Signal + indicator layer (21 clean-room indicators, 6 signal sleeves) | **~80%** | All 6 signal sleeves coded; S-IV deepest. |
| Strategy sleeves (A template + partial H2/H3; rest stubs) | **~25%** | By design — the loop generates rule-based campaigns, not hand-built sleeves. |
| Paper execution (Alpaca L1–L6: `agents/broker/` adapters, intent, sizing, risk, reconciliation) | **~35%** | Real component scaffolding exists; **not** a wired, validated, running paper runtime. The "NEXT directive." |
| Live trading (tastytrade) | **~5%** | Adapter stub only; reserved behind LOCK-029; not started. |
| Discretionary-support branch (dashboard + scanner) | **~40%** | `dashboard/` backend + frontend + scan scaffolding; maturity unverified. |
| **Actual output — strategies shipped, capital deployed** | **0%** | No system has passed the ship rule; no paper trade placed. |

### The two gates that engineering cannot resolve
1. **Does the loop produce a ship-rule survivor at all?** DONE-LINE 5 only proves
   the loop *runs*. GATE 5 (first survivor) is an empirical draw against an
   honest four-metric bar designed to kill most hypotheses. It may take
   weeks/months, or the panel may not yield one at the DSR bar (σ_trial work
   exists to tell us if the bar is even reachable). A null result is a
   *successful* outcome of the constitution, not a failure.
2. **Does a survivor survive paper?** Even a shipped strategy needs ~30 days
   clean Alpaca paper before live — and the paper runtime must be built first.

---

## 2. The full-project roadmap (five tracks)

### Track 1 — Research side → GATE 5 (ACTIVE; `CONSOLIDATED_PLAN_2026-07-16.md`)
- **Now:** loop ARMED (first tick 18:00 2026-07-17). Phase-A hardening tail
  (A-Days-2/3: R3/R4/P-2/P-3/P-6/hygiene) landing as PRs; Phase-B data jobs
  publishing (iv_surface v2, underlying_features, mirrors).
- **Next:** DONE-LINE 5 (≥3 unattended daily ticks, zero registry diffs) →
  run until first survivor (GATE 5) or mine-until-dry (SKIPPED_DRY).
- **Owner:** autonomous loop + operator (merges, gate acks, GATE 5 squash-merge).

### Track 2 — Paper execution runtime (NEXT BUILD DIRECTIVE; RESEARCH_COMPLETE P4.2)
- **Goal:** wire the existing `agents/broker/` components (alpaca_adapter,
  intent, sizing_rules, risk_rules, reconciliation, account_state, monitor)
  into a running, validated Alpaca **paper** runtime (the L1→L6 execution
  stack). Today these exist as scaffolding, not an active path.
- **Trigger:** a first survivor reaching `current_paper` makes this the
  critical path. Could be built ahead of that in parallel.
- **Scope gate:** paper-only (LOCK-034 D4; Alpaca paper keys + paper-endpoint
  hard-assert). No live path.

### Track 3 — Paper → Live (RESERVED; LOCK-029, human-gated)
- **Goal:** after ~30 days clean paper for a strategy, promote to live on
  **tastytrade** (LOCK-028 SDK; cert hard-assert), behind the reserved
  **LOCK-029** live-risk charter. `current_live` is human-signatures + operator
  merge only.
- **State:** not started; adapter stub only. This is the last major arc.

### Track 4 — Discretionary-support branch (PARALLEL; recommendations-only)
- **Goal:** dashboard + scanner + alpha-mining, read-only data access, no broker
  credentials, no write path into registry/loop/cemetery (LOCK-034 D7).
- **State:** `dashboard/` scaffolding exists (backend/frontend/scan). Independent
  of the trading path; can advance on its own cadence.

### Track 5 — Steady-state operation (ONGOING; manual §10 Phase 12)
- Weekly indicator-discovery rhythm (≤5 new indicators/wk, LOCK-008); monthly
  Board sweeps; quarterly chaos-replay; Monitor-agent drift trips auto-pause.

---

## 3. Milestone ladder (the completion checklist)

| # | Milestone | Track | Status |
|---|---|---|---|
| 1 | Research loop ARMED | 1 | ✅ 2026-07-17 |
| 2 | First tick RUNs (mines full window) | 1 | ⏳ 18:00 2026-07-17 |
| 3 | DONE-LINE 5 — ≥3 unattended ticks, zero registry diffs | 1 | ⏳ ~3 days |
| 4 | First ship-rule survivor → GATE 5 operator squash-merge → first `current_paper` strategy | 1 | ⏳ **empirical, uncertain** |
| 5 | Paper execution runtime built + validated | 2 | ⏳ next build directive |
| 6 | First strategy trading on Alpaca paper | 2 | ⏳ |
| 7 | 30d clean paper → LOCK-029 live charter (human) | 3 | ⏳ reserved |
| 8 | First live trade (tastytrade) | 3 | ⏳ far |

**"Project complete" (minimal viable autonomous fund) = milestone 8 reached
with the loop continuously feeding survivors through paper into live.** Note
milestones 4–8 are gated on empirical success, not just build effort.

---

## 4. Standing operator dependencies (carry across sessions)
- Re-mirror the 83 truncated strike-day zips (re-stamp
  `config/truncated_strike_days.txt` same PR).
- Strikes/bars mirror top-ups when data refreshes (auto re-opens ticks + fires
  P3.4 retest lifts).
- FRED API key + FINRA dissemination dates (for the remaining free mirrors).
- GATE 5 web-UI squash-merge when the first survivor's promo PR appears.
- The eventual paper-execution build directive (Track 2) and the LOCK-029 live
  charter (Track 3) are operator-initiated.

---

*Keep this in view alongside `CONSOLIDATED_PLAN_2026-07-16.md`. The consolidated
plan gets us to GATE 5; this plan is the map from GATE 5 to a live fund.*
