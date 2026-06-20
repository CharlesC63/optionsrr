# OptionsRR — Consolidated Operational Plan
**Date:** 2026-06-09  ·  **Status:** Loop validated end-to-end; governance proven; gate math broken (Board caught it)

---

## Where we are right now

**What works:**
- Full research cycle runs unattended: hypothesis → prereg (git-committed) → campaign → gate → 3-Opus Board → outcome routing → report. Smoke #1 completed in 49 min.
- Headless dev swarm proven: Smoke #2 merged 6/6 PRs autonomously.
- Governance layer is real: Board unanimously caught a pipeline leakage bug that the deterministic gate ADVANCED on. No rogue promotion occurred.
- ORATS data pipeline solid: derived columns (`iv_fcst_ratio`, `iv_fcst_ratio_pctile_1y`) shipped, 145M cache hydrated for SPY/QQQ/IWM/DIA.

**What's broken:**
- **Trigger pipeline emits per-row events instead of per-trade events.** `monies_forecast` has ~725 rows per (ticker, trade_date) — each crossing row counted as an independent event. Result: 7.4M discovery events for 4 ETFs × 600 trading days. Net Sharpe inflates to 101 (discovery) / 1287 (OOS). DSR pegs at 1.0000. AUC + hit-rate remain honest at ~0.58 — the diagnostic mismatch is what the Board caught.

**What's missing:**
- Sim structural coverage: only `iron_condor` and `debit_vertical` exist. 5+ backlog edges blocked on engine.
- Board-audit → Lead-prompt autorouter: today the human (you or me) reads audits and writes Lead prompts.
- Nightly host: research loop only runs when fired by hand on the MacBook Pro.
- AWS lift: not yet needed; Mac mini M4 is the right intermediate step.

---

## The plan — six PRs, three phases, one timeline

### Phase A — Restore gate trust (do this first, blocks everything else)

#### PR-GATE-FIX-031 — Trigger dedup + AFML uniqueness
**Status:** Prompt staged at `optionsr_logs/handoffs/PR-GATE-FIX-031_Lead_prompt.md` (134 lines)
**Effort:** ~2-4h Lead time
**Dispatch:** "Read and execute the file at optionsr_logs/handoffs/PR-GATE-FIX-031_Lead_prompt.md end-to-end now."

**Scope:**
1. One-line dedup in `campaign_runner._build_triggers` — keep one row per (ticker, trade_date), highest `_edge` magnitude
2. Wire AFML uniqueness weighting (`lib/afml/weights.py`) into the gate's Sharpe + N_eff computation
3. Fix `min_btl_events = 0` CPCV fold pathology
4. Regression test locking the dedup invariant
5. End-to-end smoke proving metrics are now believable (n_events in hundreds-to-thousands, Sharpe single digits, DSR not pegged)
6. LOCK-031 decision file

**Why first:** every downstream PR (new sims, autorouter, mini deployment, nightly cron) depends on the gate producing trustworthy verdicts. Running nightly with a broken gate just creates 365 `board_blocked` reports a year.

---

### Phase B — Close the autonomy loop

#### PR-AUTOROUTE-032 — Board audit → Lead prompt auto-dispatch
**Effort:** ~3-5h Lead time
**Depends on:** PR-GATE-FIX-031

**The gap it closes:** Today when the Board flags a bug, the human reads the audit and writes a Lead prompt. PR-AUTOROUTE-032 makes that automatic.

**Scope:**
1. New module `src/optionsr/agents/research/autoroute.py` with `route_board_audit(audit_dir: Path) -> WorkOrder | None`
2. Parse the structured Board verdict markdown — Opus already produces a "Required fixes for PASS" section with numbered prescriptions. The router extracts:
   - Cited file path(s) — Opus writes them as `src/optionsr/...`
   - Numbered fix prescriptions
   - LOCK ID claim
   - Severity (FAIL vs CONCERNS)
