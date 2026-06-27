# PR-HYGIENE-001 — Lead prompt
**Branch**: `pr/hygiene-001-root-sweep`
**Base**: `main` (currently `5cef57c`)
**Owner**: Claude Code (build) + operator (commit/merge)
**Goal**: Sweep 32 untracked files + 1 untracked directory off the repo root into `optionsr_logs/{checkpoints,handoffs,memos}/`. Delete 1 byte-identical duplicate runbook. Commit the unrelated `PROGRESS.md` modification carried over from PR-CLEAN-002's Stop hook.

This PR is **pure file relocation + one delete + one tracked-file commit**. No code changes. No doctrine inscriptions (PR-DOC-001 handles that). No new content.

---

## Why this PR exists
- 32 untracked .md files have accumulated at repo root over the M0→M1.3 campaign as planning/handoff/checkpoint artifacts.
- Root noise obscures real artifacts when starting M1.4.
- A duplicate runbook (`docs/runbooks/M1 2.1_massive_topup.md`, byte-identical to `docs/runbooks/M1.1_massive_topup.md`) was created via autocomplete and must be removed.
- `PROGRESS.md` was modified by PR-CLEAN-002's Stop hook (+45 lines) but excluded from the selective commit — it must land here.

## Pre-flight gates (verify before commit)
1. **Branch off latest main**:
   ```
   git fetch origin && git checkout main && git pull --ff-only origin main
   git checkout -b pr/hygiene-001-root-sweep
   ```
   Expected `main` head: `5cef57c` (PR #179 merge).
2. **Confirm untracked inventory matches expected list** (32 files + tmp/ dir + PROGRESS.md modified). If anything new appeared since session checkpoint, **STOP** and surface to operator.
3. **GPG**: use `-c commit.gpgSign=false` on every commit. Never `-S`.
4. **No AI attribution lines anywhere**. No `Co-Authored-By: Claude`. No `🤖 Generated with Claude Code`.

## Routing table — execute exactly as listed

### Bucket A: `optionsr_logs/checkpoints/` (5 files)
```
git mv OptionsRR_Checkpoint_2026-06-25_v2.md                          optionsr_logs/checkpoints/
git mv OptionsRR_Checkpoint_2026-06-26_M0_COMPLETE.md                 optionsr_logs/checkpoints/
git mv OptionsRR_Checkpoint_2026-06-26_M0_DOCTRINE_SYNC_COMPLETE.md   optionsr_logs/checkpoints/
git mv OptionsRR_Checkpoint_2026-06-26_M10_PR174_READY.md             optionsr_logs/checkpoints/
git mv OptionsRR_Checkpoint_2026-06-26_M13_FUGU_R2.md                 optionsr_logs/checkpoints/
```

### Bucket B: `optionsr_logs/handoffs/` (PR Lead prompts + fugu opinions, 13 files)
PR-*_Lead_prompt files (8) — Lead prompts are handoffs by convention; existing `optionsr_logs/handoffs/` already contains many `PR-*_Lead_prompt.md` files.
```
git mv PR-CI-BASELINE-001_Lead_prompt.md       optionsr_logs/handoffs/
git mv PR-CLEAN-002_Lead_prompt.md             optionsr_logs/handoffs/
git mv PR-CLEAN-002_Lead_prompt_v2.md          optionsr_logs/handoffs/
git mv PR-MASSIVE-INDICES-001_Lead_prompt.md   optionsr_logs/handoffs/
git mv PR-MASSIVE-TOPUP-001_Lead_prompt.md     optionsr_logs/handoffs/
git mv PR-ORATS-UPLOAD-001_Lead_prompt.md      optionsr_logs/handoffs/
git mv PR-REGIME-001_Lead_prompt.md            optionsr_logs/handoffs/
```
fugu artifacts (4) — opinions/reprompts are auditor handoffs:
```
git mv PR-REGIME-001_fugu_opinion.md               optionsr_logs/handoffs/
git mv PR-REGIME-001_fugu_opinion_v2.md            optionsr_logs/handoffs/
git mv PR-REGIME-001_fugu_reprompt.md              optionsr_logs/handoffs/
git mv PR-REGIME-001_fugu_scope_opinion_prompt.md  optionsr_logs/handoffs/
```
audit prompts (2) — historical dispatch artifacts:
```
git mv claude_code_audit_prompt_RESCOPE_ORATS.md   optionsr_logs/handoffs/
git mv fugu_audit_prompt_RESCOPE_ORATS.md          optionsr_logs/handoffs/
```

### Bucket C: `optionsr_logs/memos/` (12 files + tmp/ contents)
MasterPlan deltas (4) — narrative/synthesis content:
```
git mv OptionsRR_MasterPlan_DeltaPatch_2026-06-26.md             optionsr_logs/memos/
git mv OptionsRR_MasterPlan_DeltaPatch_2026-06-26_M13_FUGU_R2.md optionsr_logs/memos/
git mv OptionsRR_MasterPlan_Deltas_2026-06-25.md                 optionsr_logs/memos/
git mv OptionsRR_MasterPlan_Deltas_2026-06-25_v2.md              optionsr_logs/memos/
```
RESCOPE + reconciliation memos (4):
```
git mv OptionsRR_3Way_Reconciliation_RESCOPE_ORATS.md  optionsr_logs/memos/
git mv OptionsRR_BuildCampaign_RESCOPE_v2.md           optionsr_logs/memos/
git mv claude_code_audit_RESCOPE_ORATS.md              optionsr_logs/memos/
git mv fugu_audit_RESCOPE_ORATS.md                     optionsr_logs/memos/
```
Status/deferral/draft memos (4):
```
git mv LOCK-042_advancement_gate_carve_out_DRAFT.md                  optionsr_logs/memos/
git mv OptionsRR_LOCK009_LOCK014_OwnerField_DeferralLog_2026-06-26.md optionsr_logs/memos/
git mv OptionsRR_OD_Resolutions_2026-06-25.md                        optionsr_logs/memos/
git mv OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-25.md           optionsr_logs/memos/
git mv OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-25_v3.md        optionsr_logs/memos/
```
tmp/ — these are PR-CI-BASELINE-001 (PR #172) historical artifacts (CI baseline restoration evidence). Move whole dir contents into a dated memos subfolder, then `rmdir tmp/`:
```
mkdir -p optionsr_logs/memos/PR-CI-BASELINE-001-artifacts
git mv tmp/lock_manifest_patch.txt        optionsr_logs/memos/PR-CI-BASELINE-001-artifacts/
git mv tmp/pr_description.md              optionsr_logs/memos/PR-CI-BASELINE-001-artifacts/
git mv tmp/universe_drift.diff            optionsr_logs/memos/PR-CI-BASELINE-001-artifacts/
git mv tmp/universe_drift_analysis.md     optionsr_logs/memos/PR-CI-BASELINE-001-artifacts/
rmdir tmp
```

### Bucket D: DELETE (1 file)
**Verified duplicate** — `docs/runbooks/M1 2.1_massive_topup.md` (note: space in filename, autocomplete artifact) has MD5 `5de9d696fafb12ae6819366db1bafd7f`, byte-identical to the canonical `docs/runbooks/M1.1_massive_topup.md`:
```
rm "docs/runbooks/M1 2.1_massive_topup.md"
```

### Bucket E: Tracked file commit (1 file)
`PROGRESS.md` carries +45 lines added by PR-CLEAN-002's Stop hook (PR-CLEAN-002 selective commit deliberately excluded it). Stage as-is, no edits:
```
git add PROGRESS.md
```

## Verification step — run all probes before commit
```
set +e
echo "=== Untracked root files (should be 0 *.md and 0 dirs) ==="
ls -1 *.md 2>/dev/null | wc -l
ls -d tmp/ 2>/dev/null
echo ""
echo "=== Duplicate runbook gone? ==="
ls "docs/runbooks/M1 2.1_massive_topup.md" 2>/dev/null || echo "OK — deleted"
echo ""
echo "=== Canonical runbook still present? ==="
ls docs/runbooks/M1.1_massive_topup.md && md5sum docs/runbooks/M1.1_massive_topup.md
echo ""
echo "=== Counts in target dirs ==="
ls optionsr_logs/checkpoints/ | wc -l
ls optionsr_logs/handoffs/ | wc -l
ls optionsr_logs/memos/ | wc -l
ls optionsr_logs/memos/PR-CI-BASELINE-001-artifacts/ | wc -l
echo ""
echo "=== Staged change summary ==="
git status --short
git diff --cached --stat
```
Expected staged diff: 32 R100 renames + 1 D (delete) + 1 M (PROGRESS.md). No content changes inside the renamed files.

## Commit message (multi-line, write to /tmp/hygiene-001.txt first)
```
PR-HYGIENE-001: sweep root planning artifacts into optionsr_logs/

- Move 5 checkpoints into optionsr_logs/checkpoints/
- Move 13 handoffs (PR Lead prompts, fugu opinions, audit prompts) into optionsr_logs/handoffs/
- Move 12 memos (MasterPlan deltas, RESCOPE memos, drafts) into optionsr_logs/memos/
- Move tmp/ contents (PR-CI-BASELINE-001 artifacts) into optionsr_logs/memos/PR-CI-BASELINE-001-artifacts/
- Delete docs/runbooks/M1 2.1_massive_topup.md (byte-identical autocomplete duplicate of M1.1_massive_topup.md, MD5 5de9d696fafb12ae6819366db1bafd7f)
- Commit PROGRESS.md carried over from PR-CLEAN-002 Stop hook

No code changes. No content edits. Pure relocation + one delete to clean repo root before M1.4 (PR-ORATS-LIB-001).
```
Then:
```
git -c commit.gpgSign=false commit -F /tmp/hygiene-001.txt
```

## Push + PR
```
git push -u origin pr/hygiene-001-root-sweep
gh pr create --base main --head pr/hygiene-001-root-sweep \
  --title "PR-HYGIENE-001: sweep root planning artifacts into optionsr_logs/" \
  --body-file /tmp/hygiene-001.txt
```

## CI gate expectations
- All 15 gates should be green or self-skip.
- Most gates self-skip on file-only-move PRs touching no Python/YAML.
- `lock_manifest`: not affected (no LOCK-*.md touched).
- `contract-compat`: should pass (no contracts touched; PR-CI-FIX-001's regex hardening already on main).
- `ship-rule-check`: scans diff for banned word — the word **must not appear** in any commit message, body, or moved content. (Spot-check: the prohibited 8-letter word starts with "promo" — none of the moved files use it.)
- `quant-write-scope`: self-skips on `pr/...` branches.

## STOP conditions
- Any moved file has content delta in `git diff --cached -M` (should be pure rename score 100).
- Any LOCK-*.md or `optionsr_logs/decisions/**` file ends up touched (operator-only-write — D40).
- Duplicate runbook MD5 doesn't match before delete.
- Untracked count after staging is anything other than 0 root .md files + 0 tmp dir.
- CI shows red — surface to operator before any auto-fix.

## Out of scope for this PR
- Doctrine inscriptions (D45-D48, K45-K48, DEC-046/047/048/049) → PR-DOC-001.
- M1.4 ORATS facade work → PR-ORATS-LIB-001.
- Any content edits to the moved files.
- CODEOWNERS/branch protection.

## Success criteria
1. Repo root has 0 untracked `.md` files and no `tmp/` directory.
2. 32 file renames + 1 delete + 1 PROGRESS.md modification land in single commit.
3. All 15 CI gates green or self-skip.
4. Operator receives clean `gh pr view` showing R100 renames only.
