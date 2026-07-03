# `docs/orchestrator_charter.md` v0 — OptionsRR Four-Orchestrator Charter

**Save as:** `/Users/charleslyding/Documents/Projects/optionsrr/docs/orchestrator_charter.md`
**Ratified by:** D54 + D55 (Δ Patch 2026-07-03, pending)
**Supersedes:** No prior charter; new artifact
**Companions:** `.cursorrules`, `docs/HANDOFF_STATE.md`, `docs/master_plan/MASTER_PLAN_v2.md` §14.1 (D54/D55) + §11.7 (Operator Runbook cross-ref)

---

## §1 Purpose

OptionsRR is a stateful long-running build: 46 constitutional LOCKs, 48+ decision rows, 44 K-debt rows, 34+ lessons, a 2,613-line master plan, a 24,897-ticker substrate, and a cert-sandbox execution ladder. On 2026-06-30 we discovered that Perplexity Computer had drifted from ground truth by 12 LOCKs (Δ Patch 2026-06-30 root cause) because its chat context compacts periodically, replacing structured working memory with lossy prose summaries.

This charter adopts a **four-surface orchestration model** with a hard invariant — **Cursor is the exclusive git-commit seam** — designed to make that class of drift structurally impossible.

## §2 The four surfaces

### §2.1 Cursor — Build orchestrator
- **Role:** Owns all repo-state changes.
- **Scope:** `src/**`, `scripts/**`, `tests/**`, `docs/**`, `LOCK-*.md`, `optionsr_logs/**` (except append-only research artifacts), `.cursorrules`, `HANDOFF_STATE.md`, this charter, and every Δ Patch application to `MASTER_PLAN_v2.md`.
- **Why:** Cursor's context IS the repo. No compaction on files. Per-hunk diff review on every commit. `.cursorrules` enforces standing discipline.
- **Non-scope:** Board reviews, deep research, cross-machine ops, cron, connectors, long-form doctrine drafting.

### §2.2 Perplexity Computer — Coordination + research orchestrator
- **Role:** Field commander for research, coordination, cross-machine work, and scheduled tasks.
- **Scope:** Board reviews (parallel subagents), deep-research memos, cross-machine ops via `pc`, cron via `schedule_cron`, notifications, connectors (`gh`, Slack, Gmail, GCal, Google Drive, HuggingFace, `aws__pipedream`), PR-Lead memo drafts, drift-audit memos, memos pushed to `optionsr_logs/memos/` and `optionsr_logs/checkpoints/` (append-only research artifacts).
- **Why:** Only surface with `pc`, `schedule_cron`, parallel subagents, and connector fan-out. Irreplaceable for these.
- **Non-scope:** Repo commits, code edits, direct writes to `docs/**` or `LOCK-*.md`. Never touches the git seam.

### §2.3 Claude co-work — Deep-think + artifact drafting
- **Role:** Long-form doctrine authoring surface.
- **Scope:** LOCK-N body drafts, per-quant charter refinement, opinion-role deep synthesis (single-thread deep-think), Master Plan v3 authoring when we get there, iterative Artifact revision, project-scoped knowledge base (mirrors `MASTER_PLAN_v2.md` + all LOCKs + `lessons.md`).
- **Why:** Larger context window than Perplexity Computer's chat; artifact versioning better than "share_file with same name"; project-scoped knowledge = every chat sees the same substrate.
- **Non-scope:** Repo commits, `pc` operations, connectors, cron, code execution.

### §2.4 Claude Code (Fable 5) + codex CLI (fugu) — Execution
- **Role:** Keyboard-adjacent code writing + audit dispatch.
- **Scope:** Claude Code = the model doing the typing in IDE/CLI for OptionsRR sessions (Fable 5, when returned). codex CLI = fugu audit dispatch. Both unchanged from prior workflow.
- **Non-scope:** Repo commits route through Cursor per D55 (execution surfaces stage; Cursor commits).

## §3 The invariant — Cursor is the git seam (D55)

**Every commit to the OptionsRR repo passes through Cursor's per-hunk diff review.**

Not Perplexity Computer's `pc files edit` or `pc files write`. Not Claude co-work's artifact copy-paste. Not Claude Code's implicit save-and-commit. Every doctrine change is:

1. **Drafted** in the appropriate surface (Computer memo, Claude co-work Artifact, or Cursor Composer)
2. **Reviewed** at operator's terminal against the file on disk in Cursor's diff view
3. **Committed** by the operator running `git commit -c commit.gpgSign=false ...`

**Why:** The 2026-06-30 drift happened because Computer's working memory diverged from the file on disk without anyone noticing. Cursor's diff view makes divergence impossible to miss — you cannot commit a hunk without seeing exactly what changed against ground truth.

