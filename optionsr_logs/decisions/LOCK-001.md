# LOCK-001 · Three-Group Architecture (Quants / Devs / Runtime / Board)
Date: 2026-05-16
Status: ACTIVE

## Decision

OptionsRR is organised into exactly three groups with fixed scopes, fixed model classes, and fixed write-allow lists:

- **Group A — Build Swarm.** Session-scoped, Claude Code worktrees. Two guilds:
  - **Quants Guild** (Opus-backed): three leads (Lead-A trend, Lead-B mean reversion, Lead-C intraday/macro). Owns `src/optionsr/sleeves/**`, `src/optionsr/signals/**`, `src/optionsr/indicators/**`, `feature_registry/**`, `notebooks/research/**`.
  - **Devs Guild** (Sonnet-backed): Lead-Platform (`contracts.py`, `lib/`, CI, hooks), Lead-Infra (`infra/`, AWS, secrets, registry write path), Lead-Runtime (`agents/`, broker integration).
- **Group B — Runtime Agents.** Continuous, LangGraph. Six nodes: Orchestrator, Regime, Hypothesis, Signal Research, Risk, Execution, Monitor. Deterministic orchestration. PostgresSaver for checkpoints.
- **Group C — Governance Board.** Event-scoped, read-only. Three Opus reviewers (Auditor, Tester, Risk Reviewer) spawned on every promotion PR. PASS from all three required to merge.

Cross-group communication is restricted to the three legal interfaces (LOCK-002, LOCK-003, and `optionsr_logs/decisions/LOCK-NN.md` itself). No shared globals, no parallel YAML files, no side-channel S3 paths.

## Evidence

- `OptionsRR_CLAUDE_MANUAL.md` §0 (Four Invariants), §6 (Three-Group Architecture).
- Phase 0 triage of `~/Documents/GitHub/optionsr-platform`: the cross-talk that emerged when single agents owned both strategy code and runtime code was the recurring source of OptionsR drift.

## Conditions (revoke if X happens)

Revoke only if:
- A demonstrated need emerges for a fourth group (e.g., separate compliance group) AND a successor LOCK is authored AND the Governance Board's Auditor signs off.
- Or the project ceases to use Claude Code as the Group A runtime.

## Signatures

- Auditor: Charles Lyding
- Tester:  Charles Lyding
- Risk:    Charles Lyding
