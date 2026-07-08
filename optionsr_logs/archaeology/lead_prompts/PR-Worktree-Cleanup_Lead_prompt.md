# PR-Worktree-Cleanup — SAFE cleanup of the ~182 uncommitted working-tree entries (preserve handoffs/docs/audit + the datetime modernization; delete ONLY confirmed cloud-sync duplicates)

**Branch:** `chore/worktree-cleanup` off `main`.
**Run AFTER PR #116 merges**, and only when no other Claude Code git operation is
active (a `.git/index.lock` was observed held during #116 — wait for it to clear).
**This is housekeeping — no thesis, no source-behavior change beyond committing edits
that already exist on disk.**

## DO NOT (the whole reason this handoff exists)

The naive reading of "clean up the uncommitted files" is `git checkout -- . && git
clean -fdx`. **NEVER do that here.** The working tree's ~127 untracked files are NOT
junk — they include the **entire `optionsr_logs/handoffs/` corpus** (every PR/LOCK
handoff in project history), this session's strategy outputs
(`VALIDATION_FALSE_NEGATIVE_AUDIT_2026-06-07.md`, `AUTONOMOUS_FOUNDATION_ROADMAP.md`,
`RESEARCH_DATA_LAKE.md`, `EDGE_RESEARCH_CHARTER.md`, `META_LABEL_FEATURE_CATALOG.md`,
the 0DTE playbooks), and `memory/`. A blanket clean destroys all of it. The 55
modified TRACKED files are a real `datetime.now(timezone.utc)→datetime.now(UTC)`
modernization + test/signal updates — **review and commit, never `git checkout` them
away.**

## The three buckets (classify deterministically, act differently on each)

### Bucket 1 — JUNK: cloud-sync collision copies (DELETE, but only when proven identical)
Untracked paths whose basename matches `^(.+) [0-9]+\.(\w+)$` (a literal " 2.ext"
suffix) or a `… 2/` directory — e.g. `src/optionsr/data/adjusted 2.py`,
`config/corporate_actions 2.yaml`, the `tests/indicators/**/* 2.py` block,
`docs/...originals/ORIGINALS_thinkscript 2.md`, `optionsr_logs/.../* 2.csv|md`.
Procedure: for each, locate the canonical sibling (same path minus the ` N`). If the
sibling exists AND `cmp -s "<dupe>" "<canonical>"` is byte-identical → `rm` the dupe.
**If the sibling is missing OR differs → DO NOT delete; add it to a REVIEW list and
print it** (a conflict copy can occasionally be the newer/divergent version). Print
the full deleted list and the review list.

### Bucket 2 — KEEP + COMMIT: intentional untracked artifacts
Everything untracked that is NOT a Bucket-1 dupe: all `optionsr_logs/handoffs/*.md`
and `PR_*`/`PR-*`, `optionsr_logs/audits/VALIDATION_FALSE_NEGATIVE_AUDIT_2026-06-07.md`,
`docs/architecture/{AUTONOMOUS_FOUNDATION_ROADMAP,RESEARCH_DATA_LAKE}.md`,
`docs/indicators/{META_LABEL_FEATURE_CATALOG,originals/ORIGINALS_simplertrading}.md`,
`docs/zero_dte/{EDGE_RESEARCH_CHARTER,OPTIONSRR_0DTE_PLAYBOOK,..._COMPLETE}.md`,
`optionsr_logs/{charter_drafts,pr-q.4.1}/`, `scripts/indicator_verification/`, the
non-dupe reports/JSONs. Commit these to the cleanup branch in a few logical commits
(e.g. `docs: commit accumulated handoff corpus`, `docs: session strategy artifacts
(audit, roadmap, charter, data-lake, meta-label catalog)`). None are LOCK files,
charter-pinned files, `registry.yaml`, or `trial_manifest.json`, so **no special
trailer is required** — but VERIFY that with `git diff --cached --name-only` before
each commit; if any pinned/guarded path sneaks in, split it out and follow its
sole-writer rule.

### Bucket 3 — REVIEW + COMMIT: the 55 modified tracked files
The `datetime.now(UTC)` modernization + test rewrites + ingest/signals/regime edits
(`scripts/{log_trial,promote,fit_per_ticker_d,per_ticker_lint}.py`,
`src/optionsr/{lib/registry,data/...,signals/...,sleeves/_regime/...,ingest/...}.py`,
many `tests/**`). These are real, pre-existing edits. **Run the full suite FIRST**
(`PYTHONPATH=src .venv/bin/python -m pytest -q`). If green, commit as
`chore: datetime UTC modernization + test/signal updates`. **If anything fails, STOP
and report — do not discard the edits and do not force them through.** Note
`scripts/{promote,log_trial,fit_per_ticker_d}.py` and `trial_manifest.json` are
sole-writer-guarded: committing *source edits* to those scripts is fine (the guard is
on `registry.yaml`/`trial_manifest.json`/`frac_diff:` writes, not on the script code),
but double-check no guarded data file is in the staged set.

### Bucket 4 — MACHINE-LOCAL: gitignore, don't commit
`.claude/settings.local.json` (per-clone), `v72_workflow/` (scratch), and any local
cache dirs. Add to `.gitignore`. `memory/` and `.claude/skills/`: commit ONLY if the
operator wants them shared; otherwise gitignore. Default: gitignore
`settings.local.json` and `v72_workflow/`; ASK the operator about `memory/` and
`.claude/skills/` (leave untracked until they answer — do not delete).

## Steps

0. Confirm `git status` matches this analysis (counts may have shifted slightly);
   re-derive the three buckets programmatically, don't hardcode the file list.
1. Bucket 1: byte-compare + delete identical dupes; print deleted + review lists.
2. Bucket 4: extend `.gitignore`; commit the `.gitignore` change.
3. Bucket 2: commit the KEEP untracked artifacts (grouped).
4. Bucket 3: run full suite → if green, commit the modernization; else STOP+report.
5. `git status` should now be clean except any intentionally-ignored/parked paths.
   Run CI-equivalent checks locally (pytest, mypy contracts.py, import-linter,
   lock_integrity, per_ticker_lint) — all green.
6. Push `chore/worktree-cleanup`; open PR vs `main`; report the deleted-dupes count,
   the review list, and the commit breakdown. Operator merges.

## Hard constraints

NEVER `git checkout -- .` / `git clean -fdx` / blanket discard; NEVER delete a
divergent or sibling-less " N" file without operator review; NEVER discard the 55
modified files; respect every sole-writer guard (`registry.yaml`/`trial_manifest.json`/
charter/`frac_diff:`); do not edit any LOCK file or hash-pinned charter; `ib_async`
only; no Claude trailers; "advancement gate" terminology. This branch must not change
any study verdict or model.

## Done means

Cloud-sync dupes removed (identical-only), the handoff corpus + session strategy docs
committed, the datetime/test modernization committed (suite green) or escalated, a
clean `git status`, CI green, PR open vs `main` awaiting operator merge. A printed
REVIEW list of any " N" files that differed from their canonical sibling.

---
*Origin: operator 2026-06-08 typed "clean up the 177 uncommitted files on main" into
Claude Code. Oversight layer intervened: the untracked set is mostly the intentional
handoff corpus + this session's audit/roadmap/charter/catalog, not junk — only the
~45 cloud-sync " N.ext" copies are safe to delete. This handoff makes the cleanup
surgical so nothing valuable is lost.*
