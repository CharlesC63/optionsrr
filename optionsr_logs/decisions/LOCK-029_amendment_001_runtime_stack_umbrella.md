# LOCK-029 Amendment 001 — Runtime Trading Stack Umbrella

**Status:** ACTIVE
**Date drafted:** 2026-06-21
**Operator:** Charles Lyding
**Amends:** LOCK-029 (Broker stack closure; tastytrade-only; httpx unification path) — 2026-06-20
**Authority:** Master Plan v2 §6.2.1 (umbrella structure), §6.4 step 6 (amendments as separate manifest entries), §6.6 (LOCK-029-umbrella sequence to first paper trade), §8.6 (deferred questions resolved here at LOCK-029-draft-time)
**Folds:** —
**Superseded by:** —

---

## Context

Master Plan v2 §6.2 anchors LOCK-029 as the **thin umbrella for the runtime
trading stack** (L1–L6 ladder + Reporting Agent + broker adapters). The
ratified LOCK-029 (2026-06-20, D1–D11) is a **closure LOCK** that ratifies
the present broker-stack steady state (tastytrade-only, cert-sandbox, httpx
ordering invariant). Closure content is correct and load-bearing for any
future broker work; the umbrella content the plan reserves LOCK-029 for is
distinct and additive.

Per §6.4 step 6 ("amendments live as separate files and get their own manifest
entries") and the LOCK-023 amendment_001/003/004 precedent, the umbrella
content lands as an **amendment**, preserving the closure ratify commit and
adding the umbrella scope as a new manifest entry.

This amendment satisfies the §6.6 sequence:

> 1. Quant Army trio lands (LOCK-040 → 041 → 042) ✅ ratified 2026-06-21
> 2. **LOCK-029 umbrella lands** ← this amendment
> 3. `agents/broker/` code accretes; sub-LOCKs L3/L4/L5/L6 ratified as warranted (LOCK-044+)
> 4. First **equity-only** strategy promotes to paper on Massive bars lake

---

## Sub-decisions

### A1 — Scope: the runtime trading stack

The runtime trading stack consists of **eight deterministic components**, all
under `src/optionsr/agents/broker/`:

| Component | Authority | Status today |
|---|---|---|
| **L1 Intent** | deterministic | unbuilt |
| **L2 Sizing** | deterministic | unbuilt |
| **L3 Risk** | deterministic | unbuilt (`risk.py` empty) |
| **L4 Execution — tastytrade cert adapter** | deterministic | built (LOCK-028) |
| **L4 Execution — Alpaca paper adapter** | deterministic | unbuilt |
| **L5 Reconciliation** | deterministic | unbuilt |
| **L6 HARD-tier Monitor** | deterministic | unbuilt |
| **Reporting Agent** (A1, A2, B1, B2) | deterministic | unbuilt |

No component of the runtime stack is LLM-mediated. LLM advisory (Monitor
SOFT-tier under LOCK-040 D2) is a separate observer; it is not part of L1–L6
and never emits orders.

### A2 — Authority class: deterministic forever

Per LOCK-040 D2 row 1, the runtime trading stack is **deterministic forever**.
Pure Python; on-disk inputs only; no Claude call surface anywhere on
L1→L2→L3→L4→L5→L6→Reporting. Modification of the authority class requires
a new LOCK that explicitly amends LOCK-040 and this amendment.

### A3 — Location

All eight components live under `src/optionsr/agents/broker/`. The directory
already exists. Sub-paths:

```
src/optionsr/agents/broker/
├── tastytrade_adapter.py        (LOCK-028)
├── alpaca_adapter.py            (A1, unbuilt)
├── intent.py                    (L1, unbuilt)
├── sizing.py                    (L2, unbuilt)
├── risk.py                      (L3, exists empty)
├── reconciliation.py            (L5, unbuilt)
├── monitor.py                   (L6 HARD, unbuilt)
├── state.db                     (L5 reconciliation store — see A6)
└── exit_queue/                  (L6→L1 exit handoff — see A7)
```

Reporting Agent lives at `src/optionsr/agents/reporting/` (sibling, not under
`broker/`) because it spans research-side (A1) and live-side (A2, B1, B2)
artifacts:

```
src/optionsr/agents/reporting/
├── a1_pre_paper.py
├── a2_pre_live.py
├── b1_daily_ops.py
└── b2_weekly_ops.py
```

### A4 — Asset class scope: options-aware from day 1

The umbrella commits to **three asset classes from day 1**:

1. **Equities** (single-leg, cash)
2. **Multi-leg equity options spreads** (single-ticker, multi-leg `OrderSpec.legs`)
3. **Cash-settled European-style index options** (SPX, NDX, RUT — multi-leg)

Schemas (`OrderSpec`, `OrderLeg`, `OrderResult`, `Quote`, `AccountEvent` in
`contracts.py` LOCK-003) are already options-aware. No retrofit when
LOCK-043 lands and Massive options + indices arrive — the contracts carry the
multi-leg payload from L1 to L4 unchanged; only the strategy's `OrderSpec.legs`
content differs between equity-only and options strategies.

Today's reality: only equity bars exist in the lake, so only equity strategies
can be authored. The stack runs equity-only until LOCK-043 enables
`query_options_chain`.

### A5 — Strategy entry rule

A strategy "going live" means: **its strategy id is added to the ladder's
allow-list** at `config/runtime/strategy_allowlist.yaml` (single writer:
`scripts/promote.py`, LOCK-002 firewall extension). Nothing else changes in
the ladder.

The allow-list has **two tiers**:
- `paper:` — strategies routed to Alpaca paper adapter
- `live:` — strategies routed to tastytrade cert sandbox adapter (cert-only
  per LOCK-029 D4; live-order path remains unreachable until a future LOCK
  opens it)

`promote.py` is the sole writer. Operator squash-merge of A1 promotes a
strategy from research → `paper:`. Operator squash-merge of A2 (after the
paper-evidence window) promotes from `paper:` → `live:`. Both squash-merges
are gated on the fail-closed counter (LOCK-036).

### A6 — Reconciliation store

**Resolution of §8.6 Q1:** L5 reconciliation store is **sqlite at
`agents/broker/state.db`** with WAL mode.

- **Sole writer:** L5 reconciliation (`reconciliation.py`)
- **Readers:** L1 (current positions), L3 (risk limits), L6 (open-position
  HARD-tier checks), Reporting Agent (B1/B2 P&L), `promote.py` (paper-evidence
  attestation for A2)
- **Schema:** versioned via `schema_version` table; migrations land as
  sub-LOCK if the schema changes shape
- **Backups:** the file is included in the Mac-mini rsync mirror (Phase C)
- **Constitutional commitment:** sqlite is the umbrella's choice. If a
  future strategy needs sub-millisecond position lookups, a sub-LOCK may add
  an in-memory layer in front; the on-disk truth stays sqlite

### A7 — L6 exit path

**Resolution of §8.6 Q2:** L6 writes HARD-tier exits to a **file-based exit
queue** at `agents/broker/exit_queue/<timestamp>_<strategy>_<uuid>.json`.

- L6 produces exit `OrderSpec` files using atomic write (`tmp/` + rename)
- L1 on every cycle: **drain `exit_queue/` first**, then read strategy
  intents from the allow-list — exits cannot be starved by new intents
- Drained files move to `exit_queue/processed/` for audit
- The exit `OrderSpec` flows L1 → L2 → L3 → L4 like any other order; the
  queue is only the inbox, not a parallel pipeline

### A8 — L6 market-data source

**Resolution of §8.6 Q3:** L6 receives quotes via the **broker adapter's
quote stream**, not the research lake.

- `BrokerAdapter` Protocol (LOCK-028) already specifies sequence-of-`Quote`
  streaming
- L6 subscribes to the quote stream for tickers in open positions
- Research lake (`scripts/backfill_massive.py`, end-of-day writer) is for
  backtests only — not suitable for live HARD-tier monitoring
- For Alpaca paper: Alpaca's paper-tier quote stream is the L6 source for
  paper strategies; for tastytrade cert: tastytrade's quote stream. Both are
  adapter-internal — no separate live-feed infrastructure

### A9 — Reporting Agent scope

The Reporting Agent owns **four artifact templates**:

| Report | Trigger | Reads | Writes |
|---|---|---|---|
| **A1 pre-paper** | Gate ADVANCE + Board unanimous PASS | Gate verdict JSON, prereg, audit reports | `optionsr_logs/reports/promotion/<strategy>/A1.md` |
| **A2 pre-live** | Paper-evidence window clears | A1 + paper-window state.db + drift events + reconciliation | `optionsr_logs/reports/promotion/<strategy>/A2.md` |
| **B1 daily ops** | End of trading day | state.db, exit_queue/processed, fills, P&L | `optionsr_logs/daily/<YYYY-MM-DD>.md` |
| **B2 weekly ops** | End of trading week | Five B1 reports + drift + regime + Sharpe vs prereg | `optionsr_logs/weekly/<YYYY-Www>.md` |

All four are deterministic Python writing markdown. No LLM in the report
generation path. Operator reads A1 and A2 before the two squash-merges that
gate paper and live promotion respectively. B1/B2 are advisory reads — no
operator action required unless they surface a drift or kill event.

### A10 — Component sub-LOCK allocation

Per §6.6, component-level sub-LOCKs (LOCK-044+) accrete only where authority
is non-obvious. The umbrella does **not** pre-allocate. Sub-LOCKs are written
when:

- A component's authority class would deviate from "deterministic forever"
  (none are planned to)
- A new single-writer artifact is introduced (e.g., `state.db` is already
  named here, so no sub-LOCK needed)
- A second broker adapter is added (Alpaca paper adapter is named in A1 but
  its single-writer / cert-equivalent boundary is a sub-LOCK candidate)
- An asset-class boundary is crossed in a way A4 does not already cover

If a component lands without authority ambiguity, no sub-LOCK is required.
The umbrella + LOCK-040 D2 row 1 already provides full constitutional cover
for routine implementation work.

### A11 — Build sequence after ratify

The umbrella does **not** mandate a strict build order for L1–L6, but the
following dependency order is the only one that compiles:

1. **L4 Alpaca paper adapter** (sibling to existing tastytrade cert adapter)
2. **L3 Risk** (file exists empty; needs sizing input to risk-check)
3. **L1 Intent** + **L2 Sizing** (parallelizable; both produce `OrderSpec` shapes)
4. **L5 Reconciliation** + sqlite schema
5. **L6 HARD-tier Monitor** + exit_queue
6. **Reporting Agent** (A1 first — gates the first paper promotion)
7. **First equity-only strategy** chartered, gated, A1-promoted

Each step is one Claude Code Lead PR. Each Lead PR follows the standard
session shape: scope, acceptance tests, hook compliance, no `Co-Authored-By:
Claude` / `🤖 Generated with Claude Code` in commits. Sub-LOCK only where A10
warrants.

### A12 — What this amendment does NOT do

To pre-empt misreading:

- Does **NOT** alter LOCK-029 D1–D11 closure content. Today's tastytrade-only
  + cert-only + httpx-ordering invariants stay verbatim.
- Does **NOT** open the live-order path. Cert-only assertion in LOCK-029 D4
  stays load-bearing. Live capital remains gated on a future LOCK that
  explicitly opens it.
- Does **NOT** purchase Massive options data or trigger LOCK-043. Options
  schemas are pre-wired (A4); options data is a separate operator decision.
- Does **NOT** instantiate any strategy. The first strategy is a Quant Army
  output that lands after the ladder + Reporting are built.
- Does **NOT** authorize the autonomous research loop to write to the live
  ladder. LOCK-030 D2 (self-promote to `current_paper` only) remains binding.

---

## Acceptance criteria (pre-ratify)

| Check | Method | Status |
|---|---|---|
| LOCK-029 closure content (D1–D11) unchanged | `diff` against ratified `LOCK-029_broker_stack_closure.md` | pre-verified |
| `src/optionsr/agents/broker/` directory exists | `test -d` | passes |
| `src/optionsr/contracts.py` `OrderSpec.legs: list[OrderLeg]` exists | grep | passes |
| `BrokerAdapter` Protocol present (LOCK-028) | grep `@stable_contract.*BrokerAdapter` | passes |
| `agents/research/promote.py` exists (chokepoint reference) | `test -f` | passes |
| LOCK-040 D2 row 1 "deterministic forever" reference intact | grep | passes |
| Master Plan v2 §6.2.1, §6.4, §6.6, §8.6 references resolve | manual | passes |

---

## Rollback plan

This is an amendment, not new code. Rollback is `git revert` of the ratify
commit. No data destroyed; no contract surface altered. The umbrella content
becomes un-recorded, which means future L1–L6 work loses its constitutional
anchor — but no executable behavior changes because no code ships under this
amendment.

---

## Sequencing

Ratify is a single commit on `main`:

1. Append `LOCK-029_amendment_001_runtime_stack_umbrella.md` line to
   `lock_manifest.txt` (separate manifest entry per §6.4 step 6, matching
   the LOCK-023 amendment precedent)
2. Flip this file's status DRAFT → ACTIVE
3. Single commit, operator-self-ratify per Master Plan v2 §14.3,
   required-checks bypass

No enforcement code ships under this amendment. The umbrella scope it
ratifies is what subsequent Claude Code Lead PRs build against.

---

## Notes

This amendment completes the §6.6 sequence step 2 ("LOCK-029 umbrella
lands"). The Quant Army trio (LOCK-040 → 041 → 042) ratified 2026-06-21
unblocked this amendment; this amendment unblocks step 3 (`agents/broker/`
code accretion).

The first Claude Code Lead PR after ratify is **L4 Alpaca paper adapter** —
per A11 dependency order, the only component that compiles standalone.
Subsequent PRs walk L3 → L1+L2 → L5 → L6 → Reporting (A1) → first equity
strategy through the gate.
