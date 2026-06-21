# OptionsRR — Quant Army Charter

**Version:** v1.1
**Date:** 2026-06-20
**Status:** Operator-confirmed in chat (v1.0 §1–§10, v1.1 adds §6 Universe definitions). Becomes constitutional once squash-merged to `docs/charters/QUANT_ARMY_CHARTER.md`.

**Changelog:**
- **v1.1 (2026-06-20)** — Added §6 Universe definitions (`liquid_priced` interim universe; `optionable_liquid` target state when Massive options lands). Renumbered subsequent sections: old §6→§7, §7→§8, §8→§9, §9→§10, §10→§11.
- **v1.0 (2026-06-20)** — Initial ratification.

---

## 1 — Why this charter exists

OptionsRR was originally conceived as an **army of LLM quants**, not as a guild
building a single Hypothesis Agent that the guild itself half-quants for. The
codebase drifted from that intent: `family_allowlist`, `_MECHANISM_MIN_CHARS`,
`RUNNABLE INVENTORY`, the 0DTE-only Edge Research Charter, and the single-agent
M3 pipeline are all examples of **the guild doing the quants' jobs**.

This charter restores the original intent. It is the constitutional document
that defines:

- What an OptionsRR quant *is*
- What the guild builds *for* quants
- What the guild does *not* build (because it would be quant work)
- How quants are spawned, scored, and retired
- How the army's output reaches paper and live capital

Everything in Master Plan v2 §3 and §4, and any future research-side LOCK, is
downstream of this document.

---

## 2 — The two populations (precise definitions)

OptionsRR has exactly two populations of intelligent actors. Confusing them is
the root cause of every architectural drift to date.

### 2.1 — Guild (build-time)

The **guild** is the population of humans (the operator) plus Claude-in-IDE
working through PRs. The guild's job is to build and maintain the *infrastructure*
that makes quant work possible. Concretely:

- The data lake (Massive bars now; Massive options, Massive indices next; ORATS/UW optional re-add)
- The deterministic tools quants use (`query_lake`, `compute`, `cite`, `cemetery.search`, `memo.submit`)
- The Memo Writer formatter / submission contract
- The Campaign Runner (deterministic execution of pre-registered test plans)
- The Gate (four-metric + Wilson + Disjoint-OOS Council)
- The Board (3-Opus advisory)
- The Reporting Agent (A1, A2, B1, B2)
- The broker adapters (tastytrade cert sandbox, Alpaca paper)
- The runtime stack (Runtime Orchestrator, Risk Agent, Execution Agent, Monitor, Regime)
- The LOCK ledger, ship-rule check, CI

The guild **does not**:

- Author hypothesis templates
- Enumerate "valid feature families"
- Set character-count floors on mechanism prose
- Whitelist "runnable columns"
- Write the per-book mechanism backlogs (`structural levels / opening gap / dealer gamma / intraday VRP`)
- Pick which charter persona a quant should adopt

All of those are quant work.

### 2.2 — Quant Army (runtime)

The **quant army** is the population of LLM agents that perform the actual
research work. Each quant is a single LLM session given:

- The Edge Research Charter for the book it is working in
- Tool access to the lake and supporting services
- A scratchpad for intermediate work
- The cemetery + retest queue (so it does not repropose dead edges)
- A memo submission contract (the schema its output must satisfy)

The quant **does**:

- Read the charter
- Decide what to investigate (self-declared specialization)
- Form a mechanism-first hypothesis grounded in literature and market structure
- Query the lake to test the hypothesis empirically
- Construct any features it needs (these features live in its memo, not in a guild-curated library)
- Check the cemetery for prior-art collisions
- Write a memo-grade pre-registration
- Submit the memo to the gate

The quant **does not**:

- See the gate's pass/fail logic (it sees thresholds via the charter, but the gate code is not in its context)
- See other quants' in-flight work
- Vote on its own memo
- Decide what runs in paper or live

---

## 3 — The contracts between guild and army

The interface between the two populations is narrow and contractual. There are
exactly four contracts.

### 3.1 — Tools contract

The guild guarantees that the following deterministic tools exist, are versioned,
are tested, and return auditable outputs:

