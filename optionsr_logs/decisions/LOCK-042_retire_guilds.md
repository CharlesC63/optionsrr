# LOCK-042 — Retire guild-as-org-unit

**Status:** DRAFT (operator self-ratification per Master Plan v2 §14.3 pending D7 satisfied)
**Date drafted:** 2026-06-20
**Operator:** Charles Lyding
**Supersedes:** the `Quants Guild` / `Devs Platform` / `Devs Infra` / `Devs Runtime` organizational scheme used in `CLAUDE.md`, `docs/guilds/`, and `config/*.yaml` headers prior to LOCK-040.
**Superseded by:** —
**Folds:** —
**Forward-referenced by:** LOCK-040 §"Supersedes" and LOCK-040 §"Out of scope" both name LOCK-042 as the formal retirement of guild-authored research.

---

## Context

The pre-LOCK-040 development model organized contributors into four "guilds":
**Quants**, **Devs Platform**, **Devs Infra**, **Devs Runtime**. Allow/deny path lists
in `CLAUDE.md §"Guild allow/deny"` and `Owner:` headers in `config/*.yaml` referenced
those guilds as the unit of authority.

LOCK-040 replaced that scheme with **four authority classes** (`deterministic`,
`hybrid`, `llm_advisory`, `operator`) attached to **individual quants** via
`quants/<id>/charter.yaml`. LOCK-041 added the **per-quant worktree infrastructure**
that physically isolates each quant's write_scope. The guild abstraction no longer
maps to any enforcement boundary — only the per-quant charter and the LOCK-040 §D4
operator-only path list do.

LOCK-042 retires the guild abstraction in **live config** only. The
`optionsr_logs/**` history (including LOCK files, MASTER_LOG, handoffs, audits, and
board reports that mention guilds) is left untouched per LOCK-009 immutability.

---

## Sub-decisions

### D1 — Scope of retirement

LOCK-042 modifies only the following live-config surfaces:

1. `CLAUDE.md` §"Guild allow/deny"
2. `docs/guilds/quants.md`, `docs/guilds/devs.md`
3. `memory/glossary.md` (line referencing "Guilds")
4. `config/universe.yaml`, `config/costs.yaml`, `config/data_coverage.yaml` header `Owner:` lines

All other guild mentions live in `optionsr_logs/**` and are **immutable history**.
LOCK-042 does not touch them.

### D2 — Doctrine file disposition

`docs/guilds/quants.md` and `docs/guilds/devs.md` are **moved** (not deleted) to
`optionsr_logs/archive/guilds/`. Each receives a banner inserted at the top:

```
> **RETIRED by LOCK-042 (2026-06-20).** This document describes the pre-LOCK-040
> guild-as-org-unit scheme. The live authority model is defined by LOCK-040
> (per-quant charter, 4 authority classes) and LOCK-041 (per-quant worktree
> infrastructure). This file is preserved for historical reference only.
```

After the move, `docs/guilds/` is removed (empty directory).

### D3 — `CLAUDE.md` §"Guild allow/deny" rewrite

The section header `## Guild allow/deny` is replaced with
`## Authority & write_scope`. The body is rewritten to:

- Drop the four guild names (`Quants`, `Devs Platform`, `Devs Infra`, `Devs Runtime`)
- Point to **LOCK-040 §D4** as the canonical source of operator-only paths
- Point to **LOCK-041** as the source of per-quant write_scope enforcement
- Keep no inline deny-path list (single source of truth principle)

Indicative replacement text:

```markdown
## Authority & write_scope

Authority is defined per-quant by `quants/<id>/charter.yaml` (LOCK-040). Each
charter declares one of four authority classes — `deterministic`, `hybrid`,
`llm_advisory`, `operator` — and an explicit `write_scope` glob list.

Per-quant write_scope is enforced at two points: a local pre-commit hook and a
GitHub Actions CI workflow (LOCK-041).

Operator-only paths (no quant may write to them under any authority class) are
listed in **LOCK-040 §D4**. That list is the canonical source; do not duplicate
it here.

Quant onboarding: `scripts/new_quant.sh <id>` (LOCK-041 §D5).
```

### D4 — Config header owner relabel

The three live config files carry `Owner:` headers that name a guild:

| File | Before | After |
|---|---|---|
| `config/universe.yaml` | `# Owner: Lead-Platform (Devs Guild)` | `# Owner: operator (LOCK-040 authority: operator)` |
| `config/costs.yaml` | `# Owner: Lead-Platform (Devs Guild)` | `# Owner: operator (LOCK-040 authority: operator)` |
| `config/data_coverage.yaml` | `# Owner: Lead-Runtime (Devs Guild)` | `# Owner: operator (LOCK-040 authority: operator)` |

