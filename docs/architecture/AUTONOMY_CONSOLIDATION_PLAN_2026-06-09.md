# OptionsRR — Autonomy Consolidation Plan
**Date:** 2026-06-09 · **Author:** Cowork (operator-driven) · **Status:** awaiting approval

> Operator directive (verbatim, 2026-06-08): *"I give you full autonomy. I want the hedgefund to be working as it was designed."*
> Operator directive (verbatim, 2026-06-09 00:20 ET): *"we must consolidate and create a clean plan… build the missing agents to make the pipeline autonomous. After everything passing and paper trade passing I do want it autonomously trading live. but thats late but I want it recorded."*

## §0 What this plan is

A single sequenced roadmap from where we are tonight (loop reaches gate, n_events=0 due to one miscalibrated threshold) to **fully autonomous live trading** — built strictly on the spec already in the repo (`docs/architecture/three_groups.md`, `docs/manual/OptionsRR_CLAUDE_MANUAL.md §6`, `docs/architecture/AUTONOMOUS_FOUNDATION_ROADMAP.md`). No new architecture is invented. Every phase ends with a recordable artifact (LOCK, PR, prereg).

The plan supersedes my earlier ad-hoc PR queue. The threshold tune, IC-sim dedup, loader telemetry, AWS hygiene, launchd arming — all of them — are absorbed as concrete `WorkOrder`s into the Phase-by-Phase build.

## §1 The end state (what "working as designed" means)

The repo's canonical spec defines three groups. The end state is:

**Group A — Build Swarm** (session-scoped, Claude Code worktrees, code-writing):
- Quants Guild: Lead-A (trend/cont., owns A/A-195/A2/B1 + S-IV/S-FLOW), Lead-B (mean-rev, owns B3/MR/QB/D + S-DP/S-SM), Lead-C (intraday/macro, owns I39/I78/0DTE/M + S-GEX/S-NETP). Each Lead spawns per-sleeve Opus subagents in its own worktree.
- Devs Guild: Lead-Platform (`contracts.py`, `lib/`, CI, hooks), Lead-Infra (`infra/`, AWS, secrets, registry write path), Lead-Runtime (`agents/`, broker integration).

**Group B — Runtime Agents** (continuous, LangGraph, PostgresSaver checkpoints):
- Orchestrator, Regime Agent (HMM + LightGBM twin), Hypothesis Agent (Opus), Signal Research Agent (XGBoost), Risk Agent (Kelly), Execution Agent (broker), Monitor Agent (CUSUM/Page-Hinkley/SPRT).

**Group C — Governance Board** (event-scoped, read-only, spawned per promotion PR):
- Auditor (AFML compliance), Tester (re-runs four ship metrics), Risk Reviewer (caps/slippage/correlation). Unanimous PASS required to merge a promotion PR.

**Governance spine** (HUMAN — undelegatable, recorded but never auto-bypassed): operator merges every PR; operator approves every campaign prereg; operator activates live capital with a LOCK-029 risk charter; Cowork audits and holds the rigor line, never holds credentials, never places orders.

## §2 Where we actually are tonight

Built ✅ / Spec'd-not-built ❌ inventory:

| Group | Component | Status | Evidence |
|---|---|---|---|
| A | Quants Lead-A/B/C autonomous spawn | ❌ | No `src/optionsr/agents/swarm/` orchestrator; today's "Lead" is one Claude Code session played by hand |
| A | Devs Lead-Platform/Infra/Runtime autonomous spawn | ❌ | Same — only one Lead session, role-mixed |
| A | Allow-list enforcement via hooks | 🟡 | `.claude/hooks/ship-rule-check.sh` exists; per-guild path enforcement does not |
| A | `WorkOrder` queue (loop → Quants) | ❌ | Loop ends at `gate_fail` and stops; no queue, no router |
| B | Orchestrator (deterministic Python) | ❌ | No LangGraph runtime |
| B | Regime Agent | 🟡 | `agents/regime.py` exists; not yet wired into LangGraph |
| B | Hypothesis Agent (Opus) | ✅ | `agents/research/hypothesis.py`, smoke-verified |
| B | Signal Research Agent (XGBoost) | ❌ | Not built |
| B | Risk Agent (Kelly) | ❌ | Not built |
| B | Execution Agent (tastytrade) | 🟡 | LOCK-028 broker pivot in flight; cert sandbox only |
| B | Monitor Agent (CUSUM etc.) | 🟡 | `agents/monitor.py` exists; not wired |
| C | Auditor / Tester / Risk Reviewer | ✅ | `agents/research/board.py`, 3-Opus, smoke-tested |
| Loop | Campaign runner | ✅ | Smoke #4 reached gate; verdict written |
| Loop | Auditor agent (independent replication) | ❌ | Roadmap-blocker for green-light per §AUTONOMOUS_FOUNDATION_ROADMAP |
| Loop | Promotion agent (paper→advancement via Wilson) | ❌ | Not built |
| Infra | Launchd plist armed | ❌ | `.plist.disabled`, placeholder paths, no ENABLED flag |
| Infra | AWS hygiene | ❌ | Idle EC2 `i-058db834ae21c0949` burning ~$30/mo; AWS key `AKIAYI7AGGNGG3KFYCSF` not rotated; stale IBKR/ThetaData secrets |