| Tool | Purpose | Auditability |
|---|---|---|
| `query_lake(symbols, start, end, fields, transforms)` | Parameterized read from the lake; returns a dataframe | Every call logged with arguments + result hash |
| `compute(expr, inputs)` | Safe numeric operations on dataframes | Expression + input hashes logged |
| `cite(query)` → list of papers | Literature search grounded in a vetted corpus | Query + returned paper IDs logged |
| `cemetery.search(hypothesis_sketch)` | Semantic + structural lookup against dead hypotheses | Query + matches logged |
| `retest_queue.check(hypothesis_sketch)` | Lookup against retest-queue exclusions | Query + matches logged |
| `memo.submit(payload)` | The only path from quant to gate | Payload schema-validated, hashed, persisted |

The quant has access to these tools and **no others**. No network access. No
arbitrary code execution. No filesystem writes outside its scratchpad.

### 3.2 — Charter contract

The guild publishes one or more Edge Research Charters (see §4). Each charter
defines, for one holding-period book:

- **What counts as a valid mechanism** (the four-part requirement: counterparty, persistence reason, capacity bound, falsifiable prediction)
- **What is constitutionally forbidden** (indicator-nostalgia, backtest-shopping, post-hoc rationalization, cemetery retread)
- **The relationship between charter and gate** (which metrics the charter expects the gate to apply to this book)

Charters do **not** enumerate mechanisms, feature families, or hypothesis
templates. They define the *rules of the discipline*, not its content.

### 3.3 — Gate contract

The guild guarantees that any memo submitted via `memo.submit` will be:

1. Validated against the submission schema (rejected with a structured error if malformed)
2. Cemetery-checked (rejected if it collides with a dead hypothesis)
3. Retest-queue-checked (rejected if it collides with an excluded retest)
4. Passed to the Campaign Runner for execution exactly as the memo pre-registered
5. Scored by the gate using the metrics the memo pre-registered
6. Forwarded to the Board for advisory review if the gate passes
7. Surfaced to the operator via the A1 report

The quant's pre-registered test plan is **immutable** after submission. The
guild does not modify it, re-window it, or apply post-hoc metric substitutions.

### 3.4 — Identity contract

Each quant invocation receives a stable identifier and is associated with:

- A spawn timestamp
- The charter version it ran against
- The tool versions it called
- A scratchpad URI
- The memo it produced (if any)

This is the audit trail. The operator can replay any past quant's research arc
deterministically up to the LLM call (the LLM itself is non-deterministic; the
*context* given to it is deterministic).

---

## 4 — Charter system (per-book, shared rules)

The Edge Research Charter system has **five files**, replacing the single
0DTE-only document:

| File | Content | Status |
|---|---|---|
| `docs/charters/EDGE_CHARTER_SHARED.md` | Constitutional rules: four-part mechanism, prereg-first, no-indicator-nostalgia, cemetery check, gate relationship, memo schema | UNBUILT |
| `docs/charters/EDGE_CHARTER_H0_0DTE.md` | Renamed from existing `docs/zero_dte/EDGE_RESEARCH_CHARTER.md`; remains data-blocked until H0 substrate exists | EXISTS (needs rename + scope-trim) |
| `docs/charters/EDGE_CHARTER_H1_2_4day.md` | H1-specific: counterparties at 2–4 day hold, persistence reasoning, capacity bound, structural realities | UNBUILT |
| `docs/charters/EDGE_CHARTER_H2_weekly.md` | H2-specific | UNBUILT |
| `docs/charters/EDGE_CHARTER_H3_position.md` | H3-specific (position trades, 2–8 weeks) | UNBUILT |

A quant is spawned with **exactly one book assignment** and reads
`EDGE_CHARTER_SHARED.md` + the matching per-book charter. It does not see the
other books' charters.

Authoring H1/H2/H3 charters is real research effort. It is scheduled as a
defined deliverable in Master Plan v2 §12. Until those charters exist, the army
cannot operate in those books.

This rework is **LOCK-040** when it is opened.

---

## 5 — Spawning, parallelism, scoring, retirement

### 5.1 — Spawn

Each research cycle, the **Quant Runner** (guild-built, deterministic) spawns
N quants. N is configurable; the starting value is **N=3**. Each spawn:

1. Selects a book (round-robin across active books — H1, H2, H3 initially)
2. Selects an origination mode (manual seed, backlog seed, or autonomous)
3. Loads the shared charter + the book's charter into the quant's context
4. Loads the cemetery + retest queue snapshots
5. Hands the quant the tool handles
6. Starts the quant

