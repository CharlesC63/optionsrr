# OptionsRR Autonomy Plan Audit Report

## 1. Executive Summary
- **Verdict**: APPROVE-WITH-CHANGES
- **Top 3 Risks**:
  1. The Execution Agent still uses `ib_async` in the `Group B` specifications of `docs/manual/OptionsRR_CLAUDE_MANUAL.md` and `docs/architecture/three_groups.md`, while `AUTONOMOUS_FOUNDATION_ROADMAP.md` and `optionsrr_autonomy_plan.md` state a pivot to `tastytrade`. The plan does not explicitly instruct the correction of the outdated documentation.
  2. The Hook-Enforced Guild Allow-Lists check in Phase A1 (A1.3) does not explicitly describe *how* it determines the active guild to correctly apply the pre-commit guard, as well as test coverage for the hooks before A1 lands (as called out in §4 of the plan).
  3. No explicit deployment configuration is provided for the PostgresSaver on a Mac mini for the LangGraph checkpoints, posing a deployment parity risk.

## 2. Findings by Axis

### Axis 1: Spec Consistency
- **Pass/Concern/Fail**: Concern
- **Evidence**:
  - `optionsrr_autonomy_plan.md` correctly models the Swarm design (Leads A, B, C; Platform, Infra, Runtime), and matches `three_groups.md` and the `AUTONOMOUS_FOUNDATION_ROADMAP.md`.
  - Phase A4.2 specifies `Execution Agent on tastytrade cert sandbox only`, aligning with Phase 1 of `AUTONOMOUS_FOUNDATION_ROADMAP.md` (`LOCK-028 broker amendment (IBKR/ib_async -> tastytrade)`).
  - However, `docs/architecture/three_groups.md` and `OptionsRR_CLAUDE_MANUAL.md` still list `Execution Agent` using `ib_async`, and Lead-Runtime owning `broker integration (ib_async)`.
- **Required Changes**: Add a step in Phase A0 or A1 to explicitly amend `docs/architecture/three_groups.md` and `OptionsRR_CLAUDE_MANUAL.md` to reflect `tastytrade` instead of `ib_async`, resolving the LOCK-028 conflict.

### Axis 2: Autonomy Completeness
- **Pass/Concern/Fail**: Pass
- **Evidence**:
  - `WorkOrder` queue and Lead spawn machinery is addressed in Phase A1.1 and A1.2.
  - Hook allow-list enforcement is addressed in Phase A1.3.
  - Group B runtime agents (Orchestrator, Regime, Hypothesis, Signal Research, Risk, Execution, Monitor) are listed and addressed across Phase A2 and A4.
  - Group C Governance (Auditor, Tester, Risk Reviewer) is explicitly maintained (A2.1).
  - Promotion Agent is covered in Phase A2.2.
  - Operator gate preservation is strictly maintained (A1.4, Phase A5).
- **Required Changes**: None.

### Axis 3: Mac mini M4 vs AWS Fargate Deployment Parity
- **Pass/Concern/Fail**: Concern
- **Evidence**:
  - Launchd schedule for local is specified in A3.1.
  - AWS hygiene (Secrets Manager) is addressed in A3.2.
  - DynamoDB state vs Git-commit semantics is addressed in A3.3.
  - The plan acknowledges the LangGraph PostgresSaver gap in §4 Risks: "Either stand up a local Postgres or use a SQLite-backed alternative for Phase A2/A4; either way, decide before A2." But it does not explicitly assign a step to build it.
- **Required Changes**: Add a concrete step in Phase A1 (likely A1.1 or A1.2) to implement the SQLite/Postgres backend for LangGraph checkpoints to ensure Mac mini parity before A2 relies on it.

### Axis 4: No-Live-Capital Firewall
- **Pass/Concern/Fail**: Pass
- **Evidence**:
  - Phase A4.2 limits the Execution Agent to the tastytrade cert sandbox.
  - Phase A5 strictly defines the Hard preconditions: `LOCK-029-live-risk-charter` signed, operator explicit activation tagline, AWS credentials, and prod OAuth app.
  - Phase A4.2 emphasizes "Nothing in Phases 1-3 may place a live order" (from Roadmap) and A5 states "Every phase between B1 -> B4 requires an operator gate."
