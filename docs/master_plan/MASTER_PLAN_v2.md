# OptionsRR Master Plan v2

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Signed off:** 2026-06-21 (Phase A; §14.3 conditions 1–4 met)
**Last canonical update:** 2026-07-07 (Δ22.A text reconciliation; running log of all updates in §14.5)
**Status:** Binding (per §14.3). Amendments after this revision require a new LOCK or a v3 master plan.
**Supersedes:** Master Plan v1 (`OptionsRR_MasterPlan.md`).

---

## Table of Contents

1. Thesis
2. Architecture (2a Research/Approve, 2b Live L1–L6)
3. Narrative walkthrough
4. Agent populations
5. Advancement gate
6. LOCK ledger
7. Data substrate
8. Per-strategy live ladder (L1–L6)
9. System state today
10. Right now (dispatch)
11. Operator runbook
12. Four-phase roadmap
13. Open empirical questions
14. Decision log + Known debt

---

---

## Canonical update events captured in this revision

| Event | Commit | LOCK | What workspace S01–S14 captures that the repo file doesn't |
|---|---|---|---|
| LOCK-040 amendment-001 ratified (research governance) | `5b23016` | LOCK-040 am-1 | S10 dispatch reorder; S04 quant charter mandates; correlation gate 0.40 ceiling |
| Wave α merged (L5 state.db, L1 Intent, L2 Sizing) | `06d2be7`, `8b930d4`, `535539e` | LOCK-029.L1/L2/L5 | S09 system-state; "Phase C is 4-of-6 rungs built"; Wave β next dispatch |
| LOCK-043 ratified (Intrinio substrate + regime service + dormancy) | `2e9732e` | LOCK-043 | S07 §7.1–§7.10; S14 D11/D12/D26 amendments + D31–D35 + K19–K29 |
| LOCK-043 amendment-001 ratified (Security Master + Fundamentals selective) | `67d843f` → `69dc88d` → `26582f0` | LOCK-043 am-1 | S07 §7.6 + new §7.11; S14 D36/D37 + K30/K32/K33; §14.5 status log |

---

## §1 — Thesis

OptionsRR is an **autonomous quantitative options hedge fund of one**, run by a
single operator who acts as **governor, not operator-in-the-loop**. Its
purpose is to discover, prove, and trade a small portfolio of statistically
defensible options strategies across four holding-period books (defined in §5),
under a constitutional guarantee that **no strategy reaches live capital without
passing a deterministic four-metric gate, a Wilson lower-bound floor, a
Disjoint-OOS Council vote, a three-seat Board sign-off (3-model Board — Fable 5
per LOCK-040 am-002), and a final operator
squash-merge ratification**, in that order and without exception.

**State of the build:** the research-and-approve side is operational — Quant
Army infrastructure pending LOCK-041, but the gate, board, A1, and operator
squash-merge chain all exist. The **runtime trading stack is unbuilt**: the
six institutional layers (signal generation, portfolio construction,
pre-trade risk, execution, position-keeping and reconciliation, HARD-tier
monitor) are designed but not implemented under `agents/broker/`. **No
strategy can trade — paper or live — until LOCK-029 (the live-risk and
runtime-stack charter) is ratified and those layers are built.** This is a
gated milestone, not a near-term reality. The Alpaca paper venue is the
rehearsal substrate for that scaffolding once it exists. Master plan v2
records this honestly in §2.2 (scope-admission) and §4 (per-layer audit).

The system is built on four deliberate asymmetries:

1. **Deterministic where it commits, generative where it originates.** Claude
   may *propose* hypotheses, draft memos, and sit on the Board, but every
   number that influences an approval, an order, or a halt is computed by
   pure Python from on-disk inputs (LOCK-038). The gate, the risk agent,
   the execution agent, and `promote.py` are deterministic forever.

2. **Research substrate vs. live substrate are intentionally different.**
   Research currently runs on **Massive equities + Massive indices + Massive
   options**; the planned target state is **ORATS for options + Massive for
   equities** once the ORATS backfill and parser are in place. Live runs on
   **tastytrade cert sandbox** (LOCK-028 retired IB) and **Alpaca paper**
   (LOCK-034 D0). The bridge is `promote.py` — the one file that gates
   research artifacts into the live track, with a fail-closed counter
   (LOCK-036) that rejects any loop-init live promotion.

3. **Build-time guilds vs. runtime agents are separate populations, and the
   runtime research population is an army of LLM quants, not a single
   Hypothesis Agent.** Four guilds (Quants A/B/C, Devs-Platform, Devs-Infra,
   Devs-Runtime) exist only during PR work to enforce file-ownership boundaries
   via `.claude/guild_allowlists.yaml`. They do not run in production. The
   runtime research population is the **Quant Army** — N parallel LLM quants
   per cycle, each spawned with a charter, tool access to the lake, and a
   memo submission contract; ratified at v1.0 in the **Quant Army Charter**
   and tracked under LOCK-040 (charter rework), LOCK-041 (army
   infrastructure), and LOCK-042 (retirement of guild-authored research
   constraints such as `family_allowlist`, `_MECHANISM_MIN_CHARS`, and
   `RUNNABLE INVENTORY`). The non-research runtime population is the
   deterministic-or-advisory set — Gate, Board, Monitor, Regime, plus the
   unbuilt Risk / Execution / Reporting / Runtime Orchestrator under
   `agents/broker/` — that executes the research-to-live pipeline unattended.
   The guild builds infrastructure for the army; the guild does not do quant
   work.

4. **The research loop is fed by a continuous alpha-mining pipeline, not by
   manual hypothesis typing.** An institutional fund cannot run on
   operator-typed hypotheses alone — throughput collapses to zero the moment
   the operator stops typing, and the strategy roster goes stale. A
   dedicated alpha-mining feed surfaces *strategy-shaped* candidates
   (signal + structure + universe + holding-period book) from inputs such as
   options flow, dark-pool prints, dealer-gamma positioning, volatility-surface
   anomalies, and technical scanners across the 134-ticker universe. The
   feed lands in `agents/research/hypothesis.py` and is processed through
   the standard memo → Board → gate chain. **Design is pending** (inputs,
   weighting, output schema, cadence — see §13); this paragraph commits to
   the *necessity*, not the *mechanism*.

The operator's job is to **ratify LOCKs and strategy promotions by
squash-merge, clear halts by hand, and read the Reporting Agent's
audit-grade artifacts at the operator's checkpoints**. Operator ratification
is not a rubber-stamp on top of the Board — it is the final commit point.
The Board advises; the operator commits.

The **Reporting Agent** (unbuilt, in `agents/broker/reporting.py`) emits
four distinct deterministic artifacts to `optionsr_logs/reports/`:

- **A1 pre-paper report** — once per strategy, after Board approve, before
  Alpaca paper. Operator reads → squash-merge authorizes paper.
- **A2 pre-live report** — once per strategy, after paper-evidence sufficient,
  before tastytrade live. Operator reads → squash-merge authorizes live capital.
- **B1 daily ops report** — fund-wide, after US market close. Positions,
  P&L attribution, drift events, halts, broker/data health, day's research
  activity.
- **B2 weekly ops report** — fund-wide, after Friday close. Rolled-up P&L
  by strategy/book/sleeve, week's drift events, research throughput,
  known-debt aging, LOCK ratifications.

All four are deterministic-only (LOCK-038 D2 row 6). All four are file-based —
written to disk, read by the operator on a pull basis. No Slack, no email,
no push notifications.

Everything else — hypothesis generation, backtesting, gating, Board review,
paper trading, drift monitoring, regime tagging — runs on its own.

The bet, in one line: **a single operator, governing an army of LLM quants
that propose, a deterministic gate that judges, and a deterministic
six-layer runtime stack that executes, can run a real options fund if — and
only if — the boundary between generative proposal and deterministic commit
is enforced by config, not by code-review judgement, AND the runtime stack
is built to institutional standard before any capital flows.**

---

## §2 — Architecture

The system is two halves connected by a single commit point (the operator's
squash-merge). The split is intentional and deserves two diagrams:

- **Diagram 2a — Research & Approve side.** Data substrate, alpha-mining,
  the **Quant Army** (Quant Runner spawning N parallel LLM quants per cycle,
  each backed by the deterministic tool surface) feeding the Memo → Campaign
  Runner → Gate → Board pipeline, the per-memo A1 pre-paper report, and the
  operator's squash-merge that authorizes paper trading. Constitutional inputs
  to the army are the Charter system (5 files — SHARED + H0/H1/H2/H3) and
  the prior-art state (cemetery, retest queue, edge backlog).
- **Diagram 2b — Commit & Run side.** `promote.py`, the live track
  (Runtime Orchestrator → Risk → Execution → Alpaca paper / tastytrade
  live), the A2 / B1 / B2 reports flowing back to the operator, the
  Monitor and Regime agents, and the manual halt-clear loop via the KILL
  file.

The arrow at the boundary — operator squash-merge → `promote.py` →
`runtime_orchestrator` — is the **only** path from research into live
capital. There is no other route. `promote.py` is fail-closed (LOCK-036):
it rejects any loop-init live promotion regardless of upstream state.

### 2.1 — Reading the diagrams

**Color conventions** (same across 2a and 2b):

| Color | Meaning |
|---|---|
| Purple (light) | LLM-native (Hypothesis, Memo, Board) |
| Purple (bold, dark) | Deterministic forever (Gate, promote.py, Risk, Execution) |
| Grey | Hybrid — deterministic primary + LLM advisory (Monitor, Regime) |
| Yellow | Unbuilt (everything in `agents/broker/`, the mining engine) |
| Pink (bold) | Operator commit point (squash-merge) |
| Green | Reporting Agent + report-flow edges |

**Edge conventions:**

| Style | Meaning |
|---|---|
| Solid | Built and active |
| Dashed | Designed but unbuilt OR future-state path |
| Dotted | Advisory / monitoring / non-gating flow |

### 2.2 — What the diagrams do NOT show

The live cluster ⑥ in diagram 2b appears as a tidy line of boxes: Runtime
Orchestrator → Risk → Execution → broker adapter. That visual is
structurally correct and **implementation-honest is much worse**. The
entire runtime trading stack is unbuilt. The boxes are placeholders for
the institutional checklist a real systematic equities/options bot must
implement, and none of them are written under `agents/broker/`.

The checklist decomposes into **six runtime layers**:

| Layer | Job | Status today |
|---|---|---|
| **L1 — Signal generation** | Per-strategy live scan of the universe (real-time bars / quotes), comparison against pre-registered entry criteria, emission of order intents | **Unbuilt** — research-side Campaign Runner exists; live-side per-strategy signal loop does not |
| **L2 — Portfolio construction** | Combine signals across N live strategies, size positions (vol-targeting, Kelly fraction, sleeve cap, sector cap, correlation limit), produce target portfolio | **Unbuilt** — no portfolio optimizer, no cross-strategy sizing logic |
| **L3 — Pre-trade risk** | Per-order checks: position limits, sleeve cap, Greeks budget, portfolio VaR, kill-file state, halt state, regulatory limits | **Designed, unbuilt** — `agents/broker/risk.py` empty, LOCK-029 unwritten |
| **L4 — Execution** | Route orders to broker, choose execution style (market / limit / VWAP / TWAP / participation), monitor fills, handle partials/rejects/cancels, attribute slippage | **Designed, unbuilt** — `agents/broker/execution.py` empty |
| **L5 — Position-keeping + reconciliation** | Track positions in real time, reconcile against broker book continuously, detect breaks, handle corporate actions | **Unbuilt** — no reconciliation loop, no break-detection |
| **L6 — HARD-tier Monitor** | Live drift halts, regime-transition halts, drawdown halts, kill-file writes (deterministic primary; LLM advisory deferred per LOCK-038 D2) | **Partial** — SOFT-tier exists; HARD-tier halt logic unbuilt |

**Together these six layers are the LOCK-029 scope.** LOCK-029 (the reserved
live-risk and runtime-stack charter, unwritten) must specify each layer's
interface, deterministic behavior, audit requirements, and test posture.
Until LOCK-029 ships and L1–L6 are implemented:

- **No strategy trades — paper or live.** Squash-merging a strategy into the
  paper roster commits a manifest, but there is no Runtime Orchestrator to
  pick it up, no signal loop to fire entries, no risk/execution path to
  route through. Paper trading is as gated as live trading on this stack.
- The Alpaca paper venue is the **rehearsal substrate** for that
  scaffolding once it exists, not a currently-active trading venue.
- The tastytrade live route (shown dashed in 2b) requires LOCK-029
  ratification, full L1–L6 implementation, **and** a per-strategy A2 report
  + operator squash-merge. Three independent preconditions.

Master plan v2 §4 carries the detailed per-layer audit (what each layer
needs, what realistic delivery looks like, what LOCK governs it). §12 carries
the roadmap that orders L1–L6 delivery against research-side work. The honest
framing: **the architecture is sound; the implementation gap is the entire
runtime trading stack.**

### 2.3 — The eight clusters

1. **Data substrate** — research feed. Current: the **research lake**
   (`s3://optionsrr-703-research-569016464204` per LOCK-045 am-003; single
   bucket, facade access via `query_lake.py`). Populated: **Massive stocks
   bars** (`massive-stocks/`, M1.1; 24,897 tickers, survivorship-clean,
   splits/dividends applied at read-time) and **Massive indices**
   (`massive-indices/`, M1.2); Massive flat-files ingest + stocks/indices
   manifests landed with Phase 5 (PR #189 · `90555d1`). **ORATS bulk EOD
   Strikes** (175 GB, 2007–2026) is DELIVERED and locked under LOCK-045
   (§7.12); M1.5 lake ingest is HALTED pending schema-width re-amendment
   (§14.5, 2026-06-29). Massive options: planned. Intrinio: PAUSED
   (LOCK-043). Unusual Whales: capture-dependent, no historical API. See §7.

2. **Alpha-mining** — institutional necessity, **design pending**. The
   mining engine consumes data + external signals (flow, dark pool, gamma,
   vol-surface, scanners) and emits **M4 seeds** into the Quant Runner. Without
   it, the research loop loses its most institutional origination mode; with
   it wrongly specified, the loop is fed garbage. §13 carries the open design
   questions.

3. **Quant Army** — the research pipeline, restructured under LOCK-041 as a
   population of N parallel LLM quants per cycle (Quant Army Charter v1.1).
   The cluster contains four sub-blocks:
   - **Quant Runner** (guild-built, deterministic). Spawns N quants per
     research cycle. N=3 starting, concurrency-capped. Each spawn loads the
     shared charter + the matching per-book charter + the cemetery + the
     retest queue snapshots + (optionally) an M2 backlog seed or M4 mining
     seed.
   - **Quant army** (LLM, N parallel; Fable 5 primary / Opus 4.8 fallback
     per LOCK-040 am-002). Each quant is one LLM session bound to a
     **locked family mandate** (LOCK-040 am-001 A1) — the economic
     mechanism it is allowed to harvest:

     | Quant | Family | Representative trade structures |
     |---|---|---|
     | Q-A | Premium collection / vol selling | Credit verticals, iron condors, calendars, cash-secured puts, defined-risk short strangles |
     | Q-B | Directional / momentum / event | Debit verticals, long calls/puts, diagonals, unusual-flow follow, gamma-flip directional plays |
     | Q-C | Mean-reversion / dispersion / relative-value | Ratio spreads, butterflies, dispersion baskets, calendar RV, skew arb, statistical pairs |

     Family assignment is locked at activation; re-mandate only via LOCK
     amendment, and out-of-family submissions are rejected (am-001 A1/A4;
     deterministic enforcement hook queued). Within its mandate the quant
     reads its charter, decides what to investigate, queries the lake,
     constructs whatever features it needs, and writes a memo-grade
     pre-registration naming its economic mechanism and regime conditioning
     (am-001 A2). Quants do not communicate.
   - **Tool surface** (deterministic, auditable). The contractual interface
     between quants and the rest of the system: `query_lake`, `compute`,
     `cite`, `cemetery.search`, `retest_queue.check`, `memo.submit`. Every
     call is logged with arguments and result hashes. `query_lake` is scoped
     to the `liquid_priced` universe (Quant Army Charter §6 — close ≥ $10
     + trailing dollar-volume ≥ $10M with window `W` declared at the memo
     level, default 21 trading days, range 20–60); the universe renames to
     `optionable_liquid` and gains the optionable predicate when Massive
     options data lands.
   - **Downstream pipeline** (Memo stream → Campaign Runner → Gate → Board).
     The Campaign Runner executes each memo's pre-registered test plan
     deterministically. The Gate scores each memo against its pre-registered
     metrics (4-metric + Wilson + Disjoint-OOS Council). The Board reviews
     each memo that passes the gate; advisory only.

   The retired single-Hypothesis-Agent pipeline
   (`src/optionsr/agents/research/hypothesis.py` + `generated_hypothesis.py`
   with `family_allowlist` / `_MECHANISM_MIN_CHARS` / `RUNNABLE INVENTORY`)
   is tracked for removal under LOCK-042. See §4 and §5.

4. **Reporting Agent** — `agents/broker/reporting.py` (unbuilt). Emits four
   distinct deterministic artifacts to `optionsr_logs/reports/`: A1 pre-paper,
   A2 pre-live, B1 daily ops, B2 weekly ops. File-based, pull-based, no
   push channels. See §1 and §11.

5. **Operator** — Charles. Three actions: read reports, squash-merge to
   ratify, clear halts by hand. Operator squash-merge is the **final
   commit point** — it is what authorizes paper (after A1) and live (after
   A2). The Board advises; the operator commits.

6. **Live track** — `src/optionsr/agents/broker/` (substantially BUILT).
   `promote.py` is the only entry. Runtime Orchestrator → Risk → Execution →
   broker adapters. Alpaca paper is the rehearsal venue; tastytrade cert
   sandbox is the live venue (LOCK-028 retired IB). On disk today:
   `alpaca_adapter.py`, `tastytrade_adapter.py`, `reconciliation.py`
   (+ `reconciliation_reader.py`, `reconciliation_schema.py`),
   `account_state.py`, `intent.py` (+ `intent_strategy_loader.py`),
   `sizing.py`, `sizing_rules.py`, `symbology.py`, `exit_queue/`. Only
   `risk.py` is MISSING — NON-EXISTENT, not an empty stub
   (PR-L3-Risk-001 pending) — and `monitor.py` (one level up at
   `src/optionsr/agents/`) is SOFT-tier only (PR-L6-Monitor-001 pending
   for HARD-tier per D19). See §13 for the institutional checklist
   LOCK-029 must address.

7. **Monitor + Regime** — `src/optionsr/agents/monitor.py` (partial,
   SOFT-tier only; HARD-tier per D19 pending PR-L6-Monitor-001) and
   `src/optionsr/agents/regime.py` + `regime_features.py`. Both are hybrid
   in design per LOCK-038 D2 rows 4–5 (LOCK-038 folded into LOCK-040):
   deterministic primary, LLM advisory. The Regime EOD feature surface is
   ACTIVE per LOCK-046 (`regime_feature_surface`, PR #177 · `8eecc31`,
   manifest entry 152), consuming the massive-indices lake (LOCK-045
   substrate); it remains advisory-only until the L1–L6 stack is complete.
   Monitor's LLM advisory layer stays deferred behind LOCK-029. See §13.

8. **Charter system + prior-art state** — constitutional inputs that govern
   what the army may propose. The **Charter system** is LOCK-tier, not
   filesystem-tier: authority lives in LOCK-040 (per-quant charter, + am-001
   research governance) + LOCK-034 (charter v2) + LOCK-023 (strategy charter
   immutability, + 4 amendments). The four holding-period books (H0 0DTE,
   H1 2–4 day, H2 weekly, H3 position) are `book:` field values carried on
   each hypothesis (`hypothesis.py`), not files — no `docs/charters/` file
   set exists or is planned.
   The **prior-art state** is the cemetery (dead hypotheses), the retest queue
   (excluded retests), and the edge backlog (curated M2 seeds). The army
   reads all four artifacts; it does not write to them — cemetery additions
   happen post-gate, retest-queue updates happen post-board, backlog updates
   are an operator action.

### 2.4 — The two reading orders

The architecture supports two natural reading orders depending on what
the reader is trying to understand:

- **Build order (which agents come first?):** ② → ③ (Quant Army — Runner,
  tool surface, army members) → ④ → ⑥ — read 2a left-to-right, then 2b
  left-to-right. The charter system ⑦ + prior-art state ⑧ are constitutional
  prerequisites read along the way. This is the order the four-phase roadmap
  (§12) follows.
- **Approval-chain order (how does a strategy reach live capital?):** ③
  Quant (memo) → ③ Campaign Runner → ③ Gate → ③ Board → ④ A1 → ⑤ Operator
  squash-merge → ⑥ promote.py → ⑥ Runtime → ⑥ Risk → ⑥ Execution → ⑥ Alpaca
  paper → ④ A2 → ⑤ Operator squash-merge → ⑥ tastytrade live. This is the
  five-checkpoint approval chain referenced in §1 and detailed in §5.

Both reading orders converge on the same five commit points: **Gate,
Wilson floor, Disjoint-OOS Council, Board, operator squash-merge** — in
that order, with the operator squash-merge happening twice (once at A1,
once at A2).

---

## §3 — How OptionsRR works (narrative walkthrough)

This section follows a single hypothetical strategy from origination to live
capital. It is meant to be readable straight through, without consulting other
sections. Cluster numbers in parentheses refer to the §2 diagrams.

For accuracy: the research pipeline operates as a **Quant Army** of N parallel
LLM quants per cycle (§1 third asymmetry, Quant Army Charter v1.1). The
narrative below follows **one quant producing one memo**; in reality, the
same cycle has N–1 sibling quants doing the same thing in parallel, none
seeing the others' work. The downstream pipeline (Memo → Campaign → Gate →
Board → A1) processes each memo independently.

### 3.1 — Origination: how a quant gets spawned

A research cycle begins when the **Quant Runner** (③, guild-built,
deterministic) spawns N quants. N=3 starting; the cap is
concurrency-controlled (Charter §5). Each spawn is parameterized by:

- A **book assignment** (round-robin across H1, H2, H3 — H0 remains data-blocked under LOCK-034 D1)
- The **shared charter** + the **per-book charter** for that book (Charter §4)
- The **cemetery snapshot** + **retest queue snapshot** (prior-art state)
- A **tool handle bundle** (`query_lake`, `compute`, `cite`, `cemetery.search`, `retest_queue.check`, `memo.submit`)
- A **scratchpad URI** for working memory
- One of four **origination seeds**:

| Mode | Seed handed to the quant | Status today |
|---|---|---|
| **M1 — Manual** | Operator-written seed sentence | Works |
| **M2 — Curated backlog** | Item drawn from `EDGE_BACKLOG` | Works (`agents/research/edge_backlog.py`) |
| **M3 — Autonomous** | No seed; the quant operates from charter + tools + cemetery alone | Replaces current `generated_hypothesis.py` semantics under LOCK-041 / LOCK-042 |
| **M4 — Alpha-mining** | Strategy-shaped candidate surfaced by mining engine (flow, dark pool, gamma, vol-surface, scanners) | Unbuilt (§13) |

In every mode, the quant does the same downstream work: read the charter,
decide what to investigate, query the lake, construct whatever features it
needs, check the cemetery, and write a memo. The seed only varies the
*starting point*; it does not vary the discipline.

The retired single-Hypothesis-Agent path (`agents/research/hypothesis.py` +
`generated_hypothesis.py` with `family_allowlist` / `_MECHANISM_MIN_CHARS` /
`RUNNABLE INVENTORY`) is tracked for removal under LOCK-042. Until LOCK-041
+ LOCK-042 land, the legacy path continues to operate against the existing
0DTE charter — the codebase is not broken in the interim.

### 3.2 — The Edge Research Charter system

The constitutional document the army reads is the **Edge Research Charter**.
Today there is one charter file, `docs/zero_dte/EDGE_RESEARCH_CHARTER.md`
(v1.0, 2026-06-08), and it has four structural problems the master plan v2
names honestly:

1. **Scope mismatch.** The charter is 0DTE-specific (capacity bound "≥10 SPX
   points within 5–60 min", intraday-flavored mechanism backlog). The active
   research books are H1/H2/H3 (LOCK-034 D1), because H0 is data-blocked.
   A quant assigned to H1/H2/H3 is therefore reading H0 guidance while proposing
   non-H0 edges.
2. **Missing per-book charters.** No charter exists for H1 (2–4 day),
   H2 (weekly), or H3 (position 2–8 weeks). These books each have different
   counterparty structures, persistence reasons, capacity bounds, and
   appropriate structure allowlists — they cannot share a charter.
3. **Taxonomy mismatch.** The charter's mechanism backlog (structural levels /
   opening gap / dealer gamma / intraday VRP) does not match the code-side
   family allowlist (`VOL_PRICING` / `DEALER_FLOW` / `CONFLUENCE` /
   `SYSTEM_PRIMARY`). Both retire under LOCK-042; the charter becomes the
   single source of mechanism guidance.
