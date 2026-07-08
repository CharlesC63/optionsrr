# PR-LOOP-HARDEN-039 — Unattended-loop hardening (tombstone, dispatcher TTL, Board arming, lake tripwire)

**Branch:** `pr/loop-harden-039` off `main` (must include #149 + #150). Open as PR vs
`main`. Do not self-merge.
**Why:** the operator has paused mining/scanning to focus on the autonomous fund. These
four items are what stand between "the loop runs when fired by hand" and "the loop can be
trusted to run nightly unattended": crashed cycles are currently invisible (audit S2-V10),
the swarm dispatcher is jammed by stale guild locks (audit lead addendum), the self-repair
detection layer ships dark, and OOS windows can be silently trigger-blind (S3-V5).
**Operator context:** ORATS + UW subscriptions are paused; everything here is lake-only.
Mining (MINE-01) is staged but PAUSED by operator decision 2026-06-10 — do not touch
`src/optionsr/mining/` (it does not exist yet and must not exist after this PR either).

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- Do NOT touch `lib/afml/gates.py` constants, `contracts.py`, `models/registry.yaml`,
  any `LOCK-*.md`, or the disposition logic inside `agents/research/loop.py:run_cycle`
  (wrappers around its call sites are fine).
- Per-file ruff only; failure modes log-and-continue except where specified.

## Scope (4 items, one commit each)

### 1. Cycle tombstone (S2-V10)
Wrap the `run_cycle(cfg)` call sites in `scripts/research/run_loop_cycle.py:main` and
`scripts/research/smoke_one_cycle.py` with try/except: on any unhandled exception, emit
`research.cycle_error` to the activity ledger (fields: error class, redacted message,
stage-unknown cid fallback `CYCLE-ERR-<uuid12>` if the cycle died before minting one),
then RE-RAISE (the process must still fail loud; the ledger just can't be blind anymore).
Test: a stub cfg whose hypothesis agent raises → ledger gets the tombstone, exception
propagates.

### 2. Dispatcher lock TTL + scoping (audit lead addendum)
`src/optionsr/agents/swarm/dispatch.py`:
- `_guild_busy` gains TTL + liveness: a lock file older than `LOCK_TTL_HOURS` (default 12,
  env-overridable) OR whose recorded PID is dead is treated as STALE — log
  `swarm.stale_lock_cleared`, remove it, report guild free. Lock files should be written
  with `{pid, started_at, work_order_id}` JSON going forward (tolerate legacy empty files:
  age-only check).
- Scope the lock dir to the injected queue (`queue_dir / "_locks"`), not the hardcoded
  `DEFAULT_QUEUE_DIR` — this also fixes the machine-local `tests/swarm/test_dispatch.py`
  failure.
- One-time cleanup: remove the five stale 2026-06-08/09 locks at
  `optionsr_logs/work_orders/_locks/*.lock` in this PR (they are tracked? if untracked,
  delete via a `scripts/swarm/clear_stale_locks.py` utility shipped here and note it).
Tests: stale-by-age, stale-by-dead-pid, fresh-lock-busy, injected-dir scoping.

### 3. Arm the self-repair detection layer (dark switches #1/#2)
- Wire `LoopConfig.board_on_every_cycle` into `run_loop_cycle.py:build_loop_config` behind
  env `RESEARCH_BOARD_EVERY_CYCLE` (default **off** — it costs ~3 Opus calls/cycle; the
  operator flips it when arming the mini).
- Document (in `docs/architecture/` one short page or an existing page's section) the full
  arming checklist for unattended nightly operation: `ENABLED` flag, `KILL` file location,
  `RESEARCH_BOARD_EVERY_CYCLE`, the autoroute daemon plist (currently
  `com.optionsrr.research-loop.plist.disabled`) and its `AUTOROUTE_AUTO_DISPATCH`
  default-off sentinel, promotion cap env, and the #149/#150 durability kill-switches.
  This page is the runbook PR-DEPLOY-MINI-033 will execute.

### 4. Lake coverage tripwire (S3-V5)
`src/optionsr/data/orats_lake.py:_derive_monies_forecast`: when the `summaries` implied
leg's max trade_date is EARLIER than the requested `end`, log a LOUD warning
(`orats_lake.iv_fcst_ratio.coverage_truncated` with both dates and the count of
trigger-blind trading days) AND attach the coverage end as a DataFrame attr
(`df.attrs["iv_fcst_ratio_coverage_end"]`) so the campaign runner/report can surface it.
Post-harvest check: report in the PR body the ACTUAL current summaries coverage end for
SPY/QQQ/IWM/DIA from the local cache (the 2026-06-10 harvest likely closed the old
2025-04-30 gap — verify, don't assume; no network, cache only).

## Acceptance criteria
1. All CI green; new tests green; `tests/swarm/test_dispatch.py` passes ON THIS MACHINE
   (the scoping fix) — call that out explicitly in the PR body.
2. Arming-checklist doc exists and is referenced from PROGRESS.md's dated section.
3. PR body: the four items mapped to their audit findings (S2-V10, lead addendum, S2-V9
   dark switches, S3-V5) + the verified summaries coverage end dates.

**Out of scope:** FABLE5 knob wiring + cost guard (PR-FABLE5-READY-041, next),
cemetery calendar (PR-CEMETERY-CAL, queued), mining/dashboard anything, mini deployment.

**End of PR-LOOP-HARDEN-039 handoff.**
