# LOCK-001 · Three-Group Architecture (Quants / Devs / Runtime / Board)
Date: 2026-05-16
Status: ACTIVE

## Decision

OptionsRR is organised into exactly three groups with fixed scopes, fixed model classes, and fixed write-allow lists:

- **Group A — Build Swarm.** Session-scoped, Claude Code worktrees. Two guilds:
  - **Quants Guild** (Opus-backed): three leads (Lead-A trend, Lead-B mean reversion, Lead-C intraday/macro). Owns `src/optionsr/sleeves/**`, `src/optionsr/signals/**`, `src/optionsr/indicators/**`, `feature_registry/**`, `notebooks/research/**`.
  - **Devs Guild** (Sonnet-backed): Lead-Platform (`contracts.py`, `lib/`, `pyproject.toml`, CI, hooks), Lead-Infra (`infra/`, AWS, secrets, registry write path), Lead-Runtime (`agents/`, broker integration).
- **Group B — Runtime Agents.** Continuous, LangGraph. Six nodes: Orchestrator, Regime, Hypothesis, Signal Research, Risk, Execution, Monitor. Deterministic orchestration. PostgresSaver for checkpoints.
- **Group C — Governance Board.** Event-scoped, read-only. Three Opus reviewers (Auditor, Tester, Risk Reviewer) spawned on every promotion PR. PASS from all three required to merge.

Cross-group communication is restricted to the three legal interfaces (LOCK-002, LOCK-003, and `optionsr_logs/decisions/LOCK-NN.md` itself). No shared globals, no parallel YAML files, no side-channel S3 paths.

## Carve-outs

### C-1 · Local `StandardScaler` in `sleeves/_regime/hmm.py` (2026-05-20)

The `StandardScaler` dataclass at `src/optionsr/sleeves/_regime/hmm.py:17`
is intentionally located in Quants territory rather than `lib/`. Rationale
(from the class docstring): "Reimplemented locally to avoid pulling sklearn
into the regime sleeve's runtime surface; `optionsr.lib` is the strict-typed
AFML layer and we don't want to widen its dependencies for one fit/transform
pair."

This carve-out:
- Authorises the existing placement at `sleeves/_regime/hmm.py` indefinitely.
- Does NOT generalise — any future generic ML utility defaults to `lib/`
  ownership (Lead-Platform). New carve-outs require a successor LOCK entry.
- Permits Quants to modify the class without Lead-Platform review, subject
  to the LOCK-006 gates (the class's outputs feed the HMM-likelihood gate).
- If sklearn is ever added to `pyproject.toml` dependencies for a different
  reason, this carve-out is auto-revoked and the class moves to `lib/`.

## Dependency change protocol

Any change to `pyproject.toml` `dependencies` or `optional-dependencies`
arrays — add, remove, or version bump — requires:

1. **Owner-author:** Lead-Platform writes the diff.
2. **Consultation:** The guild whose code newly depends on the addition
   (or stops depending on the removal) must be named in the PR body.
   For Quants additions, name the lead (Lead-A/B/C) whose sleeve needs it.
   For Runtime/Infra additions, name Lead-Runtime/Lead-Infra respectively.
3. **PR body must answer:** Why is this dep needed? Why this version pin?
   Is there an existing dep that already provides this functionality
   (DRY check)?
4. **Carve-out check:** If the new dep would invalidate a LOCK-001
   carve-out (e.g. adding sklearn invalidates C-1), call it out
   explicitly and either revoke the carve-out in the same PR or justify
   why the carve-out survives.
5. **No silent additions from sub-agents:** If Lead-A/B/C/Runtime/Infra
   needs a new dep mid-PR, STOP, surface for Lead-Platform review,
   do not silently add to `pyproject.toml`.

This protocol does NOT apply to `[tool.*]` sections of `pyproject.toml`
(ruff config, pytest config, mypy config) — those are CI tooling owned
by Lead-Platform directly, no consultation required.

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