This is a **label change only**. These files are not enumerated in LOCK-040 §D4's
operator-only path list, but they are also not enumerated in the
`deterministic`/`hybrid` quant allow-list (`src/optionsr/sleeves/**`,
`src/optionsr/signals/**`, `src/optionsr/indicators/**`, `feature_registry/**`,
`notebooks/research/**`, `optionsr_logs/audits/**`, `optionsr_logs/memos/**`,
`quants/<quant_id>/**`). As a result, no non-operator quant may write to them under
the write_scope linter (LOCK-041 §D5). Relabeling the `Owner:` header from
`Lead-X (Devs Guild)` to `operator` makes the de-facto authority explicit and
removes the dangling guild reference. No semantic shift in who may write.

### D5 — Glossary edit

`memory/glossary.md` line 12 currently reads (verbatim, surrounding pipes preserved):

```
| Guilds | Quants (sleeves/signals/indicators/feature_registry/notebooks), Devs Platform (contracts/lib/CI), Devs Infra (infra/AWS/registry via promote.py), Devs Runtime (agents/broker). Allow/deny in root CLAUDE.md. |
```

Replace with:

```
| Guilds | **RETIRED by LOCK-042.** Pre-LOCK-040 org unit. Live authority model: per-quant charter (LOCK-040) + per-quant worktree (LOCK-041). Operator-only paths: LOCK-040 §D4. |
```

### D6 — No code changes

LOCK-042 does **not** rename or move any file in `src/`, `tests/`, `scripts/`,
`feature_registry/`, `models/`, or any other code path. No folder named after a
guild exists in those trees (verified by survey — only `docs/guilds/` carries
the name).

### D7 — Acceptance criteria

| # | Criterion |
|---|---|
| D7.1 | `grep -rni "guild" docs/ config/ memory/ CLAUDE.md` returns only the glossary's `RETIRED by LOCK-042` pointer line in `memory/glossary.md`. No remaining live-config or live-doctrine reference treats guild as an active concept. (`optionsr_logs/archive/guilds/` is intentionally outside this grep's path set — it is immutable archive history.) |
| D7.2 | `docs/guilds/` does not exist. `optionsr_logs/archive/guilds/quants.md` and `optionsr_logs/archive/guilds/devs.md` both exist and both start with the D2 banner. |
| D7.3 | `CLAUDE.md` no longer contains the section header `## Guild allow/deny`. It contains `## Authority & write_scope` referencing LOCK-040 and LOCK-041 by name. The inline deny-path list is removed. |
| D7.4 | `config/universe.yaml`, `config/costs.yaml`, `config/data_coverage.yaml` headers carry `# Owner: operator (LOCK-040 authority: operator)`. |
| D7.5 | `memory/glossary.md` line 12 starts with `**RETIRED by LOCK-042.**`. |
| D7.6 | `optionsr_logs/decisions/lock_manifest.txt` has a `LOCK-042_retire_guilds.md` line with this file's SHA-256. |
| D7.7 | LOCK-040's forward references to LOCK-042 are now satisfied (LOCK-040 §"Supersedes" line stating the implicit guild-authored research model is "formally retired by LOCK-042"). No textual change to LOCK-040 needed — it already anticipated this. |

### D8 — Deferred / out of scope

- `scripts/research/`, `optionsr_logs/research/`, `tests/agents/research/` are **not**
  guild artifacts. They concern the research pipeline (a process, not an org unit)
  and are retained.
- The phrase "guild" in historical handoffs, audits, board reports, and prior LOCK
  files in `optionsr_logs/**` is immutable history per LOCK-009 and is not touched.
- Decommissioning the legacy multi-expert team prompt templates: out of scope; the
  expert-team workflow itself is unaffected by this LOCK (only the org-unit label
  was named "guild").

### D9 — Rollback plan

A single `git revert <LOCK-042-enforcement-sha>` restores all four surfaces. The
two archived doctrine files remain in `optionsr_logs/archive/guilds/` after revert
(immutable archive); the revert simply restores their old copies in `docs/guilds/`.
Operator can then `git rm` the archive copies if a full rollback is desired. No
data is destroyed by LOCK-042.

### D10 — Sequencing

LOCK-042 enforcement is a **single commit** on `main` (per the existing operator
self-ratification model under Master Plan §14.3, with required-checks bypass):

1. Move `docs/guilds/{quants,devs}.md` → `optionsr_logs/archive/guilds/` with banners (D2)
2. Edit `CLAUDE.md` §"Guild allow/deny" → §"Authority & write_scope" (D3)
3. Edit 3 config headers (D4)
4. Edit `memory/glossary.md` line 12 (D5)
5. Append `LOCK-042_retire_guilds.md` line to `lock_manifest.txt` (D7.6)
6. Flip this file's status DRAFT → ACTIVE in a follow-up ratify commit (per existing convention)

---

## Notes

LOCK-042 is a **labels + docs** retirement. It carries no enforcement code of its
own — the enforcement (per-quant write_scope, operator-only paths) lives in
LOCK-040 and LOCK-041. Retiring the guild abstraction here is the final step in
the LOCK-040 → LOCK-041 → LOCK-042 trilogy that replaces the implicit guild model
with the per-quant charter + worktree model.