Quants run in parallel. They do not communicate.

### 5.2 — Parallelism cap

The Quant Runner enforces a **hard concurrency cap** to control cost and
contention on the lake. Initial cap: N=3 concurrent. Future scaling is a
LOCK-tracked decision, not an unbounded knob.

### 5.3 — Scoring (deferred)

The army does not score itself. The **gate + board + paper-evidence window**
score memos, and the memos' downstream P&L scores the quants implicitly.

A future LOCK (not in scope today) may introduce per-quant track records
(memo-acceptance rate, gate-pass rate, paper-substrate Sharpe of accepted
memos). Until then, every quant is treated identically.

### 5.4 — Retirement

A quant has no persistence across cycles. Each cycle spawns fresh quants. The
scratchpad and memo are persisted as artifacts; the quant identity itself is
ephemeral.

This is a deliberate choice: it prevents an army member from accumulating
biases or "house style" across cycles, and it keeps each cycle's research arc
fully reproducible.

---

## 6 — Universe definitions

The army queries the lake through `query_lake` (tools contract §3.1), scoped
by a **named universe**. A universe is a constitutional artifact: it defines
who is in and out of the trade-able set on any given date. Universes are
append-only and operator-ratified — quants do not invent new universes mid-cycle.

### 6.1 — `liquid_priced` (interim, current state)

The operating universe today, while the lake holds only Massive bars
(equities OHLCV + transactions).

**Predicate, evaluated per `(symbol, date)`:**

1. `close(symbol, date) >= $10.00`
2. `mean(dollar_volume(symbol, [date - W, date - 1])) >= $10_000_000`

where `W` is the **liquidity window in trading days**, declared at the memo
level (see §6.3). The predicate is evaluated **as-of each date** in a query
range — a symbol that qualifies in 2018 but is delisted in 2021 is included
for 2018 dates and excluded for 2022 dates. Survivorship is handled by the
lake; universe membership is the per-date filter on top.

**Data dependencies:**
- Massive bars (`close`, `volume`) — present

**Status:** active. The default universe for all army research today.

### 6.2 — `optionable_liquid` (target, when options data lands)

The target-state universe once Massive options is in the lake. Adds a third
predicate:

3. `has_listed_options(symbol, date) == True` (point-in-time)

**Data dependencies:**
- Massive bars — present
- Massive options reference data (for the point-in-time optionable roster) — UNBUILT

**Status:** target. The rename from `liquid_priced` to `optionable_liquid` is
a constitutional change tracked under the same future LOCK that adds the
options-chain query tool (`query_options_chain`). Until that LOCK lands,
`liquid_priced` is the universe of record.

### 6.3 — The liquidity window `W` is a memo-level parameter

`W` is declared by each quant in its memo's pre-registration. It is **not**
a `query_lake` parameter — the tool reads `W` from the active memo context.
This keeps `query_lake` parameter-light and forces methodological choices
into pre-registration where the gate can record and enforce them.

- **Default `W`:** 21 trading days (one trading month)
- **Allowed range:** 20 ≤ W ≤ 60 trading days
- **Per-memo:** exactly one `W` per memo; cannot vary across queries within a single research arc
- **Cemetery + retest queue:** entries are keyed on `(hypothesis_sketch, universe, W)` so two memos using different windows on the same hypothesis sketch are not treated as collisions

A memo that wants `W` outside [20, 60] must open a separate LOCK to expand
the range; this is a constitutional change, not a research choice.

### 6.4 — Future universes

Additional named universes (e.g. `liquid_priced_large`, `liquid_priced_sector_x`)
are append-only and added by operator PR with a documented predicate. Quants
cannot invent new universes; they choose among ratified ones.

---

## 7 — What this retires from the current codebase

When LOCK-041 (Quant Army infrastructure) lands, the following guild-authored
constraints are **retired**:

| Construct | Location | Why it retires |
|---|---|---|
| `family_allowlist` | `agents/research/generated_hypothesis.py` (~line 85) | Guild enumerating valid hypothesis families is guild-doing-quant-work |
| `_MECHANISM_MIN_CHARS = 120` | same file | Mechanism quality is Board's job, not character count |
| `RUNNABLE INVENTORY` (column whitelist + stats summary) | `build_generation_prompt` | Replaced by `query_lake` tool — quant queries what it needs |
| 0DTE-only charter coupling | `docs/zero_dte/EDGE_RESEARCH_CHARTER.md` as sole charter | Replaced by 5-file charter system (§4) |
| Single Hypothesis Agent run per cycle | `agents/research/hypothesis.py` callsite | Replaced by Quant Runner spawning N quants |

