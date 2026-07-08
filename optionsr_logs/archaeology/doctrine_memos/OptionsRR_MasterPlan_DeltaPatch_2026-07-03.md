# OptionsRR — Master Plan v2 Delta Patch 2026-07-03

**Supersedes:** `OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md` (sha256 `b36211ff8bf58569ddf70f73eb3a2e5f36327ecf668d459ce9985e25dd12c335`) — same 12 Δ items PLUS Δ13–Δ16 for four-orchestrator adoption. The 2026-06-30 patch was drafted but never applied; this patch is its authoritative revision.

**Target:** `/Users/charleslyding/Documents/Projects/optionsrr/docs/master_plan/MASTER_PLAN_v2.md`
**Master plan snapshot at draft time:** sha256 `b5644406ca5d3b0ea2ecb846344ccc51a39dc24b62f7fb2201a48af460edd061` · 173,793 bytes · unchanged since 2026-06-28 02:00
**Repo HEAD:** `186b699a` on `main`
**Author surface:** Perplexity Computer (final Δ Patch before four-orchestrator handoff)
**Apply via:** Cursor (per D55 — Cursor is exclusive git seam)
**Commit ceremony:** each Δ = one signed commit (`-c commit.gpgSign=false`); no `Co-Authored-By`; no `Generated with Claude Code`
**Sequencing rule:** Δ1 → Δ2 → Δ3 → Δ4 → Δ5 → Δ6 → Δ7 → Δ8 → Δ9 → Δ10 → Δ11 → Δ12 → Δ13 → Δ14 → Δ15 → Δ16 (each atomic and independently commit-able)

---

## Δ Items 1–12: Inherited from `DeltaPatch_2026-06-30.md`

Δ1–Δ12 are **verbatim** the 12 items from the prior patch memo. They are not re-copied here to prevent transcription drift. When applying, read them directly from `optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md` (already on Mac).

