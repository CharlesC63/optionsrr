# OptionsRR — Cursor New Chat Bootstrap (2026-07-07, v2)

**Version:** v2 — reflects Δ22.A in-flight (PR #193 open, awaiting Fugu audit → operator merge). Supersedes the v1 bootstrap at `/tmp/CURSOR_NEW_CHAT_BOOTSTRAP_2026-07-07.md` (which assumed post-merge state).

---

**OptionsRR — resuming after clean chat transition**

Prior chat completed Δ22.A execution (PR #193 open, mergeable, clean, 19/19 green). Currently awaiting Fugu audit round-trip before operator merges. You are picking up post-merge work + subsequent queue items.

## Step 1 — Verify current state

```
cd /Users/charleslyding/Documents/Projects/optionsrr
git rev-parse HEAD
git status
gh pr view 193 --json state,mergeable,mergeStateStatus,mergeCommit
gh pr list --state open --json number,title
```

Expected at this moment: HEAD at `841a101`, tree may have `CURSOR_DELTA22A_PROCEED.md` and other carry-over dispatch files untracked (do not remove — housekeeping is deferred to a PR-TRACK sweep). PR #193 state OPEN, mergeable CLEAN.

## Step 2 — Standing doctrine (enforce every commit)

- NO `Co-Authored-By: Claude` trailer
- NO `🤖 Generated with Claude Code` trailer
- `git -c commit.gpgSign=false commit -m "..."` (GPG broken, `-c` BEFORE subcommand)
- Cursor CLI on macOS is `agent`, not `cursor`
- Python: `~/.local/bin/uv run --no-sync python`
- No `declare -A` (macOS bash 3.2)
- Case-strict ACK: `proceed` / `Proceed` / `PROCEED`
- ORATS for options; NEVER Polygon/ThetaData
- **D40:** operator-only-write on `optionsr_logs/decisions/**`
- **D55:** Cursor sole commit seam; Computer never commits
- **S1 (session hygiene):** always use `grep -Hn` for file/line citations; never quote bare line numbers. (Root cause of the D50 confabulation earlier this session — multi-file grep without `-H` misattributed Δ9-memo lines to master plan.)

## Step 3 — Ledger truth (memorize)

- Highest committed D-row is **D48**. D49-D53 do NOT exist yet.
- Δ9 memo (`optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md`) contains a **false 1M dividends figure** — MUST substitute **2,032,074** if ever applied.
- True corp-actions counts: **27,919 splits + 2,032,074 dividends** (per PR #192 fail-loud re-pull).
- D50 inscription is a future Δ20 obligation, blocked on tech-debt #1 (CODEOWNERS + branch protection).

## Step 4 — Priority queue (execute only on operator dispatch)

1. **Post-Δ22.A merge tasks (auto after operator merges #193):**
   - Update `HANDOFF_STATE.md` with Δ22.A row + landed merge SHA
   - Report new `main` HEAD SHA (needed for Δ22.B/Δ22.C anchor re-grounding)
   - Commit chat-transition handoff artifacts to `optionsr_logs/handoffs/` (dispatch coming separately from operator, sources staged at `/tmp/CURSOR_CHAT_HANDOFF_2026-07-07.md` and `/tmp/CURSOR_NEW_CHAT_BOOTSTRAP_2026-07-07.md`)

2. **PR-AUDIT-35-TRUE-COUNTS** — Phase 3.5 audit synthesis dividends count correction
   - Spec: `/tmp/AUDIT_PHASE35_TRUE_COUNTS_EDIT_SPEC.md` (67L / 5935B)
   - Target: `optionsr_logs/audits/phase3.5/OptionsRR_DataAudit_Phase3.5_Report.md`
   - Base gate: post-Δ22.A HEAD or later; blob-SHA gate: `c7c74773b39bacaa9461d9146507af5b9181a710`
   - 3 byte-exact edits (E1/E2/E3): dividends 1M→2,032,074, splits 27,895→27,919
   - Doc-only, not a LOCK amendment

3. **Δ22.B** — LOCK-032 supersession + `claude_models.yaml` comment (D40 operator hand — you do not draft)

4. **Δ22.C** — Family-mandate enforcement (`config/research_families.yaml` + charter schema + `family_check.py` at memo intake, NOT gate.py per LOCK-030 D3). DISPATCH GATE: after Phase 3.5b panel closes.

**Deferred (gate-blocked):**

- **Phase 4.5 ORATS integrity panel dispatch** — clock-blocked on ORATS sync (ETA 3-4 AM; ~49% at 82.4 GB / 3,423 of 4,903 zips as of 23:16 EDT)
- **LOCK-047 Data Validation Doctrine draft** — blocked on Phase 4.5 findings
- **Δ20 memo** (D49-M1.3 milestone ledger inscription) — blocked on tech-debt #1
- **Δ21 memo** (MASTER_PLAN_v2 3-Opus→3-model sweep + hypothesis.py src-layout fix) — blocked on tech-debt #1

**Standing WATCH (all pending):**

- Tech-debt #1 CODEOWNERS + branch protection (URGENT — gates Δ20/Δ21)
- Tech-debt #2 repo move out of `~/Documents/` (URGENT — affects `pc push` paths)
- Tech-debt #3 `forbidden_imports.yaml` (gates Wave β PR-L3-Risk-001)
- Tech-debt #4 PR-DOC-002 hygiene sweep (after tech-debt #3)
- Tech-debt #5 Session-close checkpoint discipline (STANDING)
- K19 Intrinio SIVB survivorship-bias (standing debt, Intrinio-touching backtests only)
- Massive access key rotation (LOCK-045 am-003:62-63 deferred, needs operator confirmation)
- LOCK-009/009-v2 universe yaml pin refresh (queued from PR #188 commit 214b95d, optional)
- PR-TRACK sweep — carry-over dispatch files at repo root (`CURSOR_DELTA22A_PROCEED.md`, `CURSOR_SLOT7_PROCEED.md`, etc.) need batch cleanup

**L-lesson candidates awaiting next batch:**

- **L-grep-H** (from D50 confab): multi-file grep outputs require filename attribution (`grep -H` or one file per command) before any doctrine claim

## Step 5 — Acknowledge

Report Step 1 output. Then acknowledge doctrine reception with a single line:

`Bootstrap read. Standing by at HEAD <SHA>. Awaiting Fugu → operator merge #193 → dispatch.`

Do not act on the queue until operator gives explicit `proceed` / `Proceed` / `PROCEED` for a specific item.