**Exception carve-out:** Append-only research artifacts under `optionsr_logs/memos/` and `optionsr_logs/checkpoints/` may be pushed directly by Perplexity Computer via `pc push`. These do not affect doctrine and are memo-format only.

## §4 Seam rules

### §4.1 Doctrine files
Files: `docs/master_plan/MASTER_PLAN_v2.md`, `LOCK-*.md`, `docs/lessons.md`, `optionsr_logs/decisions/**`, `docs/orchestrator_charter.md`, `docs/HANDOFF_STATE.md`, `.cursorrules`.

**Flow:** Draft anywhere → apply via **Cursor** → operator commits.

### §4.2 Code files
Files: `src/optionsr/**`, `scripts/**`, `tests/**`, `data/static/**`, `config/**`.

**Flow:** Cursor Composer or Claude Code (Fable 5) → operator commits via Cursor. Never edited from Computer or Claude co-work.

### §4.3 PR-Lead prompts (`optionsr_logs/prompts/`)
**Flow:** Drafted by Computer memo OR Claude co-work Artifact → applied via **Cursor** → dispatched by operator to codex CLI (fugu) or Claude Code (Fable 5) → PR opened → Cursor merges after fugu audit.

### §4.4 Board reviews (multi-opinion synthesis)
**Flow:** Originated by **Computer** (parallel subagents for each opinion role: ml_research, quant_pm, software_arch, options_micro) → synthesis memo in Computer → optional deep-think refinement pass in Claude co-work → final memo committed via **Cursor**.

### §4.5 Cross-machine ops
**Owner:** Perplexity Computer only. `pc bash`, `pc push`, `pc pull`, `pc files read/write/edit`, `pc daemon watch`, `pc osascript`, `pc spotlight`, etc. No other surface has this capability.

### §4.6 Scheduled / recurring tasks
**Owner:** Perplexity Computer only. `schedule_cron` for nightly unattended fund loop, drift monitors, digest notifications. Configured from Computer chats. Runs autonomously.

### §4.7 Connectors
**Owner:** Perplexity Computer only. `gh` CLI (GitHub), Slack, Gmail, GCal, Google Drive, HuggingFace, `aws__pipedream`, `finance`. Never delegated to other surfaces.

### §4.8 Δ Patch discipline (standing rule per D54/D55)
After every: pivot · milestone completion · lesson banked · drift item found · PR merged →
1. Draft a Δ Patch memo in `optionsr_logs/memos/` (Computer OR Claude co-work OR direct-in-Cursor)
2. Operator reviews
3. **Cursor** applies each Δ item as a hunk with per-hunk diff review
4. Operator commits each Δ as a separate signed commit (`-c commit.gpgSign=false`)
5. Cursor updates `docs/HANDOFF_STATE.md` "Recently completed" section

**Non-negotiable.** Sections requiring active maintenance: §6.1 (LOCKs), §7.10, §7.12, §9, §10, §12.8, §14.1, §14.2, §14.5.

### §4.9 Handoff pointer discipline
`docs/HANDOFF_STATE.md` names which surface holds the baton for each in-flight item.
- Every in-flight doctrine or code item has a row
- Every row's "next action" that changes repo state routes to Cursor (D55)
- Baton conflicts (two surfaces claiming same item) → freeze both, operator escalation, resolve in HANDOFF_STATE before any commit

## §5 Worked examples

### §5.1 Applying a Δ Patch
1. Perplexity Computer drafts `OptionsRR_MasterPlan_DeltaPatch_2026-07-03.md` in memo
2. Pushes to Mac at `optionsr_logs/memos/` via `pc push`
3. Operator opens Cursor, reads memo alongside `MASTER_PLAN_v2.md`
4. Cursor applies each Δ (Δ1, Δ2, ...) as a hunk with diff review
5. Operator commits each Δ: `git commit -c commit.gpgSign=false -m "docs(master-plan): Δ1 — §7.10 substrate status refresh"`
6. Post-application: Cursor updates `docs/HANDOFF_STATE.md` moving Δ Patch row to "Recently completed" with SHA

### §5.2 Drafting a LOCK amendment (LOCK-045 am-002)
1. Computer OR Claude co-work drafts amendment body in memo/artifact
2. Draft pushed to Mac at `optionsr_logs/memos/`
3. Cursor applies to `LOCK-045.md` with diff review
4. Operator commits: `git commit -c commit.gpgSign=false -m "lock(LOCK-045): amendment-002 — M1.5 PIVOT rationale"`
5. Amendment reference added to `optionsr_logs/decisions/lock_manifest.txt` via Cursor
6. Corresponding Δ Patch memo drafted to update `MASTER_PLAN_v2.md` §6.1 amendment row + §14.5 status log entry
7. HANDOFF_STATE row moved to "Recently completed"

