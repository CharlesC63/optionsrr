# PR-ADS-DESIGN-035 — Push, open, verify, and merge the mining/scanner design PR

**Branch:** `pr/ads-design-035` (local, 3 commits on `main` @ `d5cf9c5` / PR #146):
`d967368` design doc · `ec9db61` LOCK-034 status flip + manifest re-pin · this handoff.
**Docs/governance only. Squash-merge ONLY on the operator's explicit approval in-session.**

Hard rules: no `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in the PR
title/body. Never amend/rebase existing commits — fix forward with new commits.

## What this PR is

1. **Phase 8/9 design doc** `docs/design/ADS_ALPHA_MINING_AND_SCANNER_DESIGN_2026-06-10.md`
   — alpha mining (GP miner under OptionsRR governance: mechanism rule, single lib/afml
   gate, trial-honest DSR, cemetery-aware) + discretionary dashboard/scanner (7-agent port,
   Massive/ORATS only, recommendations-only boundary), from the operator's private
   `optionspro-tradestation` reference repo. 6-PR build split, Phase-0-hygiene-gated.
2. **LOCK-034 status flip** PROPOSED → ACTIVE, citing its ratification (squash-merge of
   PR #146), with the `lock_manifest.txt` line re-pinned to the new sha256 **in the same
   commit** — the sanctioned one-edit procedure from the PR-CHARTER-V2-034 handoff step 9.
3. Restructure-plan Phase 9 marked UNBLOCKED; consumed charter merge handoff annotated;
   PROGRESS.md appended.

## Steps

1. `git fetch origin && git checkout pr/ads-design-035`
   `git log --oneline main..pr/ads-design-035` → expect 3 commits, oldest `d967368`.
   `git diff main..pr/ads-design-035 --name-only` must contain ONLY:
   `PROGRESS.md`, `docs/design/ADS_ALPHA_MINING_AND_SCANNER_DESIGN_2026-06-10.md`,
   `optionsr_logs/RESTRUCTURE_PLAN_2026-06-09.md`,
   `optionsr_logs/decisions/LOCK-034_charter_v2.md`,
   `optionsr_logs/decisions/lock_manifest.txt`,
   `optionsr_logs/handoffs/PR-CHARTER-V2-034_merge_prompt.md`,
   `optionsr_logs/handoffs/PR-ADS-DESIGN-035_merge_prompt.md`.
   Any src/tests/models/feature_registry/.github path → STOP and report.
2. Pre-flight lock integrity:
   `sha256sum optionsr_logs/decisions/LOCK-034_charter_v2.md` must equal the manifest's
   LOCK-034 line. The LOCK-034 diff must be EXACTLY the one Status line; the manifest diff
   EXACTLY the one re-pinned LOCK-034 line. Anything else → STOP.
3. `git push -u origin pr/ads-design-035`, then `gh pr create --base main` with title
   `docs(design): mining + scanner design from reference repo; LOCK-034 status to ACTIVE`
   and a body from "What this PR is" above.
4. Wait for CI (lock_integrity is the gate that matters; the rest are docs-only no-ops).
   Red → STOP and report; fix forward only per step-2 rule.
5. Print summary + CI table; merge ONLY on "merge it" / "approved" / "squash-merge it":
   `gh pr merge --squash --delete-branch`.
6. Post-merge on main: re-verify the LOCK-034 hash matches the manifest; append a dated
   PROGRESS.md section (PR number, merge SHA) per the Stop hook.

**End of handoff.**
