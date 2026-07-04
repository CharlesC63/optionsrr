# LOCK-040 Amendment 002 — Fable 5 Reactivation: Runtime Model Authority for Research-Loop Roles

**Status:** ACTIVE
**Date drafted:** 2026-07-03
**Operator:** Charles Lyding
**Amends:** LOCK-040 (Per-Quant Charter) — 2026-06-21; LOCK-040 am-001 (Research Governance) — 2026-06-22
**Folds:** —
**Superseded by:** —
**Supporting evidence:** PR #187 (merged as `6746c76a7bb4fdd3cd9b06b0d9e0e6047769f34d`, 2026-07-03 16:58 EDT); PR #160 superseded by PR #187 (not GitHub auto-close — "Supersedes" is not an auto-close keyword; PR #160 closed manually or via merge of #187); Anthropic API smoke-test 2026-07-03; `OptionsRR_Checkpoint_2026-07-03.md` (four-orchestrator handoff)

---

## Context

LOCK-040 established the Quant Army (Q-A/Q-B/Q-C) and LOCK-040 am-001 governed *what* they research and *how* they prove it (family mandates, hypothesis file discipline, correlation gate, indicator library). Neither charter names the runtime model authority that powers the generative research-loop roles — that authority was managed operationally via feature flags in `config/claude_models.yaml` and `models/registry.yaml`.

Two structural developments force a doctrine amendment:

1. **Fable 5 was decommissioned then reactivated.** During the decommissioning period, PR #160 was drafted to repoint hypothesis_agent + board_reviewer from Fable 5 → Opus 4.8. On 2026-07-03 Anthropic reactivated Fable 5; PR #187 flipped `FABLE5_HYPOTHESIS` and `FABLE5_BOARD` feature-flag defaults `false → true`, and PR #160 was superseded by PR #187 (closed as no-longer-needed).
2. **PR #187 was the first post-D55 PR-flow merge**, applying doctrine (D55 sole commit seam via Cursor) that had not yet been captured in any LOCK-*. Without a doctrine anchor, the *policy* (who can invoke Fable 5, under what conditions, with what fallback) drifts back into operational flag files that lack D40 protection scope.

This amendment closes both. It does **not** modify LOCK-040's per-quant operational charter, LOCK-040 am-001's research governance, or the L1–L6 runtime trading stack. It codifies runtime model authority for the three research-loop roles as doctrine, so subsequent model transitions (upgrades, decommissioning, emergency fallbacks) are gated by LOCK-amendment rather than by silent flag edits.

The user correction of record — **"fable 5 is claude anthropic and the most powerful model"** — is treated as the doctrinal statement of Fable 5's status; this amendment expresses that status operationally.

---

## Sub-decisions

**Numbering note:** this amendment uses `am-002-N` (sequential integer) rather than am-001's `A1..A6` scheme. Both patterns are acceptable under LOCK-040. Future amendments should pick one and stay internally consistent; there is no doctrine requirement to match am-001's scheme.

### am-002-1 — Runtime model authority for research-loop roles

The three research-loop roles are bound to Fable 5 as **primary**, Opus 4.8 as **fallback**, per the following table. This table is the doctrine source of truth; `config/claude_models.yaml` and `models/registry.yaml` are the operational reflection generated via `scripts/promote.py` (LOCK-002 sole-writer discipline).