Three problems with my recent execution that motivate the rewrite:
1. I was playing Quants and Lead-Platform simultaneously in one Cowork session — every probe and PR prompt went through me by hand.
2. The loop has no machinery to send "n_events=0 on EDGE-01" to Lead-A as a `WorkOrder`. It dies on the floor.
3. AWS state still has unrotated keys and idle compute from prior phases. This is a credential-hygiene LOCK-violation we keep deferring.

## §3 The plan — five phases, each ends with a LOCK or PR-merge

### Phase A0 — Stabilize tonight (unblocks current smoke; ≤ 1 hour wall-clock)

The single open finding from smoke #4 is that EDGE-01's `trigger_threshold=1.30` is unreachable in the discovery window (max 1.230). The ORATS-canonical level is 1.15. This is exactly the kind of finding the to-be-built Auditor agent will fix automatically — but tonight we ship it manually so the loop produces a real verdict and we have a baseline.

- **PR-EDGE-01-threshold-tune** (prompt already staged at `optionsr_logs/handoffs/`): Lead-Platform-style edit; one-line spec change + regression test.
- **PR-Docs-Tastytrade-Pivot** (added per audit): amend `docs/architecture/three_groups.md` and `docs/manual/OptionsRR_CLAUDE_MANUAL.md §6` to replace `ib_async` with `tastytrade` for the Execution Agent and Lead-Runtime broker integration. Closes the LOCK-028 documentation drift surfaced by the audit.
- Re-run smoke #5: expect real DSR, real verdict, `final_report.md` written.
- **Defer** the launchd arm. Loop arms only after Phase A2 lands (Auditor agent guards it).
- **Defer** AWS hygiene to Phase A2 (Lead-Infra owns it).

Done = both PRs merged + smoke #5 produces a non-NaN verdict.

### Phase A1 — Build Swarm orchestration (the missing Group A)

Build `src/optionsr/agents/swarm/` per the spec:

**A1.1 — `WorkOrder` schema + queue**
- Typed dataclass: `WorkOrder(id, kind, payload, guild, owner_lead, source_correlation_id, created_at, status)`.
- Kinds: `spec_amend`, `simulator_fix`, `data_repair`, `infra_change`, `contract_change`, `promotion_review`, `bug_report`.
- Persisted in `optionsr_logs/work_orders/<id>.json` (append-only; hash chain matches `auto_promo` pattern).
- Loop emits a WorkOrder whenever `gate_fail` carries a diagnostic-eligible cause (n_events=0, dsr=nan, blocked_on_data, sim_error). The Auditor agent (Phase A2) is what produces the WorkOrder; for now the loop emits stub WorkOrders that humans triage.

**A1.2 — Lead spawn machinery**
- `swarm/launcher.py` spawns a Claude Code subprocess per Lead in a dedicated worktree (`worktrees/lead-<role>/`).
- Each Lead boots with a system prompt that pins its allow-list (echo of `CLAUDE.md §Guild allow/deny`), reads the WorkOrder, and emits a PR.
- Hooks (`.claude/hooks/guild-check.sh`) enforce the path allow-list as a pre-commit guard.
- Concurrency cap: ≤ 1 Lead per guild active at a time (sleeve subagents under a Lead can fan out).

