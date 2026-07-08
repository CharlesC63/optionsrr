# OptionsRR — Checkpoint 2026-07-03 (Gate 0 · Governance Installed + Fable 5 Reactivated)

**Date**: 2026-07-03 16:58 EDT
**Session**: OptionsRR — 2026-07-03 Bootstrap Session — Four-Orchestrator Adoption + Fable 5 Reactivation
**Author**: Perplexity Computer (coordination surface, D54)
**Supersedes**: OptionsRR_Checkpoint_2026-07-03_FourOrchestrator_Adoption.md (build-state baseline)
**Companion**: OptionsRR_MasterPlan_DeltaPatch_2026-07-03.md (pending Cursor application; will pick up +Δ17)

---

## Purpose

Log the successful completion of **Gate 0 governance install** (four foundational files codifying D54/D55) AND the inline **Fable 5 reactivation** (all three research-loop roles now default to Fable 5). This checkpoint marks the transition from "Computer-orchestrated build with drift risk" to "Cursor-orchestrated build with durable single-writer discipline" — with the first end-to-end PR-flow merge under D55 completed successfully.

---

## What just happened (2026-07-03, 16:00 – 16:58 EDT)

### 4 D55-compliant governance commits + 1 PR-flow merge

| Commit  | File / PR                                       | Type   | Method                                |
|---------|-------------------------------------------------|--------|----------------------------------------|
| aa4a520 | `.cursorignore`                                 | direct | operator terminal (governance install) |
| a7086cb | `.cursorrules`                                  | direct | operator terminal (governance install) |
| df16539 | `docs/HANDOFF_STATE.md`                         | direct | operator terminal (governance install) |
| e856580 | `docs/orchestrator_charter.md`                  | direct | operator terminal (governance install) |
| 6746c76 | `config(models): activate Fable 5 defaults (#187)` | squash-merge | PR-flow (branch-protected, 19/19 CI green) |

**Total insertion**: 424 lines across 4 governance files + 8 lines in 2 config files (5th commit).