4. **Data substrate misalignment.** The charter assumes an ORATS lake. Current
   reality is **Massive bars only** (equities OHLCV + transactions, 24,897
   tickers, 2016–2026, survivorship-clean). ORATS and Unusual Whales are
   canceled; Massive options and indices are planned. The charter does not
   mention any of this.

The target charter system is **five files** instead of one:

| File | Content | Status |
|---|---|---|
| `docs/charters/EDGE_CHARTER_SHARED.md` | Constitutional rules: four-part mechanism, prereg-first, no-indicator-nostalgia, cemetery check, gate relationship, memo schema, universe predicate (Charter §6) | UNBUILT |
| `docs/charters/EDGE_CHARTER_H0_0DTE.md` | Renamed from existing zero_dte file; remains data-blocked until H0 substrate exists | EXISTS (needs rename + scope-trim) |
| `docs/charters/EDGE_CHARTER_H1_2_4day.md` | H1-specific mechanism backlog, counterparties, capacity bound, structures | UNBUILT |
| `docs/charters/EDGE_CHARTER_H2_weekly.md` | H2-specific | UNBUILT |
| `docs/charters/EDGE_CHARTER_H3_position.md` | H3-specific | UNBUILT |

The Quant Runner loads `EDGE_CHARTER_SHARED.md` + the matching per-book
charter into each quant's context at spawn time (Charter §5.1). A quant sees
exactly one per-book charter; it does not see the other books' charters.

This rework is the **LOCK-040** workstream. Authoring the H1/H2/H3 charters
is genuine research effort (what mechanisms work at weekly hold? who is the
loser? why does it persist? what is the capacity bound?) and is scheduled in
§12 as a Phase-2 or Phase-3 deliverable. Until those charters exist, the army
cannot operate in those books, and the master plan v2 records this honestly.

### 3.3 — The quant's research arc and memo

Once spawned with charter + tools + cemetery + (optional) seed, the quant
owns its full research arc:

1. **Reads the charter** — the shared rules + the per-book reality.
2. **Self-declares specialization** — what angle this quant is taking on the
   book (vol, microstructure, dealer-flow, cross-section, etc.). Not
   guild-assigned; the quant decides based on charter + seed + its own reading.
3. **Queries the lake** — via `query_lake`, scoped to the `liquid_priced`
   universe (Charter §6). Results land in scratchpad as handles; `compute()`
   operates on those handles to extract summary structures. The quant
   constructs whatever features it needs as part of its own work.
4. **Cites literature** — via `cite()`. The quant grounds its hypothesis in
   prior research where it can.
5. **Checks prior art** — via `cemetery.search()` and `retest_queue.check()`.
   A hypothesis that collides with a dead one or a retest-excluded one is
   self-rejected before submission; the quant either pivots or stops.
6. **Writes the memo** — a memo-grade pre-registration containing:
   - The hypothesis statement (what the edge is)
   - The mechanism (four-part: counterparty, persistence reason, capacity bound, falsifiable prediction)
   - The pre-registered test plan (metrics, windows, cutoffs)
   - The universe and the liquidity window `W` (per Charter §6.3)
   - The feature definitions the quant used (cited from scratchpad work)
   - Literature citations
7. **Submits the memo** — via `memo.submit()`. This is the only path from
   quant to gate. The submission is schema-validated, hashed, persisted.

The memo is **pre-registration**: once `memo.submit()` returns success, the
test plan is frozen. The Campaign Runner cannot test different metrics,
windows, or universe-windows than the memo specifies. The gate scores against
the memo's declared metrics, not against a guild-chosen set. This is the
constitutional guarantee against backtest-fitting via metric-shopping (Charter
§3.3).

N quants run this arc in parallel each cycle. The downstream pipeline
processes each successful submission independently.

### 3.4 — Campaign

The **Campaign Runner** (③, deterministic) executes the pre-registered
test plan against the research data substrate (① — Massive bars today;
Massive options + indices when they land). It generates Stage-A in-sample
results, Stage-B in-sample results, and Disjoint-OOS results across the
time windows the memo specified, scoped to the universe and window `W` the
memo declared. Output is a results object containing the four gate metrics
(Sharpe, hit-rate, max-drawdown, profit-factor) per window plus the
trade-level log.

The Campaign Runner does not know whether the strategy will pass. It runs
the test plan, deterministically, and emits the numbers. One Campaign
Runner invocation per submitted memo.

### 3.5 — Gate

The **Gate** (③, deterministic forever) is the constitutional artifact.
It applies, in this order:

1. **Four-metric gate** — does the strategy clear the per-metric thresholds
   on every required window? If any metric on any required window fails,
   the strategy is rejected.
2. **Wilson lower-bound floor** — even if hit-rate passes the point
   estimate, does the Wilson lower bound on hit-rate (at the configured
   confidence level) also clear? This blocks small-sample wins.
3. **Disjoint-OOS Council** — do the disjoint out-of-sample windows
   independently agree the strategy is real? This blocks overfit
   strategies that pass Stage-A/B but fall apart on truly held-out data.

No LLM in any of these. No human in any of these. Pass = the strategy
graduates to the Board. Fail = the strategy goes to the cemetery
(`agents/research/cemetery.py`) with the failing metric recorded.

### 3.6 — Board

The **3-model Board** (③, LLM advisory; Fable 5 primary / Opus 4.8 fallback
per LOCK-040 am-002) reads the memo + the campaign
results, **per memo that passed the gate**. Three independent model personas —
Quant, Risk, Skeptic — each produce a memo-grade review and a vote (approve /
reject / abstain). Board votes are advisory. They are *not* the commit point.
Even a unanimous Board approve does not authorize paper trading; the operator
does, downstream.

The Board's job is to catch what the deterministic gate cannot: design
flaws, regime-fragility arguments, hidden assumptions, prior knowledge the
metrics don't encode. If any Board persona votes reject, the strategy is
flagged for operator attention but does not automatically fail — the operator
decides whether the rejection is fatal at the A1 review step.

Board does not know the quant's identity. The army is anonymous from the
Board's perspective — each memo is judged on its merits, not on a quant's
track record. Per-quant track records may become a future LOCK once the
army has produced ≥30 memos (Charter §9).

### 3.7 — A1 pre-paper report

If the Gate passed and the Board returned at least an advisory approve
(or operator-overridable concerns), the **Reporting Agent** (④,
`agents/broker/reporting.py`) emits the **A1 pre-paper report** to
`optionsr_logs/reports/promotion/<strategy>/A1.md`. The A1 is
deterministic-only — every number in it is reproducible from the
campaign log without re-running an LLM. The A1 contains:

- Strategy identity, sleeve, holding-period book, universe
- Pre-registered test plan as written in the memo
- All four gate metrics per window, with Wilson bounds
- Disjoint-OOS Council vote
- Board votes (three persona reviews, verbatim)
- Per-trade log summary statistics
- Known-debt flags carried into paper (regime gaps, data caveats, etc.)

The A1 is the artifact the operator reads before authorizing paper.

### 3.8 — Operator: paper-auth squash-merge

The **operator** (⑤) reads the A1 and decides. If the operator
authorizes paper, the decision is recorded by **squash-merging a PR**
that advances the strategy into the paper roster. The squash-merge is
the final commit point — it is *the* operator action. Not a thumbs-up
in chat, not a verbal "go", not a config-file flip. A signed
squash-merge in git, with the strategy's manifest committed.

This squash-merge unlocks the next step.

### 3.9 — promote.py

The squash-merge triggers (or, more precisely, allows) the next run of
**`promote.py`** (⑥, `scripts/promote.py`, Devs-Infra-owned, deterministic
forever). `promote.py` reads the committed manifest, checks the
fail-closed counter (LOCK-036), and — if the counter is in a sane state
— advances the strategy from research into the paper roster the
Runtime Orchestrator will pick up.

`promote.py` is **the** chokepoint. Any attempt to bypass it
(hand-editing a roster file, calling the Execution Agent directly) is
both architecturally forbidden and caught by the CI ship-rule check.
Loop-init live promotions are rejected unconditionally — this is what
"fail-closed counter" means.

### 3.10 — Live track: paper

The **Runtime Orchestrator** (⑥, unbuilt) picks up the new strategy
from the roster on its next cycle. It hands the strategy's order
intent to the **Risk Agent** (⑥, deterministic forever, unbuilt), which
applies pre-trade limits: sleeve cap, portfolio VaR, kill-file state,
halt state, Greeks budget, position concentration. If any check fails,
the order is rejected and logged; the strategy stays paper-listed but
no order goes through.

If risk clears, the **Execution Agent** (⑥, deterministic forever,
unbuilt) routes the order to the **Alpaca paper** broker adapter. Fills
come back, positions update, the trade log appends.

This is paper trading. The strategy now runs daily without operator
intervention. The Monitor Agent (⑦) watches it for drift; the Regime
Agent (⑦) tags the current regime; B1 daily ops reports start including
this strategy's positions and P&L.

### 3.11 — Paper-evidence window

The strategy runs in paper for as long as it takes to accumulate
**sufficient paper evidence**. What counts as "sufficient" is a
LOCK-029 question — likely a combination of:

- Minimum trade count
- Minimum elapsed time
- Live-substrate Sharpe still inside the prereg confidence interval
- No drift event fired by Monitor
- No regime transition that the strategy was not pre-registered to handle

Until the paper-evidence threshold clears, **no A2 report is emitted**.
The strategy is silently paper-trading; the operator sees it daily via
B1 and weekly via B2, but is not asked to make a live-promotion
decision.

### 3.12 — A2 pre-live report

When the paper-evidence threshold clears, the Reporting Agent emits the
**A2 pre-live report** to `optionsr_logs/reports/promotion/<strategy>/A2.md`.
The A2 is similar to the A1 in structure but is built on **live-substrate
evidence** (Alpaca paper fills, real broker latency, real slippage,
real regime exposure during the paper window), not just backtest
numbers. The A2 contains:

- Everything in the A1 (carried forward for context)
- Paper-window trade log
- Paper-window Sharpe / hit-rate / drawdown vs. prereg expectations
- Drift events fired during paper (if any), with disposition
- Regime exposures during paper
- Slippage attribution
- Reconciliation status (paper book vs. broker book)
- Recommendation to operator: live-ready / extend paper / kill

The A2 is the artifact the operator reads before authorizing live capital.

### 3.13 — Operator: live-auth squash-merge

The operator reads the A2. If the operator authorizes live, the decision
is again recorded by squash-merging a PR — this time promoting the
strategy from paper to live. This is the second operator-commit point
in the strategy's lifetime.

This squash-merge is gated on **LOCK-029 being ratified** (no live
capital can flow until the live-risk charter exists). With LOCK-029
ratified and the A2 squash-merge committed, `promote.py` next-cycle
moves the strategy to the live roster.

### 3.14 — Live

The Runtime Orchestrator now routes this strategy's orders to the
**tastytrade cert sandbox** (⑥, LOCK-028 retired IB). Risk Agent and
Execution Agent operate identically to the paper path — same code, same
deterministic checks — with the broker adapter as the only difference.

Monitor continues to watch for drift. If drift fires, Monitor writes the
KILL file and emits a drift event into B1. The operator clears the KILL
file by hand once the situation is understood. Neither code nor Claude
may clear the KILL file (LOCK-038 D2 row 11, LOCK-006 §3).

The strategy is now live. B1 daily and B2 weekly reports continue to
include it. The operator's job is to read the reports, clear halts when
they fire, and ratify the next strategy's A1 / A2 when they land.

### 3.15 — Summary of commit points

For a single strategy from origination to live capital, the five
constitutional commitments fire in this order:

| # | Commitment | Who/what | Output |
|---|---|---|---|
| 1 | Pre-registration | Memo writer | Memo locks the test plan |
| 2 | Gate (4-metric + Wilson + Disjoint-OOS Council) | Deterministic Python | Pass/fail |
| 3 | Board advisory vote | 3 Fable-5 personas (LOCK-040 am-002) | Three reviews + three votes |
| 4 | Operator squash-merge: paper auth | Charles | Strategy enters paper roster |
| 5 | Operator squash-merge: live auth | Charles | Strategy enters live roster |

Commitments 2, 4, and 5 are hard gates — any one of them blocks the
strategy from advancing. Commitment 1 is structural (you cannot
backtest without pre-registering). Commitment 3 is advisory (the
operator can override at #4 or #5).

The system has **no other path to live capital**. Every strategy that
ever trades real money has passed all five commitments. This is the
constitutional guarantee §1 promised.

---

## §4 — Agent populations

OptionsRR has exactly **two populations** of intelligent actors, separated by
*when they act*:

- **Build-time population** — the **Guild**. Acts during PR work. Does not
  run in production.
- **Runtime population** — everything that runs unattended after operator
  squash-merge. Subdivides into a **research runtime** (the Quant Army) and
  a **non-research runtime** (the deterministic-or-advisory operational stack).

This separation is constitutional (Quant Army Charter §2). Confusing the two
populations is the root cause of every architectural drift the project has
suffered to date — the most recent being the guild authoring `family_allowlist`,
`_MECHANISM_MIN_CHARS`, and `RUNNABLE INVENTORY` constraints that are
properly the quants' work, not the guild's.

This section enumerates each population precisely: who is in it, what they do,
what their authority boundary is, and what governs them.

---

### 4.1 — Build-time: the Guild

The guild builds and maintains the system's infrastructure. It does not run
in production.

**Members:**

- **The operator** (Charles) — sole human in the guild
- **Claude-in-IDE** working through PRs against `optionsrr` — guided by the
  operator, scoped by `.claude/guild_allowlists.yaml`

**Sub-guilds (file-ownership boundaries enforced by allowlist):**

| Guild | Scope | Examples of files |
|---|---|---|
| **Quants A / B / C** | Research-side strategy and methodology work | `agents/research/*`, `strategies/*`, `memo/*`, `docs/charters/*` |
| **Devs-Platform** | Shared infrastructure | `core/*`, `data/*`, common libraries |
| **Devs-Infra** | Promotion, ship-rule check, AWS | `scripts/promote.py`, `infra/*`, `terraform/*` — CI at `.github/*` and hooks at `.claude/hooks/*` are **operator-only** (LOCK-040 amendment 003 §A2) |
| **Devs-Runtime** | The runtime trading stack (L1–L6 when built) | `agents/broker/*` |

**What the guild builds:**

- The data lake (Massive bars now; Massive options + indices when they arrive)
- The deterministic tools the army uses (`query_lake`, `compute`, `cite`, `cemetery.search`, `retest_queue.check`, `memo.submit`)
- The Memo Writer formatter / submission contract
- The Campaign Runner (deterministic execution of pre-registered test plans)
- The Gate (four-metric + Wilson + Disjoint-OOS Council)
- The Board (3-model advisory — Fable 5 per LOCK-040 am-002; runtime-resident but guild-authored prompt and persona definitions)
- The Reporting Agent (A1, A2, B1, B2)
- The broker adapters (tastytrade cert sandbox, Alpaca paper)
- The full runtime trading stack L1–L6 (signal generation, portfolio construction, risk, execution, reconciliation, HARD-tier monitor) — **all unbuilt today**
- The LOCK ledger, ship-rule check, CI

**What the guild does NOT do** (constitutional prohibitions per Charter §2.1):

- Author hypothesis templates
- Enumerate "valid feature families"
- Set character-count floors on mechanism prose
- Whitelist "runnable columns"
- Write per-book mechanism backlogs (`structural levels / opening gap / dealer gamma / intraday VRP`)
- Pick which charter persona a quant should adopt
- Score memos
- Make trade-or-no-trade decisions

All of those are runtime work — either the Quant Army's (research decisions) or
the deterministic runtime stack's (operational decisions). When the guild does
them, the system stops being autonomous and becomes a guild-curated panel.

**Authority boundary:** the guild's commits are bounded by LOCK-038 (LLM
authority boundary) and the file-ownership allowlist. Every PR is reviewed
by the operator and squash-merged; this is the same operator-commit pattern
that authorizes paper and live trading.

---

### 4.2 — Runtime research: the Quant Army

**Members:** N parallel LLM quants per research cycle. N = 3 starting,
concurrency-capped. Each quant is one LLM session; quants do not communicate.

**Authority:** Charter §3 (four contracts — tools, charter, gate, identity).
A quant's authority is bounded entirely by what its tools allow and what its
memo submission contract accepts.

**Lifecycle:** Charter §5. Spawned by Quant Runner with charter + tools +
cemetery + (optional) seed. Owns its full research arc — query the lake,
construct features, write the memo, submit. Ephemeral — no persistence across
cycles. Memo is the durable artifact.

**Status today:** unbuilt. Replaces the existing single-Hypothesis-Agent path
when LOCK-041 (army infra) + LOCK-042 (retirement of guild-authored research
constraints) land. The legacy path (`agents/research/hypothesis.py` +
`generated_hypothesis.py`) continues to operate in the interim against the
existing 0DTE charter; it is the placeholder, not the design.

**Constitutional reference:** Quant Army Charter v1.1.

---

### 4.3 — Runtime non-research: the operational stack

This is everything that runs unattended *outside* the research loop. It
subdivides by authority class per LOCK-038 D2:

#### 4.3.1 — Deterministic forever

These components are deterministic Python from on-disk inputs. No LLM. No
human-in-loop after operator squash-merge.

| Component | File / cluster | Status |
|---|---|---|
| **Gate** (4-metric + Wilson + Disjoint-OOS Council) | `agents/research/gate.py` (or equivalent) | **Built** (research-side, per-memo) |
| **Campaign Runner** | `agents/research/campaign.py` | **Built** |
| **`promote.py`** (research → paper → live promotions with fail-closed counter LOCK-036) | `scripts/promote.py` | **Built** |
| **Runtime Orchestrator** (L1+L2 coordinator) | `agents/broker/orchestrator.py` | **Unbuilt** |
| **Signal Generators (L1)** (per-strategy live scan + entry detection) | `agents/broker/signals/*.py` | **Unbuilt** |
| **Portfolio Constructor (L2)** (cross-strategy sizing, vol targeting, sleeve caps) | `agents/broker/portfolio.py` | **Unbuilt** |
| **Risk Agent (L3)** (pre-trade limits, Greeks budget, kill/halt state) | `agents/broker/risk.py` | **Unbuilt** (empty file) |
| **Execution Agent (L4)** (order routing, execution style, fill management) | `agents/broker/execution.py` | **Unbuilt** (empty file) |
| **Position-keeping + Reconciliation (L5)** | `agents/broker/positions.py` + `agents/broker/recon.py` | **Unbuilt** |
| **HARD-tier Monitor (L6)** (live drift halts, drawdown halts, kill-file writes) | `agents/monitor.py` HARD path | **Unbuilt** (SOFT only today) |
| **Reporting Agent** (A1, A2, B1, B2 — all deterministic per LOCK-038 D2 row 6) | `agents/broker/reporting.py` | **Unbuilt** (empty file) |
| **Broker adapters** (Alpaca paper, tastytrade cert sandbox) | `agents/broker/adapters/*.py` | **Unbuilt** |

**LOCK-029 scope:** L1–L6 plus reporting plus broker adapters. The single
unwritten charter that governs the entire deterministic runtime trading stack.

#### 4.3.2 — Hybrid (deterministic primary + LLM advisory)

These components have a deterministic primary path that decides; an optional
LLM advisory layer adds color but cannot override the deterministic decision
(LOCK-038 D2 rows 4–5).

| Component | Deterministic primary | LLM advisory | Status |
|---|---|---|---|
| **Monitor Agent** (SOFT-tier today; HARD-tier under L6) | Drift detection, halt firing, KILL-file logic | Commentary on drift events, regime context | SOFT-tier: built. HARD-tier + LLM layer: unbuilt (deferred) |
| **Regime Agent** | Regime classification from market state | Narrative on regime transition | Research-side: partial. Runtime side: unbuilt (deferred) |

The LLM advisory layers on Monitor and Regime are **deferred until
`agents/broker/` exists and LOCK-029 is written**. Until then, only the
deterministic primary paths matter.

#### 4.3.3 — LLM advisory only

| Component | Job | Authority | Status |
|---|---|---|---|
| **3-model Board** (Quant / Risk / Skeptic personas; Fable 5 per LOCK-040 am-002) | Read each memo + campaign results; produce review + vote | Advisory only — votes are *not* commit points; operator can override at A1 | Built (research-side, per-memo) |

The Board is the only purely-LLM runtime component. Its outputs flow into the
A1 report; the operator decides whether a reject vote is fatal.

#### 4.3.4 — Operator (the only human at runtime)

| Action | Frequency | Output |
|---|---|---|
| **Read A1, A2, B1, B2 reports** | A1/A2 per strategy; B1 daily after close; B2 weekly Friday close | None (read-only) |
| **Squash-merge paper-auth PR** | Per strategy passing gate + board | Strategy enters paper roster |
| **Squash-merge live-auth PR** | Per strategy passing paper-evidence window | Strategy enters live roster (requires LOCK-029) |
| **Clear KILL file by hand** | Per halt event | Strategy/sleeve resumes (no code or LLM may do this — LOCK-006 §3, LOCK-038 D2 row 11) |
| **Squash-merge LOCK ratifications** | Per LOCK | LOCK becomes constitutional |
| **Squash-merge backlog updates / charter updates** | Operator-paced | Edge backlog or charter changes |

The operator is **governor, not operator-in-the-loop**. They do not authorize
individual trades, set position sizes, or modify orders. They commit
LOCKs and ratify reports — the same pattern as A1 / A2.

---

### 4.4 — Population summary

| Population | Members | When active | Authority class | Constitutional reference |
|---|---|---|---|---|
| Guild | Operator + Claude-in-IDE under allowlists | PR work only | Operator-ratified per PR | LOCK-038, guild_allowlists.yaml |
| Quant Army | N parallel LLM quants per cycle | Each research cycle | Bounded by tools + charter + memo contract | Quant Army Charter v1.1 |
| Deterministic runtime | Gate, Campaign, promote.py, L1–L6, Reporting, broker adapters | Continuous (when built) | Pure Python from on-disk inputs | LOCK-029 (unwritten), LOCK-036, LOCK-038 D2 |
| Hybrid runtime | Monitor, Regime | Continuous (when built) | Deterministic decides; LLM advises | LOCK-038 D2 rows 4–5 |
| LLM-advisory runtime | 3-model Board (Fable 5) | Per memo (research cycle) | Advisory only; operator commits | LOCK-038 D2 row 3; LOCK-040 am-002 |
| Operator | Charles | Discrete: reports + squash-merges + KILL-file | Final commit on every constitutional change | §1, §3.8, §3.13 |

---

### 4.5 — Honest implementation state

The architecture above describes the **target system**. The current
implementation state, audited against §2.2:

| Population | Built | Partial | Unbuilt |
|---|---|---|---|
| Guild | Operator + Claude-in-IDE workflow operational; allowlists enforced | — | — |
| Quant Army | — | Legacy single-Hypothesis-Agent path (placeholder) | LOCK-041 / LOCK-042 |
| Deterministic runtime — research side | Gate, Campaign Runner, promote.py | — | — |
| Deterministic runtime — trading stack (L1–L6, reporting, adapters) | L1 Intent (`8b930d4`), L2 Sizing (`535539e`), L4 broker adapters (Alpaca paper `abaf3da` + tastytrade cert), L5 reconciliation + `account_state` (`06d2be7`), symbology, exit queue | Reporting (module present; A1/A2/B1/B2 templating unbuilt) | L3 `risk.py` (NON-EXISTENT — PR-L3-Risk-001); L6 HARD-tier Monitor (D19 — PR-L6-Monitor-001) |
| Hybrid runtime | Regime EOD feature surface (LOCK-046, PR #177 · `8eecc31`) | Monitor SOFT-tier | Monitor HARD-tier (D19); Regime runtime side; LLM advisory layers |
| LLM-advisory runtime | 3-model Board — Fable 5 primary, Opus 4.8 fallback (LOCK-040 am-002, PR #187 · `6746c76`) | — | — |
| Operator | Operational | — | — |

**The implementation gap is concentrated in two places:**

1. **Quant Army infrastructure** — research-side; gated by LOCK-041 + LOCK-042
2. **Runtime trading stack L1–L6 + reporting + broker adapters** — runtime-side; gated by LOCK-029

Both are gated by LOCKs that are not yet written. §12 (roadmap) carries the
order in which these gates open.

The honest framing repeated from §2.2: **the architecture is sound; the
implementation gap is the entire runtime trading stack, plus the Quant Army
infrastructure that replaces the placeholder M3 path.**

---

## §5 — The Gate

The Gate is the **single binding pass/fail** between research and the Board.
A memo's campaign result either advances to Board review or it does not.
There is no second appeal, no operator override at this layer, and no LLM
involvement. The Gate is pure Python over on-disk inputs (§4.3.1).

The previous 12-6-9 catalog (12 sleeves / 6 signals / 9 indicators) has been
retired — the architecture does not maintain a fixed-shape strategy taxonomy.

---

### 5.1 — What the Gate decides

Input: one `CampaignResult` (the per-strategy campaign execution output from
the Campaign Runner).

Output: one `GateOutcome` with verdict ∈ `{ADVANCE, FAIL, UNDERPOWERED}`.

| Verdict | Meaning | Routing |
|---|---|---|
| **ADVANCE** | Cleared both legs (see §5.2) | Memo proceeds to Board |
| **FAIL** | At least one leg explicitly failed | Memo retires to cemetery |
| **UNDERPOWERED** | Below statistical-power floor, no leg failed | Memo parked (no FAIL, no cemetery row) per LOCK-027 |

`advanced=True` requires **both** Stage-B `ADVANCE` **and** Disjoint-OOS
delta-1 `SURVIVE`. This is the #113 lesson encoded — one-leg gates leaked.

---

### 5.2 — The two legs

The Gate is a binary AND of two independent statistical legs.

**Leg 1 — Stage-B four-metric gate** (`stage_b_gate`):
Operates on the in-study campaign results.

| Metric | Threshold | Constant | Notes |
|---|---|---|---|
| Net Sharpe (annualized) | > 1.0 | `SHIP_SHARPE_MIN` | Per-event Sharpe annualized via events-per-year |
| DSR (Deflated Sharpe Ratio) | > 0.95 | `SHIP_DSR_MIN` | Bailey/López de Prado |
| AUC | ≥ 0.55 | `SHIP_AUC_MIN` | Score vs. label discrimination |
| Path-IC | ≥ 0.04 | `SHIP_PATH_IC_MIN` | Rank correlation of forecast and realized |

All four must clear simultaneously. Constant-edge rule-based triggers are
allowed to declare AUC and Path-IC `N/A-by-design` (LOCK-027 §2) rather than
register as `NaN → FAIL`.

**Leg 2 — Disjoint-OOS delta-1 verdict** (`delta1_oos_verdict`):
Operates on a strictly disjoint out-of-sample window. Requires:

- Binomial significance on hit rate (`binom_p`)
- Net Sharpe > 1.0 on the OOS net stop-fill series
- DSR > 0.95 on OOS

Both conditions required → `SURVIVE`. Otherwise `FAIL` (or `UNDERPOWERED` if
under-sampled).

**Both legs are computed against the same `SHIP_*` constants** — there is no
configuration drift between in-study and OOS thresholds.

---

### 5.3 — Statistical power floor (UNDERPOWERED handling)

Per LOCK-027, a result with too few events is not failed — it is parked.

A leg is `underpowered` when:

- `n_events < STAGE_A_MIN_EVENTS`, **or**
- `n_events < min_btl_events`, where `min_btl_events` =
  `false_strategy_min_backtest_length(n_trials, target_annual_sharpe=1.0, periods_per_year=epy)`

When **either** leg is underpowered **and** neither leg explicitly failed,
the Gate returns `UNDERPOWERED`. No cemetery row is written, no FAIL is
recorded. The memo can be re-run later with more data.

This is a deliberate departure from naive gating: insufficient evidence is
not evidence of insufficiency.

---

### 5.4 — Wilson scoring (where it lives)

Wilson score interval is **not** in the main four-metric Gate. It governs
the **paper-protocol kill rule** (`paper_protocol_kill`) — a separate
post-promotion check that fires when a paper-traded strategy's live hit-rate
drifts below threshold.

- `wilson_score_interval(successes, n, confidence=0.80)` — two-sided
- `wilson_upper_bound(successes, n, confidence=0.80)` — one-sided

The paper-kill rule uses the **one-sided upper bound** (the strict
post-deployment check). The Gate itself uses the four-metric + disjoint-OOS
pair, not Wilson.

This is a frequent source of confusion: Wilson lives in the same module
(`lib/afml/gates.py`) but governs the paper kill switch (LOCK-006 §3
adjacent), not the research-to-Board gate.

---

### 5.5 — The "single canonical helper" rule (LOCK-027 §7)

`src/optionsr/agents/research/gate.py` is **a router only**. It contains:

- The `SHIP_THRESHOLDS` dict (for logging and display)
- One function: `evaluate_gate(campaign) -> GateOutcome`
- A call into `lib/afml.gates.stage_b_gate`
- A call into `lib/afml.gates.delta1_oos_verdict`

That's it. **No module outside `lib/afml/` may:**

- Re-implement a four-metric check
- Hand-roll a threshold comparison
- Write the literal values `0.55`, `0.04`, `0.95`, or `1.0` as gate cut-offs
- Compute a verdict by any other path

This is enforced by ship-rule check. Any PR introducing a parallel gate path
is blocked at commit. The constants are imported from `lib/afml.gates`; no
other source of truth exists.

---

### 5.6 — Authority class

| Property | Value |
|---|---|
| Authority class (LOCK-038 D2) | Deterministic forever |
| Population (§4.3.1) | Runtime non-research, row 1 |
| LLM involvement | None |
| Human-in-loop | None |
| Operator override | None at this layer (operator can override at A1, after Board) |
| Inputs | `CampaignResult` on disk |
| Outputs | `GateOutcome` written to memo bundle |

The Gate is the **lowest-authority high-stakes** component in the system:
it has no judgment (pure deterministic) but its output decides whether work
reaches the Board at all.

---

### 5.7 — What advances and what retires

| Verdict | Memo state | Cemetery? | Board review? |
|---|---|---|---|
| `ADVANCE` | Routes to Board | No | Yes |
| `FAIL` | Retires | Yes (cemetery row written) | No |
| `UNDERPOWERED` | Parked | No | No |

A quant whose memo lands in `FAIL` has the cemetery row available to all
future quants via `cemetery.search` (Charter §3) — failed mechanisms become
public knowledge across the Army, so duplication is detected before a memo
is even drafted.

An `UNDERPOWERED` memo may be re-submitted later by any quant once more
data accrues; no constitutional re-application overhead exists.

---

### 5.8 — Status today

**Built and shipped:**
- `src/optionsr/agents/research/gate.py` (89 lines — router)
- `src/optionsr/lib/afml/gates.py` (603 lines — canonical helpers)
- `SHIP_*` constants
- `stage_b_gate`, `delta1_oos_verdict`, `wilson_*`, `paper_protocol_kill`
- Ship-rule check enforcement of the single-helper rule

**No outstanding work on the Gate itself.** The Gate is one of the few
components in the system that is complete and constitutional.

Open questions about the Gate (deferred to §13):

- Whether `SHIP_SHARPE_MIN = 1.0` is appropriate for very-low-frequency
  strategies (currently a uniform threshold)
- Whether disjoint-OOS window length should adapt to the campaign's
  in-study window
- Whether `confidence=0.80` for the paper-kill Wilson check is the right
  posterior power level

None of these are blocking; the current values are constitutional and any
change requires a new LOCK.

### 5.9 — Locked AFML methodology (pointer)

The Gate's statistical machinery sits on the locked AFML toolkit in
`src/optionsr/lib/afml/`: `PurgedCPCV` (combinatorial purged
cross-validation splitter, AFML Ch 7), feature-importance tooling, and the
canonical gate helpers in `gates.py`. Labeling (triple-barrier), sample
weighting, and the DSR formula are locked per the manual §5 methodology as
amended by LOCK-027; parameters change only by LOCK. This subsection is a
pointer, not a re-specification — `OptionsRR_CLAUDE_MANUAL.md` §5 and
LOCK-027 are authoritative.

---

## §6 — LOCK ledger

LOCKs are the project's constitution. A LOCK is created when a decision is
important enough that re-litigating it later would cost more than the
decision itself. Each LOCK is a single Markdown file in
`optionsr_logs/decisions/`, hash-pinned in `lock_manifest.txt`, and ratified
by operator squash-merge.

This section is the canonical inventory. It is generated from the live
manifest at `optionsr_logs/decisions/lock_manifest.txt`. When this section
disagrees with the manifest, the manifest wins.

---

### 6.1 — Ratified LOCKs (live in manifest)

| ID | Title | Status |
|---|---|---|
| **LOCK-001** | Three-Group Architecture (Quants / Devs / Runtime / Board) | ACTIVE |
| **LOCK-002** | `models/registry.yaml` is the A→B firewall; only `scripts/promote.py` may write | ACTIVE |
| **LOCK-003** | `@stable_contract` requires explicit LOCK reference for any signature change | ACTIVE |
| **LOCK-004** | Hypothesis Agent has zero trading authority | ACTIVE |
| **LOCK-005** | `config/costs.yaml` is the single source of execution costs | ACTIVE |
| **LOCK-006** | Regime Agent validation path (HMM-likelihood + LightGBM-AUC, not four-metric ship rule) | ACTIVE |
| **LOCK-007** | Two sleeve layers: 12 strategy sleeves consume 6 signal sleeves; signal sleeves never trade | ACTIVE |
| **LOCK-008** | Indicator-Discovery Swarm protocol; promotion rate-limited to 5 new indicators/week | ACTIVE |
| **LOCK-009** | `config/universe.yaml` pinned by SHA256; mutation requires explicit re-lock PR | ACTIVE |
| **LOCK-009-v2** | Phase 9 universe redesign (supersedes LOCK-009 v1 113-ticker design) | LOCKED |
| **LOCK-010** | `MarketState` extended to v1.1.0 — additive non-breaking | ACTIVE |
| **LOCK-011** | `optionsr_logs/trial_manifest.json` — sole legal writer is `scripts/log_trial.py` | ACTIVE |
| **LOCK-012** | Canonical ORATS historical bucket = `optionsrr-orats-569016464204` | ACTIVE |
| **LOCK-013** | `scripts/fit_per_ticker_d.py` is sole legal writer to `frac_diff:` blocks | ACTIVE |
| **LOCK-014** | Massive vendor-prefix carve-out under LOCK-012 | ACTIVE |
| **LOCK-015** | MarketState v1.2.0 — additive `provider_mode` + `as_of_source` fields | ACTIVE |
| **LOCK-016** | Visual-Only Demotion List | RATIFIED |
| **LOCK-017** | Confluence-Score Primary-Model Architecture | RATIFIED |
| **LOCK-018** | Confluence-Grade Promotion Gate | RATIFIED |
| **LOCK-019** | TS-VRP Indicator | RATIFIED |
| **LOCK-020** | S-SKEW Indicator | RATIFIED |
| **LOCK-021** | *(reserved — sequence note only, no LOCK file)* | RESERVED |
| **LOCK-022** | DISP Indicator | RATIFIED |
| **LOCK-023** | Strategy Charter Immutability (+ amendments 1, 3, 4 + closeout 30-strategies) | ESTABLISHED |
| **LOCK-024** | Strategy 005 universe narrowed to indices; structural parameters locked | ACTIVE |
| **LOCK-025** | Phase-0 advancement-gate hardening (DSR σ_SR fix + minBTL guard + PBO/path-IC demotion + Harvey-Liu haircut) | ACTIVE |
| **LOCK-026** | Strategy 005 (VRP-IC-Index) DEPRECATED — DOUBLE-RED under honest deflation | ACTIVE |
| **LOCK-027** | Validation-stack recalibration (false-negative remediation) | ACTIVE |
| **LOCK-028** | Broker = tastytrade (sandbox-enforced; NO live-order path) | ACTIVE |
| **LOCK-029** | Runtime Trading Stack Charter (umbrella + sub-LOCKs L3/L4/L5/L6) — file `optionsr_logs/decisions/LOCK-029_broker_stack_closure.md` + amendment-001 `LOCK-029_amendment_001_runtime_stack_umbrella.md` | ACTIVE |
| **LOCK-030** | Autonomous research loop (self-promote to paper; live capital human-gated) | ACTIVE |
| **LOCK-031** | Trigger-row deduplication (one event per ticker-trade-date) for the campaign runner | ACTIVE |
| **LOCK-032** | Claude model routing for research-loop LLM roles (Fable 5 behind flags) | ACTIVE |
| **LOCK-033** | *(VACATED — never written; substance absorbed by LOCK-048 D2 + LOCK-048 am-001 A1)* — see `SEQUENCE_NOTE_LOCK-033_vacated.md` (LOCK-050 D4.1). The number is permanently retired; no future record may take it. | VACATED |
| **LOCK-034** | Charter v2 — mission, holding-period books, system primaries, paper venue, discretionary branch | ACTIVE |
| **LOCK-035** | Cumulative generated-family multiplicity must deflate the advancement gate | ACTIVE |
| **LOCK-036** | Generated-family counter must be git-durable, monotonic, and fail-closed | ACTIVE |

**Count:** 34 ratified LOCKs spanning 2026-05-16 → 2026-06-14. One reserved slot
(LOCK-021); LOCK-033 is VACATED (LOCK-050 D4.1). One missing-but-promised (LOCK-029, see §6.2).

---

### 6.2 — Unwritten but constitutional: LOCK-029

LOCK-029 is the **runtime trading stack charter** — the single constitution
for the L1–L6 institutional stack plus reporting plus broker adapters.
It does not yet exist as a Markdown file.

**Scope (from §4.3.1):**

| Component | Status |
|---|---|
| L1 Signal generation (per-strategy live scan) | UNBUILT |
| L2 Portfolio construction (sizing, vol-target, sleeve caps) | UNBUILT |
| L3 Pre-trade risk (limits, NBBO, margin) | UNBUILT (`agents/broker/risk.py` empty) |
| L4 Execution (routing, fill management) | UNBUILT |
| L5 Position-keeping + reconciliation | UNBUILT |
| L6 HARD-tier Monitor (halts, kill switch) | UNBUILT (SOFT-tier partial) |
| Reporting Agent (A1, A2, B1, B2) | UNBUILT |
| Broker adapters (Alpaca paper, tastytrade cert sandbox) | UNBUILT |

**Constitutional admission (per §1, §2.2, §4.5):** No strategy trades —
paper OR live — until LOCK-029 is written and ratified.

#### 6.2.1 — The umbrella-plus-sub-LOCKs structure

LOCK-029 is written as a **thin umbrella**, not a 500-line monolith — but it
is **options-aware from day one**. The constitutional surface is final at
ratification; no retrofit when Massive options data arrives.

The umbrella establishes only:

1. **Scope** — the eight components above
2. **Authority class** — deterministic forever (LOCK-038/LOCK-040 D2 row 1)
3. **Location** — `src/optionsr/agents/broker/*`
4. **Asset classes covered** — equities, multi-leg equity options spreads,
   **and cash-settled European-style index options (SPX, NDX, RUT)**.
   Schemas, contracts, and adapter interfaces are options-native and
   index-aware from the start. The equity-first deployment sequence is a
   data-gating constraint on *which strategies trade first*, not a
   stack-capability limit.
5. **The rule** — no strategy trades (paper or live) until LOCK-029 +
   required sub-LOCKs are ratified

Target length: ~50 lines. Single Board review. No premature design of L4
execution semantics or L3 risk thresholds — sub-LOCKs handle those.

**Options-awareness in the umbrella means:** order schemas accept multi-leg
combos, position schemas carry expiry/strike/multiplier and settlement type
(physical vs cash) and exercise style (American vs European), risk surface
includes Greeks budgets and assignment exposure (and the absence of
assignment for European-style index options), reporting carries Greeks P&L
broken out by underlying, broker adapters declare options + index-option
support. None of these need to be *implemented* at umbrella ratification —
they must only be *declared* in the contract surface so the stack is
complete when options data lands.

**What LOCK-029 does NOT cover** (explicit boundary to prevent
authority-creep):

- **Regime Agent** — governed by LOCK-006 (validation methodology) +
  LOCK-040 (authority class, via the dissolved LOCK-038 fold-in). Sits in
  the §4.3.2 hybrid runtime tier (deterministic primary + LLM advisory),
  outside the deterministic L1–L6 stack. Produces a label, not a trade.
- **Monitor SOFT-tier** — partial-built today, predates LOCK-029. Only the
  HARD-tier (L6: halt firing, KILL-file writes) is inside LOCK-029.
- **The Gate** — LOCK-027/LOCK-035 territory. Research-side, separate
  authority surface (§5).
- **The data substrate** — LOCK-012/LOCK-014/LOCK-043 territory. LOCK-029
  consumes lake data through deterministic tools; it does not govern the
  lake itself.

**Sub-LOCKs accrete as code is written**, one per component when its design
surfaces a non-obvious authority decision (the LOCK-035/LOCK-036 pattern
from the multiplicity-deflation work). Numbered LOCK-044+ as they land.

| Component | Sub-LOCK likely? | Reason |
|---|---|---|
| L1 Signal generation | No (under umbrella) | Mechanical: charter → trigger detection → candidate orders |
| L2 Portfolio construction | No (under umbrella) | Vol-target + sleeve cap formulas are well-known; no novel authority |
| L3 Pre-trade risk | **Yes** | NBBO checks, margin computation, kill-state read — each has non-obvious failure modes |
| L4 Execution | **Yes** | Routing logic, order types, partial-fill handling — non-obvious authority |
| L5 Position-keeping + reconciliation | **Yes** | Reconciliation truth-source (broker vs internal) is constitutional |
| L6 HARD-tier Monitor | **Yes** | Halt firing + KILL-file write semantics; LOCK-006 §3 adjacent |
| Reporting Agent | No (under umbrella) | Schemas only; deterministic from `agents/broker/` state |
| Broker adapters | No (under umbrella) | Adapter pattern; tastytrade + Alpaca already scoped by LOCK-028 |

#### 6.2.2 — Strategy sequencing (data-gated, not stack-gated)

The current lake substrate (`s3://optionsrr-massive-bars-569016464204`)
contains **Massive bars only — no options chain, no indices**. Massive
options + indices arrive **after OptionsRR is built**.

Therefore:

- **First strategy on L1–L6 = equity-only.** No options chain required. Runs
  against the existing Massive bars lake. Reaches paper trading on the same
  substrate that exists today.
- **Options strategies become buildable when LOCK-043 lands** (Massive options
  + indices arrive). **The L1–L6 stack does NOT change at that point** — it
  is already options-aware at LOCK-029 ratification (§6.2.1). LOCK-043 is
  strictly about *data substrate*, not stack capability.

This sequence is what makes LOCK-029 reachable: it can be written, ratified,
and exercised against real data **before** the options lake exists — while
still being constitutionally complete the moment it lands.

#### 6.2.3 — Full sequence to first paper trade

```
  LOCK-040  →  LOCK-041  →  LOCK-042   (Quant Army trio)
      ↓
  LOCK-029 umbrella  (options-aware: scope + authority + components + rule)
      ↓
  agents/broker/ code accretes; sub-LOCKs L3 / L4 / L5 / L6 land as warranted
  (stack is constitutionally complete the moment LOCK-029 ratifies)
      ↓
  First EQUITY-ONLY strategy advances to paper on Massive bars lake
  (data-gated, not stack-gated — options branches exist but are dormant)
      ↓
  Massive options + indices arrive  →  LOCK-043 lands  (data substrate only)
      ↓
  First OPTIONS strategy becomes buildable on the already-complete stack
```

§12 (four-phase roadmap) carries the calendar version of this sequence.

---

### 6.3 — Queued LOCK candidates (post-v2)

Four new LOCKs are queued for ratification.

**The Quant Army trio** (sequenced 040 → 041 → 042):

| ID | Title | Drives | Status |
|---|---|---|---|
| **LOCK-040** | **Per-quant charter rule + authority-class table.** Every quant has exactly one charter; charters are ephemeral; no cross-quant contamination. Folds in LOCK-038's authority-class table (Deterministic / Hybrid / LLM-advisory / Operator) as constitutional law, not design doc. | Quant Army Charter v1.1 §2–§4; supersedes LOCK-038 design doc; amendment-001 ratified 2026-06-23 at `82ee25a`; amendment-002 (Fable 5 reactivation) 2026-07-03; amendment-003 (enforcement surfaces operator-only; `.claude/guild_allowlists.yaml` canonical) 2026-07-23 | ACTIVE |
| **LOCK-041** | **Quant Army runtime infrastructure.** Quant Runner, deterministic tools (`query_lake`, `compute`, `cite`, `cemetery.search`, `retest_queue.check`, `memo.submit`), scratchpad, parallelism (N=3 starting), scoring, and the charter file substrate (five-file SHARED + per-quant layout) that implements LOCK-040. | Quant Army Charter v1.1 §3, §5 | ACTIVE |
| **LOCK-042** | **Retirement of guild-authored research constraints** (`family_allowlist`, `_MECHANISM_MIN_CHARS`, `RUNNABLE INVENTORY`, single-Hypothesis-Agent path in `agents/research/hypothesis.py` + `generated_hypothesis.py`). | Charter v1.1 §7 | ACTIVE |

**Sequencing rationale:** LOCK-040 is constitutional law (the rule). LOCK-041
is infrastructure (the implementation). LOCK-042 is retirement (only safe
once the replacement is operational). All three must precede any strategy
reaching paper trading, since they govern how memos are authored.

**Governance channel** (ratified 2026-07-23):

| ID | Title | Trigger | Status |
|---|---|---|---|
| **LOCK-049** | **The one-way ratification channel (plan PROPOSES · LOCK BINDS) + retroactive ratification of four plan-bound decisions.** D1: plan/ledger rows PROPOSE and RECORD; only a ratified LOCK or amendment may BIND (a) the status of a manifested LOCK or amendment, (b) a data contract, (c) a standing-process gate. A ratified LOCK file — its `Status:` line included — is byte-immutable with no typographical exception, so every correction rides a new amendment file; and the ratification ceremony (file at its final path in `optionsr_logs/decisions/` + a non-DRAFT `Status:` + sha256 appended to `lock_manifest.txt`) must land in ONE commit, with `decisions/_staging/` optional. D2: retroactively ratifies **D56** (LOCK-043 RETIRED / amendment-001 VOIDED), the 2026-07-22 research-loop **HARD-PAUSE** (resume gated on the DF-6 precondition set in full), the **five UW-capture-dependent signal sleeves' research set-aside** (S-FLOW, S-GEX, S-NETP, S-DP, S-SM; S-IV unaffected; not a retirement), and the **three 2026-07-22 operator build directives** (39-column recovery via am-005's versioned `strikes_ext`; Massive completeness confirmed; indicators→lake still gated on the DF-4 charter LOCK). D3: fixes the `RAIL-R*` / `MC-R*` / `<AUDIT-SLUG>-R*` identifier namespaces and maps every existing bare `R3` / `R4` use. | Fable-5 LOCK/architecture audit 2026-07-23 — finding G7 (a parallel ratification channel exists) / Recommendation R4 | ACTIVE |

**Research-governance charters** (Fable-5 remediation tranche 2, 2026-07-23):

| ID | Title | Drives | Status |
|---|---|---|---|
| **LOCK-051** | **IND-10 indicator-discovery charter (budget rule, binding leg, no-ADVANCE finding).** D1 pins the family at exactly 337 clean-room sub-parts (13 TOS/225 + 8 TSP/112), all OHLCV-bar-derived. D2 inscribes the unit check: `events_per_year` returns `n / span_years` and is fed back into minBTL as `periods_per_year`, so the power test reduces to `span_years < minBTL_years` — **cross-sectional breadth buys no multiplicity budget**. D3 identifies the BINDING leg as the disjoint delta-1 OOS window (`gate.py:58` routes the same `n_study` into the `delta1_oos_verdict` call; `gate.py:70` — the `advanced = ... and delta1.verdict == "SURVIVE"` line — requires SURVIVE), states the ceiling as a RULE recomputed per campaign from `resolve_windows()`, and records a dated illustrative snapshot only. D4 records that IND-10 has **no ADVANCE path** under the current wiring and charters it DISCOVERY-ONLY. D5 strikes the "19.47y chain panel" headroom for bars-derived families. D6 defers every programme threshold (P1–P9) to a named amendment; no IND-10 campaign may run before it ratifies. Supersedes LOCK-034 D2 in part (confirmation-only → discovery-eligible, bounded). | Fable-5 audit `FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md` Top Risk #6 / R10 | RATIFIED 2026-07-23 |


**Data substrate restatement** (sequenced after Massive options + indices arrival):

| ID | Title | Trigger | Status |
|---|---|---|---|
| **LOCK-043** | **Intrinio research substrate + regime service** — ratified 2026-06-23 at `2e9732e` (amendment-001 at `26582f0`). PAUSED 2026-06-24 following ORATS bulk acquisition: Intrinio-options substrate dropped in favor of ORATS bulk EOD Strikes (see LOCK-045 + Δ14 + D39). **RETIRED permanently 2026-07-08** (no revival path), with amendment-001 **VOIDED** — recorded at D56 and ratified as a LOCK-level decision by **LOCK-049 D2.1**; the file headers on disk read RETIRED / VOIDED. The stocks/security-master/fundamentals work under LOCK-043 am-1 does not advance. | D56 (2026-07-08); LOCK-049 D2.1 | RETIRED |
| **LOCK-045** | **Research Lake substrate topology, facade contract, and cache freshness SLA.** Single bucket `s3://optionsrr-research-lake/` (us-east-1, Intelligent-Tiering, versioning ON, SSE-S3); IAM split (MacBook RW / Mac mini R-only); `src/optionsr/data/query_lake.py` facade is the only permitted reader; Mac mini Parquet cache (UNIVERSE_134 × last 2y) refreshed by launchd daemon, current by 08:30 ET each weekday; raw zips + transcoded per-ticker Parquet (Snappy, sorted, idempotent); earnings-aware features dropped from v1 facade (OD-A — deferred to v2 backlog). Supersedes LOCK-012 ORATS-bucket and LOCK-014 Massive-carve-out for the research-lake substrate. Ratified 2026-06-26 at `81bc4fe`; manifest entry 151. Status header corrected DRAFT → ACTIVE under LOCK-050 D2 on 2026-07-23; manifest hash re-pinned in the same commit. | ORATS bulk delivered 2026-06-25 + OD-A/B/C/D resolutions | ACTIVE |
| **LOCK-046** | **EOD Regime Feature Surface — contracts + two-role reconciliation.** Authorizes `RegimeAxis`/`RegimeFeatures`/`RegimeCalendar`/`RegimeSnapshot` in `contracts.py` (version 1.0.0, lock="LOCK-046"). Inscribes the two-role reconciliation of regime artifacts: Role 1 (LOCK-006 HMM+LightGBM classifier preserved) + Role 2 (EOD Regime Feature Surface, new, parallel never downstream). Composite `regime-state.json` written to `optionsr_logs/runtime/regime-state.json` (gitignored). Additive — does not modify, deprecate, or re-version LOCK-003 `RegimeState`, LOCK-006 `regime_v0_1_0`, or LOCK-015 `MarketState`. v1 `skew` axis sources `^SKEW` index (upgrades to ORATS-strikes-derived at M1.5 with no contract change). | PR-REGIME-001 merged 2026-06-26 at `8eecc31`; manifest entry 152. LOCK sha256 `57f2018ee241389b4da11adf62a9aac4754c365042f6011acf9703dd5a3bd02e` (status header corrected DRAFT → ACTIVE under LOCK-050 D2 on 2026-07-23; hash re-pinned in the same commit). | ACTIVE |
| **LOCK-048** | **Quant-Army activation (ephemeral N-quant model) + ORATS strikes-universe expansion.** D1: the research population is the ephemeral Quant Army (N=3 per cycle, deterministic Quant Runner, spawn-stamp identity, memo as the only durable artifact), superseding the persistent single-quant generative path; hermes authority class corrected `llm_advisory` → `hybrid`. D2: strikes-chain membership becomes predicate-derived (a ticker is chain-bearing iff ≥1 transcoded strikes partition per `orats/_manifests/strikes_universe.parquet`), retiring the 22-ETF `CHAIN_UNIVERSE` frozenset as a membership gate; `liquid_priced` (Charter §6.1) remains the as-of per-cycle tradability filter. LOCK-047 remains reserved by reference for the Data Validation Doctrine. | Ratified 2026-07-10 by operator hand-commit at `b11201e` (GATE 1); manifest hash appended. Amendment-001 (ingress doctrine + universe + iv_surface) staged in `decisions/_staging/`, pending GATE 3. | ACTIVE |
| **LOCK-050** | **Ledger ratification completeness, amendment-base integrity, and phantom-number release.** D1: RETIRES the never-instantiated durable-quant identity `hermes` — its charter was never landed to `main`, so the LOCK-040 §D5 ceremony was never completed and the registry `status: active` was a false ledger fact; ordinary LOCK-041 §D6 `active → retired` with `retired_lock_ref` = LOCK-050, `lock_ref` UNCHANGED at LOCK-041, and `authority_class` value `hybrid` ratified-in-place (not changed); NO charter, BOARD-charter record, or manifest charter-hash is created. Amends LOCK-041 §D6 with a correction exception permitting `authority_class` / `lock_ref` correction by a ratified LOCK. LOCK-040 is NOT amended — §D5(2) constrains the PR title only. D2: LOCK-045 and LOCK-046 ratified as-is by status-line correction (both were operator-ratified 2026-06-26 at `81bc4fe` / `8eecc31`; only the DRAFT headers were never flipped), manifest hashes re-pinned in the same commit. D3: no ACTIVE-class amendment may sit on a non-ACTIVE base — enforced by the new `amendment-base-integrity` step in `.github/workflows/lock-ratification-completeness.yml`; the DRAFT qualifier allowlist is deleted. D4: LOCK-033 VACATED permanently (`SEQUENCE_NOTE_LOCK-033_vacated.md`); LOCK-047 formally RESERVED, not written (`SEQUENCE_NOTE_LOCK-047_reserved.md`). | Fable-5 audit `FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md` findings G5 / G6 / G9 (Recommendation R8; the hermes finding G5 is resolved by the operator's Option-B RETIREMENT election, not R7's charter). Drafted under the operator's SESSION-19 LOCK-fix delegation; effective on the operator's squash-merge (LOCK-049 D1). | ACTIVE |
| **LOCK-052** | **Charter v3: governance re-basing, data-readiness adjudication, and generated-trial vacations.** D1 registers the hvs/ivrank staleness and iv_surface SCHEMA-v2 underivation as coverage-registry gaps (the 2026-07-22 KILL's cause). D2 re-dispositions the GEN-ivstress-pcs-01 burial FAIL-PROVISIONAL with a condition-gated lift via `data/cemetery_lifts.yaml`. D3 vacates the June–July 2026 generated batch (7 campaigns / 27 configurations) at gate-read only — the raw manifest and LOCK-036 monotonic guard untouched (`generated_manifest.load_vacations()`). D4 re-bases the entire decision ledger: Appendix A classifies all 110 prior files (24 BINDING authority/invariant, 41 SPLIT — authority stays, pinned parameters demoted to config, 45 HISTORICAL); going forward LOCKs bind only authority and invariants, empirical parameters live in versioned config (LOCK-040 §D6.1 unchanged); D4.5 opens the under-review register (ship-rule conjunction, confirmatory window, multiplicity aggregation, gate question, roster economics). D5 inscribes the fill-first priority doctrine. `CLAUDE.md` rewritten as the Charter v3 session brief under D4.6. | Operator full-authority grant 2026-07-29 (in-session, verbatim in the ratification record); classification by 8-reader full-text audit with adversarial verification (86 demotions checked, 3 corrected). Ratified by operator-directed commit `2551807` 2026-07-30. | ACTIVE |

---

### 6.4 — How a LOCK is born

The procedure is constitutional itself (implicit in LOCK-001 and LOCK-030):

1. **Triggering event** — a decision is identified as constitutionally
   important (e.g., a new authority boundary, a hash-pinned artifact, a
   single-writer rule)
2. **Draft** — operator + Claude-in-IDE draft the LOCK as a Markdown file
   in `optionsr_logs/decisions/`
3. **Mechanism** — the LOCK is written with `What`, `Why`, `How`, `Status`,
   `Scope`, `Amends` (if applicable) sections
4. **PR + Board review** — for high-stakes LOCKs (e.g., LOCK-035, LOCK-036),
   the three-model Board (Fable 5 per LOCK-040 am-002) reviews and ratifies on the PR
5. **Operator squash-merge** — the merge is the constitutional commit
6. **Manifest entry** — the LOCK file's SHA256 lands in
   `optionsr_logs/decisions/lock_manifest.txt`
7. **CI enforcement** — `.github/workflows/lock_integrity.yml` enforces
   manifest integrity on every PR

Once ratified, a LOCK can only be amended — never silently overwritten.
Amendments (e.g., LOCK-023 amendments 1, 3, 4) live as separate files and
get their own manifest entries.

---

### 6.5 — LOCK classes (informal taxonomy)

The ledger has four implicit classes of LOCK:

**Architectural** — system structure and authority boundaries:
- LOCK-001 (groups), LOCK-002 (registry firewall), LOCK-004 (hypothesis no
  trading authority), LOCK-007 (two sleeve layers), LOCK-028 (broker),
  LOCK-030 (research loop), LOCK-034 (charter v2)

**Single-writer / canonical-source** — declares one authoritative writer or
source-of-truth for a critical artifact:
- LOCK-002 (registry), LOCK-005 (costs), LOCK-009 (universe), LOCK-011
  (trial manifest), LOCK-012 (ORATS bucket), LOCK-013 (frac_diff),
  LOCK-014 (Massive carve-out), LOCK-036 (generated manifest)

**Validation / gate methodology** — the four-metric Stage-B gate and its
adjacent statistics:
- LOCK-006 (regime classifier exemption), LOCK-016 (visual demotion),
  LOCK-017 (confluence primary model), LOCK-018 (confluence gate),
  LOCK-025 (gate hardening), LOCK-027 (validation recalibration),
  LOCK-031 (trigger dedup), LOCK-035 (multiplicity deflation)

**Contract / data-shape** — the cross-group data-contract surface:
- LOCK-003 (`@stable_contract`), LOCK-010 (MarketState v1.1.0), LOCK-015
  (MarketState v1.2.0), LOCK-023 (charter immutability), LOCK-024 (S005
  parameter freeze)

A small handful of LOCKs are scoped to **single-strategy decisions**
(LOCK-024 S005 narrowing, LOCK-026 S005 deprecation, UNIVERSE_LOCK_001
S005 pilot). These are mechanically the same as architectural LOCKs but
narrower in blast radius.

---

### 6.6 — Status today

**The ledger is healthy.** 34 ratified LOCKs covering one month of
constitutional work. CI enforces manifest integrity. Operator squash-merge
is the ratification gate.

**The gap is LOCK-029** — the runtime trading stack charter. Until it is
written and ratified, no strategy may reach paper trading, regardless of
how cleanly it clears the Gate (§5) or the Board (§3). LOCK-029 lands as a
**thin umbrella** (§6.2.1), not a monolith; component-level sub-LOCKs
(LOCK-044+) accrete only where authority is non-obvious.

**Sequence to first paper trade:**

1. Quant Army trio lands (LOCK-040 → 041 → 042) — restructures how research authors itself
2. LOCK-029 umbrella lands — scope + authority + components + rule
3. `agents/broker/` code accretes; sub-LOCKs for L3/L4/L5/L6 ratified as warranted
4. First **equity-only** strategy advances to paper on the existing Massive bars lake
5. Massive options + indices arrive → LOCK-043 lands → first options strategy buildable

Equity-first sequencing is what makes LOCK-029 reachable today rather than
gated on the options lake that does not yet exist.

**LOCK-038 is dissolved as an orphan** — its content (authority-class table)
folds into LOCK-040, where it becomes constitutional rather than design-doc.

---

## §7 — Data substrate

The data substrate is the single source of truth that every quant, every
campaign, every gate, and every live-runtime read consumes. It sits below
the architecture, below the LOCK ledger, below the trading stack. When the
substrate is wrong, every layer above it is wrong.

This section enumerates what the substrate is today, what is committed to
exist, and what is planned. It is the operational view of LOCK-012 +
LOCK-014 and the forward planning for LOCK-043.

---

### 7.1 — What exists today

**One bucket, one dataset, one writer:**

| Property | Value |
|---|---|
| Bucket | `s3://optionsrr-massive-bars-569016464204` |
| Region | `us-east-1` |
| Account | `569016464204` |
| Dataset | Massive bars (daily OHLCV from `us_stocks_sip/day_aggs_v1`) |
| Coverage floor | 2016-06-20 (vendor GET-entitlement floor) |
| Adjustment | RAW (no split/dividend baked in); read-time adjustment in `optionsr.data.massive_bars_lake` |
| Sole writer | `scripts/backfill_massive.py` (carve-out under LOCK-014) |
| Corporate actions | `config/corporate_actions.yaml` (manual, hash-verified ratios) |

**Lake config:** `config/massive_bars_lake.yaml`

**Partition layout:**

- Bars: `bars/{TICKER}/year=YYYY/{TICKER}_bars_YYYY.parquet`
- Corporate actions: `corpactions/{splits,dividends}.parquet`

**Audited state (from prior validation work):**

- 24,897 tickers
- 2016-06-20 → 2026 coverage
- 127,485 partitions
- ~24.4M daily bars
- 1.98 GB compressed
- Survivorship-clean

---

### 7.2 — What does NOT exist today

**Options chains:** none. The lake has no IV surfaces, no Greeks, no
strike-level option data. ORATS data lives at the deprecated bucket below
(see §7.4) but is no longer being refreshed.

**Indices:** none in the Massive lake. SPX, NDX, VIX, etc. data is not yet
ingested.

**Intraday bars:** none. Daily OHLCV only.

**Quote/trade tick data:** none.

**Dark pool / unusual flow / GEX:** none. Unusual Whales was canceled
(may return per operator decision).

**This is why the first paper-trading strategy must be equity-only on daily
bars** — that is the only dataset the substrate actually supports today
(\u00a76.2.2).

---

### 7.3 — Open data gaps (live registry)

`config/data_coverage.yaml` is the canonical registry of known gaps. It is
consumed read-only by `optionsr.agents.research.data_coverage`. Maintained
by harvest PRs — never deleted, only `status: open → closed`.

Active open gap:

| Gap ID | Dataset | Window | Status | Trigger |
|---|---|---|---|---|
| `orats-summaries-2025-05-06` | ORATS summaries | 2025-05-01 → 2025-06-30 | open | Subscription pause; harvest closed when ORATS resumes or dataset retires |

Downstream effects of this gap (captured in the registry):
- `iv_fcst_ratio` is structurally blind on the gap window because it requires the
  summaries implied-leg
- Any trigger gated on summaries data fails closed (NaN > threshold = False)
- The retest queue re-arms automatically when the gap closes

Operator policy (recorded 2026-06-12): *"it's too early to bury some
[memos] because I don't have enough clean data"* — UNDERPOWERED memos are
not converted to FAIL while data gaps remain open.

---

### 7.4 — Deprecated / dormant substrate

**ORATS bucket** (LOCK-012, canonical when active):

- `s3://optionsrr-orats-569016464204/`
- Sole writer: `scripts/backfill_orats.py`
- Subscription canceled (may return per operator decision)
- Data through 2025-04-30 (last cached trade_date); gap 2025-05 → 2025-06 open

**LOCK-009 v1 universe:** superseded by LOCK-009-v2 (universe v2 with 143
single-name/ETF tickers + 25 indices). v1 file (`config/universe.yaml`,
113 tickers) is preserved for hash-pin continuity but not the active
universe.

**Unusual Whales / dark pool / GEX feeds:** canceled, no active substrate.

**IB / ib_async:** retired per LOCK-028. Broker substrate is tastytrade
cert sandbox + Alpaca paper only.

---

### 7.5 — Universes

The substrate carries **only predicate-defined universes** — membership
rules evaluated at query time against the live lake. The two file-defined
universes (`config/universe.yaml` LOCK-009 v1, `config/universe_v2.yaml`
LOCK-009-v2) are **dormant alongside ORATS**: they were authored for the
ORATS-vendored substrate and are not used by the Quant Army. They remain
hash-pinned for ledger continuity but no live work consumes them.

The Quant Army Charter v1.1 §6 predicate universe has three components:

| Component | Definition |
|---|---|
| **Optionable** | Has listed options |
| **Price ≥ $10** | Close on the evaluation date is at least $10 |
| **Liquid** | Trailing-average dollar-volume ≥ ~$10M over W days (≈ 1M shares at the $10 floor; expressed as dollar-volume so it stays consistent across price levels) |

**Trailing window W:**

- **Default:** W = 21 trading days
- **Range:** 20 – 60 trading days (never finally pinned beyond this band)
- **Authority:** memo-level parameter — a memo may override the default
  within the 20–60 range; the override is recorded in the memo's manifest
  alongside other parameter declarations
- **Why a band, not a fixed value:** liquidity smoothing windows in this
  range are all defensible; pinning a single value was deliberately
  rejected. Memos that depend on a specific W document why

Because optionability cannot be evaluated against the current substrate
(no options data in the lake), the predicate is split into two named
universes:

| Name | Predicate | Status |
|---|---|---|
| `liquid_priced` | close ≥ $10 AND trailing dollar-volume ≥ $10M over W days (W default 21, override 20–60) | **Interim** — the optionable predicate is dropped because the substrate cannot evaluate it. Usable today against Massive bars |
| `optionable_liquid` | `liquid_priced` AND optionable | **Target** — the full Charter §6 predicate. Requires options data; becomes operational when LOCK-043 lands |

**Quant Army usage today:** `liquid_priced` is what the army filters
against the existing Massive bars lake. Every memo that scopes to a
universe declares `liquid_priced` (or its W override). No memo invents
an ad-hoc universe predicate, and no memo references the dormant
`universe.yaml` / `universe_v2.yaml` files.

**Transition to `optionable_liquid`:** when Massive options + indices
arrive and LOCK-043 lands, `liquid_priced` is renamed to
`optionable_liquid` and the optionable predicate is reinstated. Existing
memos that used `liquid_priced` are not retroactively rewritten; new
memos use `optionable_liquid`. The rename is on the LOCK-043 amendment
list (§6.3).

**Why this is a Charter §6 concern, not just a config:** universe
definitions are constitutional because they determine what "the data"
means for every signal, every backtest, every gate evaluation. A change
to the predicate — e.g., relaxing the price floor or extending W's range —
is a Charter amendment, not a config edit.

---

### 7.6 — Single-writer rules (constitutional)

The substrate is defended by single-writer rules — each authoritative
artifact has exactly one legal writer, enforced by ship-rule check.

| Artifact | Single writer | LOCK |
|---|---|---|
| `models/registry.yaml` (A→B firewall) | `scripts/promote.py` | LOCK-002 |
| `config/costs.yaml` | (canonical SOT, no auto-writer) | LOCK-005 |
| `config/universe.yaml` | PR + LOCK-009 mutation | LOCK-009 |
| `config/universe_v2.yaml` | PR + LOCK-009-v2 mutation | LOCK-009-v2 |
| `optionsr_logs/trial_manifest.json` | `scripts/log_trial.py` | LOCK-011 |
| `s3://optionsrr-orats-569016464204/` | `scripts/backfill_orats.py` | LOCK-012 |
| `s3://optionsrr-massive-bars-569016464204/` | `scripts/backfill_massive.py` | LOCK-014 |
| `feature_registry/per_ticker/<ticker>.yaml` `frac_diff:` blocks | `scripts/fit_per_ticker_d.py` | LOCK-013 |
| `optionsr_logs/generated_manifest.json` (gen-family counter) | `scripts/promote.py` (fail-closed) | LOCK-036 |
| `feature_registry/strategy_charter/*.yaml` | Operator PR (immutable post-ratification) | LOCK-023 |
| `s3://optionsrr-intrinio-569016464204/stocks/` | `scripts/backfill_intrinio_stocks.py` | LOCK-043 |
| `s3://optionsrr-intrinio-569016464204/options/` | `scripts/backfill_intrinio_options.py` | LOCK-043 |
| `s3://optionsrr-intrinio-569016464204/indices/` | `scripts/backfill_intrinio_indices.py` | LOCK-043 |
| `agents/regime/state.json` | `scripts/compute_regime_state.py` | LOCK-043 |
| `s3://optionsrr-intrinio-569016464204/security_master/` | `scripts/backfill_intrinio_security_master.py` | LOCK-043 am-1 |
| `s3://optionsrr-intrinio-569016464204/fundamentals/` | `scripts/backfill_intrinio_fundamentals.py` | LOCK-043 am-1 |
| `data/static/intrinio_sector_allowlist.yml` | Operator PR + LOCK amendment (taxonomy_version bump) | LOCK-043 am-1 |

This is the substrate's defense: no other code, agent, or human path may
write these artifacts directly. Every mutation is a PR that updates the
LOCK file and `lock_manifest.txt` in the same commit.

---

### 7.7 — How the army reads the substrate

The Quant Army does not read S3 directly. It reads via deterministic tools
(Charter v1.1 §3, §6) that are built and maintained by the Devs-Platform
guild:

| Tool | Reads | Status |
|---|---|---|
| `query_lake` | Massive bars + corp actions (adjusted at read time) | Built |
| `query_options_chain` | Options chains | **Unbuilt** — lands with LOCK-043 |
| `compute` | Deterministic feature/indicator math | Built |
| `cite` | Citation lookups for memos | Built |
| `cemetery.search` | Failed-memo registry | Built |
| `retest_queue.check` | Gaps + re-arm state | Built |
| `memo.submit` | Submission gateway | Built |

A quant that asks for options data today gets a tool-level error, not a
silent NaN. The substrate failure mode is fail-closed.

---

### 7.8 — Substrate growth path

**Phase 1 — today:** Massive bars only. Equity-only research and equity-only
paper trading.

**Phase 2 — LOCK-043 trigger:** Massive options + indices arrive. The bucket
restatement consolidates the substrate under one authority. ORATS bucket
either re-activates (if subscription resumes) or formally retires.

**Phase 3 — speculative, not committed:** intraday bars, quote/trade ticks,
unusual flow if needed. Each addition requires its own LOCK because each is
a single-writer artifact.

Every substrate addition is mechanically:

1. Operator decision to acquire the data
2. Sole-writer script lands
3. LOCK + manifest entry
4. Quant Army deterministic tool exposes it
5. Universe predicates (Charter §6) extend if applicable

This is the same pattern that brought Massive bars in (LOCK-014). It will
bring options + indices in via LOCK-043.

---

### 7.9 — Substrate honesty (what we tell ourselves)

The substrate is **the smallest piece of OptionsRR that is also the most
constraining**. Today it carries one dataset. Every strategy idea is
filtered by what the substrate actually contains, not by what the architecture
could theoretically handle.

This is correct, not a flaw. The previous architectural failure modes
(strategies authored against data that did not exist, charters citing
ORATS fields that had not been ingested) were substrate-blindness. The
fail-closed substrate makes that class of error impossible.

The Quant Army Charter §3 (deterministic tools) and the data-coverage
registry (§7.3) together ensure: no quant can write a memo against data
that the substrate does not vouchsafe.

---

### 7.10 — Status today (one-line summary)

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

---

### 7.11 — LOCK-043 amendment-001 ratified scope (2026-06-23 at `26582f0`)

The v2 substrate as locked under LOCK-043 covers three Intrinio datasets
(stocks EOD, options EOD, index series) plus the platform regime classifier
service. **LOCK-043 amendment-001 (manifest entry 149, LOCK sha256
`9af5a52c…9bf244c98`) extends the substrate with two additional Intrinio
packages and one operator-maintained classification YAML, all binding as of
`26582f0` on `main`.**

**§7.11.a — US Security Master (binding).** Sanctioned research-time canonical
reference dataset at `s3://optionsrr-intrinio-569016464204/security_master/`,
snapshot-versioned by date with point-in-time integrity. Sole writer:
`scripts/backfill_intrinio_security_master.py`. Columns include FIGI /
`composite_figi` / `share_class_figi`, `cik`, ticker history,
`security_type` (→ standardized `type`), exchange MIC, `delisted`,
`primary_listing`, `etf`, `last_corporate_action`, SIC code, and the
Intrinio standardized classification quadruple `(sector, industry_category,
industry_group, legacy_industry_category)` used by
`query_intrinio.is_financial_sector` and `query_intrinio.is_real_estate_sector`.
Resolves: the `universe_manifest.parquet` ticker→FIGI→SECURITY_ID resolution
gap; K26 sector lookup (replaces the planned SIC→GICS crosswalk — see K32);
ticker re-use collisions; the options-universe pre-filter that prevents wasted
API rate on warrants, preferred shares, and SPAC units.

**§7.11.b — US Fundamentals, limited scope (binding).** Sanctioned at
`s3://optionsrr-intrinio-569016464204/fundamentals/`. Sole writer:
`scripts/backfill_intrinio_fundamentals.py`. **In scope:** standardized
financials (income / balance / cash flow), 130+ calculated ratios and metrics,
company metadata (SIC, sector, industry, employees), IPO history. **Out of
scope under am-1 — deferred to K30:** as-reported financial statements,
insider transactions, 13F institutional holdings, raw 10-K/10-Q/8-K filing
text, XBRL searchable notes, aggregate-by-SIC pre-rollups, FRED economic
series, news, press releases. Future inclusion of any deferred component
requires a chartered hypothesis cite and a new LOCK amendment. **K31
subscription gate cleared at am-1 drafting** — Intrinio MCP probe
`get_standardized_financials("AAPL-income_statement-2023-FY")` returned HTTP
200 on 2026-06-23; K31 was recorded in §14.5 status log but **not migrated**
to §14.2.

**§7.11.c — Sector-allowlist YAML (binding).** `data/static/intrinio_sector_allowlist.yml`
(`taxonomy_version: 1`) pins the four allowlists used by gate enforcement:
`financials_industry_categories = [Banking, Insurance, Trading]`;
`real_estate_membership` predicate `industry_group == "REIT" OR
legacy_industry_category == "Real Estate"`; `financials_ticker_whitelist =
[V, MA, PYPL, SPGI]` (K32-W operator-judgment); `intentional_exclusions =
[UNH]`. YAML self-pin: `pinned_at_commit: 67d843f` (recorded in commit
`69dc88d`). YAML sha256 `96009a05…0af9c3fb9b3` recorded in manifest entry 149.
The YAML is an operator-PR-only artifact: each amendment bumps
`taxonomy_version` (K32 — §14.2).

**§7.11.d — Ingest order (binding, gate-enforced).** Amendment-001 inserted
Security Master into the LOCK-043 sequencing chain and re-pinned the order
at the `query_intrinio` gate level:

1. Stocks (substrate-ready post LOCK-043).
2. Security Master (universe filter + K26 resolution + K19 enumeration).
3. Index series (correlation-gate factors: VIX / SPX / VVIX / SKEW).
4. `compute_regime_state.py` first cycle (writes `agents/regime/state.json`).
5. First Q-B equity-only charter under LOCK-040 + LOCK-042.
6. Options (pre-filtered universe; activates `optionable_liquid` predicate per D35).
7. Fundamentals (selective scope per §7.11.b).

A hypothesis file that imports `query_intrinio_options` before step 2's first
snapshot lands, or `query_intrinio_fundamentals` before step 2 lands, fails
the lint. Deviation requires a §14.5 status-log entry citing rationale.

**§7.11.e — Sole-writers added to §7.6 by amendment-001:** see the three new
rows in the §7.6 table above (`security_master/`, `fundamentals/`, and the
sector-allowlist YAML).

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

# §8 — Per-Strategy Live Ladder (L1–L6)

**Status:** L1–L6 stack is **unbuilt**. Only the broker adapter (L4 foothold) exists. Sequence below is the ratification + build order; nothing executes for any strategy until the umbrella LOCK-029 + the per-rung sub-LOCKs are ratified.

---

## 8.1 What "the ladder" is

The ladder is the **fixed pipeline every strategy traverses on every event** once it has cleared the §5 advancement gate. It is not optional, not per-strategy custom, and not LLM-mediated. Every rung is deterministic Python in `src/optionsr/agents/broker/` (umbrella name; the directory already exists). The same six rungs apply to equities-only and options strategies — options just carry multi-leg `OrderSpec` payloads through the same code path.

A strategy "going live" means: a strategy id is added to the ladder's allow-list. Nothing else changes in the ladder.

---

## 8.2 The six rungs

| Rung | Name | Owns | Authority |
|---|---|---|---|
| **L1** | Intent | Reads strategy's last gate-approved feature card → emits `AgentOutput` containing a candidate `OrderSpec` (no sizing, no risk check yet). | deterministic |
| **L2** | Sizing | Applies strategy charter's position-sizing rule to the candidate. Fills `OrderSpec.quantity`. | deterministic |
| **L3** | Risk | Hard-checks the sized order against portfolio + per-strategy + per-symbol limits. Pass → forward. Fail → reject with reason; logged but **never** rewritten. | deterministic |
| **L4** | Execution | Submits via `TastytradeAdapter` (cert sandbox) or `AlpacaAdapter` (paper). Returns `OrderResult`. **No live-order path exists.** | deterministic |
| **L5** | Reconciliation | Matches `OrderResult` + subsequent `AccountEvent` stream against the strategy's expected fill. Persists a reconciliation record. | deterministic |
| **L6** | Monitor | Watches the open position against HARD-tier exit conditions from the strategy charter (stop, expiry, drawdown). Emits exit `OrderSpec` back into L1. | deterministic (HARD-tier rules only) |

**Key boundaries:**
- **No LLM anywhere on the ladder.** Quant Army research, LLM advisory, and operator UX live entirely upstream of L1 (in research) and outside the ladder. The Monitor SOFT-tier (which can be LLM-advisory under LOCK-038 → folded into LOCK-040) is not L6; it is a separate observer that produces operator alerts, not orders.
- **Risk (L3) cannot rewrite an order.** It approves or rejects. Rewriting orders is a research-side activity — the next event re-enters at L1.
- **Reconciliation (L5) is the single source of truth for "what we own."** Strategy code reads positions from the reconciliation store, never from the broker directly.
- **Monitor (L6) only emits HARD-tier exits.** SOFT-tier signals (regime change, drift, IC decay) go to the operator, not the ladder.

---

## 8.3 What exists today

| Rung | Status | Path |
|---|---|---|
| L1 | unbuilt | — |
| L2 | unbuilt | — |
| L3 | unbuilt; `agents/broker/risk.py` is the planned home but is **empty** | — |
| L4 | **partial: cert adapter exists** | `src/optionsr/agents/broker/tastytrade_adapter.py` (LOCK-028) |
| L4 | unbuilt: Alpaca paper adapter | — |
| L5 | unbuilt | — |
| L6 | unbuilt | — |

Contracts the ladder will use are **already typed and frozen** in `src/optionsr/contracts.py` (LOCK-003): `OrderSpec`, `OrderLeg`, `OrderResult`, `Quote`, `AccountEvent`, `BrokerAdapter`. The ladder is plumbing through pre-existing contracts, not new contract design.

---

## 8.4 Ratification order

The umbrella **LOCK-029** ratifies the L1–L6 shape, the deterministic-forever authority class, the asset classes (equities + multi-leg equity options spreads + cash-settled European index options), and the "no strategy trades until ratified" rule. It is thin (~50 lines) and options-aware from day 1.

Each rung gets its own sub-LOCK before that rung's code is written:

| Order | Sub-LOCK | Covers |
|---|---|---|
| 1 | LOCK-029 (umbrella) | L1–L6 shape, authority class, asset classes |
| 2 | LOCK-029.L3 | Risk rung — limits, rejection semantics, audit |
| 3 | LOCK-029.L4 | Execution rung — adapter contract reaffirm, cert-sandbox boundary |
| 4 | LOCK-029.L5 | Reconciliation rung — store schema, idempotency, position-of-truth rule |
| 5 | LOCK-029.L6 | Monitor HARD-tier rung — exit-only authority, no SOFT mixing |

L1 (Intent) and L2 (Sizing) are thin enough to ride under the umbrella without sub-LOCKs; their behaviour is fully specified by the strategy's gate-approved feature card + charter sizing rule.

---

## 8.5 First trip down the ladder

The first strategy to traverse L1→L5 end-to-end will be **equity-only on Massive bars**, in tastytrade cert. Options-bearing strategies are blocked until **LOCK-043** (data substrate restatement after Massive options + indices land). The ladder code does not change between the equity-only first run and the first options run — only the strategy's `OrderSpec.legs` content changes from one leg to multi-leg.

---

## 8.6 Open questions deferred to the umbrella draft

1. Where does the reconciliation store live? (sqlite at `agents/broker/state.db` is the leading candidate; not decided.)
2. Does L6 own the exit-`OrderSpec` re-entry into L1, or does it write to an exit queue the orchestrator polls?
3. How does the ladder receive market-data ticks for L6 — pull from the same store research uses, or its own thin live feed?

These are LOCK-029-draft-time decisions, not master-plan-time.

---

# §9 — System State Today (USER EDIT POINT)

**Snapshot date:** 2026-06-21
**Source:** `CharlesC63/optionsrr` @ `main` (HEAD `09b95ac` 2026-06-20)
**Purpose:** This is the section the operator edits when reality diverges from the plan. Everything below is a factual claim; flag anything wrong before §10.

---

## 9.1 Data substrate

| Item | State |
|---|---|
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
| ORATS open gap | `orats-summaries-2025-05-06` (2025-05-01 → 2025-06-30) — left as historical artifact |
| `config/universe.yaml` (LOCK-009 v1, 113 tickers) | **dormant**, hash-pinned for ledger continuity, not used by live work |
| `config/universe_v2.yaml` (LOCK-009-v2, 143+25) | **dormant**, hash-pinned, not used |
| Active universe | predicate-only (Charter §6: Optionable, Price≥$10, Liquid, W 20-60) |

---

## 9.2 Strategies in the repo

**There are no live strategies.** No strategy has cleared the §5 advancement gate, and none is wired into a (non-existent) L1–L6 ladder. The only strategy directory that ever held code, `strategy_005_vrp_ic_index`, was deprecated under LOCK-026 — it did not work, and the data underneath it was incomplete; it is treated as archaeology and not as a live or pending strategy.

Strategy charters drafted under LOCK-034 (`feature_registry/strategy_charter_v2/`) are spec-only — no code, no gate run, no live status.

---

## 9.3 The L1–L6 ladder

| Rung | State | Path |
|---|---|---|
| L1 Intent | unbuilt | — |
| L2 Sizing | unbuilt | — |
| L3 Risk | unbuilt (planned: `agents/broker/risk.py`, currently empty) | — |
| L4 Execution (tastytrade cert) | partial: adapter exists | `src/optionsr/agents/broker/tastytrade_adapter.py` (LOCK-028) |
| L4 Execution (Alpaca paper) | unbuilt | — |
| L5 Reconciliation | unbuilt | — |
| L6 Monitor HARD-tier | unbuilt | — |

Contracts (`OrderSpec`, `OrderLeg`, `OrderResult`, `Quote`, `AccountEvent`, `BrokerAdapter`) are typed and frozen in `src/optionsr/contracts.py` under LOCK-003.

---

## 9.4 Gate

| Item | State |
|---|---|
| Router | `src/optionsr/agents/research/gate.py` (89 lines) |
| Canonical helpers | `src/optionsr/lib/afml/gates.py` (603 lines) |
| Thresholds | `SHIP_AUC_MIN=0.55`, `SHIP_PATH_IC_MIN=0.04`, `SHIP_DSR_MIN=0.95`, `SHIP_SHARPE_MIN=1.0` |
| Verdicts | ADVANCE / FAIL / UNDERPOWERED |
| Advance rule | `advanced=True` ⇔ Stage-B ADVANCE AND delta1 SURVIVE |
| Wilson use | one-sided upper bound, conf=0.80, governs `paper_protocol_kill` only (not the main Gate) |

---

## 9.5 Quant Army

| Item | State |
|---|---|
| Charter v1.1 | drafted in workspace (`OptionsRR_QuantArmyCharter.md`); **not yet committed to repo** |
| Per-quant charter rule | queued as LOCK-040 (folds LOCK-038) |
| Army infrastructure | queued as LOCK-041 |
| Guild-authored research retirement | queued as LOCK-042 |
| Status | zero quants instantiated; framework only |

---

## 9.6 LOCK ledger

| Item | State |
|---|---|
| Ratified | LOCK-001 through LOCK-036, **34 LOCKs** (LOCK-021 and LOCK-033 reserved/unused) |
| Manifest | `optionsr_logs/decisions/lock_manifest.txt` |
| Unwritten umbrella | LOCK-029 (deterministic broker stack) — options-aware from day 1, ~50 lines |
| Queued | LOCK-040, LOCK-041, LOCK-042, LOCK-043 |
| LOCK-043 trigger | ratify when Massive options + indices land; data-substrate restatement only; does NOT modify LOCK-029 |

---

## 9.7 Broker stack

| Item | State |
|---|---|
| tastytrade cert sandbox adapter | built (LOCK-028) |
| Live-order path | **does not exist** anywhere in the codebase (hard-asserted in adapter) |
| Alpaca paper adapter | not started |
| IB / `ib_async` | retired under LOCK-028 |
| Unusual Whales | retired/dormant |

---

## 9.8 Repo housekeeping (last 24h)

Recent commits (HEAD-first):
- `09b95ac` 2026-06-20 chore(cleanup-fix): finish incomplete archive moves
- `9aa9407` 2026-06-20 chore(cleanup-B): prune 33+ stale worktrees; journal cleanup to PROGRESS
- `dc934bb` 2026-06-20 chore(cleanup-D1): consolidate master-plan pointer
- `ab06099` 2026-06-20 chore(cleanup-A): archive 6 stale top-level docs + refresh README status
- `8ab2ceb` 2026-06-20 Merge pull request #165 from CharlesC63/pr/massive-bars-lake

Last substantive code merge: PR #165 (Massive bars lake) on 2026-06-20.

---

## 9.9 What can actually run today

| Capability | Today |
|---|---|
| Pull historical equity bars from Massive lake | ✅ |
| Run AFML feature engineering on those bars | ✅ |
| Score a strategy through the §5 advancement gate | ✅ |
| Persist gate verdicts + audit artifacts | ✅ |
| Trade anything (paper or cert) | ❌ — no L1–L6 stack |
| Touch options anywhere | ❌ — no options data, no options strategy code |
| Run a Quant Army cycle | ❌ — no army instantiated |
| Live regime classifier serve | partial — `regime.py` exists in agents, output not wired to anything trading-shaped |

---

## 9.10 USER EDITS

> *(blank — write corrections, additions, or "this is wrong because…" here. Anything that survives review enters §14 as Known Debt.)*

---

# §10 — Right Now (Dispatch)

**Purpose:** the single next move, its predecessors, and what is intentionally not next.

**Status as of 2026-06-23:** Phase A ✅ done · Phase B ✅ done (LOCK-029 umbrella + amendment-1 ratified, all sub-LOCKs covered) · Phase C in progress (L1/L2/L4/L5 merged; L3 Risk and L6 Monitor remain).

---

## 10.1 The next move

**Dispatch Wave β — L3 Risk + L6 Monitor HARD.**

Why this and not anything else:
- Wave α (#168 L1 / #169 L2 / #170 L5) and PR #167 L4 are merged into `main`. The deterministic ladder is now four-of-six rungs built. L3 and L6 are the last two structural rungs before the first equity-only strategy can trip end-to-end against tastytrade cert.
- L3 Risk consumes L2's sized `OrderSpec` and is the gate between sizing and execution. It must approve-or-reject; never rewrite (D17).
- L6 Monitor HARD consumes L4 (execution) and L5 (reconciliation) and is the post-trade kill arm. SOFT-tier signals route to the operator outside the ladder (D19).
- Both rungs are parallel-eligible under LOCK-029 amendment-1 §A11 because they consume already-merged contracts.

After Wave β merges, Phase C exit criterion (30 consecutive cert-sandbox days with L5 drift = 0) becomes runnable.

---

## 10.2 What must precede Wave β

Nothing further in ratification. LOCK-029 amendment-1 (ratified) provides the full ladder contract surface for L3 and L6. The remaining work is the Lead prompts and the PRs.

---

## 10.3 The strict sequence from here

1. **Dispatch Wave β** — draft PR-L3-Risk-001 and PR-L6-Monitor-001 Lead prompts; spawn lead-runtime quants in parallel worktrees per LOCK-041.
2. **Adversarial review + squash-merge** Wave β PRs.
3. **Draft LOCK-043** (platform regime service / data substrate restatement). Trigger is internal infra readiness, not the Massive options purchase.
4. **Charter and gate-approve one equity-only strategy** through the Quant Army path (LOCK-040 + LOCK-042).
5. **Wire approved strategy into the ladder allow-list** (L1 strategy allowlist scaffolding from #168 is the load point).
6. **Trip end-to-end against tastytrade cert sandbox** → Phase C exit clock starts (30 trading days, L5 drift = 0).
7. **Massive options + indices purchase** (operator decision, not pre-committed) → Phase D entry.
8. **First options strategy** buildable on the same L1–L6 ladder (no ladder code changes; LOCK-029 is options-aware).

No step can be reordered without re-justifying the dependency in writing.

**Already-done sequence (carried for ledger continuity):** LOCK-040 → LOCK-041 → LOCK-042 → LOCK-029 umbrella → LOCK-029 amendment-1 → PR #167 L4 → PR #170 L5 → PR #168 L1 → PR #169 L2.

---

## 10.4 What is explicitly NOT next

- Writing a new strategy ahead of Wave β. (No L3/L6 = no end-to-end ladder; charter work without the ladder is debt.)
- Touching the dormant ORATS bucket or the dormant universe YAMLs. (Hash-pinned for ledger continuity, otherwise inert.)
- Purchasing Massive options data. (Phase D trigger; first equity-only ladder trip happens first.)
- Re-touching the gate (`gate.py`). (Settled under LOCK-031 and LOCK-035.)
- Adding rungs beyond L6. (Portfolio-level risk is post-Phase-D per §12.7.)
- Live trading. (Out of scope for master plan v2 per D29.)

---

## 10.5 First check after Wave β merges

Open question to resolve before the first equity-only strategy enters the gate: **which equity-only strategy gets the first cert-sandbox trip?** The master plan v2 does not pre-commit to a strategy choice; the decision belongs to the chartered quant authority under LOCK-040 + LOCK-042.

---

# §11 — Operator Runbook

**Purpose:** the day-to-day rhythm at Charles's terminal. Not a checklist — a description of how a working day is structured today (research-only era) and how that rhythm changes when the L1–L6 ladder lights up.

---

## 11.1 Today's daily rhythm (no live trading)

| Phase | What happens | Where |
|---|---|---|
| Start | Read `CLAUDE.md` session-start brief; read three newest `optionsr_logs/decisions/LOCK-*.md`; summarise current/paper/research status in 3 sentences. | terminal |
| Pull | Refresh Massive bars lake to latest close: `scripts/backfill_massive.py` (sole writer; LOCK-014). | S3 |
| Research | Work a single research thread (charter draft, gate run, AFML pipeline component, regime study). One thread per session. | local repo |
| Persist | Audit artifacts → `optionsr_logs/audits/`; memos → `optionsr_logs/memos/`; board reports → `optionsr_logs/board_reports/`; gate verdict JSONs → `optionsr_logs/strategy_*/`. | local repo |
| Ratify | If the day produced a decision: write `optionsr_logs/decisions/LOCK-NN.md`, append to `lock_manifest.txt`, commit. | local repo |
| Close | `git status` clean. PROGRESS journal updated. No dangling worktrees (LOCK-034 housekeeping rule). | terminal |

**Cadence rule:** one LOCK per day is the ceiling, not the floor. Most days produce zero LOCKs and only audits.

---

## 11.2 The five guardrails the runbook enforces

| Guardrail | Mechanism | Where it lives |
|---|---|---|
| No AI co-authorship trailers or generated-by signature lines on commits | pre-commit / hook | local |
| `.claude/hooks/ship-rule-check.sh` blocks the 8-letter word starting with "promo" — use "advancement gate" or "LOCK-N gate" | hook | `.claude/hooks/` |
| Strategy-roster changes require a LOCK | `.claude/hooks/charter-immutable.sh` | `.claude/hooks/` |
| Guild allow/deny enforced on every PR | `.claude/hooks/guild-check.sh` | `.claude/hooks/` |
| PROGRESS journal required on every session-end | `.claude/hooks/progress-required.sh` | `.claude/hooks/` |

These are the rails. They are not negotiable per session.

---

## 11.3 The two repos of truth

| Repo | Role |
|---|---|
| `CharlesC63/optionsrr` @ `main` | the canonical state. Everything binding lives here. |
| `~/Documents/Projects/optionsrr/` (local) | the working copy. Code edits happen here, push to remote when ready. |

Anything not in either (workspace files, scratchpads, agent context) is by definition not binding. The master plan v2 sections in `/home/user/workspace/` become binding only when committed into the repo (likely under `docs/master_plan/`) after §14 sign-off.

---

## 11.4 How the rhythm changes when the L1–L6 ladder lights up

When the first strategy clears the §5 gate and LOCK-029 + sub-LOCKs are ratified:

| Phase | New activity |
|---|---|
| Pre-market (≈08:30 ET) | L1 emits intents for the day's allow-listed strategies; L2 sizes them; L3 risk-checks. Operator reviews the resulting `OrderSpec` list in cert sandbox. |
| Open | L4 submits to tastytrade cert sandbox. L5 begins reconciliation against `AccountEvent` stream. |
| Intraday | L6 monitors HARD-tier exits. Operator monitors SOFT-tier alerts (separate channel, never the ladder). |
| Close | L5 final reconciliation. Daily P&L attribution memo written to `optionsr_logs/daily/`. |
| End of day | Same as 11.1 (research, persist, ratify, close). |

The research-day rhythm in 11.1 does not go away when trading lights up — it runs **alongside** the trading day, because the Quant Army keeps producing research while strategies run.

---

## 11.5 What the operator never does

- Edit a strategy mid-trade. Strategy code is read-only between gate-approval and the next preregistration cycle.
- Pull positions from the broker directly. Always via L5's reconciliation store.
- Bypass `ship-rule-check.sh`. The 8-letter word is gone from the vocabulary.
- Use IB / `ib_async` / `ib_insync`. Retired under LOCK-028.
- Introduce Polygon or ThetaData. ORATS is dormant but the substitution rule (ORATS for options, Massive for bars) stands.
- Trade live. There is no live-order path in the codebase. tastytrade cert + Alpaca paper only.

---

## 11.6 Recovery paths

| Incident | First action |
|---|---|
| Bars lake out of date | Re-run `scripts/backfill_massive.py`. Fail loudly if the writer reports a partition skew. |
| Gate verdict looks wrong | Re-run with the same seed under `scripts/strategy_*/run_*_gate.py`; diff verdict JSONs. Never edit `lib/afml/gates.py` for a single anomaly. |
| Reconciliation drift | Halt the affected strategy via the kill-switch (LOCK-029 sub-LOCK L5). Reconcile manually against tastytrade cert. Do not resume until L5 store and broker state match exactly. |
| Hook failure on commit | Read the hook output. Fix the violation. Do not bypass with `--no-verify`. |
| LOCK manifest disagrees with decisions dir | The decisions dir is truth; the manifest is rebuilt from it. |

---

## 11.7 The single ritual

End of every working session, three lines in PROGRESS:
1. What I did.
2. What I decided (LOCKs written, or "none").
3. What is next.

If those three lines cannot be written honestly, the session was unproductive — name it as such and stop.

---

# §12 — Four-Phase Roadmap

**Purpose:** the longer arc. §10 dispatches the next move; §12 names the four phases the project moves through and what event ends each.

Phase boundaries are **events**, not calendar dates. A phase ends when its exit criterion fires, not when a quarter does.

---

## 12.1 Phase A — Authority foundation

**Where we are now.**

| Item | State |
|---|---|
| Goal | Bind the research authority model so quants can be instantiated and their output is governed. |
| Entry | LOCK-036 ratified (current state). |
| Work | Ratify LOCK-040 (per-quant charter, folds LOCK-038) → LOCK-041 (Army infra) → LOCK-042 (retire guild-authored research). |
| Code touched | Charter v1.1 → repo. No agent code yet. |
| Exit criterion | LOCK-042 ratified AND first instantiated quant has produced a memo through the new path. |

Phase A is short, paperwork-heavy, and entirely about ratification. Nothing trades.

---

## 12.2 Phase B — Deterministic stack ratification

**Builds the ladder authority without writing ladder code.**

| Item | State |
|---|---|
| Entry | Phase A exit. |
| Work | Ratify LOCK-029 umbrella (~50 lines, options-aware) → LOCK-029.L3 → LOCK-029.L4 → LOCK-029.L5 → LOCK-029.L6. |
| Code touched | Adds the LOCK records and any tiny supporting docs. Still no L1–L6 implementation. |
| Exit criterion | All five sub-LOCKs ratified AND `agents/broker/risk.py` is non-empty as the first thin implementation that proves the L3 contract. |

Phase B intentionally separates **deciding the shape** from **writing the code**. The shape is the harder problem.

---

## 12.3 Phase C — First equity trip

**The ladder runs end-to-end for one equity-only strategy in tastytrade cert sandbox.**

| Item | State |
|---|---|
| Entry | Phase B exit. |
| Work | Implement L1 → L2 → L3 → L4 → L5 → L6 in `agents/broker/` rung by rung. Charter and gate-approve one equity-only strategy. Wire it into the ladder allow-list. Trip end-to-end against tastytrade cert. |
| Code touched | `agents/broker/{intent,sizing,risk,execution,reconcile,monitor}.py`; one strategy directory under `src/optionsr/strategies/`. |
| Exit criterion | One equity-only strategy completes 30 consecutive trading days of cert-sandbox operation with L5 reconciliation drift = 0 AND L6 HARD-tier behaving as charter specifies. |

Phase C is the **first time the project actually trades** — even though it's cert sandbox with no money. The discipline-test is reconciliation drift staying at zero, not P&L.

---

## 12.4 Phase D — Options era

**Options data arrives, options strategies become buildable.**

| Item | State |
|---|---|
| Entry | Phase C exit AND Massive options + indices purchase complete AND data ingested. |
| Work | Ratify LOCK-043 (data substrate restatement only; LOCK-029 already covers options). Build the options ingestion path. Charter and gate-approve the first options strategy. Trip it through the same L1–L6 (no ladder code changes — just multi-leg `OrderSpec`). |
| Code touched | Options ingestion scripts; first options strategy directory. Ladder code is **untouched** because LOCK-029 was options-aware from day 1. |
| Exit criterion | One multi-leg options strategy completes 30 consecutive trading days of cert-sandbox operation with L5 reconciliation drift = 0. |

Phase D ends the four-phase roadmap. Beyond Phase D is the **multi-strategy / paper-money / Alpaca paper / live-conversation era**, which is out of scope for this master plan v2 and will get its own document.

---

## 12.5 Phase-to-LOCK map

| Phase | LOCKs ratified inside this phase |
|---|---|
| A | LOCK-040, LOCK-041, LOCK-042 |
| B | LOCK-029 (umbrella) + LOCK-029.L3, L4, L5, L6 |
| C | (no new LOCKs strictly required; sub-LOCK amendments allowed) |
| D | LOCK-043 |

---

## 12.6 Phase invariants (true in every phase)

- No live-order path in the codebase.
- ORATS bucket dormant. Massive bars lake is the sole live data source until Phase D.
- Strategy 005 is archaeology, not revived.
- Universe is predicate-defined only (Charter §6); the `universe*.yaml` files stay dormant.
- One LOCK per day ceiling. No silent roster changes.

---

## 12.7 What this roadmap does NOT cover

- **Live trading.** No phase in this document leads to real money. The crossing from cert/paper to live is a separate decision under a future LOCK, deliberately not pre-committed.
- **Discretionary-support branch** (`docs/architecture/discretionary_support.md`). Read-only, recommendations-only; runs in parallel to all four phases on its own cadence.
- **Multi-strategy concurrency.** Phase C and Phase D each prove **one** strategy. Concurrency design is post-D.
- **Portfolio-level risk** (cross-strategy correlation, factor exposure caps). Folded into L3 for now; will need its own rung when concurrent strategies arrive.

---

## 12.8 Live status (append-only progress log)

**Updated 2026-06-23 23:00 ET. `main` HEAD = `535539e`. Manifest = 147 entries.**

| Phase | State | Evidence |
|---|---|---|
| A — Authority foundation | ✅ **DONE** | LOCK-040 ratified (`e181fae`); LOCK-041 ratified (`0fe55d2`); LOCK-042 ratified (`28eb789`). First instantiated quant produced LOCK-040 amendment-1 memo (`82ee25a`). |
| B — Deterministic stack ratification | ✅ **DONE** | LOCK-029 ratified (`0b94866`); LOCK-029 amendment-1 ratified (`f9d0ebd`); covers L1–L6 contracts including the per-quant-charter umbrella structure. Sub-LOCKs L3/L4/L5/L6 are folded into the umbrella + amendment-1 rather than separate records. |
| C — First equity trip | 🟡 **IN PROGRESS** | 4-of-6 rungs merged: PR #167 L4 Alpaca (`abaf3da`), PR #170 L5 state.db (`06d2be7`), PR #168 L1 Intent (`8b930d4`), PR #169 L2 Sizing (`535539e`). Remaining: L3 Risk + L6 Monitor HARD (Wave β). |
| D — Options era | ⏸️ **NOT STARTED** | Entry blocked on Phase C exit + Massive options purchase event. |

### Wave α merge record (2026-06-23)

| PR | Lead | Merge SHA | Merged at (UTC) |
|---|---|---|---|
| #170 | L5 state.db schema + sole-writer + read-only reader | `06d2be7` | 2026-06-23T03:06Z |
| #168 | L1 Intent node + strategy allowlist scaffolding | `8b930d4` | 2026-06-23T03:12Z |
| #169 | L2 Sizing node + canonical sizing rules | `535539e` | 2026-06-23T03:27Z |

Adversarial review completed prior to merge. No blocking findings; L5 caught and fixed a `parents[3]` path bug from its own handoff. L2 hardened beyond spec (finite-Decimal validation, malformed JSON/YAML guards).

### Wave β — next dispatch

- **PR-L3-Risk-001** — consumes L2 sized `OrderSpec`; approve-or-reject only (D17).
- **PR-L6-Monitor-001** — consumes L4 execution + L5 reconciliation; HARD-tier exits only (D19).
- Both parallel-eligible per LOCK-029 amendment-1 §A11.

---

# §13 — Open Empirical Questions

**Purpose:** the list of questions where we currently have a stance but **no evidence** — the things data must answer before the corresponding LOCK can move from "ratified" to "validated." Every item here is something an honest critic would press on.

Each question has: a **claim** (what the plan currently assumes), a **test** (what would resolve it), and a **status** (where the answer comes from).

---

## 13.1 Gate calibration

**Claim:** the four-metric ship rule (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, Sharpe > 1.0) admits real strategies and rejects noise.
**Test:** Run the gate against (a) a known-positive synthetic strategy with planted edge, (b) random-label permutations of a real feature set, (c) a known-failed strategy (Strategy 005 archaeology). Verdict distribution must separate cleanly.
**Status:** untested as a calibration battery. Strategy 005's failed verdict is anecdotal, not a calibration point. **Open.**

## 13.2 Reconciliation drift = 0 as Phase C exit

**Claim:** zero L5 reconciliation drift over 30 consecutive trading days is achievable and meaningful.
**Test:** Phase C itself. If drift hits 0 only after manual intervention, the bar is wrong; if drift is non-zero but bounded, we need a tolerance threshold instead of "= 0."
**Status:** unknown until L5 exists. **Open.**

## 13.3 Wilson confidence in paper-protocol kill

**Claim:** one-sided Wilson upper bound at conf=0.80 is the right kill threshold for paper-protocol failures.
**Test:** Backtest the kill rule against historical hypothetical paper sequences (synthesized from gate-passed strategies that subsequently underperformed in held-out periods). Measure false-kill rate vs miss-bad-strategy rate.
**Status:** the threshold is inherited, not derived. **Open.**

## 13.4 W window length

**Claim:** W ∈ [20, 60] with default 21 is sufficient for the liquidity predicate.
**Test:** Compute `optionable_liquid` membership at W ∈ {20, 21, 30, 42, 60} over the full Massive history. Measure membership stability and turnover. If turnover at W=21 is high, the default should move.
**Status:** Massive bars cover this today. Has not been run. **Open, runnable now.**

## 13.5 LLM authority boundary (LOCK-038 → LOCK-040)

**Claim:** LLMs are advisory-only on the SOFT-tier and have zero authority on the ladder.
**Test:** Audit every code path that could let an LLM-generated artifact become an `OrderSpec` field. The boundary is verified by the absence of such paths, not the presence of a rule.
**Status:** rule exists, audit does not. **Open.**

## 13.6 Quant Army worktree/branch/fork question

**Claim:** an instantiated quant can be given an isolated working area without polluting `main`.
**Test:** LOCK-041 will pick one of {worktree, branch, fork}. The choice has consequences for how memos are reviewed and committed. The right answer depends on whether quants are short-lived (worktree) or long-lived with their own history (branch/fork).
**Status:** the master plan does not pre-commit. **Open, blocks LOCK-041 drafting.**

## 13.7 Reconciliation store location

**Claim:** sqlite at `agents/broker/state.db` is sufficient for L5.
**Test:** sqlite is fine for one strategy, one account. The boundary case is multi-strategy concurrent writes. If LOCK-029.L5 is single-writer, sqlite is correct; if multi-writer, it is not.
**Status:** undecided at master-plan time; LOCK-029.L5 drafting decides. **Open.**

## 13.8 L6 exit re-entry mechanism

**Claim:** L6 HARD-tier exits re-enter the ladder at L1 as new `OrderSpec` events.
**Test:** Alternative is a dedicated exit queue the orchestrator polls. The L1 re-entry path is conceptually cleaner; the exit queue may be operationally safer (exits cannot be starved by new intents). Decision is LOCK-029.L6's.
**Status:** undecided. **Open.**

## 13.9 Equity-only first-strategy edge

**Claim:** at least one equity-only strategy on Massive bars can clear the §5 gate.
**Test:** any equity-only strategy chartered post-Phase-A goes through the gate. If repeated attempts fail UNDERPOWERED, the gate calibration question (§13.1) becomes urgent; if they FAIL on metrics, the strategy ideas are bad and the Quant Army's job is harder than the plan assumes.
**Status:** unknown. **Open — blocks Phase C exit if unanswerable.**

## 13.10 Options edge claim

**Claim:** options strategies (especially multi-leg, cash-settled European index) are where the real edge lives, justifying the entire build.
**Test:** Phase D. The four-phase roadmap is a bet that options edge is real and accessible to retail-scale capital. If Phase D produces zero gate-cleared options strategies, the thesis fails and the project is an expensive equity-trading framework.
**Status:** unprovable until Phase D. **Open — the bet of the whole project.**

## 13.11 30-day cert-sandbox criterion

**Claim:** 30 consecutive trading days of zero-drift cert-sandbox operation is enough evidence to advance to the next phase.
**Test:** Operational. 30 is conventional; if drift events cluster at month boundaries (option expiries, dividend events, corporate actions), 30 may be insufficient. Some shops use 60 or 90.
**Status:** chosen, not justified. **Open.**

## 13.12 Cost of being deterministic-forever

**Claim:** keeping the ladder deterministic forever (no LLM anywhere on L1–L6) is the right architectural call.
**Test:** if a strategy idea requires LLM-mediated reasoning at trade time (e.g., parsing earnings transcripts), the deterministic boundary forces the LLM upstream into research and the strategy must encode its reasoning into deterministic features. This may be impossible for some ideas. We will find out which.
**Status:** the architectural call stands. Whether it leaves edge on the table is **open.**

---

## 13.13 What is NOT open

For clarity, the following are settled and not on this list:

- The four-metric ship rule's **operationalization** (LOCK-027). Whether it's the right rule is §13.1; how it's computed is settled.
- The L1–L6 shape. It's deterministic-forever, six rungs, options-aware from LOCK-029 day 1. The shape is closed; the implementation details inside each rung are §13.6–§13.8.
- ORATS dormant, Massive bars active, Polygon/ThetaData prohibited. Closed.
- IB / `ib_async` retirement. Closed.
- tastytrade cert + Alpaca paper as the only execution surfaces until a future LOCK opens live. Closed.
- Strategy 005 deprecated, no revival. Closed.
- The `universe*.yaml` files dormant, predicate-only universe live. Closed.

---

## 13.14 How a question moves off this list

A question is resolved when:
1. **Evidence exists** (a backtest, an audit report, a Phase C/D operational result), AND
2. **The evidence is durable** (artifact under `optionsr_logs/`, hash-referenced from a LOCK), AND
3. **A LOCK either ratifies the answer or amends a prior LOCK to reflect it.**

A question without evidence cannot be closed by argument alone, no matter how confident the argument.

---

# §14 — Decision Log + Known Debt

**Purpose:** every binding choice this master plan v2 makes, and every piece of debt we are knowingly taking on. After sign-off, anything in §14.1 is closed; anything in §14.2 is named, owned, and tracked.

---

## 14.1 Decision Log — what this master plan settles

Each row: the decision, the section that justifies it, and whether it is new in v2 or carried from v1.

| # | Decision | Justified in | v1/v2 |
|---|---|---|---|
| D01 | Thesis is autonomous quantitative options hedge fund with deterministic ladder + chartered research authority. | §1 | carry |
| D02 | Two architectural views: 2a Research/Approve (Quant Army), 2b Live (L1–L6 stack). | §2 | new |
| D03 | Four sub-guilds (Quant Army runtime research, deterministic, hybrid, LLM-advisory, operator). | §4 | new |
| D04 | 12-6-9 (12 sleeves / 6 signals / 9 indicators) is **retired**. No replacement catalog. | §4 | new |
| D05 | Advancement gate: AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, Sharpe > 1.0; verdicts ADVANCE/FAIL/UNDERPOWERED; advanced=True ⇔ Stage-B ADVANCE AND delta1 SURVIVE. | §5 | carry |
| D06 | Wilson upper bound (conf=0.80) governs paper_protocol_kill only, not the main gate. | §5 | clarify |
| D07 | LOCK ledger is 34-ratified (LOCK-001..LOCK-036, LOCK-021 + LOCK-033 reserved). | §6 | carry |
| D08 | LOCK-029 is a thin (~50 line) umbrella, options-aware from day 1, with sub-LOCKs for L3/L4/L5/L6. | §6, §8 | new |
| D09 | LOCK-038 (LLM authority boundary) is **folded into LOCK-040**. | §6 | new |
| D10 | LOCK-040 / LOCK-041 / LOCK-042 / LOCK-043 are queued and named. | §6 | new |
| D11 | Massive bars lake (`s3://optionsrr-massive-bars-569016464204`) is the sanctioned live-trading data source; subscription paused 2026-06-23, bucket dormant pending operator resubscription. Hash-pinned for ledger continuity. Reactivation requires only a §14.5 status-log entry. *(Amended by LOCK-043 ratification 2026-06-23.)* | §7, LOCK-043 §D | carry-amend |
| D12 | ORATS bucket is dormant; subscription canceled; data not live but not deleted. Dormancy-and-preservation doctrine extended symmetrically to Massive via LOCK-043. | §7, LOCK-043 §D | carry-extend |
| D13 | Universe is **predicate-defined only**: Optionable AND Price≥$10 AND Liquid (W 20-60, default 21). | §7 | new |
| D14 | `config/universe.yaml` and `config/universe_v2.yaml` are dormant; hash-pinned for ledger continuity. | §7 | new |
| D15 | Six-rung ladder: L1 Intent / L2 Sizing / L3 Risk / L4 Execution / L5 Reconciliation / L6 Monitor HARD. | §8 | carry-formalize |
| D16 | Ladder is deterministic forever. No LLM on any rung. | §8 | carry-formalize |
| D17 | L3 risk approves or rejects; never rewrites orders. | §8 | new |
| D18 | L5 reconciliation store is the single source of truth for positions; strategies never read positions from the broker. | §8 | new |
| D19 | L6 emits HARD-tier exits only; SOFT-tier signals route to the operator outside the ladder. | §8 | new |
| D20 | No live-order path exists in the codebase; tastytrade cert + Alpaca paper are the only execution surfaces. | §9, §11 | carry |
| D21 | Strategy 005 is deprecated (LOCK-026) — did not work, data incomplete. No revival. Archaeology only. | §9 | new (acknowledged) |
| D22 | There are zero live strategies. | §9 | new (acknowledged) |
| D23 | Next dispatch action is LOCK-040. | §10 | new |
| D24 | Four phases: A Authority → B Stack ratification → C First equity trip → D Options era. | §12 | new |
| D25 | Phase exit criterion (Phase C and D): 30 consecutive trading days with L5 drift = 0. | §12 | new |
| D26 | LOCK-043 was triggered by the operator pivot to Intrinio-primary research substrate on 2026-06-23 (cost reasons). Original "Massive options + indices ingest event" wording **superseded** and preserved only as historical artifact. Any future Massive options + indices arrival triggers LOCK-044 or a LOCK-043 amendment, not a second activation of this LOCK. *(Amended by LOCK-043 ratification 2026-06-23.)* | §6, §12, LOCK-043 §D | amend |
| D27 | Operator runbook ceiling: one LOCK per day. | §11 | new |
| D28 | PROGRESS journal "three honest lines" is the single end-of-session ritual. | §11 | new |
| D29 | Live trading is **out of scope** for this master plan. The crossing is a future LOCK, deliberately uncommitted. | §12 | new |
| D30 | Discretionary-support branch runs parallel to all four phases, read-only, recommendations-only. | §12 | carry |
| D31 | Intrinio is the sanctioned research-time substrate at `s3://optionsrr-intrinio-569016464204` for stocks (immediate, from bulk CSV), options (immediate, via API backfill), and index series (VIX/SPX/VVIX/SKEW). | LOCK-043 §I.stocks, §I.options, §I.index | new (LOCK-043) |
| D32 | Platform regime classifier service writes to `agents/regime/state.json` on four axes (vol, gamma, trend, skew) with documented proxies for axes pending canonical input; proxy-citation rule operative in hypothesis files. | LOCK-043 §R | new (LOCK-043) |
| D33 | `query_intrinio` is the sole read interface for the Intrinio lake; the advancement gate rejects strategies that import `query_intrinio` inside `src/optionsr/ladder/`. | LOCK-043 §Q | new (LOCK-043) |
| D34 | Massive bars lake is dormant pending operator resubscription; symmetric treatment with ORATS dormancy. Reactivation requires only a §14.5 status-log entry, not a new LOCK. | LOCK-043 §D | new (LOCK-043) |
| D35 | `optionable_liquid` predicate activates on the trading day following the operator's §14.5 entry citing the first successful options ingest run that covered the full `liquid_priced` universe for ≥1 trading day. | LOCK-043 §I.options | new (LOCK-043) |
| D36 | US Security Master sanctioned as research-time canonical reference dataset at `s3://optionsrr-intrinio-…/security_master/`, snapshot-versioned by date with point-in-time integrity. Resolves the ticker→FIGI→SECURITY_ID resolution gap, K26 sector lookup precursor, and the options-universe pre-filter dependency. Sole writer: `scripts/backfill_intrinio_security_master.py`. Gate enforcement on financials/real-estate splits operates on the `(sector, industry_category, industry_group, legacy_industry_category)` quadruple via the pinned allowlists in `data/static/intrinio_sector_allowlist.yml`. | LOCK-043 am-1 §I.security_master | new (LOCK-043 am-1) |
| D37 | US Fundamentals sanctioned in *limited scope* at `s3://optionsrr-intrinio-…/fundamentals/`: standardized income/BS/CF statements, 130+ calculated ratios & metrics, company metadata (SIC, sector, industry, employees), IPO history. As-reported, insider, 13F, raw filing text, XBRL searchable notes, aggregate-by-SIC, FRED series, news, and press releases are explicitly **out of scope** under am-1; future inclusion requires a chartered hypothesis cite and a new LOCK amendment. Sole writer: `scripts/backfill_intrinio_fundamentals.py`. Subscription gate K31 cleared at drafting (Intrinio MCP probe 2026-06-23 returned HTTP 200 on `get_standardized_financials`). | LOCK-043 am-1 §I.fundamentals | new (LOCK-043 am-1) |
| D38 | **Research substrate v1 is locked to ORATS bulk + Massive bars + Massive indices**, hosted in single bucket `s3://optionsrr-research-lake/` (us-east-1, Intelligent-Tiering, versioning ON), accessed exclusively through `src/optionsr/data/query_lake.py` facade. Topology: S3 truth + Mac mini R-only Parquet cache (UNIVERSE_134 × last 2y) refreshed by `scripts/sync_lake_cache.py` launchd daemon to be current by 08:30 ET each weekday. No direct `boto3.client('s3')` calls permitted outside the LOCK-045 §8 allowlist. | §7.12, LOCK-045 | new (LOCK-045) |
| D39 | **LOCK-043 is PAUSED indefinitely as of 2026-06-24.** Intrinio-options substrate dropped in favor of ORATS bulk delivery (2026-06-25). LOCK-043 ratification commits remain in manifest for historical integrity; stocks/security-master/fundamentals scripts written under LOCK-043 am-1 are not deleted but do not advance further. Reactivation requires a new LOCK amendment citing a concrete trigger (operator-named, not pre-committed). D31, D32, D33, D34, D35, D36, D37 status: **carried-but-superseded by D38 for v1 substrate purposes**. | LOCK-043 PAUSED notice; PivotLog 2026-06-24; ORATS bulk delivery 2026-06-25 | new (operator pivot) |
| D40 | **`optionsr_logs/decisions/**` and `LOCK-*.md` at repo root are operator-only-write under CODEOWNERS + GitHub branch protection.** No fugu / Claude Code / agent write-access to ratified LOCK files. Operator commits all LOCK inscriptions at terminal. Branch protection requires CODEOWNERS approval on any PR touching these paths. | operator reconciliation Q3 (2026-06-25) | new (governance) |
| D41 | **OD-A: Earnings-aware features DROPPED for v1.** `next_earnings_date`, `weeks_to_next_earnings`, `ex_earnings_iv30d`, `implied_earnings_move` are NOT in the v1 facade public API. Deferred to v2 backlog with chartered-hypothesis-cite + new LOCK amendment as activation requirements. v1 hypotheses must be earnings-agnostic (term-structure / IV rank MR / RV-vs-IV / skew / gamma-dealer / cross-sectional dispersion families). | LOCK-045 §6, §10; OD Resolution Memo 2026-06-25 | new (LOCK-045) |
| D42 | **OD-B: Two-tier storage** — S3 (`us-east-1`, Intelligent-Tiering) is single source of truth; Mac mini Parquet cache is the hot-slice query surface. No third tier. Cache is reconstructible from S3 truth; S3 is reconstructible from raw zips. | LOCK-045 §3 | new (LOCK-045) |
| D43 | **OD-C: Dual-format upload** — raw zips at `orats-strikes/raw/` (immutable, audit-only, lifecycle → Glacier Instant Retrieval after 180d) + transcoded per-ticker per-year Parquet at `orats-strikes/by-ticker/{TICKER}/year=YYYY/` (Snappy, sorted by trade_date/expiration/strike/call_put, idempotent, SHA256 source-zip provenance in metadata). Quant code reads Parquet only; raw is forensic-only. | LOCK-045 §4, §5 | new (LOCK-045) |
| D44 | **OD-D: Single bucket + facade** — one S3 bucket `optionsrr-research-lake` (substrate-prefix isolation, not bucket-per-substrate); single `src/optionsr/data/query_lake.py` Python facade is the only permitted access path. No direct `boto3.client(s3)` outside LOCK-045 §8 allowlist (`query_lake.py`, `sync_lake_cache.py`, `backfill_massive_bars.py`, `backfill_massive_indices.py`, `transcode_orats_to_parquet.py`, `upload_orats_bulk.py`). CI guardrail enforces. | LOCK-045 §3, §6, §8 | new (LOCK-045) |
| D45 | **M1.0 ORATS bulk upload infra landed at `011aacd` (PR #174, merged 2026-06-26).** Upload script `scripts/upload_orats_bulk.py` + IAM bootstrap + S3 lifecycle JSON + `_manifests/orats-strikes-raw.sha256` writer. Destination prefix `s3://optionsrr-research-lake/orats-strikes/raw/`. Provenance file: `proposed_doctrine_updates.md` (drained by PR-DOC-001). Operator data upload (175 GB, 4,905 zips) tracked separately as M1.0 OPERATOR DATA todo. | §7.12, LOCK-045 §3.1, §4.1 | new (M1.0) |
| D46 | **M1.1 Massive equities daily-bars top-up writer landed at `0258670` (PR #175, merged 2026-06-26).** `scripts/backfill_massive_bars.py` redirected sole-writer to `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`; corpactions at `massive-stocks/corpactions/{splits,dividends}.parquet`; manifest at `_manifests/massive-stocks.sha256`; storage class `INTELLIGENT_TIERING` set at PutObject time (Path A / K42 inherited). Legacy bucket `s3://optionsrr-massive-bars-569016464204` ORPHANED (operator decides decommission timing — separate cleanup PR). | §7.12, LOCK-045 §3.1; D11 superseded for research-lake substrate purposes | new (M1.1) |
| D47 | **M1.2 Massive indices sole-writer landed at `4a5cfd8` (PR #176, merged 2026-06-26).** `scripts/backfill_massive_indices.py` writes to `s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet`; manifest at `_manifests/massive-indices.sha256`; `^` prefix preserved literally in S3 keys; vendor `I:` → universe `^` mapping via existing `optionsr.ingest.massive.pullers`; ~26 symbols across 3 tiers; storage class `INTELLIGENT_TIERING` set at PutObject time (Path A / K42 inherited). Legacy `s3://optionsrr-data-569016464204/historical/massive/indices/` ORPHANED (not modified by this PR; future cleanup PR). | §7.12, LOCK-045 §3.1 | new (M1.2) |
| D48 | **M1.3 EOD Regime Feature Surface landed at `8eecc31` (PR #177, merged 2026-06-26) under LOCK-046.** Two-role reconciliation ratified: Role 1 (LOCK-006 HMM+LightGBM classifier preserved untouched) + Role 2 (new EOD Regime Feature Surface in `indicators/regime_axes.py` + `agents/regime_features.py`). Four new locked contracts (`RegimeAxis`/`RegimeFeatures`/`RegimeCalendar`/`RegimeSnapshot`) added to `contracts.py` version 1.0.0. Composite `regime-state.json` writes to `optionsr_logs/runtime/regime-state.json`. Feature card `feature_registry/cards/regime_state.yaml` renamed to `regime_features.yaml` to remove confusability with the locked `RegimeState`. `market_state_producer.py` PARKED in follow-up PR-CLEAN-002 (`5cef57c`) per K36. v1 `skew` axis sourced from `^SKEW` index (`source="cboe_skew_index"`) — upgrade path to ORATS-strikes-derived 25-delta RR at M1.5 with no contract change. | §6 LOCK-046; LOCK-006 §A | new (LOCK-046 / M1.3) |
| D49 | M1.0 ORATS bulk operator data upload complete | ORATS bulk raw upload ratified complete: 4,903 raw zips, 181,467,844,379 bytes / 169.0 GiB, 2007-01-03 → 2026-06-24, `scripts/upload_orats_bulk.py` reference run ~5h / ~85 Mbps, L21/L22 banked. Active substrate bucket is `s3://optionsrr-703-research-569016464204/`, superseding stale `optionsrr-research-lake` wording. Citations: optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md:326; docs/lessons.md:31; docs/lessons.md:33; optionsr_logs/archaeology/doctrine_memos/OptionsRR_ProjectLedger_2026-06-30.md:141; docs/master_plan/MASTER_PLAN_v2.md:3-6; src/optionsr/lib/buckets.py:13 | RATIFIED |
| D50 | M1.1 Massive equities top-up complete; corp-actions poison pill corrected | Massive equities top-up ratified complete for 2026-01-01 → 2026-06-29: 121 day-files, 13,543 partitions, 1,445,769 rows, manifest regenerated to 13,545 entries. Corporate actions corrected: splits 27,919 (was 27,895 stale) and dividends 2,032,074 (was ~1M cap-artifact; corrected via PR #192 merge 61feafd). INTELLIGENT_TIERING enforced at PutObject per K42. Citations: optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md:327; optionsr_logs/archaeology/checkpoints/OptionsRR_Checkpoint_2026-06-30_pre_M12.md:22-25; optionsr_logs/audits/OptionsRR_Checkpoint_2026-07-07_M17_pre_drift_audit.md:55-57; optionsr_logs/audits/drift_register_2026-06-30.md:80; docs/lessons.md:31 | RATIFIED |
| D51 | M1.2 Massive indices Path A coverage ratification complete | M1.2 Massive indices dispatch ratified under Path A: days=880, missing=2783, 75 partitions, 15,523 rows, 19 landed symbols of 26 targets; missing vendor-scope symbols `^MID` `^SML` `^DXY` `^MOVE` `^TICK` `^TRIN` `^ADD`; `^RUT` has 2024/2025/2026 but 2023 absent. Massive indices coverage floor is 2023-01-XX. LOCK-046 uncompromised: only concrete symbol `^SKEW` present; `RegimeAxis.available: bool` handles degradation by design. L34 banked; TECH-DEBT #36/#37/#38 filed. Citations: optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md:328; optionsr_logs/archaeology/checkpoints/OptionsRR_Checkpoint_2026-06-30_post_M12.md:22; optionsr_logs/archaeology/checkpoints/OptionsRR_M12_coverage_ratification_2026-06-30.md:6; optionsr_logs/archaeology/checkpoints/OptionsRR_M12_coverage_ratification_2026-06-30.md:81; docs/lessons.md:81 | RATIFIED |
| D52 | M1.5 PIVOT ratified: PR-ORATS-INGEST-001 halted, PR-ORATS-PROBE-001 substituted | M1.5 pivot ratified: PR-ORATS-INGEST-001 halted before implementation after adversarial verification found non-monotonic 37↔39 ORATS schema reality invisible to LOCK-045 §5.2 as drafted — first 39-col date 2021-03-12, revert to 37 cols 2021-03-15→2021-05-27, stable 39 from 2021-05-28+. Discovery-first PR-ORATS-PROBE-001 merged 2026-07-01 at `186b699a` (PR #185, 19/19 CI green); added `scripts/probe_orats_bulk.py` + `_is_macos_sidecar()` for the `ORATS_SMV_Strikes_20130419.zip` AppleDouble gotcha; gates INGEST-002 with DRF-005 + DRF-007. L24/L25/L26/L27/L28/L29/L30/L31 banked. Citations: optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md:329; docs/master_plan/MASTER_PLAN_v2.md:2594; docs/master_plan/MASTER_PLAN_v2.md:2604; optionsr_logs/archaeology/root_scratch/m15_halt_report.md:14-17; optionsr_logs/archaeology/checkpoints/OptionsRR_Checkpoint_2026-06-30_post_M12.md:13; docs/lessons.md:41-55 | RATIFIED |
| D53 | iCloud sync toxicity confirmed; cures and repo-relocation tech debt ratified | macOS/iCloud toxicity ratified as urgent operator-hygiene discovery (L32/L33): ~80 phantom ` 2.` filename siblings under `~/Documents/Projects/optionsrr/`; `.pth` files in `.venv/lib/python3.12/site-packages/` acquired `UF_HIDDEN`, causing Python 3.12 `site.py` to skip them → `ModuleNotFoundError: No module named 'optionsr'` despite valid venv. Immediate cure `chflags nohidden .venv/lib/python*/site-packages/*.pth`; `.gitignore` guard tied to `stash@{0}` / PR-DOC-002; long-term cure is repo relocation out of `~/Documents/`. Citations: optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md:330; docs/lessons.md:73; docs/lessons.md:77; docs/orchestrator_charter.md:133-139 | RATIFIED |
| D54 | Adopt four-orchestrator model for OptionsRR | Four-surface orchestration model ratified: (1) Cursor = build orchestrator (repo edits, Δ Patch application, git ceremony); (2) Perplexity Computer = coordination + research orchestrator (Board reviews, deep-research, cross-machine `pc` ops, cron, notifications, connectors, PR-Lead memo drafts); (3) Claude co-work = deep-think + doctrine drafting surface (LOCK bodies, per-quant charter refinement, opinion synthesis, future Master Plan v3); (4) Claude Code (Fable 5) + codex CLI (fugu) = execution surfaces unchanged. Root cause: compaction-driven drift in Perplexity Computer chat context. Governance surface `docs/orchestrator_charter.md`; ratified alongside D55. Citations: optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-07-03.md:54; optionsr_logs/archaeology/checkpoints/OptionsRR_Checkpoint_2026-07-03_FourOrchestrator_Adoption.md:115-116; docs/orchestrator_charter.md:4 | RATIFIED |
| D55 | Cursor is the exclusive git-commit seam | Cursor is the exclusive git-commit seam for OptionsRR. No commit originates directly from Perplexity Computer (via `pc files edit`/`pc files write`) or Claude co-work (via artifact export). Every doctrine change — `MASTER_PLAN_v2.md`, `LOCK-*.md`, `docs/lessons.md`, `optionsr_logs/decisions/**`, `docs/orchestrator_charter.md`, `docs/HANDOFF_STATE.md`, `.cursorrules` — passes through Cursor per-hunk diff review before operator commit. Carve-out: Computer may push append-only artifacts to `optionsr_logs/memos/` and `optionsr_logs/checkpoints/`, but must not touch `docs/**`, `LOCK-*.md`, `optionsr_logs/decisions/**`, or `.cursorrules`. Citations: optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-07-03.md:55; optionsr_logs/archaeology/checkpoints/OptionsRR_Checkpoint_2026-07-03_FourOrchestrator_Adoption.md:120-121; docs/orchestrator_charter.md:41; docs/HANDOFF_STATE.md:7 | RATIFIED |
| D56 | Intrinio permanently retired; substrate locked to ORATS + Massive-stocks + Massive-indices in `optionsrr-703-research-569016464204` | Intrinio permanently retired per operator ruling 2026-07-08 (no revival path). LOCK-043 header status → RETIRED from current `DRAFT v2`; LOCK-043 Amendment 001 → VOIDED from ACTIVE; §6 ledger currently records LOCK-043 PAUSED. The six named Intrinio artifacts — `scripts/backfill_intrinio_security_master.py`, `scripts/backfill_intrinio_indices.py`, `scripts/backfill_intrinio_fundamentals.py`, `scripts/backfill_intrinio_stocks.py`, `scripts/backfill_intrinio_options.py`, `scripts/query_intrinio.py` — plus `compute_regime_state.py` are doctrine-only references that were **never implemented in git history**; nothing needs archive beyond existing doctrine history. The only real Intrinio artifact found in history is `data/static/intrinio_sector_allowlist.yml`, not the dead `config/` path. `src/optionsr/data/query_lake.py` (21,580 B) is reaffirmed sole substrate facade for ORATS Strikes + Massive stocks + Massive indices from `s3://optionsrr-703-research-569016464204/`; affirms D38/D44, no bypass. No live market-data feed and no live-order path exist; validation is historical backtest + tastytrade cert-sandbox / Alpaca paper until MP v3. Citations: optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:8; optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:3; docs/master_plan/MASTER_PLAN_v2.md:1333; optionsr_logs/memos/fugu_audit_RESCOPE_ORATS.md:14; optionsr_logs/memos/OptionsRR_BuildCampaign_RESCOPE_v2.md:56; docs/master_plan/MASTER_PLAN_v2.md:1620; src/optionsr/lib/buckets.py:13; src/optionsr/data/query_lake.py:2; docs/master_plan/MASTER_PLAN_v2.md:2469; docs/master_plan/MASTER_PLAN_v2.md:2471 | RATIFIED |
| D57 | The one-way ratification channel is inscribed; four plan-bound decisions retroactively ratified | LOCK-049 ratified 2026-07-23: plan/ledger rows PROPOSE and RECORD; only LOCKs/amendments BIND manifested-LOCK status, data contracts and standing-process gates; a ratified LOCK file (its Status line included) is byte-immutable with no in-place exception, so corrections ride a new amendment file; and the three-part ratification ceremony (final path + non-DRAFT Status + manifest sha256) must land in one commit. Retroactively ratifies D56 (LOCK-043 RETIRED / amendment-001 VOIDED — recording that `538350b` effected it by in-place edit of two MANIFESTED LOCK files, the base then at `DRAFT v2` and amendment-001 then `ACTIVE`, with the manifest hashes refreshed only later at `fad6f5e`; a route now forbidden), the 2026-07-22 research-loop HARD-PAUSE, the five UW-capture-dependent signal sleeves' research set-aside, and the three 2026-07-22 operator build directives. Also fixes the `RAIL-R*` / `MC-R*` / `<AUDIT-SLUG>-R*` identifier namespaces. Citations: `optionsr_logs/decisions/LOCK-049_one_way_ratification_channel.md`; `docs/master_plan/MASTER_PLAN_v2.md:2506`; `optionsr_logs/INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md:763-764,786,789-791,803`; `optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md:64,154` (all as of `c3f4d85`) | RATIFIED |

---

## 14.2 Known Debt — what we are knowingly carrying

Each row: the debt, why we are taking it, and when it must be addressed (or "indefinite" if no planned trigger).

| # | Debt | Why we take it | Trigger to address |
|---|---|---|---|
| K01 | LOCK-029 unwritten while the entire roadmap depends on it. | The umbrella is small and the shape is settled in this plan; writing it is Phase B work, not master-plan work. | Phase B entry. |
| K02 | Quant Army Charter v1.1 not yet committed to the repo. | Drafted and validated; commit waits until §14 sign-off so it lands with the master plan. | Master plan sign-off. |
| K03 | LOCK-040 not yet ratified, but referenced throughout the plan. | Plan must be writable before the LOCK that operationalizes it. | §10 dispatch action. |
| K04 | Gate has not been calibrated as a battery (synthetic positive + permutation negative + Strategy 005 negative). | Calibration is a research task; the gate is operational without it. | Before Phase C first equity trip — §13.1. |
| K05 | W window length is set by default (21) without empirical justification. | Massive bars cover this; the study is runnable today but was not done before this plan. | Any time before first strategy goes through the gate. |
| K06 | Reconciliation store location and schema are undecided. | Sub-LOCK LOCK-029.L5 decides this; the master plan correctly does not pre-commit. | Phase B (LOCK-029.L5 drafting). |
| K07 | L6 exit re-entry mechanism (re-enter at L1 vs dedicated exit queue) is undecided. | Same as K06. | Phase B (LOCK-029.L6 drafting). |
| K08 | Quant worktree/branch/fork question is open. | LOCK-041 decides; master plan does not pre-commit. | LOCK-041 drafting (Phase A). |
| K09 | No portfolio-level risk layer (cross-strategy correlation, factor exposure). | Folded into L3 because we have zero concurrent strategies. | When the second concurrent live strategy is proposed. |
| K10 | L5 Reconciliation as a separate rung is over-engineered for a single-broker single-account paper system. | Discipline trumps minimalism; pays off when Alpaca paper is added alongside tastytrade cert. | Indefinite — chosen cost. |
| K11 | OMS and EMS collapsed into L4. | Correct for a single venue; will need to split when multi-broker / smart routing arrives. | Multi-broker arrival. |
| K12 | LLM authority boundary is a rule, not an audited code property. | The audit (§13.5) is itself a debt item. | Before Phase C. |
| K13 | 30-day Phase exit criterion is conventional, not derived. | A conventional number is better than no number; can be revisited if drift clusters at expiries. | After first Phase C attempt completes. |
| K14 | ORATS bucket and `universe*.yaml` files are dormant but not deleted. | Ledger continuity (LOCK references depend on hashes); deletion would orphan history. | Indefinite — chosen cost. |
| K15 | The ORATS-summaries gap (2025-05-01 → 2025-06-30) is left as a historical artifact. | ORATS is dormant; the gap is harmless because no live work depends on those data. | Indefinite. |
| K16 | The master plan v2 is in workspace files (`OptionsRR_MasterPlan_v2_S0*_*.md`), not yet in the repo. | Sectional review precedes commit. | After §14 sign-off — commit under `docs/master_plan/`. |
| K17 | The chartered discretionary-support branch is referenced but not specified in this plan. | Its own document (`docs/architecture/discretionary_support.md`) is the source of truth. | Indefinite — separate governance. |
| K18 | The thesis bet (options edge is real and accessible) is unprovable until Phase D. | The thesis is the bet; an unmade bet has no edge. | Phase D completion. |
| K19 | Intrinio US Composite has survivorship bias for failure-mode delistings (SIVB absent). | Dataset is what we have; bias is gate-enforced in every affected memo. | Resubscription to Massive or addition of a delisted-equities supplement. |
| K20 | Pre-2021-01-24 `FIFTY_TWO_WEEK_HIGH/LOW` values reference Intrinio's pre-2020 history outside this dump; flagged via `fifty_two_week_external_dep=True`. | Recomputable from raw OHLC for any in-range date; flag makes the limit explicit. | Indefinite — chosen cost. |
| K21 | Gamma and skew regime axes use proxies (`vix_adjusted_breadth_v1`, `spy_put_call_oi_v1`) until canonical Intrinio inputs are sourced. | Regime conditioning is required by §A2; proxies are better than placeholder text. | First Intrinio options ingest completes; replace skew proxy with 25-delta RR derived from chains. |
| K22 | Intrinio options backfill is API-rate-limited (no bulk export). | Operator's current subscription tier is API-only. | Subscription upgrade or ORATS/Massive resubscription. |
| K23 | Yang-Zhang volatility indicator re-pinning against `query_intrinio` output. | Indicator library is substrate-agnostic by design; pinned tests reference fixed datasets. | **Before `compute_regime_state.py` runs for the first time on Intrinio** (gated by runtime guard). |
| K24 | Vol-regime (VIX 14/22, RV21 12%/20%) and trend-regime (ADX14 25) thresholds carried from practitioner defaults; no empirical calibration against the OptionsRR substrate. | Workable defaults; better than no values. | Before the first regime-gated backtest cites these thresholds as part of signal construction. |
| K25 | Spin-offs and cash mergers excluded from auto-extracted `corporate_actions/`; require operator entry in `overrides/manual_overrides.parquet`. | Heuristic detection cannot distinguish reliably; manual review is correct here. | First spin-off or M&A flagged in `requires_manual_review[]` of an ingest log. |
| K26 | GICS sector classifications not yet ingested; `_meta/sector_overrides/manual_sectors.parquet` is operator-maintained. | GICS licensing not yet procured; manual override covers the gate-enforcement need. | When GICS or an equivalent free classification is ingested. |
| K27 | `is_optionable` minimum chain viability threshold (20 strike-expiry rows with `OI > 0`) is provisional. | Better than the one-row default; calibration requires real options data. | After first full options backfill completes; calibrate against empirical chain liquidity. |
| K28 | `QA_MIN_OPTIONS_BACKFILL_TRADING_DAYS = 252` is provisional. | One annual IV cycle is a defensible starting point. | After first Q-A campaign runs; calibrate against empirical event counts. |
| K29 | CBOE `^SKEW` index is used as a proxy for VIX 25-delta risk reversal in the §A3 factor set. | The §SKEW index is documented as a skew proxy; full RR requires SPX options chain. | When Intrinio options backfill covers SPX for at least 252 trading days. |
| K30 | Deferred fundamentals components under am-1: as-reported financial statements, insider transactions, 13F institutional holdings, raw 10-K/10-Q/8-K filing text, XBRL searchable notes, aggregate-by-SIC pre-rollups, FRED economic series, news, press releases. | Not on the L1–L6 critical path; storage and API rate cost without identified research demand. | A chartered hypothesis cites the deferred component as a required input. Resolution path: a new LOCK amendment registers the additional component, names a sole writer, extends `query_intrinio`, and ratifies in a single commit (no piecemeal additions). |
| K32 | Intrinio classification allowlists (financials + real-estate split, GICS-40/60 equivalents) pinned at am-1 ratification in `data/static/intrinio_sector_allowlist.yml` (`taxonomy_version: 1`). Allowlists: `financials_industry_categories = [Banking, Insurance, Trading]`; `real_estate_membership` predicate = `industry_group == "REIT" OR legacy_industry_category == "Real Estate"`; `financials_ticker_whitelist = [V, MA, PYPL, SPGI]` (K32-W operator-judgment for GICS-40 names Intrinio mis-buckets under Services); `intentional_exclusions = [UNH]` (health insurance, GICS-35, known gate mis-inclusion). | Intrinio may add new `industry_category` values, rename existing ones, or shift bucket boundaries between snapshots; the gate would silently re-bucket strategies if the allowlist drifted. Pinning at YAML + LOCK keeps drift observable. | A snapshot delivers an `industry_category` value not in the current allowlist, OR a chartered hypothesis cites a ticker outside the whitelist that the operator believes Intrinio mis-buckets. Each amendment bumps `taxonomy_version` in the YAML. |
| K33 | Intrinio classification-vintage cutover date is unknown. The `legacy_sector`/`legacy_industry_category`/`legacy_industry_group` fields prove a reclassification cutover happened; the date is not documented in the API response. | A backtest whose `as_of_date` predates the cutover should join on legacy labels; without the cutover date the `classification_vintage='legacy'` argument is operator-judgment. | Operator confirms cutover date from Intrinio documentation or support and records it in §14.5; the sole writer's snapshot rows carry both current and legacy labels until then so no data is lost in the interim. |
| K34 | **K19-K29 status: carried-but-deferred under LOCK-043 PAUSED.** Intrinio-substrate K-debt rows remain inscribed for ledger continuity but are not addressed in v1. Each is reactivated only if LOCK-043 reactivation amendment is filed. | LOCK-043 PAUSED (D39); preserve ledger continuity. | LOCK-043 reactivation amendment with concrete trigger. |
| K35 | **Earnings calendar service deferred to v2 backlog.** OD-A drops earnings-aware features from v1 facade. Activation requires a chartered hypothesis citing earnings dependence + new LOCK amendment registering the earnings service. | Earnings dependence is research-population debt, not substrate debt; defer to keep v1 narrow. | A chartered hypothesis cites `next_earnings_date` or `implied_earnings_move`; new LOCK amendment registers the service + writer + facade extension. |
| K36 | **`market_state_producer.py` carries an obsolete reference to the LOCK-043 Intrinio regime state contract.** The file is scheduled for PARK under PR-CLEAN-002 §4 (not deleted — preserve for ledger continuity). | Avoid in-place modification of LOCK-referenced code without a new LOCK; PARK leaves the file untouched but marked. | PR-CLEAN-002 §4 dispatches; renames to `market_state_producer.py.PARKED` and adds a `_PARKED.md` sidecar citing D39. |
| K37 | **Three Massive writers coexist on Mac local: `backfill_massive.py`, `backfill_massive_bars.py`, `backfill_massive_lake.py`.** PR-CLEAN-002 §2-§3 dispatches to retire `backfill_massive.py` (LOCK-014 carve-out — preserve in `legacy/` for hash-pin) and `backfill_massive_lake.py` (orphan), elevating `backfill_massive_bars.py` to sole-writer status against the research lake. | Three writers cause ambiguity in M1.1 dispatch; consolidation is hygiene, not substrate. | PR-CLEAN-002 merges to main with three-file resolution + universe.yaml owner: field. |
| K38 | **Doctrine-path desync in three places.** D33 cites `src/optionsr/ladder/` (actual: `src/optionsr/agents/broker/`); LOCK-040-am-1 cites `src/optionsr/research/indicators/` (actual: `src/optionsr/indicators/`) and `src/optionsr/agents/strategies/` (actual: `src/optionsr/strategies/`). | Repo layout has drifted from doctrine text; corrections must be operator-committed under PR-CLEAN-002 §5 (D-row text update — not in this Δ batch). | PR-CLEAN-002 §5 commits D33 + LOCK-040-am-1 text corrections under operator authority on `optionsr_logs/decisions/**`. |
| K39 | **`query_lake.py` golden-record CI fixture not yet inscribed.** LOCK-045 §6 mandates a CI fixture pinning iv30d/iv60d/iv90d/orFcst20d/slope/deriv/contango/iv_rank_1y for a fixed (ticker, trade_date) tuple against ORATS-reference values with documented tolerances. Fixture must land in M1.4 (PR-ORATS-LIB-001). | Without the fixture, facade drift is undetectable. | M1.4 PR-ORATS-LIB-001 merges with golden-record fixture in `tests/golden/query_lake_reference.parquet` + `tests/test_query_lake_golden_record.py`. |
| K40 | **LOCK-009 / LOCK-014 owner-field amendment DEFERRED.** Δ12 (universe.yaml `owner: operator-only`) and Δ13 (massive_bars_lake.yaml `owner: operator-only`) were specified to bring file-level owner metadata into alignment with D40 governance, but execution requires the LOCK-009 mutation procedure (YAML version bump + LOCK file hash update + manifest update — all in same commit) and CI workflow `universe_lock.yml` would otherwise fail. Mixing CI-blocking LOCK mutations with documentation-only Δ patches was rejected per "ONE CI PR" reconciliation answer. Δ12 was applied via `pc files edit` at 2026-06-26 00:54 ET and **reverted** at 00:55 ET; SHA256 returned to pinned `71b269818da540590fd9b3147d3fce6b41876b6a3740c336503aad28067783e1`. Δ13 was abandoned before execution. Workspace artifact: `OptionsRR_LOCK009_LOCK014_OwnerField_DeferralLog_2026-06-26.md`. | Owner-field changes are governance amendments deserving their own LOCK amendment + PR, not chore-config commits piggybacking on a doctrine-sync PR. | Dedicated PR `pr/lock-009-014-am-owner-field` (or two PRs — one per LOCK) executes full LOCK-009 + LOCK-014 mutation procedure: YAML edit + version bump + LOCK file hash update + manifest line update + single commit per LOCK + Lead-Platform reviewer tag. Verify LOCK-014 actually hash-pins massive_bars_lake.yaml first; if NOT, Δ13 can be a simple chore commit. |
| K41 | **Secrets Manager rotation for lake IAM DEFERRED.** Static access keys in operator's `~/.aws/credentials` is the M1.0 credential surface. Quant Army runtime + Mac mini daemon use distinct IAM principals (RW / R-only split per LOCK-045 §3). | Rotation infrastructure not on the critical path for M1.x; lake bucket is private with public-access fully blocked; SSE-S3 default. | Future PR `pr/lake-iam-secrets-rotation` — operator-triggered, no fixed deadline. |
| K42 | **Lake tier-assignment doctrine = Path A.** Every writer sets `StorageClass='INTELLIGENT_TIERING'` at PutObject time. Lifecycle policy carries only the two non-default rules: `orats-strikes/raw/** → Glacier Instant Retrieval after 180d` and `_manifests/** noncurrent expiry after 90d`. All future writers (M1.5 ORATS transcode, future substrates) MUST follow this pattern; lifecycle policy does NOT auto-assign tier for new prefixes. | Per-writer explicit tier assignment is auditable and resilient to lifecycle-policy drift; centralised lifecycle assignment would silently re-tier objects on policy edits. | Indefinite — chosen architecture. Revisit only if Intelligent-Tiering pricing changes materially against the workload. |
| K43 | **Canonical lake partition shape = `by-{ticker,symbol}/{KEY}/{YYYY}.parquet`** — flat (no `year=YYYY` Hive segment, no `{KEY}_bars_` filename prefix). Manifest second column carries the lake-relative key (e.g. `massive-stocks/by-ticker/AAPL/2024.parquet`), NOT the basename, because flat `{YYYY}.parquet` basenames collide across keys. Two-space delimiter + lexicographic sort preserved per LOCK-045 §4.4. M1.5 ORATS Parquet transcode + all future per-key time-series substrates MUST follow this shape. | Hive-style `year=YYYY` partitions buy nothing for pyarrow `dataset` readers used by the facade, and add cognitive overhead; flat basenames keep S3 listings clean and pyarrow dataset reads ignore the segment regardless. | Indefinite — chosen architecture; any deviation must be ratified by LOCK amendment. |
| K44 | **`by-symbol/{SYM}/{YYYY}.parquet` is the canonical partition form for index substrates** where the symbol is a non-tradable calculated level (e.g. `^VIX`) or cash-settled index (e.g. `^SPX`). Vendor `I:` prefix is mapped to universe `^` prefix at write time; S3 keys preserve `^` literally. The flat `{YYYY}.parquet` file shape and lake-relative manifest-key precedent from K43 still apply. | Index symbols carry the `^` prefix convention universally in OptionsRR's universe (LOCK-009 v2); preserving the prefix in S3 keys keeps key-derived ticker resolution trivial; vendor prefix mapping is centralised in `optionsr.ingest.massive.pullers`. | Indefinite — chosen architecture; future index substrate additions (cross-asset, FX, rates) inherit the same shape unless a future LOCK amendment carves out an exception. |
| K49 | **Liquid-universe liquidity-momentum bias (STANDING A1 flag — RESEARCH_COMPLETE P1.4).** The liquid_chain research universe is resolved ONCE per cycle as-of the DISCOVERY-WINDOW END (`optionsr.data.universe.resolve_liquid_chain_universe`; campaign seam `campaign_runner._expand_universe_policy`; cache `optionsr_logs/research/liquid_universe.json`) and the frozen set applies retroactively across discovery and forward into OOS. Residual bias: names that grew liquid/priced by discovery end are conditioned on having risen; mid-window delistings are excluded; only the top-1500 chain-bearing candidates by manifest `n_rows` are liquidity-evaluated. Optimistic for long-side momentum edges. Charter §6.1's per-(symbol,date) predicate text describes the PREDICATE, not the per-cycle operational resolution — disclosed in `docs/charters/EDGE_CHARTER_SHARED.md`, `docs/architecture/data_dictionary.md`, and `config/data_coverage.yaml` `universe:`. (K-number provenance: K44 = highest §14.2 row; K45 is the FOUR-PROBE RULE number in the PR-CLEAN-002/PR-HYGIENE-001 handoff docs; K45–K48 are cited as doctrine inscriptions in `optionsr_logs/archaeology/lead_prompts/PR-HYGIENE-001_Lead_prompt.md:175`; K46 also names the four-probe item closed into CLAUDE.md — K49 is the first number verified unreferenced repo-wide, 2026-07-12.) | Per-date universe evaluation requires a per-date bars sweep per campaign (cost) and a point-in-time membership series the campaign runner does not yet consume. The plan red-team flagged the bias (`plan_redteam_findings.json`, LOW finding "liquid_universe as-of discovery-window END conditions discovery-window selection on future liquidity"); the operator-approved v2 directive chose disclosure + standing debt over per-date evaluation (P1.4). | P2.2 carries the flag verbatim into every A1 known-debt section; lifted only when per-date universe evaluation ships (a chartered change to `resolve_liquid_chain_universe` + campaign runner, own PR + disclosure). |

---

## 14.3 Sign-off

This master plan v2 becomes binding when:

1. The operator signs off on §1 through §14.
2. Charter v1.1 (`OptionsRR_QuantArmyCharter.md`) is committed to the repo.
3. Sections §1–§14 are concatenated into a single `docs/master_plan/MASTER_PLAN_v2.md` and committed.
4. LOCK-040 is drafted (it does **not** need to be ratified for the plan to be binding — only drafted, because LOCK-040 is the first decision the plan dispatches).

Until all four conditions are met, master plan v2 is **draft** and any section can be amended without LOCK overhead. After the four conditions are met, amendments require either a new LOCK or a v3 master plan.

---

## 14.4 What sign-off does NOT do

- Does not ratify LOCK-029, LOCK-040, LOCK-041, LOCK-042, or LOCK-043. Those are separate ratification acts.
- Does not authorize any trading. The "no live-order path" invariant is preserved.
- Does not commit any agent code. Phase B and Phase C do that, in order.
- Does not move the project off the predicate-only universe or onto a new data source.
- Does not close any §13 open question. Those close only with evidence.

Sign-off is **the act of agreeing on the map**, not the act of moving on it.

---

## 14.5 Live status log (append-only)

This section is operator-only writes. Each entry records a binding event after master plan v2 sign-off; entries are never edited or deleted.

| Date | Event | Evidence |
|---|---|---|
| 2026-06-21 | PR #167 L4 Alpaca paper broker adapter merged. | `abaf3da` on `main`. |
| 2026-06-23 | LOCK-040 amendment-1 ratified (research governance: family mandates, hypothesis discipline, correlation gate 0.40 ceiling, indicator library, six-stage promotion). | `82ee25a` on `main`. Manifest entry 147. |
| 2026-06-23 | Wave α merged: PR #170 L5 state.db (`06d2be7`), PR #168 L1 Intent (`8b930d4`), PR #169 L2 Sizing (`535539e`). Adversarial review clean. | Phase C is 4-of-6 rungs built; Wave β (L3 Risk + L6 Monitor) is the next dispatch. |
| 2026-06-23 | LOCK-043 ratified (Intrinio pivot: stocks/options/index substrate + regime service + dormancy). SPLIT_RATIO convention verified against AAPL 2020-08-31 (0.25 = price multiplier). Master plan §S07 + §S14 promotion deferred to PR-DOCS-001. | `2e9732e` on `main`. Manifest entry 148. LOCK sha256 `aacf95d080da7c424dcc4d0a48535c3e066f88c3d5c5cbbfe36eaf2f8ce51847`. |
| 2026-06-23 | LOCK-043 amendment-001 ratified (US Security Master + US Fundamentals selective scope + sector-allowlist YAML self-pin). Three commits on top of `2e9732e`: `67d843f` (ratify LOCK + YAML + manifest), `69dc88d` (YAML self-pin `pinned_at_commit: 67d843f`), `26582f0` (manifest format fix — basename-only two-column sha256sum convention restored by fugu mid-ratification). Manifest entry 149. LOCK sha256 `9af5a52cb9085431ca1b7b85a306e37cb850024465abe3acb8e592e198d44c98`. YAML sha256 `96009a05b48aee0c9c46de8d93556868efd244c9e709827f0e40c0af9c3fb9b3`. K31 cleared at drafting (Intrinio MCP probe `get_standardized_financials("AAPL-income_statement-2023-FY")` returned HTTP 200; active US Fundamentals subscription confirmed; K31 not migrated to §14.2). K32 allowlists pinned in `data/static/intrinio_sector_allowlist.yml` `taxonomy_version: 1`. D36, D37 → §14.1. K30, K32 (re-scoped), K33 → §14.2. | `26582f0` on `main`. |
| 2026-06-24 | **Intrinio buildout HALTED by operator.** ORATS bulk acquisition decision taken; Intrinio-options substrate dropped from v1. LOCK-043 enters PAUSED state. Substrate-state captured in `OptionsRR_PivotLog_2026-06-24_INTRINIO_HALT.md` (workspace; promotion to `docs/master_plan/` pending under future cleanup PR). No commit; binding event recorded here. | `OptionsRR_PivotLog_2026-06-24_INTRINIO_HALT.md` |
| 2026-06-25 | **ORATS bulk EOD Strikes DELIVERED.** 175 GB, 4,905 zips (`ORATS_SMV_Strikes_YYYYMMDD.zip`), coverage 2007-01-03 → 2026-06-24, 39 fields per row incl. smoothSmvVol/extVol/full Greeks. Staged at `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/` on MacBook Pro M3 Max. Next-day delivery cadence verified (2026-06-24 file delivered 09:04 ET 2026-06-25). Companion spec doc `ORATS Strikes Description 1.1.docx` delivered alongside. M1.0 upload to `s3://optionsrr-research-lake/orats-strikes/raw/` pending under LOCK-045 inscription. | ORATS delivery email 2026-06-25 09:04 ET |
| 2026-06-25 | **Three-way reconciliation memo + OD-A/B/C/D resolutions locked.** Round 1 + Round 2 expert audits + operator reconciliation produced 5 governance answers (LOCK-043 PAUSED / market_state_producer PARK / CODEOWNERS+branch-protection / ONE CI PR / full M0→M4 55-80 working days) + 4 OD resolutions (OD-A drop earnings-aware v1 / OD-B two-tier S3+Mac-mini-cache / OD-C raw+Parquet / OD-D single bucket+facade). Provenance: `OptionsRR_OD_Resolutions_2026-06-25.md`, `OptionsRR_3Way_Reconciliation_RESCOPE_ORATS.md`, `OptionsRR_BuildCampaign_RESCOPE_v2.md`. | OD Resolution memo 2026-06-25 |
| 2026-06-25 | **LOCK-045 drafted** (`LOCK-045_research_lake_substrate_and_facade.md` at repo root, SHA256 `cb469f32…`). Inscribes substrate topology (single bucket + IAM split + Intelligent-Tiering), facade contract (`query_lake.py` public API v1 + 7 derived helpers + boto3 allowlist), and cache freshness SLA (Mac mini Parquet cache current by 08:30 ET via launchd). Formal ratification commit pending under post-PR-merge LOCK-045 inscription commit. | LOCK-045 draft @ repo root |
| 2026-06-25 | **PR-CI-BASELINE-001 merged as PR #172 → `main@19b4a95b`.** Restores 4 broken CI workflows (lock_integrity / universe_lock / guild_hook / pytest) via 3 commits: `a688ed4` RC-1 manifest append (PR-CI-BASELINE-001_Lead prompt sha256 line), `8038c34` RC-2 universe.yaml revert (drop pr-ci-baseline-001 ticker drift), `71b44f4` RC-3 CLAUDE.md guild allowlist section. All 15 workflows GREEN on PR; all 8 workflows GREEN on main post-merge. fugu-executed (sakana fugu via codex CLI; 47m25s wall). M0 phase complete. | PR #172 merge commit `19b4a95b` on `main`. |
| 2026-06-26 | **Doctrine-sync Δ batch landed on branch `doctrine-sync-2026-06-26` (parent `19b4a95b`).** Operator commits in dependency order: Δ14 `e31ce48` (ORATS bulk substrate §7.10/§7.12/§9.1), Δ11 `e6d5360` (LOCK-043 → PAUSED §6 ledger), Δ6/Δ7/Δ8 `ed30738` (D38/D39/D40 §14.1), Δ15 `e29b2d6` (LOCK-045 row §6 ledger), Δ18-21 `f1f8549` (D41-D44 OD-A/B/C/D §14.1), Δ9 `3907a37` (K34-K39 §14.2), Δ9b `d674dea` (K40 LOCK-009/LOCK-014 owner-field DEFERRAL §14.2). Δ12 (universe.yaml owner) and Δ13 (massive_bars_lake.yaml owner) DEFERRED to dedicated `pr/lock-009-014-am-owner-field` PR (workspace artifact: `OptionsRR_LOCK009_LOCK014_OwnerField_DeferralLog_2026-06-26.md`); Δ12 was applied at 00:54 ET and reverted at 00:55 ET — universe.yaml SHA256 returned to pinned `71b269818da540590fd9b3147d3fce6b41876b6a3740c336503aad28067783e1`. Δ17 (M1 calendar) and Δ22 (fugu agent-surface §11) were no-op against master plan (no anchor strings present); informational fact "M0→M4 full calendar = 55-80 working days, with M1.0 ORATS bulk upload + M1.5.5 Mac mini cache daemon baked in" inscribed via prior status-log row (this row's 2026-06-25 entry). fugu-via-codex-CLI is the agent surface for PR-execution from this batch forward; "Claude Code" appears in master plan only as governance text (D40) referring to the historical and present set of write-restricted agents. PR creation + push + CI watch + merge follow this commit. | this section + Δ commits on `doctrine-sync-2026-06-26` |
| 2026-06-26 | **LOCK-045 formally ratified.** `LOCK-045_research_lake_substrate_and_facade.md` committed into `optionsr_logs/decisions/` (sha256 `cb469f32…`); appended to `optionsr_logs/decisions/lock_manifest.txt` as manifest entry 151. Operator commit at terminal per D40. Status flips from DRAFT (pre-operator-commit) → ACTIVE in PR-DOC-001 (this commit). | `81bc4fe` on `main`. Manifest entry 151. |
| 2026-06-26 | **M1.0 ORATS bulk upload infra merged as PR #174 → `main@011aacd`.** Upload script + IAM bootstrap + lifecycle JSON + manifest writer + provenance proposal. M1.1 unblocked. Operator data upload (175 GB / 4,905 zips) deferred to a separate operator action tracked in the PR-DOC-001 todo list — M1.0 PR merge does not by itself populate the lake. | PR #174 merge commit `011aacd` on `main`. |
| 2026-06-26 | **M1.1 Massive equities daily-bars top-up merged as PR #175 → `main@0258670`.** `scripts/backfill_massive_bars.py` redirected sole-writer to `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`. Path A storage-class assignment enforced at PutObject on bars + corpactions. M1.2 (indices) unblocked. Legacy `s3://optionsrr-massive-bars-569016464204` bucket ORPHANED. | PR #175 merge commit `0258670` on `main`. |
| 2026-06-26 | **M1.2 Massive indices sole-writer merged as PR #176 → `main@4a5cfd8`.** `scripts/backfill_massive_indices.py` writes to `massive-indices/by-symbol/{SYM}/{YYYY}.parquet`. `^` prefix preserved literally. M1.3 regime service unblocked for first downstream consumer of the indices lake facade. | PR #176 merge commit `4a5cfd8` on `main`. |
| 2026-06-26 | **LOCK-046 inscribed + M1.3 EOD Regime Feature Surface merged as PR #177 → `main@8eecc31`.** LOCK-046 file (`LOCK-046_regime_feature_surface.md`, sha256 `c205a79e…`) added to `optionsr_logs/decisions/`; manifest entry 152 appended. Two-role reconciliation ratified (Role 1 LOCK-006 classifier preserved; Role 2 new EOD feature surface). Four locked contracts added to `contracts.py` version 1.0.0. Status flips from DRAFT (pre-operator-commit) → ACTIVE in PR-DOC-001 (this commit). Follow-up PR-CLEAN-002 (`5cef57c`) parked `market_state_producer.py` per K36 (prescription divergence — moved to `optionsr_logs/handoffs/parked/` rather than `.PARKED` extension + sidecar; disposition deferred to PR-DOC-002). | PR #177 merge commit `8eecc31` on `main`. Manifest entry 152. |
| 2026-06-28 | **§14.5 ratification — Two-phase golden-record fixture strategy for M1.4 PR-ORATS-LIB-001.** LOCK-045 §12.8 acceptance ("`query_lake.py` golden-record fixture green") is operatively satisfied by two phases: **Phase 1 (M1.4 merge)** — `tests/golden/query_lake_reference.parquet` exists with synthetic placeholder rows (`source_endpoint = "PLACEHOLDER"`); `tests/test_query_lake_golden_record.py` exists and is mechanically green by `@pytest.mark.skipif(not _real_fixture_present(), ...)`; the test's SKIPPED status counts as "green" for §12.8 because the LOCK was authored before the lake was populated and the test cannot run against absent data. **Phase 2 (post-M1.5)** — within 5 trading days of M1.5 PR-ORATS-INGEST-001 merging (lake populated with at least one full year of real ORATS Parquet for at least one ticker), operator captures ≥20 (ticker, trade_date) pairs of ORATS-native iv30d / iv60d / iv90d / orFcst20d / slope / deriv / contango / ivPct1y via a one-shot `orats data delayed-cores` + `orats data delayed-ivrank` script, replaces the placeholder Parquet, and the skipif guard auto-disengages; tolerances per LOCK-045 §6.5 (iv30d/60d/90d ±0.5 vol pts, or_fcst_20d ±0.75, slope/deriv ±5% rel, contango/iv_rank_1y ±0.02 abs). **Helper-count reconciliation:** LOCK-045 §6.2 enumerates **8** derived helpers (`iv30d`, `iv60d`, `iv90d`, `or_fcst_20d`, `slope`, `deriv`, `contango`, `iv_rank_1y`); K39 confirms the same 8; the 2026-06-25 status-log row that said "7 derived helpers" was a drafting under-count and is corrected by this entry (no LOCK amendment required — the LOCK body itself was correct, only the log row's prose was off). **Drift guard:** if M1.5 has merged and the golden-record test is still SKIPPED after the 5-trading-day window, that is a tracked tech-debt deviation requiring its own §14.5 entry disposition. | PR-ORATS-LIB-001 (M1.4) Lead prompt at `/tmp/PR-ORATS-LIB-001_Lead_prompt.md` sha256 `9b6adcb9d5c7b8405c817d7f476c045f154cf46c79d610de514955b463c8ce79`; LOCK-045 §6.2 + §6.5 + §12.8; K39 in master plan §14.2. |
| 2026-07-03 | **Δ18.2a applied — §2.3 cluster 6 (Live track) broker truth-up.** `src/optionsr/agents/broker/` recorded substantially BUILT: `alpaca_adapter`, `tastytrade_adapter`, `reconciliation` (+ reader/schema), `account_state`, `intent` (+ strategy loader), `sizing`, `sizing_rules`, `symbology`, `exit_queue/` all EXIST. `risk.py` recorded NON-EXISTENT (not an empty stub; PR-L3-Risk-001 pending); `monitor.py` SOFT-tier only (PR-L6-Monitor-001 pending per D19). Path corrected to src-layout. | Δ Patch 2026-07-03 Δ18.2a (this commit); `OptionsRR_Checkpoint_2026-07-03_ArchitectureAudit.md` §2.2. |
| 2026-07-03 | **Δ18.2b applied — §2.3 clusters 7/3/8 truth-up.** Regime EOD feature surface recorded ACTIVE per LOCK-046 (PR #177 · `8eecc31`, manifest entry 152), advisory-only until L1–L6 complete; "hybrid LLM layers deferred" retained for Monitor only. src-layout paths corrected (`agents/…` → `src/optionsr/agents/…`) in clusters 7 and 3. Charter system recorded LOCK-tier (LOCK-040 + am-001 + LOCK-034 + LOCK-023 + 4 amendments); H0–H3 are `book:` field values on hypotheses, not `docs/charters/` files. | Δ Patch 2026-07-03 Δ18.2b (this commit); audit checkpoint §2.3 Drifts 1–3 + §2.4 Ahead-3. |
| 2026-07-03 | **Δ18.2c applied — §4.5 implementation table truth-up (3 rows).** Trading-stack row: L1 Intent / L2 Sizing / L4 adapters / L5 reconciliation recorded BUILT (Wave α `8b930d4`/`535539e`/`06d2be7` + PR #167 `abaf3da`); L3 `risk.py` + L6 HARD-tier remain unbuilt. Hybrid-runtime row: Regime EOD feature surface BUILT (LOCK-046); Monitor SOFT-tier partial. LLM-advisory row: "3-Opus Board" → 3-model Board, Fable 5 primary / Opus 4.8 fallback per LOCK-040 am-002 (PR #187 · `6746c76`). Note: five residual "3-Opus" occurrences remain elsewhere in the file (§3 narrative, §4 tables); out-of-scope for Slot 6, queued as Δ21. D54/D55 rows are absent from §14.1 because Δ13–Δ16 were skipped at governance-install time; queued as Δ20. | Δ Patch 2026-07-03 Δ18.2c (this commit); audit checkpoint §2.2; LOCK-040 am-002 am-002-1. |
| 2026-06-29 | **M1.5 PR-ORATS-INGEST-001 HALTED before implementation (late inscription).** Amendment v1's binding HALT triggers fired on re-verification: actual ORATS bulk header-width transition contradicts the amendment (min 39-width file date 2021-03-12, not 2022-01-03; max 37-width 2021-05-27). Branch `m15/orats-ingest` frozen; lake ingest pending schema-width re-amendment. | `m15_halt_report.md` (workspace artifact at repo root; disposition under PR-TRACK sweep). |
| 2026-07-04 | **LOCK-045 amendment-002 ratified (Vendor-Mirror Bucket Carve-Out, PR-INGEST-703-001).** DRAFT → ACTIVE (`1fedce8`); manifest entry (`10d30bb`); post-ratification addendum for rolling-floor + retry catch-set (`074bdd2`; hash refresh `aa414f1`); L41 banked (`e2b8d7b`). Same day, Slot 4 ceremony gap cured: missing LOCK-040 am-002 manifest entry added (`32a09aa`). | Commits `1fedce8`…`32a09aa` on `main`; manifest entries. |
| 2026-07-05 | **LOCK-045 amendment-003 ratified (Bucket Successor Rename) — PR #188 merged.** Active substrate renamed to `s3://optionsrr-703-research-569016464204`; all code refs routed through `OPTIONSRR_RESEARCH_BUCKET` (`00960c4`, `94464a5`); successor notes added to legacy bucket references doc-wide (`e54c96b`); ceremony-guarded files reverted to pinned bytes (`cbec246`, `214b95d`); am-002 factual inconsistency registered (`09977a3`); L42 banked (`b6e3abf`). | PR #188 merge `534f63a` on `main`; manifest entry. |
| 2026-07-05 | **Phase 5 bundle part 1 merged as PR #189.** Massive flat-files ingest + stocks/indices manifests (`71af39e`). | PR #189 merge `90555d1` on `main`. |
| 2026-07-05 | **Phase 3.5 audit filed.** Audit synthesis + 4 expert opinions committed under `optionsr_logs/audits/phase3.5/` (`8c7e545`). | `8c7e545` on `main`. |

---

## 14.6 — Pre-staged entries awaiting LOCK ratification (draft scratch)

**This section is operator-and-Computer scratch.** Entries here are
**not binding**. They become binding when (a) the corresponding LOCK
ratifies and (b) the entries are migrated into §14.1 (decisions) /
§14.2 (debt) by the same ratification commit.

### Awaiting LOCK-043 v2 ratification ~~(pending)~~ — **MIGRATED 2026-06-23 at `2e9732e`**

~~D31–D35 and K19–K29 are drafted in `LOCK-043_intrinio_substrate_and_regime_service.md`
and migrate into §14.1 / §14.2 on LOCK-043 v2 ratification (commit
steps 5 and 6 of the 7-step checklist).~~

**Status:** D31–D35 migrated into §14.1 (binding). K19–K29 migrated into §14.2 (binding). D11, D12, D26 amendments applied. §14.5 status-log entry recorded with manifest entry 148. Pending only PR-DOCS-001 promotion of this workspace document into `docs/master_plan/`.

### Awaiting LOCK-043 amendment-001 ratification ~~(pending)~~ — **MIGRATED 2026-06-23 at `26582f0`**

**Status:** D36, D37 migrated into §14.1 (binding). K30, K32 (re-scoped per am-1 §K32), K33 migrated into §14.2 (binding). K31 cleared at drafting time — recorded in §14.5 status-log entry above, **not** migrated to §14.2. Three commits on top of `2e9732e`: `67d843f` (ratify) → `69dc88d` (YAML self-pin) → `26582f0` (manifest format fix). Manifest entry 149. Pending only PR-DOCS-001 promotion of this workspace document into `docs/master_plan/`.

<details>
<summary>Original pre-stage entries (preserved for audit)</summary>

**Decisions (will migrate to §14.1):**

| # | Decision | Source |
|---|---|---|
| D36 | US Security Master sanctioned as research-time canonical reference dataset at `s3://optionsrr-intrinio-…/security_master/`, snapshot-versioned by date, point-in-time integrity. Resolves the ticker→FIGI→SECURITY_ID resolution gap, K26 sector lookup precursor, and the options-universe pre-filter dependency. Sole writer: `scripts/backfill_intrinio_security_master.py`. | LOCK-043 am-1 §I.security_master |
| D37 | US Fundamentals sanctioned in *limited scope* at `s3://optionsrr-intrinio-…/fundamentals/`: standardized income/BS/CF statements, 130+ calculated ratios & metrics, company metadata (SIC, sector, industry, employees), IPO history. As-reported, insider, 13F, raw filing text, XBRL searchable notes, aggregate-by-SIC, FRED series, news, and press releases are explicitly **out of scope** under am-1; future inclusion requires a chartered hypothesis cite. Sole writer: `scripts/backfill_intrinio_fundamentals.py`. | LOCK-043 am-1 §I.fundamentals |

**Debt (will migrate to §14.2):**

| # | Debt | Why we take it | Trigger to address |
|---|---|---|---|
| K30 | Deferred fundamentals components: as-reported, insider transactions, 13F institutional holdings, raw 10-K/10-Q/8-K text, XBRL searchable notes. | Not on the L1–L6 critical path; storage and API cost without identified research demand. | A chartered hypothesis cites the deferred component as a required input. |
| K31 | Fundamentals subscription gate. | Standard equity package may not include US Fundamentals; subscription tier needs operator confirmation. | Operator records subscription status in §14.5 status log; am-1 §I.fundamentals ingest does not run before that entry. |
| K32 | SIC→GICS sector crosswalk. Security Master delivers SIC; LOCK-043 §I.financial_sector_declaration mandates gate enforcement on GICS 40 (Financials) and 60 (Real Estate). | GICS classifications are licensed and not yet procured; SIC + operator-maintained crosswalk covers the gate's enforcement need at the cost of manual maintenance. | GICS licensing or adoption of an equivalent free classification. |

**Sequencing constraint added by am-1:**

Ingest order is fixed by dependency: stocks → security_master → indices →
`compute_regime_state.py` first cycle → first Q-B charter → options →
fundamentals. Deviation from this order requires a §14.5 status-log
entry citing rationale; the order itself is enforced by `query_intrinio`
at the gate level (a hypothesis citing `query_intrinio_options` before
options ingest completes is rejected).

</details>

### Awaiting fugu K-debt filings (no LOCK; separate operator commit)

PR-GOV-001 (LOCK-042 allowlist drift), PR-GOV-002 (UW token name drift),
PR-GOV-003 (TradingState IBKR remnant), PR-DEP-001 (scikit-learn pyproject
declare), PR-MODEL-001 (claude-fable-5 retirement — SUPERSEDED by the
2026-07-03 Fable 5 reactivation, LOCK-040 am-002 / PR #187 · `6746c76`;
do not execute), PR-TRACK-001 (.gitignore
+ 94 untracked files).

Drafted in `fugu_audit_kdebt_filings.md` (workspace). These do not migrate
to §14.1/§14.2; they migrate to a new `optionsr_logs/governance/fugu_audit_2026-06-23.md`
on operator commit. §14.5 receives a single status-log entry recording the
filings.