- **Required Changes**: None. The firewalls are structurally robust with clear configuration gates (sandbox vs. prod OAuth).

### Axis 5: Hook-Enforced Guild Allow-Lists
- **Pass/Concern/Fail**: Concern
- **Evidence**:
  - Phase A1.3 specifies a pre-commit hook (`.claude/hooks/guild-check.sh`) but does not detail how the active guild is passed to the hook.
  - Plan's §4 mentions "Bash-test every hook before Phase A1 lands."
- **Required Changes**: Modify A1.3 to specify that the active guild is exported as an environment variable (`ACTIVE_GUILD`) by the Lead Spawner, which the hook reads. Also, explicitly add the bash-testing of the hook to Phase A1.3.

### Axis 6: Governance Spine Preservation
- **Pass/Concern/Fail**: Pass
- **Evidence**:
  - Phase A1.4: "Lead opens PRs; never self-merges. Squash + delete remains operator-driven via gh pr merge."
  - Phase A2.3: "Operator still approves the merge of every spec-amend PR."
  - Phase A5 explicitly retains the `LOCK-029` risk charter operator-sign requirement and activation tagline. Unanimous PASS from Group C Board is maintained.
- **Required Changes**: None.

## 3. Plan Gap Inventory
- **Blocker**: None
- **Major**:
  - Lack of a concrete implementation step for LangGraph PostgresSaver / SQLite for local Mac mini (Acknowledged in §4, but missing from A1/A2 steps).
  - Active guild identity passing mechanism to pre-commit hook is undefined.
- **Minor**:
  - `ib_async` is still present in canonical `three_groups.md` and `OptionsRR_CLAUDE_MANUAL.md`, contradicting the `tastytrade` pivot.

## 4. Mac mini vs AWS deployment matrix
| Component | AWS Implementation | Mac mini Implementation | Status |
|---|---|---|---|
| Runtime Engine | AWS Fargate | macOS launchd | Covered (A3.1/A3.3) |
| Scheduling | EventBridge | launchd (`com.optionsrr.research-loop.plist`) | Covered (A3.1/A3.3) |
| Secrets Management | AWS Secrets Manager | OS Keychain / `.env` | Covered (A3.2) |
| State/Checkpoints | DynamoDB | Git CodeCommit mirror / SQLite (TBD) | Gap (Decision deferred in §4) |

## 5. Recommended plan revisions
Add to **Phase A0**:
```markdown
- **PR-Docs-Tastytrade-Pivot**: Amend `docs/architecture/three_groups.md` and `docs/manual/OptionsRR_CLAUDE_MANUAL.md` to replace `ib_async` with `tastytrade` for the Execution Agent and Lead-Runtime, completing the LOCK-028 documentation alignment.
```

Modify **Phase A1.3**:
```markdown
**A1.3 - Per-guild hook enforcement**
- Pre-commit hook (`.claude/hooks/guild-check.sh`) that reads `git diff --name-only` and rejects writes outside the active guild's allow-list. 
- The Lead spawner MUST export `ACTIVE_GUILD=<role>` into the subprocess environment for the hook to read.
- Write bash tests to verify the hook correctly rejects out-of-bounds writes before landing Phase A1.
```

Modify **Phase A2** (or A1) to address the PostgresSaver:
```markdown
**A2.0 - LangGraph Checkpoint Storage**
- Implement a SQLite-backed Saver (or local Postgres container config) for the LangGraph runtime to ensure local Mac mini parity.
```

## 6. Approval recommendation
**YES, WITH CONDITIONS.**
Approve the plan pending the incorporation of the recommended revisions above.

Regarding Phase A0: **YES**, the Phase A0 threshold tune PR (1.30 -> 1.15) is completely safe to merge tonight independent of the broader plan. It is a one-line spec change with a regression test that simply stabilizes the current pipeline to produce a non-NaN baseline verdict.