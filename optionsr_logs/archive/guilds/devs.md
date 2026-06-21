> **RETIRED by LOCK-042 (2026-06-20).** This document describes the pre-LOCK-040
> guild-as-org-unit scheme. The live authority model is defined by LOCK-040
> (per-quant charter, 4 authority classes) and LOCK-041 (per-quant worktree
> infrastructure). This file is preserved for historical reference only.
>
> Additional note: the broker references below (`ib_async`, `ib_insync`) are
> obsolete as of LOCK-028 (broker stack: tastytrade cert sandbox + Alpaca paper).

---

# Devs Guild

> Source: `OptionsRR_CLAUDE_MANUAL.md` §6.1. Three Sonnet-backed leads. Devs own platform, infra, and runtime — everything that is not strategy/signal/indicator research.

## Leads and ownership

| Lead | Owns |
|---|---|
| **Lead-Platform** | `src/optionsr/contracts.py`, `src/optionsr/lib/`, build system, CI, hooks |
| **Lead-Infra** | `infra/` (Terraform), AWS, secrets, registry write path |
| **Lead-Runtime** | `src/optionsr/agents/` (LangGraph runtime nodes), broker integration |

## Lead-Platform — scope

- `src/optionsr/contracts.py` — the only file under `mypy --strict`. All `@stable_contract` types live here.
- `src/optionsr/lib/` — shared utilities (no business logic).
- Build system: `pyproject.toml`, `uv.lock`, ruff config, mypy config.
- CI: GitHub Actions workflows, pre-commit hooks, import-linter rules.

## Lead-Infra — scope

- `infra/` — Terraform for AWS resources (S3 buckets, IAM, Secrets Manager).
- AWS account `569016464204` / region `us-east-1` / profile `optionsrr`.
- Secrets: `optionsr/prod/orats/token`, `optionsr/prod/unusual_whales/token` (and future broker creds).
- Registry write path: only Lead-Infra owns `scripts/promote.py`, which is the **sole** legal way to mutate `models/registry.yaml`.

## Lead-Runtime — scope

- `src/optionsr/agents/` — the six LangGraph runtime nodes (Orchestrator, Regime, Hypothesis, Signal Research, Risk, Execution, Monitor).
- Broker integration via `ib_async`. **Never** `ib_insync`.
- LangGraph orchestration is deterministic Python. PostgresSaver for checkpoints.

## Hard constraints

- Devs may NOT edit `src/optionsr/sleeves/**`, `src/optionsr/signals/**`, `src/optionsr/indicators/**`, `feature_registry/**`, or `notebooks/research/**`. That is Quants' allow list.
- `mypy --strict` runs only on `src/optionsr/contracts.py`. The rest of the codebase is mypy-lenient by design.
- Every change to a `@stable_contract` requires a LOCK file under `optionsr_logs/decisions/`.