3. Template engine that renders a Lead prompt from a prescription set (mirror the structure of PR-GATE-FIX-031's prompt)
4. Daemon-mode runner: watches `optionsr_logs/audits/` via filesystem events; on a new `board_blocked` outcome, generates the Lead prompt + writes it to `optionsr_logs/handoffs/PR-AUTO-<id>_Lead_prompt.md`
5. **Human-gated dispatch** (per your ship-rule pattern): the autorouter writes the prompt but does NOT auto-execute. You see the prompt in `handoffs/`, review, and fire the standard "Read and execute..." line yourself. This preserves the per-PR approval discipline you've established.
6. Optional knob `AUTOROUTE_AUTO_DISPATCH=1` for fully-headless mode once you trust it (off by default)

**Why second:** once GATE-FIX lands, the loop produces real verdicts. The autorouter ensures we don't bottleneck on me drafting prompts every time the Board has a finding.

---

### Phase C — Expand surface area

#### PR-SIM-01 — Five new option sims + dispatch table refactor
**Status:** Prompt staged at `optionsr_logs/handoffs/PR-SIM-01_Lead_prompt.md` (211 lines, ready to push)
**Effort:** ~4-6h Lead time
**Depends on:** PR-GATE-FIX-031

**Scope:**
1. Five new sims sharing one column contract with the existing two:
   - `long_call_sim`
   - `long_put_sim`
   - `put_debit_vertical_sim` (mirror of debit_vertical)
   - `call_credit_vertical_sim` (bear call)
   - `put_credit_vertical_sim` (bull put)
2. Dispatch table refactor in `campaign_runner._price` — replaces the if/else
3. Shared helpers extracted to `sleeves/_common/sim_helpers.py`
4. EdgeSpec extension for configurable deltas (`long_delta`, `short_delta`)
5. Allowlist expansion (`_STRUCTURES_WITH_ENGINE`)
6. Backlog refresh: EDGE-06 → put_credit_vertical, EDGE-08 → call_credit_vertical OR put_debit_vertical
7. Regression tests (per-sim smoke + dispatch-table integrity)
8. End-to-end smoke runs at least one new structure to completion

**Result:** structural coverage goes from 2 → 7. Five backlog edges flip from `blocked_on_engine` to `runnable`.

**Follow-up queue (separate PRs):**
- PR-SIM-02 — long/short strangle (small, pure vega edges)
- PR-SIM-03 — long/short butterfly (medium, 0DTE pin trades)
- PR-SIM-04 — calendar (large; unblocks EDGE-03 term-structure inversion)
- PR-SIM-05 — diagonal (large)
- PR-SIM-06 — TOS-indicator confirmation overlay

---

### Phase D — Nightly host (Mac mini M4)

#### PR-DEPLOY-MINI-033 — Mac mini as the operational node
**Effort:** ~2-3h (mostly config, no code)
**Depends on:** PR-GATE-FIX-031 (don't deploy a broken gate as a nightly)

**Why Mac mini first (not AWS):**

| Dimension | Mac mini M4 | AWS Fargate |
|---|---|---|
| Cost | $0 (you own it) | $30-60/mo |
| Cold start | None (always on) | 30-60s per cron |
| Time to nightly | 1 day | 3-5 days |
| ORATS IP | Known good (home WAN) | New IP, possible re-cert |
| Debug | SSH, native | CloudWatch tail |
| Failure recovery | You see it immediately | Needs EventBridge DLQ |

**The right sequencing:** prove the loop runs unattended on mini for 2 weeks → only then lift to AWS if redundancy is actually needed. Most people don't need AWS for a quant research nightly. They want to need AWS, but they don't.

**Scope:**
1. **Repo mirror.** Choose one:
   - **A.** `git clone` on mini, separate working copy, branches stay in sync via GitHub
   - **B.** `rsync` from MBP to mini nightly (worse — diverges from git)
   - **Recommend A.**
2. **Env setup on mini.**
   - `uv sync` or `pip install -e .`
   - `~/.optionsrr/.env` copied (same secrets — exposed-key debt acknowledged, no rotation per your call)
   - `gh auth login` for swarm PR submission
3. **Shared ORATS cache.**
   - Mount a shared volume between MBP and mini (iCloud Drive symlink, or local NAS, or `syncthing` between the two devices)
   - Target path: `data/cache/orats_lake/` (currently 145M, will grow to 2-5 GB)
   - Both devices read; only one writes per run (mini owns nightly writes after deploy)
   - Fallback: re-hydrate on mini independently (~1h one-time cost)
4. **launchd plist (daily 18:00 ET, after ORATS EOD snapshot at 15:46 + market close).**
   - Path: `~/Library/LaunchAgents/com.charleslyding.optionsrr.research.plist`
   - Wraps `caffeinate -dimsu .venv/bin/python -u scripts/research/run_loop_cycle.py` so the mini can't sleep mid-cycle
   - StandardOutPath + StandardErrorPath route to `optionsr_logs/research/nightly_$(date).log`
   - `ENABLED` flag baked into the plist via `~/.optionsrr/.env` — flip to `1` only after first manual cycle on mini validates
5. **Activity log mirror back to MBP.**
   - `rsync -a` cron on the mini, every 5 min, ships `optionsr_logs/activity/` + `optionsr_logs/reports/` + `optionsr_logs/audits/` + `optionsr_logs/research/{prereg,needs_human_review,discovery_inbox.md}` back to MBP
   - You monitor from MBP without SSHing to mini
6. **Health check.**
   - Daily 19:00 ET launchd job that posts a one-line status to a local file (or your Slack via the existing `slack_direct` connector if you want it)
   - Content: last cycle stage, n_events, gate verdict, board outcome
7. **Switch context here.** When I need to poll, I run `pc device use DDB455B5-0A29-5D4E-A1CE-A6264832D5D4` to target the mini instead of the MBP.

**Pre-flight checklist for the mini:**
- [ ] mini reachable, `pc bash` runs there
- [ ] `git clone` + `uv sync` clean
- [ ] First manual smoke cycle completes on mini (proves env parity)
- [ ] Shared cache strategy chosen + working
- [ ] launchd plist installed, `ENABLED=0` initially
- [ ] First nightly run with `ENABLED=1` produces a real cycle report
- [ ] Activity rsync back to MBP working

**Stretch goal (after 2 weeks of green nights):** AWS lift. Design already sketched — Fargate + EventBridge + Secrets Manager + DynamoDB registry mirror + CloudWatch + S3 backup. Not needed yet.

---

## Critical-path timeline

```
Day 1 (now)     →  Dispatch PR-GATE-FIX-031 from your Terminal
Day 1-2         →  Lead executes GATE-FIX-031, you approve squash-merge
Day 2           →  Re-run smoke #1, confirm believable metrics
Day 2-3         →  Dispatch PR-AUTOROUTE-032 (or push PR-SIM-01 first if you prefer)
Day 3-4         →  Dispatch PR-SIM-01
Day 4-5         →  Dispatch PR-DEPLOY-MINI-033
Day 5-7         →  First nightly cycle on mini
Week 2+         →  Monitor, gather data, queue PR-SIM-02/03/04 as needed
Week 4+         →  Decide on AWS lift based on actual operational pain
```

You can do these in parallel up to a point — GATE-FIX-031 must finish before anything else dispatches, but after that the swarm can take SIM-01 and AUTOROUTE-032 simultaneously (different files, no merge conflicts).

---

## Open governance + hygiene items (don't block the plan)

- **Security debt:** `SWARM_GH_TOKEN`, `ORATS_TOKEN`, `UNUSUAL_WHALES_TOKEN`, `MASSIVE_S3_*`, `ANTHROPIC_API_KEY` exposed in earlier session. You said forget rotation for now.
- **AWS hygiene:** terminate idle EC2 (audit_aws references one), delete stale secrets, rotate exposed access key — defer to post-mini-validation.
- **ORATS + Unusual Whales subscriptions PAUSED** — cost-sensitive. Loop runs against cached lake; no new fetches needed for current universe.
- **Tastytrade cert sandbox** is the only broker. Paper-runner skeleton (`agents/monitor.py:on_paper_trade_bar`) exists but broker→bar pipeline is not wired. Real paper-trading is a Phase E item, not blocking nightly research.
- **Clean editable reinstall (.pth bug):** documented follow-up, low priority.

---

## Decision points for you, right now

1. **Dispatch GATE-FIX-031 from your Terminal?** It's the only blocker on everything else.
2. **Push SIM-01 prompt to the Mac now** so it's queued and ready to fire the moment GATE-FIX merges?
3. **Mac mini logistics** — confirm it's plugged in, on the network, and `pc device use DDB455B5-...` works from my side?

---

## File index

- `optionsr_logs/handoffs/PR-GATE-FIX-031_Lead_prompt.md` — staged, ready to dispatch
- `optionsr_logs/handoffs/PR-SIM-01_Lead_prompt.md` — to push next
- `optionsr_logs/handoffs/PR-AUTOROUTE-032_Lead_prompt.md` — to draft after GATE-FIX merges
- `optionsr_logs/handoffs/PR-DEPLOY-MINI-033_Lead_prompt.md` — to draft after SIM-01 lands
- `optionsr_logs/reports/EDGE-01-ivfcst-revert-short_2026-06-09.md` — the bug-finding report
- `optionsr_logs/audits/BOARD-{auditor,tester,risk}-*.md` — three Opus diagnostics
- `optionsr_logs/research/needs_human_review/NEEDS-REVIEW-CAMP-14b3bce9484748dc.md` — flagged outcome

---

*Plan author: Computer · Reviewed by: Charles · Last updated: 2026-06-09 11:21 PDT*