**A1.3 — Per-guild hook enforcement**
- Pre-commit hook (`.claude/hooks/guild-check.sh`) reads `git diff --name-only` and rejects writes outside the active guild's allow-list. Lead-Platform editing `sleeves/**` should hard-fail at commit time, not at PR review.
- **Active-guild identity** (added per audit): the Lead spawner in A1.2 MUST export `ACTIVE_GUILD=<role>` (one of `lead-a`, `lead-b`, `lead-c`, `lead-platform`, `lead-infra`, `lead-runtime`) into the subprocess environment. The hook reads `$ACTIVE_GUILD`, looks up the allow-list from `CLAUDE.md`, and exits non-zero on any diff path outside that allow-list. Missing/unknown `ACTIVE_GUILD` is also a hard-fail (closed-by-default).
- **Test coverage gate**: ship `tests/hooks/test_guild_check.sh` exercising at least: (a) Lead-A touching `infra/` rejected, (b) Lead-Infra touching `sleeves/` rejected, (c) Lead-Platform touching `lib/afml/` accepted, (d) unset `ACTIVE_GUILD` rejected. Hook tests run in CI and must pass before Phase A1 merges.

**A1.4 — Operator gate preserved**
- Lead opens PRs; never self-merges. Squash + delete remains operator-driven via `gh pr merge`. This is the §6 spine — non-negotiable.

Done = Lead-Platform spawned from CLI, receives a synthetic WorkOrder, opens PR; hook blocks an allow-list violation; PR-Phase-A1 merged.

### Phase A2 — Quant agents (close the research-loop gap)

Per `AUTONOMOUS_FOUNDATION_ROADMAP.md` §"Quant agents":

**A2.0 — LangGraph checkpoint storage (added per audit)**
- Group B's Orchestrator needs a checkpoint Saver. Implement a SQLite-backed Saver (`langgraph.checkpoint.sqlite.SqliteSaver`) at `optionsr_logs/runtime/checkpoints.db` for Mac mini / local parity, with a runtime-flag swap to a Postgres-backed Saver when running on AWS Fargate (RDS or Aurora Serverless).
- This must land before A2.1 because the Auditor agent's per-cycle replication needs the cycle's checkpointed state to read.
- Lead-Runtime owns the Saver wiring; Lead-Infra owns the Terraform for the Postgres path.

**A2.1 — Auditor agent**
- Lives in `src/optionsr/agents/research/auditor.py`.
- Trigger: every cycle on `gate_fail` (and on `advanced` for the replication contract).
- Action on `gate_fail` with n_events=0: re-load lake independently, compute trigger distribution, compare to spec.threshold; if threshold is unreachable, emit `WorkOrder(kind=spec_amend, owner_lead=Lead-A|B|C by sleeve)` with empirical justification (the exact thing I did by hand tonight).
- Action on `advanced`: re-compute n_events, AUC, path-IC, DSR, Sharpe from raw parquet with standalone code; cycle is not recordable until replication matches.
- Per roadmap: this is a **green-light prerequisite** before the loop runs unsupervised.

**A2.2 — Promotion agent**
- `src/optionsr/agents/research/promotion.py`.
- Moves survivors through paper → advancement strictly via `lib/afml/gates.py` + Wilson rule.
- Writes the registry only through `scripts/promote.py` (preserves Group A/B interface contract).
- Never live — that's Phase A4.

**A2.3 — Loop wiring**
- `loop.py` calls Auditor on every campaign exit. On `WorkOrder` emitted with confidence ≥ threshold, routes to the swarm queue; below threshold, escalates to `discovery_inbox.md`.
- Operator still approves the merge of every spec-amend PR.

Done = synthetic cycle (re-run smoke) produces a verdict, Auditor replicates it, Auditor emits a clean WorkOrder for the next miscalibrated spec, Lead-A picks it up. PR-Phase-A2 merged.

### Phase A3 — Arm + AWS lift

**A3.1 — Launchd arm (local first)**
- Real paths in `scripts/research/com.optionsrr.research-loop.plist`.
- `ENABLED` flag honored.
- Daily 18:00 ET cycle.
- Kill file (`optionsr_logs/research/KILL`) honored.

**A3.2 — AWS hygiene (LOCK-violation cleanup)**
- Terminate idle EC2 `i-058db834ae21c0949`.
- Rotate AWS key `AKIAYI7AGGNGG3KFYCSF`; remove from local file; rewrite to AWS Secrets Manager.
- Delete stale IBKR/ThetaData secrets.
- Audit + emit `LOCK-029-credential-hygiene-cleanup.md`.

