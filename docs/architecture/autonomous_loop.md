# Autonomous research loop (LOCK-030)

Research → prereg → campaign → deterministic four-metric advancement gate →
unanimous three-reviewer Board sign-off (Fable 5 primary per LOCK-040 am-002) →
**self-promote to `current_paper`** → self-launch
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
9. **Survivor → unanimous three-reviewer Board sign-off** → write the auto-promotion record →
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

### The retest queue — part of the ORATS-resume checklist (PR-DATA-TRUST-048)

A gate FAIL measured on windows overlapping KNOWN data gaps routes to
`optionsr_logs/research/retest_queue.md` (`FAIL-PROVISIONAL (data coverage)`, ledger
event `research.fail_provisional_data`) instead of the cemetery — the deterministic
predicate is `agents/research/data_coverage.py` over `config/data_coverage.yaml` + the
039 lake tripwire attrs. Queued edges are SKIPPED by the Hypothesis agent (the
cemetery-skip mechanism) until their recorded gaps close. UNKNOWN coverage buries
exactly as before (fail-safe); covered-data FAILs bury exactly as before. Policy record:
`optionsr_logs/decisions/DATA_SUFFICIENCY_DISPOSITION_2026-06-12.md`.

**On ORATS resumption, the retest queue re-arms itself — the checklist is:**

1. **Top-up harvest** — re-pull `monies_forecast` / `summaries` (and any other gapped
   dataset) through present; re-verify with the coverage tripwire.
2. **Close the gaps in the same harvest PR** — flip the matching entries in
   `config/data_coverage.yaml` to `status: closed` (or narrow `gap_end`).
3. **Conditions met → queued edges re-arm automatically next cycle** — no further
   operator action: `pending_retest_edge_ids` drops every entry whose recorded
   condition now evaluates covered, and the loop re-runs each FULL campaign on the
   completed data. Sanctioned cemetery lifts (`data/cemetery_lifts.yaml`,
   operator-merged only — the loop has no write path) activate on the same condition,
   THROUGH the queue, never straight to runnable.

Re-arm is fail-CLOSED: a condition dataset the registry has never described — e.g. an
edge parked solely on a runtime-tripwire gap the registry doesn't know yet, or a
missing registry file — is NOT covered, so the edge stays parked and lifts stay inert.
Close the gap by RECORDING it (then flipping `status: closed`), never by deleting the
entry: the registry entry is the re-arm instrument.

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

## Unattended operation (Mac mini) — arming checklist (PR-LOOP-HARDEN-039)

This section is the operator runbook for fully unattended nightly operation.
Every flag name and path below has been verified against the actual code.

### Step-by-step arming

```bash
# 1. Create the enable flag (the loop checks this OR RESEARCH_LOOP_ENABLED=1/true/yes).
#    IMPORTANT: the env var match is case-sensitive — only "1", "true", "yes" work;
#    "TRUE" or "YES" do NOT arm (scripts/research/run_loop_cycle.py:94, no .lower()).
touch optionsr_logs/research/ENABLED

# 2. Copy the plist template, fix absolute paths, set Disabled=false.
cp scripts/research/com.optionsrr.research-loop.plist.disabled \
   ~/Library/LaunchAgents/com.optionsrr.research-loop.plist
# Edit the copy: replace /ABSOLUTE/PATH/TO/ with the real paths; set <Disabled>false</Disabled>.
# The plist sets PYTHONPATH but NOT RESEARCH_LOOP_ENABLED — arming relies on the flag file.

# 3. Load the agent (fires at 18:00 local, one cycle per fire, RunAtLoad=false).
launchctl load ~/Library/LaunchAgents/com.optionsrr.research-loop.plist

# 4. Verify: launchd stdout/stderr go to:
#    optionsr_logs/research/launchd.out.log
#    optionsr_logs/research/launchd.err.log
```

### Halt at any time

```bash
touch optionsr_logs/research/KILL     # checked at top of every cycle; halts immediately
launchctl unload ~/Library/LaunchAgents/com.optionsrr.research-loop.plist
```