These retirements are tracked under **LOCK-042** (Retirement of guild-authored
research constraints), opened jointly with LOCK-041.

---

## 8 — Origination modes (reframed)

The four origination modes from §3.1 of Master Plan v2 survive, but their
*meaning* changes — they now describe **what seed the quant is spawned with**,
not what entity originated the hypothesis:

| Mode | Seed given to the quant | Status |
|---|---|---|
| **M1 — Manual** | Operator-written seed sentence | Works |
| **M2 — Curated backlog** | Item drawn from `EDGE_BACKLOG` | Works (`agents/research/edge_backlog.py`) |
| **M3 — Autonomous** | No seed; quant operates from charter + tools + cemetery alone | Replaces current `generated_hypothesis.py` semantics |
| **M4 — Alpha-mining** | Seed surfaced by external mining engine (flow, dark pool, gamma, scanners) | Unbuilt (§13) |

In every mode, the quant does the same downstream work. M3 is the most
ambitious mode and the one most damaged by the current guild-authored
constraints; LOCK-041 + LOCK-042 specifically unblock it.

---

## 9 — Open questions deliberately left to later LOCKs

This charter does not decide:

- **Per-quant track records and weighting** — left to a future LOCK after the army has produced ≥30 memos
- **Quant specialization personas** (vol / microstructure / dealer-flow / cross-section) — quants self-declare today; whether the guild ever publishes recommended persona templates is a future question
- **Cross-quant communication** — currently forbidden; whether a "peer review" stage between quants and Board is useful is a future question
- **Multi-LLM army** (Claude + GPT + Gemini quants in the same army) — currently single-vendor; future LOCK
- **Memo throughput targets** — set after observing real production rate
- **Cost controls beyond the concurrency cap** — future LOCK
- **The 12-6-9 (or replacement) gate threshold catalog** — explicitly deferred per Master Plan v2 §5 edit point; gate thresholds depend on what the army actually produces

---

## 10 — Relationship to existing LOCKs and Master Plan v2

This charter, when ratified, becomes the constitutional reference for:

- **Master Plan v2 §1** — third asymmetry (guilds vs agents) gets a one-paragraph amendment naming the army explicitly
- **Master Plan v2 §2 (2a)** — research-side diagram redrawn to show N parallel quants feeding Memo→Campaign→Gate→Board
- **Master Plan v2 §3** — full rewrite of 3.1, 3.2 (charter), 3.3 (memo); new 3.2b (tools); 3.6 (board) updated to N-memos-per-cycle
- **Master Plan v2 §4** — full rewrite to make Quant Army a first-class runtime population
- **Master Plan v2 §6** — three new LOCK candidates:
  - **LOCK-040** Charter system rework (5 files)
  - **LOCK-041** Quant Army infrastructure (Quant Runner, tools, scratchpad, submission contract)
  - **LOCK-042** Retirement of guild-authored research constraints
  - Future LOCK (TBD when Massive options lands) — `query_options_chain` tool + `optionable_liquid` universe rename
- **Master Plan v2 §12** — roadmap rebuilt around army deployment phases

This charter does **not** retroactively invalidate any prior LOCK. LOCK-034
(holding-period books H0–H3), LOCK-036 (fail-closed promote.py counter),
LOCK-038 (LLM authority boundary) all stand. This charter is additive — it
defines the population that LOCK-038 was constraining.

---

## 11 — Ratification

This document was **operator-confirmed at v1.0 on 2026-06-20** in the master
plan v2 conversation. Constitutional status attaches when the operator
squash-merges it to `docs/charters/QUANT_ARMY_CHARTER.md`, same operator-commit
pattern as A1 / A2 paper-and-live authorizations.

On ratification:

1. The operator opens LOCK-040 (charter rework), LOCK-041 (army infra), LOCK-042 (retirement)
2. Master Plan v2 §1, §2, §3, §4, §6, §12 are amended per §9 above
3. The existing single-agent M3 path continues to operate against the existing 0DTE charter until LOCK-041 + LOCK-042 land — the codebase is not broken in the interim
