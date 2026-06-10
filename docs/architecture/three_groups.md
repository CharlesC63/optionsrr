# The Three-Group Architecture

> **Canonical reference.** Source: `OptionsRR_CLAUDE_MANUAL.md` §6. This document is **RULE**, not guidance. Cross-group communication is restricted to the three legal interfaces (`models/registry.yaml`, `optionsr_logs/decisions/LOCK-NN.md`, and `@stable_contract` from `src/optionsr/contracts.py`).

OptionsRR runs on three groups. Each group has a fixed scope, a fixed model class, and a fixed write-allow list. There is no cross-talk except via the three legal interfaces.

## §6.1 Group A — The Build Swarm (session-scoped, Claude Code worktrees)

### Quants Guild — three Opus-backed leads

| Lead | Owns books (LOCK-034) | Owns signal sleeves |
|---|---|---|
| **Lead-A** (Position & trend) | H3 (Squeeze-Ultra, True-Momentum, VRP-Condors, Trend-Continuation+Macro) | S-IV, S-SM |
| **Lead-B** (Short swing) | H1 (Layups, Monster-MOMO, RAF-fast, Mean-Reversion) + H2 (Weekly-Wires, RAF-full, Dip-Buy) | S-FLOW, S-DP |
| **Lead-C** (Intraday) | H0 (0DTE-Dir, 0DTE-PC, MOMO-intraday, TM-expert) | S-GEX, S-NETP |

Each Lead spawns per-system Opus quant subagents in parallel worktrees, one per active system.

**Quants allow list:**
`src/optionsr/sleeves/**`, `src/optionsr/signals/**`, `src/optionsr/indicators/**`, `feature_registry/**`, `notebooks/research/**`.

**Quants deny list:**
`src/optionsr/agents/**` (runtime), `infra/**` (Terraform), `models/registry.yaml` (only Devs may edit, via `scripts/promote.py`).

### Devs Guild — three Sonnet-backed leads

| Lead | Owns |
|---|---|
| **Lead-Platform** | `src/optionsr/contracts.py`, `src/optionsr/lib/`, build system, CI, hooks |
| **Lead-Infra** | `infra/` (Terraform), AWS, secrets, registry write path |
| **Lead-Runtime** | `src/optionsr/agents/` (runtime nodes), broker integration (tastytrade live charter per LOCK-028; Alpaca paper venue per LOCK-034 D4; `ib_async`/IBKR retired) |

## §6.2 Group B — The Runtime Agents (continuous, LangGraph)

Six LangGraph nodes, deterministic orchestration. PostgresSaver for checkpoints.

| Node | Model | Role |
|---|---|---|
| **Orchestrator** | deterministic Python | Routes events; no LLM |
| **Regime Agent** | HMM (hmmlearn) + LightGBM twin | Classifies market state from 6-vector regime input |
| **Hypothesis Agent** | Claude (per `claude_models` registry block, LOCK-032) | Generates strategy specs; **no trading authority** (LOCK-04) |
| **Signal Research Agent** | XGBoost meta-labeller | Per-system runtime meta-labeller inference |
| **Risk Agent** | rules + fractional Kelly | Position sizing, per-system and portfolio-level caps |
| **Execution Agent** | rules + slippage model | **Paper:** Alpaca paper venue (LOCK-034 D4, paper keys only). **Live:** tastytrade per LOCK-028, reachable only behind the reserved LOCK-029 live-risk charter. `ib_async`/IBKR retired; **never** `ib_insync` |
| **Trader Agents** | rules (deck management playbooks) | LOCK-034 D6: GTC entry ladders, ATR scale-outs, credit buybacks, expiry-week exits — **Alpaca paper only**; build-deferred until pipeline autonomy + Phase-0 hygiene |
| **Monitor Agent** | CUSUM / Page-Hinkley / SPRT via `river` | Drift detection; pauses systems on drift |

## §6.3 Group C — The Governance Board (event-scoped, read-only)

Three Opus reviewers in read-only worktrees, spawned on every promotion PR:

- **Auditor** — checks AFML methodology compliance line-by-line.
- **Tester** — re-runs the four ship-rule metrics on a clean clone of the PR branch.
- **Risk Reviewer** — checks risk caps, slippage assumptions, correlation to existing live sleeves.

PASS from all three required to merge a promotion PR. Comments only — Board cannot push code.