### Kill-switches and tuning knobs

| Env / path | Default | Semantics |
|---|---|---|
| `optionsr_logs/research/ENABLED` (flag file) | absent = disabled | Touch to arm. Deleted to disarm. OR-ed with `RESEARCH_LOOP_ENABLED` env. |
| `RESEARCH_LOOP_ENABLED` | unset | Case-sensitive: only `1`, `true`, `yes` arm. `TRUE`/`YES` do NOT work. |
| `optionsr_logs/research/KILL` | absent | Touch to halt the running cycle at next check. |
| `RESEARCH_LOOP_PROMOTION_CAP` | `1` | Max promotions per period. Loop halts when cap is hit. State in `optionsr_logs/research/promotion_cap_state.json`. |
| `RESEARCH_MIRROR_DISABLED` | unset | Set `1`/`true`/`yes` (case-insensitive) to skip S3 mirror. See `docs/architecture/persistence.md`. |
| `OPTIONSRR_ACTIVITY_ROOT` | `optionsr_logs/activity/` (repo-relative) | Override where activity JSONL lands. Resolved at write time. Set in every swarm Lead env by `launcher.py`. |
| `RESEARCH_BOARD_EVERY_CYCLE` | unset (off) | Set `1`/`true`/`yes` (case-insensitive) to run the three-reviewer Board on every cycle — including FAIL/UNDERPOWERED/BLOCKED outcomes — for richer reports. **Cost: ~3 Board-reviewer calls/cycle.** Board is still report-only; the deterministic gate stays binding. Wired via `build_loop_config` in `run_loop_cycle.py`. |
| `AUTOROUTE_AUTO_DISPATCH` | unset (off) | Set `1`/`true`/`yes` to have the autoroute daemon write a `.READY_TO_DISPATCH` sentinel in `optionsr_logs/handoffs/` (for an operator cron to pick up). Default: draft prompt only, no sentinel. See `scripts/research/autoroute_daemon.py`. |

### Autoroute daemon

The autoroute daemon (`scripts/research/autoroute_daemon.py`, or
`python -m optionsr.agents.research.autoroute --daemon`) polls
`optionsr_logs/audits/` every 30 seconds (default; `AUTOROUTE_POLL_SECONDS`).

- **Default (`AUTOROUTE_AUTO_DISPATCH` unset):** writes a draft Lead prompt to
  `optionsr_logs/handoffs/PR-AUTO-<id>_Lead_prompt.md`. No process is spawned.
- **With `AUTOROUTE_AUTO_DISPATCH=1`:** additionally writes
  `optionsr_logs/handoffs/PR-AUTO-<id>.READY_TO_DISPATCH` for an operator-side
  cron to pick up and feed to the swarm dispatcher.

The plist `com.optionsrr.research-loop.plist.disabled` does **not** start the
autoroute daemon — that is a separate process.

### Durability kill-switches (#149 / #150)

- **`RESEARCH_MIRROR_DISABLED`** — disables the post-cycle S3 mirror in
  `_mirror_after_cycle` and the standalone `scripts/persist/mirror_research_artifacts.py`.
  See `docs/architecture/persistence.md` for full details, S3 layout, and the
  state file (`optionsr_logs/.persist_mirror_state.json`, machine-local, gitignored).
- **`OPTIONSRR_ACTIVITY_ROOT`** — redirects all durable activity JSONL writes.
  When unset, each process resolves the root relative to its `__file__` (worktree
  Leads would write to the disposable worktree). The swarm launcher always injects
  this env var pointing at the main repo's `optionsr_logs/activity/`.

### Stale guild lock cleanup

If the swarm dispatcher was interrupted with active guild locks, the 0-byte lock
files persist and block future dispatches. The TTL reaper in the dispatcher
handles this automatically (default 12 h, `SWARM_LOCK_TTL_HOURS`). To clear them
immediately without waiting for TTL:

```bash
# Inspect (dry-run, default):
python scripts/swarm/clear_stale_locks.py

# Delete stale locks:
python scripts/swarm/clear_stale_locks.py --apply
```
