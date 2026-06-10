# PR-CHARTER-V2-034 — Push, open, verify, and merge the Charter v2 PR

**Branch:** `pr/charter-v2-034` (exists locally, 4 commits on top of `main` @ `ffe86b7`:
`702820f` Charter v2 docs · merge-handoff · self-repair-section patch · ADS/scanner design doc)
**Open as PR vs `main`. Squash-merge ONLY on the operator's explicit approval in this session.**
**This PR is docs/governance only — it must contain NO code, NO `contracts.py`, NO
`models/registry.yaml`, and NO edit to any previously pinned file.**

## Hard rules for this session

- Do NOT put `Co-Authored-By: Claude` or any robot-emoji generated-with line in commits or
  the PR body.
- Do NOT use the 8-letter P-word (advancement to a higher tier) in the PR title or body —
  say "advancement" or "LOCK-N gate" if needed. `ship-rule-check.sh` blocks it.
- Do NOT edit any `optionsr_logs/decisions/LOCK-*.md` other than (if step 2 demands it)
  re-appending the corrected LOCK-034 manifest line. LOCK files are append-only.
- Do NOT rebase, amend, or squash the existing commit locally. If a fix is needed, add a
  new commit on the branch.

## What this PR is (context for the PR body)

Charter v2 (`optionsr_logs/decisions/LOCK-034_charter_v2.md`, status PROPOSED — **the
operator's squash-merge of this PR is what ratifies it**):

- Mission charter: autonomous quant options hedge fund (research → hypothesis → prereg →
  backtest → deterministic gate → Board → Alpaca paper → tastytrade live behind reserved
  LOCK-029) + a chartered discretionary-support branch (dashboard + scanner + alpha mining).
- The 12 chart-timeframe sleeves are RETIRED (provenance alias table); canon is now 4
  holding-period books (H0 0DTE · H1 2–4 day · H2 weekly · H3 position) with fixed system
  rosters derived from the operator's verified discretionary systems.
- System primaries = rule-based composite scores; indicator sub-parts = meta-labeler
  confirmation features only; options data conditions IF/HOW/HOW-MUCH.
- Paper venue = Alpaca (paper keys + paper-endpoint hard-assert only); tastytrade remains
  the live-execution charter unchanged (LOCK-028; cert hard-assert intact).
- LOCK-023's 30 v1 strategy charters CLOSED as historical (hash-pins untouched); v2
  etchings will live in `feature_registry/strategy_charter_v2/`.
- Files: LOCK-034 + manifest append, `CLAUDE.md`, `docs/sleeves/catalog.md`,
  `docs/signals/catalog.md`, `docs/architecture/three_groups.md`, new
  `docs/architecture/discretionary_support.md`, manual amendment banner,
  `docs/indicators/catalog.md` count fix, master-plan reconciliation, restructure plan,
  indicator import audit, `PROGRESS.md`.

## Steps — execute in order, stop on any failure

1. **Verify branch state.**
   ```
   git fetch origin
   git checkout pr/charter-v2-034
   git log --oneline main..pr/charter-v2-034        # expect 4 commits, oldest = 702820f docs(charter): Charter v2 ...
   git diff main..pr/charter-v2-034 --name-only
   ```
   The diff must contain ONLY: `CLAUDE.md`, `PROGRESS.md`, `docs/architecture/discretionary_support.md`,
   `docs/architecture/three_groups.md`, `docs/indicators/catalog.md`,
   `docs/manual/OptionsRR_CLAUDE_MANUAL.md`, `docs/sleeves/catalog.md`,
   `docs/signals/catalog.md`, `optionsr_logs/OptionsRR_MasterPlan_2026-06-10.md`,
   `optionsr_logs/RESTRUCTURE_PLAN_2026-06-09.md`,
   `optionsr_logs/audits/TOS_INDICATOR_IMPORT_AUDIT_AND_RESTRUCTURE_PROPOSAL_2026-06-09.md`,
   `optionsr_logs/decisions/LOCK-034_charter_v2.md`,
   `optionsr_logs/decisions/lock_manifest.txt`,
   `optionsr_logs/handoffs/PR-CHARTER-V2-034_merge_prompt.md`,
   `docs/design/ADS_ALPHA_MINING_AND_SCANNER_DESIGN_2026-06-10.md`.
   If ANY src/, tests/, models/, feature_registry/, or .github/ path appears: STOP and report.

2. **Pre-flight the lock-integrity gate locally.**
   ```
   sha256sum optionsr_logs/decisions/LOCK-034_charter_v2.md
   grep LOCK-034 optionsr_logs/decisions/lock_manifest.txt
   ```
   The two hashes must match exactly. Also confirm the manifest change is append-only:
   `git diff main..pr/charter-v2-034 -- optionsr_logs/decisions/lock_manifest.txt` must
   show added lines only (one line, LOCK-034), zero removals. Mismatch → fix the manifest
   line in a NEW commit; never edit the LOCK file to chase the hash.

3. **Confirm no pinned v1 charter file is touched.**
   `git diff main..pr/charter-v2-034 --name-only | grep -c "feature_registry/strategy_charter/"`
   must be 0.

4. **Run the relevant local checks** (docs-only PR, so this is fast):
   ```
   uv run ruff check . && uv run ruff format --check .
   PYTHONPATH=src uv run pytest tests/agents/research -q
   ```
   Pre-existing failures unrelated to this diff (e.g. the known machine-local
   `tests/swarm/test_dispatch.py` stale-lock issue) are report-only, not blockers.

5. **Push and open the PR.**
   ```
   git push -u origin pr/charter-v2-034
   gh pr create --base main --head pr/charter-v2-034 \
     --title "docs(charter): Charter v2 - holding-period books, system primaries, Alpaca paper venue, discretionary branch (LOCK-034)" \
     --body-file <(write the body from the "What this PR is" section above, plus: \
       "Ratification: operator squash-merge of this PR ratifies LOCK-034 (status PROPOSED -> ACTIVE). \
        No code, no gate constants, no contracts, no registry slots, no pinned v1 charter files touched. \
        Companion analysis: optionsr_logs/audits/TOS_INDICATOR_IMPORT_AUDIT_AND_RESTRUCTURE_PROPOSAL_2026-06-09.md, \
        optionsr_logs/RESTRUCTURE_PLAN_2026-06-09.md, optionsr_logs/audits/FABLE5_FULL_AUDIT_2026-06-09.md")
   ```

6. **Wait for CI; report status.** All required checks must be green. The ones that matter
   here: `lock_integrity` (new LOCK + manifest append), `registry_guard` (no-op — registry
   untouched), `contract-compat` (no-op), `import_linter`/`pytest`/`ruff` (docs-only).
   If `lock_integrity` fails: read its log, fix the manifest line in a new commit (step 2
   rule), re-push. Anything else red: STOP and report before touching anything.

7. **Ask the operator.** Print a one-paragraph summary + the CI table and ask for explicit
   approval. Merge ONLY on "merge it" / "approved" / "squash-merge it".

8. **On approval:**
   ```
   gh pr merge --squash --delete-branch
   ```
   Squash commit title = the PR title (verify it carries no banned strings).

9. **Post-merge verification on `main`:**
   ```
   git checkout main && git pull
   sha256sum optionsr_logs/decisions/LOCK-034_charter_v2.md   # must still match the manifest
   head -8 CLAUDE.md                                          # Charter v2 header present
   ```
   Then update LOCK-034's `**Status:** PROPOSED (operator merge ratifies)` →
   `**Status:** ACTIVE (ratified by operator merge of PR #<n>, <date>)`. Because LOCK files
   are hash-pinned, this status flip is the ONE permitted edit and MUST update the manifest
   line in the same commit, committed directly to a tiny follow-up branch + PR titled
   `docs(governance): LOCK-034 status PROPOSED -> ACTIVE` (same merge discipline), OR — if
   the operator prefers — leave the status flip to the next governance PR and just report.
   Ask the operator which.

10. **Append a dated section to `PROGRESS.md`** (required by the Stop hook) on whatever
    branch you end on: PR number, merge SHA, CI table, and whether the status flip was done
    or deferred.

**End of merge handoff.**
