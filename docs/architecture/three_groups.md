# The Three-Group Architecture

> **Canonical reference.** Source: `OptionsRR_CLAUDE_MANUAL.md` §6. This document is **RULE**, not guidance. Cross-group communication is restricted to the three legal interfaces (`models/registry.yaml`, `optionsr_logs/decisions/LOCK-NN.md`, and `@stable_contract` from `src/optionsr/contracts.py`).

OptionsRR runs on three groups. Each group has a fixed scope, a fixed model class, and a fixed write-allow list. There is no cross-talk except via the three legal interfaces.

## §6.1 Group A — The Build Swarm (session-scoped, Claude Code worktrees)

### Quants Guild — three Opus-backed leads

| Lead | Owns strategy sleeves | Owns signal sleeves |
|---|---|---|
| **Lead-A** (Trend & continuation) | A, A-195, A2, B1 | S-IV, S-FLOW |
| **Lead-B** (Mean reversion & quick fade) | B3, MR, QB, D | S-DP, S-SM |
| **Lead-C** (Intraday & macro) | I39, I78, 0DTE, M | S-GEX, S-NETP |

Each Lead spawns per-sleeve Opus quant subagents in parallel worktrees, one per active sleeve.

**Quants allow list:**
`src/optionsr/sleeves/**`, `src/optionsr/signals/**`, `src/optionsr/indicators/**`, `feature_registry/**`, `notebooks/research/**`.

**Quants deny list:**
`src/optionsr/agents/**` (runtime), `infra/**` (Terraform), `models/registry.yaml` (only Devs may edit, via `scripts/promote.py`).

### Devs Guild — three Sonnet-backed leads

| Lead | Owns |
|---|---|
| **Lead-Platform** | `src/optionsr/contracts.py`, `src/optionsr/lib/`, build system, CI, hooks |
| **Lead-Infra** | `infra/` (Terraform), AWS, secrets, registry write path |
| **Lead-Runtime** | `src/optionsr/agents/` (LangGraph runtime nodes), broker integration (`ib_async`) |

## §6.2 Group B — The Runtime Agents (continuous, LangGraph)

Six LangGraph nodes, deterministic orchestration. PostgresSaver for checkpoints.

| Node | Model | Role |
|---|---|---|
| **Orchestrator** | deterministic Python | Routes events; no LLM |
| **Regime Agent** | HMM (hmmlearn) + LightGBM twin | Classifies market state from 6-vector regime input |
| **Hypothesis Agent** | Claude Opus | Generates strategy specs; **no trading authority** (LOCK-04) |
| **Signal Research Agent** | XGBoost meta-labeller | Per-sleeve runtime meta-labeller inference |
| **Risk Agent** | rules + fractional Kelly | Position sizing, per-sleeve and portfolio-level caps |
| **Execution Agent** | rules + slippage model, `ib_async` | IBKR order routing; **never** `ib_insync` |
| **Monitor Agent** | CUSUM / Page-Hinkley / SPRT via `river` | Drift detection; pauses sleeves on drift |

## §6.3 Group C — The Governance Board (event-scoped, read-only)

Three Opus reviewers in read-only worktrees, spawned on every promotion PR:

- **Auditor** — checks AFML methodology compliance line-by-line.
- **Tester** — re-runs the four ship-rule metrics on a clean clone of the PR branch.
- **Risk Reviewer** — checks risk caps, slippage assumptions, correlation to existing live sleeves.

PASS from all three required to merge a promotion PR. Comments only — Board cannot push code.