| Role | Primary | Fallback | Feature flag | Default | Purpose |
|---|---|---|---|---|---|
| `hypothesis_agent` | `claude-fable-5` | `claude-opus-4-8` | `FABLE5_HYPOTHESIS` | `true` | Generative hypothesis authoring for Q-A/Q-B/Q-C |
| `board_reviewer` | `claude-fable-5` | `claude-opus-4-8` | `FABLE5_BOARD` | `true` | Board review of submitted hypotheses; three-model concurrence per LOCK-040 |
| `audit_agent` | `claude-fable-5` | `claude-opus-4-8` | (already default `true` since PR #145) | `true` | Post-run audit of strategy artifacts |

**Effective behavior:** all three roles call Fable 5 on every generative or review run with no operator flag flip required. Silent fallback to Opus 4.8 is permitted **only** on Anthropic API outage or Fable 5 decommissioning event; any such fallback must be logged to `optionsr_logs/audits/model_fallback_<YYYY-MM-DD>.md` with reason and duration.

**Audit-log durability note:** `optionsr_logs/audits/` is currently gitignored (`.git/info/exclude:27`). Fallback logs written there are ephemeral working-copy artifacts, not durable evidence. For any fallback event material to advancement-gate decisions or strategy provenance, the operator must ALSO capture the event in a committed decision artifact (`optionsr_logs/decisions/<yyyy-mm-dd>_model_fallback.md` or an appended entry to the standing status log). This preserves D40-scoped durability for material events; the ignored audit log remains for high-frequency operational noise.

**Doctrine authority:** this table. Any change to primary/fallback/flag-default for any of the three roles requires a LOCK-040 amendment (am-003 or later), not a config-file edit. `scripts/promote.py` is the only writer to the yaml files (LOCK-002).

### am-002-2 — Model-transition procedure

When Anthropic ships a Fable-successor model or decommissions Fable 5, transitions follow the following sequence:

1. **Smoke-test** the successor via Anthropic API against a representative hypothesis-agent prompt; record result in `optionsr_logs/audits/model_smoketest_<YYYY-MM-DD>.md`.
2. **Draft LOCK-040 am-N** citing the smoke-test artifact and naming the new primary + fallback pair.
3. **Cursor commits** the amendment via D55 sole-commit-seam, then in a separate follow-up commit runs `scripts/promote.py` to regenerate the yaml files. That follow-up commit is the one that will carry the `X-Promoted-By: promote.py` trailer (or equivalent LOCK-002 marker); the amendment commit itself does not carry it.
4. **Feature flag defaults** are only flipped `false → true` (i.e., made active by default) after the amendment lands. Flag-flip commit body must reference the amendment SHA.
5. **Old primary** stays available as fallback for at least one full advancement-gate cycle. The 30-trading-day figure is the conventional cadence used elsewhere in the plan (MP v2 §13.11) and is used here as a default duration, not as a doctrine-derived requirement; see K13 for the open question. The operator may extend or shorten this window per amendment.
6. **Old primary removal** is executed by a subsequent LOCK-040 am-N (not by this amendment) once the retention window closes.

**Edge cases:**

- **Partial-outage / degraded-performance events** (not full API failure) fall under the same fallback-log discipline as full outage; the operator judges materiality and applies the durability rule from am-002-1.
- **Failed smoke-test** aborts the transition. The old primary + fallback pair remain in force; no amendment is drafted; the failed smoke-test artifact is retained as evidence of the abort decision.
- **Decommission-with-no-successor** (Anthropic sunsets Fable 5 with no replacement yet available) is a HALT condition for the research loop. The operator drafts an emergency am-N repointing all three roles to Opus 4.8 (or the then-current best available Anthropic model) as both primary AND documented-degradation fallback, with a K-entry opened for successor identification.
- **Provider pricing / rate-limit changes** that materially alter research-loop economics are not transitions by themselves; they surface as K-entries and may prompt an amendment via operator ratification.

**Operator ratification:** every model transition amendment must be explicitly ratified by the operator (not silently applied by Cursor); the D55 commit seam is necessary but not sufficient — the operator PROCEED gate applies to the amendment draft itself.

This procedure is the doctrine reflection of PR #187's implicit workflow (smoke-test → flag flip → doctrine capture via this amendment). Future transitions follow it explicitly, not implicitly.

### am-002-3 — LOCK-002 promotion discipline (invariant reminder)

`models/registry.yaml` and `config/claude_models.yaml` are **generated artifacts**. They are written only by `scripts/promote.py` invoked with `--mode claude-models` (or equivalent). PR #187 followed this discipline (see commit body: "promote(registry): claude_models routing config via scripts/promote.py (LOCK-002)").

Any future PR that hand-edits either yaml file is a LOCK-002 violation and must be reverted regardless of intent. This sub-decision restates LOCK-002; it does not create new discipline.

### am-002-4 — Doctrine anchor line in `.cursorrules`

`.cursorrules` shall carry a one-line pointer to this amendment so orchestrators see the source of truth without traversing all decision logs:

```
# Fable 5 runtime authority → LOCK-040 am-002 (optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md)
```

The pointer line lives in a dedicated `## Doctrine pointers` section at the end of `.cursorrules` (created if it does not yet exist). `.cursorrules` remains a lean orchestrator contract; the full doctrine text stays here in `optionsr_logs/decisions/` under D40 operator-only-write protection. The pointer is not a NON-NEGOTIABLE numbered rule; it is a doctrine index entry.

---

## Manifest entry

Upon ratification, append to `optionsr_logs/decisions/lock_manifest.txt`:

```
<sha256>  LOCK-040_amendment_002_fable5_reactivation.md
```

The amendment is a separate manifest entry, not a modification of LOCK-040's existing entry, per Master Plan v2 §6.4 step 6 and the LOCK-023 / LOCK-029 / LOCK-040 am-001 amendment precedent.

---

## Non-goals

This amendment **does not**:

- Modify LOCK-040's per-quant operational charter (worktrees, branches, sign-offs).
- Modify LOCK-040 am-001's family mandates, hypothesis file discipline, correlation gate, or indicator library.
- Modify the L1–L6 runtime trading stack or its model bindings (broker adapters, reconciliation, monitor).
- Modify the advancement gate's statistical bars (DSR, PBO, path-IC, AUC, Sharpe).
- Grant any research-loop role authority to place trades, size positions, or override L1-L6 deterministic gates. LOCK-038 (folded into LOCK-040) established the LLM authority boundary; this amendment preserves it.

## Cross-references

- **LOCK-002** — sole-writer discipline for model registry files.
- **LOCK-038** (folded into LOCK-040) — LLM authority boundary; research-loop roles are advisory-only.
- **LOCK-040** — per-quant charter (Q-A/Q-B/Q-C).
- **LOCK-040 am-001** — research governance (family mandates, hypothesis file, correlation gate, indicator library).
- **D40** — operator-only-write on `optionsr_logs/decisions/**` and LOCK-*.md.
- **D54/D55** — four-orchestrator handoff; D55 sole commit seam via Cursor.
- **K13** — open question: canonical retention window for decommissioned model as fallback (default 30 trading days used here).
- **PR #187** (`6746c76`) — the flag-flip that this amendment codifies.
- **PR #145** — original `audit_agent` default-true (predates this amendment; retained state).
- **PR #160** — superseded by PR #187; historical record of decommissioning-era Opus repoint.

## Provenance

Drafted by Perplexity Computer as memo, applied via Cursor per D55. This amendment is doctrine authority; the yaml files it references are generated artifacts, not doctrine.

---

**End of amendment.**