### Push to `origin/main`
- Fast-forward from `186b699` → `e856580` at 16:40 EDT (governance install)
- Fast-forward from `e856580` → `6746c76` at 16:58 EDT (PR #187 squash-merge)
- Branch protection: bypassed once for governance install; PR flow followed for Fable 5 (all 8+ required checks green, no admin bypass)

---

## Fable 5 reactivation — details

### Trigger
Operator confirmed via Anthropic API smoke-test on 2026-07-03 that `claude-fable-5` is responding again after brief upstream decommission (which had triggered PR #160 to repoint back to Opus 4.8; never merged).

### Change scope (PR #187)
- `config/claude_models.yaml`: 2 lines (hypothesis_agent + board_reviewer `feature_flag_default: false → true`)
- `models/registry.yaml`: regenerated via `scripts/promote.py --set-claude-models` (LOCK-002 sole-writer)
- Audit agent unchanged (already `feature_flag_default: true` since PR #145)

### Effective behavior change (as of 6746c76)

| Role              | Before (main pre-#187) | After (main at 6746c76)         |
|-------------------|-------------------------|----------------------------------|
| `hypothesis_agent`| Silently fell back to Opus 4.8 (flag off) | **Calls Fable 5 directly** |
| `board_reviewer`  | Silently fell back to Opus 4.8 (flag off) | **Calls Fable 5 directly** |
| `audit_agent`     | Called Fable 5 (flag on since #145)       | Unchanged                        |

### Cost impact
Fable 5 pricing (per LOCK-002 pricing block): **2× Opus 4.8**
- Input: $10 / Mtok (vs $5 Opus)
- Output: $50 / Mtok (vs $25 Opus)
- Prompt-cache reads billed at 90% discount to input (handled in `optionsr.agents.research.auth.estimate_cost_usd`)

### CI validation — 19/19 green
- 17 LOCK-governance + hygiene checks green
- `pytest` full suite: 3m34s, all pass
- `guild_hook`: 37s, pass (write-scope charter respected)
- **`registry_guard` passed** — confirms `X-Promoted-By: promote.py` trailer accepted (LOCK-002 sole-writer discipline validated end-to-end)
- **`ship-rule` passed** — commit message hygiene ok (no "promo" 8-letter word, no `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`)

### Provenance
- Promotion log: `optionsr_logs/promotions/2026-07-03T20-49-08Z.json`
- Registry regen commit (pre-squash): `d5a06b0`
- Config edit commit (pre-squash): `9851c8d`
- Squash-merge commit (final): `6746c76`

### Superseded PRs
- **PR #160** (Fable 5 → Opus repoint) — GitHub auto-closed on squash-merge of #187 (recognized as superseding change)

---

## Terminal lessons learned (session-scoped)

1. **Cursor CLI is `agent`, not `cursor`** (operator correction — saved to memory)
2. **Correct commit syntax**: `git -c commit.gpgSign=false commit -m "..."` — `-c` MUST come BEFORE the subcommand, NOT after (saved to memory)
3. **`python` not on operator's login-shell PATH** — Repo uses uv-managed CPython 3.12 at `.venv/bin/python`; invoke via `~/.local/bin/uv run --no-sync python scripts/...`
4. **Git pager blocks command chains** — `git diff` in a `&&` chain opens `less`; workaround `git config --global core.pager cat`
5. **`.cursorrules` v0 has one incorrect commit-syntax example** — should be fixed in next Δ Patch (item #37 tech debt updated)

---

## Where we are — post-install snapshot

### Gate 0 progress: 9 of 12 items complete (added Fable 5 inline)
- ✅ Item 1: Checkpoint 2026-07-03 baseline
- ✅ Item 2: `.cursorrules` v0 — installed as `a7086cb`
- ✅ Item 3: `docs/HANDOFF_STATE.md` v0 — installed as `df16539`
- ✅ Item 4: `docs/orchestrator_charter.md` v0 — installed as `e856580`
- 🟡 Item 5: Δ Patch 2026-07-03 — drafted at Δ16, needs +Δ17 for Fable 5 doctrine
- ✅ Item 6: All 5 artifacts shared + pushed to Mac
- 🟡 Item 7: Operator review (in progress — reviewing as installing)
- ✅ Item 8: Cursor install + workspace open + governance foundation installed
- ✅ Item 9: 4 governance commits pushed to `origin/main` (aa4a520 → e856580)
- ✅ **Item 10 (inline)**: Fable 5 reactivation via PR #187 — first D55 PR-flow merge (6746c76)
- ⏭ Item 11: Claude co-work Project bootstrap
- ⏭ Item 12: Cursor's inaugural task: apply Δ Patch 2026-07-03 (Δ1–Δ17)

### Repo state
- **HEAD**: `6746c76` (main, pushed to origin, all CI green)
- **Local commits ahead of origin**: 0
- **Governance surface**: fully active (`.cursorignore`, `.cursorrules`, `docs/HANDOFF_STATE.md`, `docs/orchestrator_charter.md`)
- **Research-loop model routing**: all 3 roles → Fable 5 by default
- **Untracked files**: unchanged from 16:40 snapshot (15 items — Cursor's job to sort in future PR-DOC sweep)

---

## New Δ item queued: **Δ17 — Fable 5 Reactivation Doctrine Capture**

To be added to `OptionsRR_MasterPlan_DeltaPatch_2026-07-03.md` before Cursor applies it. Contents:

- **Source event**: PR #187 merged as `6746c76` on 2026-07-03 20:52 UTC
- **Doctrine target**: either LOCK-040 amendment-002 OR new LOCK-046
- **Rationale**: Fable 5 model choice is a locked decision — the fund calls a 2× cost model on every hypothesis and board review. Deserves LOCK-tier ratification, not just an operational config change.
- **Master-plan update**: §14.5 status log entry `2026-07-03T20:52Z · MODEL-ROUTING · Fable 5 reactivated for all research-loop roles (hypothesis_agent + board_reviewer + audit_agent). CI 19/19 green. PR #187 → 6746c76.`
- **Master-plan update**: §7 (substrate) or §10 (dispatch) — reference the LOCK-002 sole-writer provenance chain (`optionsr_logs/promotions/2026-07-03T20-49-08Z.json`)

---

## Known untracked backlog (unchanged from 16:40)

Same list as `OptionsRR_Checkpoint_2026-07-03_FourOrchestrator_Adoption.md`. Cursor's job to sort in future PR-DOC-002 hygiene sweep (Tech Debt #37). Not touched today.

---

## What's next — clear runway

### Item 11 · Claude co-work Project bootstrap (5-minute setup, no risk)
- Anthropic web app → create Project "OptionsRR — Doctrine & Deep Think"
- Upload to Project Knowledge (drag-drop from Mac):
  - `docs/master_plan/MASTER_PLAN_v2.md` (from repo)
  - All `LOCK-*.md` files (46 total, from `optionsr_logs/decisions/`)
  - `docs/lessons.md`
  - `docs/orchestrator_charter.md` (just committed as e856580)
  - `docs/HANDOFF_STATE.md` (just committed as df16539)
  - `lock_manifest.txt` (if exists; else generate)
- Set Project System Prompt: pointer to `docs/orchestrator_charter.md`; enforce "You are Claude co-work (D54 surface). You draft doctrine + deep-think ONLY. You NEVER produce git commit commands. All commits route through Cursor."
- **No commits from this surface — ever**

### Item 12 · Cursor's inaugural task (the big one)
- Update Δ Patch 2026-07-03 to include Δ17 (Fable 5 reactivation)
- Open Cursor Composer (Cmd+L or sidebar AI icon)
- Feed Cursor: Δ Patch memo + orchestrator charter + this checkpoint
- Task: apply Δ1–Δ17 to `docs/master_plan/MASTER_PLAN_v2.md`, append L20–L34 to `docs/lessons.md`, create `optionsr_logs/audits/drift_register_2026-06-30.md`, and either amend LOCK-040 or draft new LOCK-046 for Fable 5 doctrine
- Each Δ = separate signed commit
- Route through a PR branch (`git checkout -b PR-DELTA-PATCH-2026-07-03`) — exercises branch protection like PR #187 just did

### Recommended sequence
Do **Item 11 first** (5 min), then **Item 12**. Claude co-work being alive when Cursor works gives you a cross-check surface.

---

## Standing discipline (D54/D55) — validated in the field

Item #40 of the master todo:
> After every pivot / milestone / lesson / drift item / PR merged → Δ Patch to MASTER_PLAN_v2.md via Cursor (never Computer, never Claude co-work). No exceptions.

**Validated by PR #187**: the doctrine capture for Fable 5 reactivation is being queued as Δ17 for Cursor to apply — Computer did NOT touch the master plan or write a LOCK amendment directly. This is exactly the flow the standing discipline calls for.

**Enforcement**:
- Computer drafts memos + Δ patches in `optionsr_logs/memos/` → pushes to Mac only
- Claude co-work drafts doctrine in Artifacts → user copies to `optionsr_logs/memos/` for Cursor pickup
- Cursor stages memos as PRs, applies Δ Patches, commits atomically (as PR #187 demonstrated)
- Operator merges (or PR-merges) at terminal
- No AI writes directly to repo files except through Cursor's PR flow

---

## Files & references

### Local Mac
- `/Users/charleslyding/Documents/Projects/optionsrr/.cursorignore` (committed aa4a520)
- `/Users/charleslyding/Documents/Projects/optionsrr/.cursorrules` (committed a7086cb)
- `/Users/charleslyding/Documents/Projects/optionsrr/docs/HANDOFF_STATE.md` (committed df16539)
- `/Users/charleslyding/Documents/Projects/optionsrr/docs/orchestrator_charter.md` (committed e856580)
- `/Users/charleslyding/Documents/Projects/optionsrr/config/claude_models.yaml` (updated 6746c76)
- `/Users/charleslyding/Documents/Projects/optionsrr/models/registry.yaml` (updated 6746c76)
- `/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/promotions/2026-07-03T20-49-08Z.json` (Fable 5 provenance)
- `/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/memos/` (source memos + Δ Patch)
- `/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/checkpoints/` (this file)

### GitHub
- Repo: [CharlesC63/optionsrr](https://github.com/CharlesC63/optionsrr)
- HEAD: `6746c76` on `main` (as of 2026-07-03 20:58 UTC)
- Merged PRs today: [#187](https://github.com/CharlesC63/optionsrr/pull/187) — Fable 5 reactivation
- Auto-closed PRs today: [#160](https://github.com/CharlesC63/optionsrr/pull/160) — stale Opus repoint

### Perplexity Computer session
- URL: https://www.perplexity.ai/computer/tasks/665d4590-ac6a-4213-a05d-4308a6308693
- Baseline: OptionsRR_Checkpoint_2026-07-03_FourOrchestrator_Adoption.md
