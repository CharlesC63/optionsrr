# Autonomous research loop (LOCK-030)

Research → prereg → campaign → deterministic four-metric advancement gate →
unanimous three-Opus Board sign-off → **self-promote to `current_paper`** → self-launch
the next campaign — with **no per-cycle human action**. Advancing to `current_live`
(real capital) is **PROHIBITED to the loop** and stays human-gated. **There is no
live-order path.** The scheduler ships **DISABLED**.

## The cycle (`src/optionsr/agents/research/loop.py::run_cycle`)

1. **Preflight controls** — halt if disabled, kill file present, promotion cap hit, or
   an anomaly was flagged.
2. **Hypothesis** — the Hypothesis agent drafts the next edge from the
   `EDGE_RESEARCH_CHARTER` backlog. **A proposal with no mechanism statement is dropped**
   ("no mechanism → no campaign"). The agent has zero trading authority (Invariant 3).
3. **Cemetery check** — skip dead cells (`data/cemetery.parquet`).
4. **Commit the prereg FIRST** — the git-order discipline. Under full autonomy this is the
   audit trail, not an approval checkpoint.
5. **Run the campaign** on the existing sims/strategy engines (regime-agnostic until the
   regime verdict is GREEN).
6. **Evaluate the FULL gate** via `lib/afml/gates.py` ONLY — the four-metric ship rule
   (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net Sharpe > 1.0) with the minBTL/UNDERPOWERED
   guard, **plus the mandatory disjoint-OOS delta-1 confirmatory verdict** (#113 lesson).
   **No hand-rolled gate literals** (LOCK-027 §7).
7. **Trial manifest +1** (`scripts/log_trial.py`).
8. **Dispositions:** FAIL → cemetery-write the failures; UNDERPOWERED → no FAIL, no
   cemetery; ADVANCE → the Board.
9. **Survivor → unanimous three-Opus Board sign-off** → write the auto-promotion record →
   **self-promote to `current_paper`** via `promote.py`.

## The binding check vs the Board (LOCK-030 D3)

The **deterministic recompute + the four-metric gate is the binding pass/fail**. The three
LLM Board agents (Auditor + Tester + Risk) are spawned **only on an ADVANCE survivor** and
are **veto-only**: all three must PASS (unanimity, per §6.3), but they can **never** turn a
deterministic FAIL into a pass — a FAIL never reaches the Board. Any CONCERNS/FAIL → no
promotion; the campaign is routed to `needs_human_review/`.

## §16 amendment (paper tier ONLY, LOCK-030 D2)

Manual §16 requires three Opus signatures before paper entry. LOCK-030 amends §16 **for the
`current_paper` tier only** so those three signatures may be produced **autonomously** by
the loop's Board agents. The signed record is the append-only, **hash-logged**
auto-promotion record at `optionsr_logs/auto_promotions/AUTO-PROMO-<correlation_id>.md`
(three verdicts + report URIs + gate result + correlation id; sha256 in `HASHLOG.txt`).
`current_live` is carved OUT: it keeps human Opus signatures + operator merge + a future
live-risk LOCK.

## The safety boundary (LOCK-030 D4)

With no per-cycle human checkpoint, the standing controls (`controls.py`) ARE the boundary —
hard requirements, hermetically tested, present before the scheduler is armed:

| control | behavior |
|---|---|
| global enable flag | scheduler ships DISABLED; the loop never self-arms |
| kill file | checked at the top of every cycle AND mid-cycle → halt immediately |
| per-period promotion cap | loop halts when the cap is hit, awaiting operator review |
| halt-on-anomaly | metric/data/registry drift, a Board-agent error, or repeated dissent → freeze |

`promote.py` independently enforces the ceiling: a **loop-initiated `current_live` is
rejected** with `LoopLivePromotionRejected` (no human live-risk grant exists). The loop only
ever requests `current_paper`.

## Arming (a separate, explicit operator action)

The scheduler is `scripts/research/com.optionsrr.research-loop.plist.disabled` (DISABLED).
The one-cycle entry is `scripts/research/run_loop_cycle.py`, disabled by default. To arm:

```bash
touch optionsr_logs/research/ENABLED                 # global enable flag
# edit + install the plist (set Disabled=false, fix absolute paths), then:
launchctl load ~/Library/LaunchAgents/com.optionsrr.research-loop.plist
```

Halt at any time:

```bash
touch optionsr_logs/research/KILL                    # checked at top of every cycle
```

**Team wired (PR-Autonomous-Team-Wiring).** The production `LoopConfig` is now assembled by
`scripts/research/run_loop_cycle.py::build_loop_config` — the real `ClaudeHypothesisAgent`,
`EdgeCampaignRunner`, three `ClaudeBoardReviewer`, the edge-report writer, and a `promote.py`
adapter (force + sha256). It stays **disabled by default**: `build_loop_config(enabled=False)`
and the preflight halt mean landing this PR still cannot run a cycle. The operator arms it
explicitly (above) or runs the supervised smoke once:

```bash
PYTHONPATH=src python scripts/research/smoke_one_cycle.py   # one real cycle, in-process arm
```

### The edge framework + the engine (PR-Autonomous-Team-Wiring)

The quant agent researches **options edges** (recurring mispricings that pay after costs)
across three sources: vol-pricing (ORATS lake), dealer-flow (UW GEX/flow), and multi-signal
confluence. The 12 seed edges live in `optionsr_logs/research/EDGE_BACKLOG.md` (machine mirror:
`agents/research/edge_backlog.py`). `EdgeCampaignRunner` builds the exact trigger event series
over a **discovery window + a disjoint OOS window** (#113, asserted both directions) and prices
the edge's structure by **reusing the proven simulators** — `iron_condor_sim`
(short premium) and `debit_vertical_sim` (long premium) — over the lake + Massive bars. It
returns the raw series the gate consumes and **never computes a verdict**. An edge whose trigger
data is not in the historical store (UW GEX history / an event calendar) or whose structure has
no simulator (calendars) returns **blocked-on-data / -engine** → logged to
`optionsr_logs/discovery_inbox.md`, **never cemeteried**. **Every campaign** writes a
calibration report to `optionsr_logs/reports/<edge_id>_<date>.md` (pass, fail, or blocked); the
forward 25+-instance calibration is the paper-trading phase that begins only after promotion.

## Agent auth (LLM agents only, LOCK-030 D6)

The Hypothesis agent and the three Board reviewers call Claude headless and authenticate via
`ANTHROPIC_API_KEY` from `~/.optionsrr/.env` ONLY (never hardcoded, never logged; the
`sk-ant-` shape is caught by `scripts/secret_scan.py`). `anthropic` is lazy-imported, so the
loop core and all hermetic CI tests are SDK-free. The deterministic pipeline (campaign, gate,
Tester recompute) makes no LLM calls.

## Observability

Every side-effectful action emits a `lib/activity_log` event under one campaign
`correlation_id` (`research.hypothesis_drafted`, `research.prereg_committed`,
`research.campaign_launched`, `research.gate_result`, `research.board_verdict`,
`research.auto_promotion_record_written`, `research.cemetery_write`, `research.promotion`),
with secret redaction. See `optionsr_logs/policies/OBSERVABILITY_POLICY.md`.