**Summary (for the operator's reading order — full text is in the prior memo):**

- **Δ1**: §7.10 status refresh (M1.0/M1.1/M1.2/M1.3 COMPLETE + M1.5 PIVOT insertion + LOCK-046 confirmation)
- **Δ2**: §7.12 ORATS bulk raw archive row + new probe row + transcode contract flag
- **Δ3**: §7.12.a Massive indices coverage reality (Path A ratified, 19/26 symbols, 2023+ floor)
- **Δ4**: §9.1 substrate table Options/Index data cells refreshed
- **Δ5**: §7.13 M1.5 PIVOT rationale (INGEST-001 HALTED → PROBE-001 substituted) — addresses DRF-005
- **Δ6**: §9 snapshot header refresh (2026-07-03, HEAD `186b699a`, 46 LOCKs)
- **Δ7**: §9.3 L1-L6 ladder table (surface Wave α completions L1/L2/L4/L5 merged 2026-06-23)
- **Δ8**: §12.8 live status refresh — M1.x substrate track parallel to Wave β, Wave β postponed
- **Δ9**: §14.1 D49-D53 new decisions (M1.0/M1.1/M1.2 operator-data, M1.5 PIVOT, L32/L33 cures)
- **Δ10**: §14.5 status log — 9 events 2026-06-26 → 2026-06-30
- **Δ11**: `docs/lessons.md` L20-L34 append (currently stops at L05 per DRF-003)
- **Δ12**: NEW file `optionsr_logs/audits/drift_register_2026-06-30.md` (deferred until Δ1-Δ11 approved)

**Update to Δ6** (single edit vs 2026-06-30 patch): the §9 snapshot date shifts from `2026-06-30` to `2026-07-03`, and the trailer line adds "· four-orchestrator model adopted (D54/D55)".

---

## Δ13 — §14.1 append D54 + D55 (four-orchestrator adoption)

**Anchor** (last row currently in §14.1 — after D48 row):

```
| D48 | **M1.3 EOD Regime Feature Surface landed at `8eecc31` (PR #177, merged 2026-06-26).** ...
```

**Insert after D48 row (or after D53 if Δ9 has already been applied)** — TWO new rows:

```
| D49 | *(from Δ9)* |
| D50 | *(from Δ9)* |
| D51 | *(from Δ9)* |
| D52 | *(from Δ9)* |
| D53 | *(from Δ9)* |
| D54 | **Adopt four-orchestrator model for OptionsRR.** (1) **Cursor** = build orchestrator (all repo edits, Δ Patch application, git ceremony); (2) **Perplexity Computer** = coordination + research orchestrator (Board reviews, deep-research, cross-machine `pc` ops, cron, notifications, connectors, PR-Lead memo drafts); (3) **Claude co-work** (Anthropic Projects + Artifacts) = deep-think + doctrine drafting surface (LOCK bodies, per-quant charter refinement, opinion synthesis, future Master Plan v3); (4) **Claude Code (Fable 5) + codex CLI (fugu)** = execution surfaces (unchanged). Root cause: compaction-driven drift in Perplexity Computer's chat context (§6.1 showed 34 LOCKs on 2026-06-30 while reality was 46, per Δ Patch 2026-06-30 Δ1). Governance surface: `docs/orchestrator_charter.md`. Ratified alongside D55. | `docs/orchestrator_charter.md` §2, Checkpoint 2026-07-03 | new |
| D55 | **Cursor is the exclusive git-commit seam.** No commit originates directly from Perplexity Computer (via `pc files edit` / `pc files write`) or from Claude co-work (via artifact export). Every doctrine change — `MASTER_PLAN_v2.md`, `LOCK-*.md`, `docs/lessons.md`, `optionsr_logs/decisions/**`, `docs/orchestrator_charter.md`, `docs/HANDOFF_STATE.md`, `.cursorrules` — passes through Cursor's per-hunk diff review before operator commit. Exception carve-out: Computer may push memos to `optionsr_logs/memos/` and `optionsr_logs/checkpoints/` (append-only research artifacts) but must not touch `docs/**`, `LOCK-*.md`, `optionsr_logs/decisions/**`, or `.cursorrules`. Enforcement: `docs/HANDOFF_STATE.md` baton pointer names Cursor as applier for every doctrine item in flight. Makes drift structurally impossible — a human reviews every doctrine change against the file on disk before it becomes truth. | `docs/orchestrator_charter.md` §3, `.cursorrules`, `docs/HANDOFF_STATE.md` | new (governance invariant) |
```

**Kind:** new
**Commit message:** `docs(master-plan): Δ13 — §14.1 append D54/D55 (four-orchestrator adoption + Cursor-as-git-seam)`

---

## Δ14 — §14.5 status log append (four-orchestrator adoption event)

**Anchor:** the last row of §14.5. Append (after Δ10's 9 events have been applied):

```
| 2026-07-03 | **Four-orchestrator model adopted (D54/D55).** Cursor takes build-orchestrator baton; Perplexity Computer scoped to coordination + research (`pc`, cron, connectors, Board reviews, memo drafts); Claude co-work scoped to deep-think + doctrine drafting; Claude Code (Fable 5) + codex CLI (fugu) unchanged as execution surfaces. Governance surface `docs/orchestrator_charter.md` + `docs/HANDOFF_STATE.md` + `.cursorrules` v0 added to repo root and `docs/`. Root cause: 2026-06-30 discovery of 12-LOCK drift in Computer chat context (Δ Patch 2026-06-30). D55 makes Cursor the exclusive git-commit seam. | Checkpoint 2026-07-03, `docs/orchestrator_charter.md`, D54, D55 |
```

**Kind:** append-only
**Commit message:** `docs(master-plan): Δ14 — §14.5 status log — 2026-07-03 four-orchestrator adoption`

---

## Δ15 — §11 Operator Runbook — insert new §11.7 "Orchestrator handoff", renumber current §11.7 → §11.8

**Anchor:** existing `## 11.7 The single ritual` (line 2143 of snapshot).

**Two-part edit:**

**Part A:** Rename the existing `## 11.7 The single ritual` heading to `## 11.8 The single ritual`.

**Part B:** Insert a new `## 11.7 Orchestrator handoff` section immediately before the (now-renumbered) §11.8:

```
## 11.7 Orchestrator handoff

OptionsRR runs under a four-surface orchestration model (D54). Before starting any session, verify which surface holds the baton for the item you intend to touch:

1. Read `docs/HANDOFF_STATE.md` — the living baton pointer.
2. Read `docs/orchestrator_charter.md` — the seam rules.
3. Read `.cursorrules` — standing discipline (loaded automatically by Cursor).

**Surfaces:**
- **Cursor** — build orchestrator (all repo edits, Δ Patch application, git ceremony). Exclusive git-commit seam per D55.
- **Perplexity Computer** — coordination + research (Board reviews, deep-research memos, `pc` cross-machine ops, cron, notifications, connectors, PR-Lead memo drafts). Does not commit to repo.
- **Claude co-work** (Anthropic Projects + Artifacts) — deep-think + doctrine drafting (LOCK bodies, per-quant charter refinement, opinion synthesis). Does not commit to repo.
- **Claude Code (Fable 5) + codex CLI (fugu)** — execution surfaces. Commits routed through Cursor per D55.

**Δ Patch discipline (standing rule):** After every pivot, milestone completion, lesson banked, drift item found, or PR merged → draft a Δ Patch memo in `optionsr_logs/memos/` → apply via Cursor → operator commits each Δ as a signed commit. No exceptions.

**When a doctrine conflict arises** (two surfaces claiming the same item): freeze both, operator escalation, resolve in `HANDOFF_STATE.md` before any commit.
```

**Kind:** structural (renumber + insert)
**Commit message:** `docs(master-plan): Δ15 — §11.7 new "Orchestrator handoff" section; §11.7 → §11.8 rename`

---

## Δ16 — NEW repo files (three)

**Add to repo:**

1. **`/Users/charleslyding/Documents/Projects/optionsrr/.cursorrules`** — content from `optionsr_logs/memos/OptionsRR_cursorrules_v0.md` (staged by Computer 2026-07-03)
2. **`/Users/charleslyding/Documents/Projects/optionsrr/docs/HANDOFF_STATE.md`** — content from `optionsr_logs/memos/OptionsRR_HANDOFF_STATE_v0.md`
3. **`/Users/charleslyding/Documents/Projects/optionsrr/docs/orchestrator_charter.md`** — content from `optionsr_logs/memos/OptionsRR_orchestrator_charter_v0.md`

**Kind:** new files
**Commit message pattern (three separate commits, one per file):**
- `chore: install .cursorrules v0 (D54 four-orchestrator standing discipline)`
- `docs: install docs/HANDOFF_STATE.md v0 (baton pointer per D54)`
- `docs: install docs/orchestrator_charter.md v0 (D54 four-orchestrator charter)`

---

## Post-application checklist

After all 16 Δ commits land:

1. Update `docs/HANDOFF_STATE.md` — move Δ Patch 2026-07-03 row to "Recently completed" with the last commit SHA.
2. Verify `MASTER_PLAN_v2.md` diff via `git log --oneline -20` shows 16 clean commits.
3. Recompute canonical sha256 and record in a new `optionsr_logs/checkpoints/OptionsRR_Checkpoint_2026-07-03_post_DeltaPatch.md` — from Cursor (final ceremony).
4. Push Δ Patch 2026-06-30 memo unchanged; mark it as "SUPERSEDED by Δ Patch 2026-07-03" in a top-of-file HTML comment.
5. Refresh Anthropic Claude Project knowledge (re-upload the changed doctrine files per Checkpoint 2026-07-03 Part VI).
6. Next Δ Patch will originate from Cursor OR Claude co-work → applied via Cursor. Perplexity Computer transitions to coordination + research role.

---

## Sequencing (operator ceremony)

1. Confirm Δ Patch 2026-06-30 memo is on Mac at `optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md` (it is)
2. Confirm Checkpoint 2026-07-03 + `.cursorrules` v0 + `HANDOFF_STATE.md` v0 + `orchestrator_charter.md` v0 are on Mac (Computer will push after operator approval of this Δ Patch)
3. Operator reviews all 5 artifacts (this Δ Patch + Checkpoint + 3 new repo files)
4. Operator opens Cursor at `/Users/charleslyding/Documents/Projects/optionsrr`
5. Cursor applies Δ1–Δ16 in sequence (per-hunk diff review at each step)
6. Operator commits each Δ separately with the commit message from that Δ item
7. Push to `origin/main` (no PR — direct main-branch commits are the master plan tradition per D40)
8. Update `HANDOFF_STATE.md` post-application (Cursor)
9. Refresh Claude co-work Project knowledge (operator, per Checkpoint Part VI)

---

**END Δ PATCH 2026-07-03**