### §5.3 Board review for PR-L3-Risk-001 scope
1. Computer spawns 4 parallel subagents (opinion_ml_research, opinion_quant_pm, opinion_software_arch, opinion_options_micro)
2. Each opinion pushed to `optionsr_logs/memos/PR-L3-Risk-001_opinion_*.md`
3. Computer synthesizes → `optionsr_logs/memos/PR-L3-Risk-001_expert_team_synthesis.md`
4. Optional: Claude co-work refines synthesis in Artifact with deeper-think pass
5. Cursor stages final synthesis under `optionsr_logs/memos/` (via `git add`)
6. Cursor drafts PR-L3-Risk-001 Lead prompt referencing synthesis → operator dispatches to codex CLI (fugu) OR Claude Code (Fable 5)
7. Fable 5 or fugu opens PR; fugu audits; Cursor merges

### §5.4 Nightly unattended fund loop
1. Computer configures cron via `schedule_cron` running on Mac mini launchd
2. Nightly job runs `scripts/mirror_research_artifacts.py` (LOCK-045 §6 cache)
3. Board notification via `send_notification` if drift detected
4. Any drift becomes a Δ Patch → per §4.8 → applied via Cursor
5. Computer never commits; only observes and notifies

### §5.5 Repo relocation (L32/L33 cure)
1. Operator moves repo from `~/Documents/Projects/optionsrr` to `~/Projects/optionsrr` (or similar non-iCloud path)
2. Operator updates `.cursorrules`, `HANDOFF_STATE.md`, `docs/orchestrator_charter.md`, and any launchd plists referencing old path
3. Δ Patch memo drafted (Computer) documenting the move + updated paths
4. Cursor applies all path updates + Δ Patch as single commit series
5. Anthropic Claude Project doctrine files re-uploaded from new path
6. L32 + L33 marked cured in `docs/lessons.md`

## §6 Failure modes + escapes

### §6.1 Cursor session loses context
Cursor sessions are per-editor; if a session drifts, close and reopen. `.cursorrules` reloads on session start. `HANDOFF_STATE.md` and `MASTER_PLAN_v2.md` are the ground-truth references.

### §6.2 Computer drift (the failure that produced this charter)
Every Perplexity Computer chat is compaction-bound. Mitigation: **do not rely on Computer's chat memory for ground truth about the repo.** Always ground answers by pulling files from Mac via `pc pull` or reading `pc files read`. The memory tool persists high-level facts across sessions but is not authoritative for repo state.

### §6.3 Claude co-work Project drift
Project knowledge goes stale after each Δ Patch application. Mitigation: **refresh Claude Project knowledge after every Δ Patch application.** Re-upload changed doctrine files. Automate refresh via `pc` script if repetitive.

### §6.4 Doctrine conflict across surfaces
Two surfaces holding conflicting LOCK drafts, or a `MASTER_PLAN_v2.md` edit conflict, or a HANDOFF_STATE row with two holders → **freeze all edits, operator escalation.** Resolve in HANDOFF_STATE (name a single holder), then proceed. No commit until baton is clear.

### §6.5 Cursor cannot open large file / editor lag
`MASTER_PLAN_v2.md` at 173 KB / 2,613 lines is well within Cursor's range. If future scale becomes an issue, split into sub-files (`MASTER_PLAN_v2_S01_thesis.md`, etc. — the S01–S14 sub-artifacts already exist) and use `docs/master_plan/INDEX.md` as the entry point.

## §7 Amendment ceremony for this charter

This charter itself is a doctrine file. Amendments follow the same rules:
- Draft the amendment in Computer memo OR Claude co-work Artifact
- Apply via Cursor with diff review
- Operator commits
- New D-row in §14.1 references the charter amendment

**Trivial edits (typos, formatting) may be applied directly in Cursor without amendment ceremony.**
**Structural changes (adding a new surface, changing a seam rule) require an amendment memo + D-row.**

## §8 Cross-references

- **`.cursorrules`** — standing discipline enforced at every Cursor session start
- **`docs/HANDOFF_STATE.md`** — current baton assignments
- **`docs/master_plan/MASTER_PLAN_v2.md` §11.7** — Operator Runbook reference to this charter (added in Δ Patch 2026-07-03 Δ15)
- **`docs/master_plan/MASTER_PLAN_v2.md` §14.1 D54/D55** — the constitutional ratification of this charter
- **`docs/lessons.md` L34** — banked lesson: "Never rely on any orchestrator's chat memory as authoritative for repo state; always ground against the file on disk."

---

**END `docs/orchestrator_charter.md` v0**
