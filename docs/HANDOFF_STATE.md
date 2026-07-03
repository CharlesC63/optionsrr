# `docs/HANDOFF_STATE.md` v0 — OptionsRR

**Save as:** `/Users/charleslyding/Documents/Projects/optionsrr/docs/HANDOFF_STATE.md`
**Ratified by:** D54/D55 (Δ Patch 2026-07-03, pending)
**Purpose:** Living pointer — which orchestrator holds the baton for each in-flight doctrine or code item at this moment.
**Update cadence:** Update on every handoff. Cursor updates this file whenever a Δ Patch lands. Computer updates when a memo is pushed to Mac. Claude co-work Artifact revisions are logged when the artifact is exported to a repo file.
**Invariant (D55):** Cursor is the exclusive git-commit seam. Every row's "next action" that changes repo state must terminate in Cursor.

---

## Current baton assignments — 2026-07-03

| Item | Holder | Status | Next action | Ceremony |
|---|---|---|---|---|
| **Δ Patch 2026-07-03** (supersedes 2026-06-30; adds D54/D55/orchestrator files) | Perplexity Computer | DRAFTING → OPERATOR REVIEW | Operator approves → Cursor applies Δ1–Δ16 as signed commits | D54/D55 ratification |
| **`.cursorrules` v0** | Perplexity Computer | DRAFTED | Operator reviews → Cursor commits to repo root | Part of Δ Patch 2026-07-03 Δ16 |
| **`docs/HANDOFF_STATE.md` v0** (this file) | Perplexity Computer | DRAFTED | Operator reviews → Cursor commits | Part of Δ Patch 2026-07-03 Δ16 |
| **`docs/orchestrator_charter.md` v0** | Perplexity Computer | DRAFTED | Operator reviews → Cursor commits | Part of Δ Patch 2026-07-03 Δ16 |
| **Checkpoint 2026-07-03** (build state + four-orchestrator adoption) | Perplexity Computer | DRAFTED | Pushed to Mac at `optionsr_logs/checkpoints/` (append-only, no Cursor needed) | Memo only |
| **Claude co-work Project bootstrap** | Operator | PENDING | Create Project → upload doctrine files after Δ Patch 2026-07-03 lands | Manual (checkpoint Part VI) |
| **M1.5 real-bulk ORATS probe scan** | Operator | PENDING (blocked on Δ Patch application) | Run `scripts/probe_orats_bulk.py --workers 4` after Cursor lands Δ Patch | Operator command |
| **LOCK-045 amendment-002** (DRF-005 — M1.5 PIVOT rationale) | Claude co-work OR Computer | PENDING | Draft in Claude co-work Artifact OR Computer memo → Cursor applies to `LOCK-045.md` → operator commits | Amendment ceremony |
| **LOCK-045 §5.2 rewrite** (DRF-007 — transcode contract) | Claude co-work OR Computer | PENDING | Draft in Claude co-work Artifact → Cursor applies → operator commits | Amendment ceremony |
| **PR-ORATS-INGEST-002 Lead prompt** | Perplexity Computer | PENDING (blocked on probe scan + DRF-005 + DRF-007) | Computer drafts memo → push to Mac → Cursor stages in `optionsr_logs/prompts/` → operator dispatches to codex CLI (fugu) | PR-Lead memo pattern |
| **Wave β PR-L3-Risk-001** | Claude Code (Fable 5) | PENDING (parallel-eligible per LOCK-029 am-1 §A11) | Cursor Composer or Claude Code implements → fugu audit → merge | Standard PR |
| **Wave β PR-L6-Monitor-001** | Claude Code (Fable 5) | PENDING (parallel with L3) | Same as L3 | Standard PR |
| **`docs/lessons.md` L20–L34 append** | Cursor | PENDING | Part of Δ Patch 2026-07-03 Δ11 | Δ Patch |
| **`optionsr_logs/audits/drift_register_2026-06-30.md`** (Δ12 companion) | Cursor | PENDING | Create post Δ Patch application | Δ Patch Δ12 |
| **PR-DOC-002 hygiene sweep** | Cursor | PENDING | After Δ Patch lands; disposition K36/K37/LOCK-042 DRAFT, etc. | Standard PR |
| **Repo relocation out of `~/Documents/`** (L32/L33 iCloud) | Operator | URGENT PENDING | Operator moves repo; updates paths in `.cursorrules`, `HANDOFF_STATE.md`, launchd plists, Anthropic Project paths | Manual + doctrine sync |

---

## Rules for updating this file

1. **Every row must have a Holder** — one of: `Cursor`, `Perplexity Computer`, `Claude co-work`, `Claude Code (Fable 5)`, `codex CLI (fugu)`, `Operator`. `OR` allowed only for pre-draft state.
2. **Every row's "next action" must eventually route to Cursor** if it changes repo state (D55).
3. **When a row completes**, move it to the "Recently completed" section (below) with completion date + commit SHA.
4. **When a new in-flight item emerges**, add a row immediately. Do not batch.
5. **Baton conflicts** — if two surfaces claim the same doctrine item, freeze both, escalate to operator, resolve via HANDOFF_STATE update before any commit.

---

## Recently completed

*(populated as items land)*

| Item | Holder that finished | Date | Commit SHA |
|---|---|---|---|
| *(none yet — this file is v0)* | | | |

---

## Deep-freeze (out-of-scope for this Master Plan v2 phase)

| Item | Reason | Revisit |
|---|---|---|
| Fable 5 switchover for OptionsRR agents | Awaiting Fable 5 return; OptionsRR ONLY per prior user instruction; KB4 explicitly excluded (user "forget kb4 for now") | On Fable 5 return |
| Live capital LOCK | Master Plan v3 territory; tastytrade adapter hard-asserts `cert` until then | Post Phase D exit |
| Multi-strategy concurrency + portfolio-level risk rung | Master Plan v3 territory | Post Phase D exit |
| Paper → live cutover (Alpaca paper → live) | Master Plan v3 territory | Post Phase D exit |
| Unattended fund Phase B/C/D | Parallel track, does not block first complete build | After Phase C exit |

---

**END `docs/HANDOFF_STATE.md` v0**
