> **RETIRED by LOCK-042 (2026-06-20).** This document describes the pre-LOCK-040
> guild-as-org-unit scheme. The live authority model is defined by LOCK-040
> (per-quant charter, 4 authority classes) and LOCK-041 (per-quant worktree
> infrastructure). This file is preserved for historical reference only.

---

# Quants Guild

> Source: `OptionsRR_CLAUDE_MANUAL.md` §6.1. Three Opus-backed leads. Each spawns per-sleeve Opus quant subagents in parallel worktrees.

## Leads and ownership

| Lead | Owns strategy sleeves | Owns signal sleeves |
|---|---|---|
| **Lead-A** (Trend & continuation) | A, A-195, A2, B1 | S-IV, S-FLOW |
| **Lead-B** (Mean reversion & quick fade) | B3, MR, QB, D | S-DP, S-SM |
| **Lead-C** (Intraday & macro) | I39, I78, 0DTE, M | S-GEX, S-NETP |

## Allow list (Quants may write here)

- `src/optionsr/sleeves/**`
- `src/optionsr/signals/**`
- `src/optionsr/indicators/**`
- `feature_registry/**`
- `notebooks/research/**`

## Deny list (Quants must NOT touch)

- `src/optionsr/agents/**` — runtime LangGraph nodes, owned by Devs Lead-Runtime.
- `infra/**` — Terraform, owned by Devs Lead-Infra.
- `models/registry.yaml` — only Devs may edit, and only via `scripts/promote.py`.

## How Quants ship work

Quants produce artifacts (joblib models, JSON schemas, YAML configs) and write them to S3. They then **request** a registry update by opening a promotion PR that invokes `scripts/promote.py`. They never edit `models/registry.yaml` directly. The Governance Board (Group C) reviews. PASS from Auditor + Tester + Risk Reviewer is required.

## Hard constraints

- 12 strategy sleeves, 6 signal sleeves, 9+ indicators. No silent additions.
- Every new sleeve PR must clear the four-metric ship rule: AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, post-cost Sharpe > 1.0.
- AFML pipeline per `OptionsRR_CLAUDE_MANUAL.md` §5. Locked params.
- A strategy sleeve may import from `src/optionsr/signals/` but never from another strategy sleeve. A signal sleeve may not import from any strategy sleeve at all. CI enforces via import-linter.