**A3.3 — AWS lift (Fargate + EventBridge + DynamoDB)**
- Per Phase 1/2 of the existing roadmap.
- Terraform under `infra/` (Lead-Infra owns).
- DynamoDB for `work_orders` + `cycles` state (preserves git-commit semantics via CodeCommit mirror OR explicit `skip-commit-in-aws` mode that buffers).

Done = local launchd green for 7 consecutive days, AWS hygiene PR merged, Fargate cycle runs end-to-end at parity with local.

### Phase A4 — Paper trading (Group B Risk + Execution + Monitor)

**A4.1 — Risk Agent** (rules + fractional Kelly; per-sleeve + portfolio caps).
**A4.2 — Execution Agent** on tastytrade cert sandbox only. The honest paper record (per roadmap) uses **real-time quotes via DXLink + our own fill model** — sandbox fills are fake/instant, sandbox is for order plumbing tests only.
**A4.3 — Monitor Agent** (CUSUM/Page-Hinkley/SPRT) wired to pause sleeves on drift.
**A4.4 — Wilson N=50/100 evaluation automated**.

Promotion criterion (per spec): a sleeve must pass Stage-A → Stage-B/minBTL → OOS → paper Wilson at N≥50 before live is even considerable.

Done = ≥ 1 sleeve passes Wilson N=50; auto-promotion record written; Board reviews.

### Phase A5 — Live enablement (RECORDED, not scheduled)

**Hard preconditions** (per spec, all must be true):
1. ≥ 1 strategy completes the full ladder (Stage-A → Stage-B → OOS → paper Wilson N≥50).
2. `LOCK-029-live-risk-charter` exists and is operator-signed: position caps, daily loss limit, max contracts, kill-switch, circuit breakers.
3. Operator explicit activation tagline (per §6.governance spine).
4. AWS credential rotation done (Phase A3.2).
5. tastytrade prod (not sandbox) OAuth app stood up, secrets in AWS Secrets Manager.
6. Cowork audit transcript exists and is on-disk.

When triggered:
- Phase B1: 1 contract per signal, single sleeve, manual confirm-each-trade. Run 5 trading days.
- Phase B2: kelly_fraction = 0.10 (10% of Kelly), single sleeve, automated. Daily operator review of fills.
- Phase B3: kelly_fraction = 0.25, multi-sleeve as each passes Wilson.
- Phase B4: full Kelly fraction per spec.

Every phase between B1 → B4 requires an operator gate. Cowork never holds credentials, never places orders.

**Recorded but not scheduled.** This phase exists in the plan as the destination so we don't lose the line.

## §4 Risks, footguns, undelegatables

- **Live-trading auto-promotion never happens.** Even when paper Wilson passes, the LOCK-029 charter + operator tagline is the only path to capital. This is by design.
- **Hook enforcement is the firewall.** If the per-guild allow-list hooks fail, a Lead could write outside its guild. Bash-test every hook before Phase A1 lands.
- **AWS key not rotated.** Standing finding since 2026-06-08. Phase A3.2 is overdue — folding it in formally.
- **PostgresSaver for LangGraph checkpoints** (Group B requirement) doesn't exist yet. Either stand up a local Postgres or use a SQLite-backed alternative for Phase A2/A4; either way, decide before A2.
- **Cowork ≠ Lead ≠ operator.** Cowork (this conversation) is oversight + memory + planning. Lead is build-swarm execution. Operator is you. I will stop playing Lead's role manually — that's the whole point of Phase A1.

## §5 Operator deliverables tonight

Two decisions:

1. **Approve the plan as-is?** Or amend a phase order (e.g. you want AWS hygiene before A1)?
2. **Approve the Phase A0 threshold PR to merge tonight** (already staged), so smoke #5 has a real verdict on the books before A1 starts?

If both approved: I will commit this plan to `docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md`, archive my old ad-hoc PR queue, and kick off Phase A0 immediately.

## §6 What I will NOT do without explicit operator approval

- Spawn or merge any Live (B1+) tier.
- Rotate AWS keys (operator must do this; I will write the playbook).
- Mutate `LOCK-*.md` files (LOCK-029 will be drafted; you sign).
- Self-merge any PR.
- Edit `models/registry.yaml` outside `scripts/promote.py`.
- Modify the broker adapter outside Lead-Runtime's allow-list.
