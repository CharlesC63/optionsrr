# REPO REORGANIZATION PLAN — 2026-08-06

**Status:** PROPOSAL — no file has been moved. This memo is the complete plan for
operator approval. Produced read-only from a three-pass survey (structure
inventory, frozen-surface census, reference graph) with per-claim citations.
Design principles honored: minimal blast radius over aesthetic purity; frozen
surfaces stay; history preserved via `git mv`; every phase independently
verifiable and abortable; repo fully functional between phases; nothing the
running fleet or launchd jobs touch moves before their windows allow.

**Headline numbers [VERIFIER-corrected 2026-08-06]:** Phase 0 = 8 hygiene
items (no tracked-file moves). Phase 1 = 29 tracked paths moved, zero
references (was 33: 1 file rejected on an immutable-decision citation, the 2
Cursor relics demoted to §6 operator flag, 3 memos rejected on doctrine-ledger
citations, 1 move reclassified in from Phase 2). Phase 2 = 4 moves (was 5;
2.2's companion edit was WRONG — it would have corrupted `config/
data_coverage.yaml` provenance — see §4). Phase X = 19 rejection rows.
Potential disk recovery ≈ 284 GB, of which ~278 GB (data/cache) is DEFERRED to
the standing P3 ruling and ~5.9 GB (untracked run logs) is Phase 0.

---

## 1. TARGET STRUCTURE (top 2 levels; unchanged dirs omitted rationale)

```
optionsrr/
├── CLAUDE.md, PROGRESS.md, conftest.py, pyproject.toml, uv.lock   # UNCHANGED (charter/pytest/build)
├── .cursorrules, .cursorignore                   # [VERIFIER] STAY pending §6 flag 6 — "zero refs" was FALSE (immutable LOCK-040 am-002-4 + 3 doc surfaces cite them)
├── (removed from root: forbidden_imports.yaml)   # → config/  (Phase 2; 3 companion edits)
├── (removed from disk: v72_workflow/)            # untracked pre-repo archive → relocate outside repo (Phase 0)
├── config/
│   └── forbidden_imports.yaml                    # config-shaped file joins its peers
├── data/                                         # UNCHANGED in this plan; cache purge deferred to P3 ruling
├── docs/
│   ├── architecture/overview.md                  # absorbs root docs/architecture.md (name dupe of the subdir)
│   └── (everything else unchanged; master_plan/, indicators/originals/, zero_dte/ frozen)
├── feature_registry/                             # UNCHANGED — 41 manifest pins + byte-mirror tests
├── memory/                                       # STAYS — glossary.md cited by immutable LOCK-040 am-003 / LOCK-042
├── models/, quants/, ops/, infra/, src/, tests/  # UNCHANGED (CI / hooks / import-linter / pytest freeze these)
├── scripts/
│   ├── attic/eod_backtester_greenlight.py        # confirmed-dead script (ghost strategy_005 import), preserved w/ history
│   └── (all CI/hook/launchd-named scripts unchanged in place)
└── optionsr_logs/
    ├── decisions/                                # NEVER MOVES (operator-only, 92 bare-name pins, 5 workflows, S3)
    ├── MASTER_LOG.md, trial_manifest.json, generated_trial_manifest.json,
    │   discovery_inbox.md, MASTER_PLAN.md (stub), INSTITUTIONAL_GRADE_…MASTER_PLAN.md,
    │   DATA_EDGE_DECISION_…md, RESTRUCTURE_PLAN_2026-06-09.md, FUGU_TRANSITION_PROMPT_…md,
    │   "Data-Sufficiency Audit … .md"            # [VERIFIER] added — cited by immutable LOCK-048 am-002 (X19)
    │                                             # STAY at root: CI-guarded, charter-required, or cited by immutable decisions/config
    ├── archive/
    │   ├── ARCHIVE_INDEX.md                      # NEW: old-path → new-path map (keeps historical citations honest)
    │   ├── master_plans/                         # EXISTS — absorbs superseded plan generations
    │   ├── briefs/                               # NEW — dated briefs, external audit dumps (space-names fixed)
    │   └── pr-q.4.1/                             # absorbs the 2 tracked files of the cryptic run dir
    ├── memos/
    │   ├── (9 pinned PR-VolSell-* + all decision/code-cited + live runbooks — UNMOVED)
    │   └── archive/                              # NEW — superseded working memos ≤2026-07-10, citation-free only
    ├── audits/, reports/, handoffs/, build_2026_07_10/, research/, runs/,
    │   chaos/, ship_runs/, runtime/, …           # UNCHANGED (pins / CI / daemons / fleet / S3 mirror — see Phase X)
    └── (root loose files: 12 archived per Phase 1/2 [VERIFIER-corrected: 9 in 1.1 + 1 in 1.6 + 2 in 2.1/2.3]; the rest stay)
```

Rationale for conservatism: the reference graph shows every deep restructuring
candidate is machine-referenced (lock_manifest relative pins, S3 mirror keys
embedding relative paths per `src/optionsr/lib/persist.py:230`, launchd plists,
CI path literals). Organizing *within* `optionsr_logs/archive/` and
`optionsr_logs/memos/archive/` keeps the quant `write_scope` prefix contract
(`scripts/lint_quant_charter.py:94` allows `optionsr_logs/memos/`) and touches
zero frozen surfaces.

---

## 2. PHASE 0 — ZERO-RISK HYGIENE (no `git mv` of tracked content)

Nothing here changes any tracked file path. Items 0.1–0.4 are git metadata;
0.5–0.8 are untracked-file disposal. Each is independently abortable.

**0.1 Worktree prune — OPERATOR DECISION.** 12 worktrees exist; the 8 under
`.claude/worktrees/` (8.6 GB) sit on an operator-only surface (LOCK-040
am-003) and several branches carry unmerged work (`systems/monster-momo`,
`systems/tenx`, `lake/iv-surface-v2-resume-fix`, `research/condor-cost-fix`,
`systems/true-momentum`, `lake/iv-surface-v2-parallel-publish`,
`canary/preflight-alpaca-paper`, `canary/fill-capture-hardening`).
Operator runs, per worktree confirmed merged/abandoned:
`git worktree remove <path> && git worktree prune`.
Verify: `git worktree list` shows only live entries.

**0.2 Merged local branch cleanup.** 61 branches are fully merged to main
(`git branch --merged main | grep -vcE '^\*|  main$'` = 61, verified
2026-08-06), including 7 `worktree-agent-a*` and 14 `worktree-wf_*` throwaway
names. Command (safe: `-d` refuses unmerged):
`git branch --merged main | grep -vE '^\*|^  main$' | xargs -n1 git branch -d`
Verify: `git branch --merged main` lists only main; full suite unaffected (no
working-tree change).

**0.3 Stale remote branches — OPERATOR DECISION.** ~60 stale remote
`worktree-agent-*` branches; deletion needs remote write
(`git push origin --delete <branch>`). Operator approves the roster first:
`git branch -r --merged origin/main`.

**0.4 Stash triage — OPERATOR DECISION.** 16 stashes exist (`git stash list |
wc -l` = 16, 2026-08-06; up from 10 at inventory time). Several are labeled
ruff-format drift "not mine". Operator reviews `git stash list` and drops
per-stash; no blanket `stash clear` proposed.

**0.5 Tool-cache / OS-litter sweep.** All untracked (verified: `git ls-files
.coverage .DS_Store` empty). Delete `__pycache__/` (root), `.coverage`,
`.DS_Store`, and add to `.gitignore` (NOT `.claude/**` — `.gitignore` is not
an operator-only surface): `__pycache__/`, `.coverage`, `.DS_Store`,
`.grimp_cache/`, `.import_linter_cache/`, `.mypy_cache/`, `.pytest_cache/`,
`.ruff_cache/` (any lines not already present).
Verify: `git status --porcelain` no longer lists them; `uv run pytest -q` green.

**0.6 Untracked run-log disposal (~5.9 GB).** `optionsr_logs/runs/` is fully
untracked (`git ls-files optionsr_logs/runs` empty, verified 2026-08-06). The
four May-2026 phase9v2 ingest transcripts (2.7G + 1.4G + 1.2G + 527M) are
one-shot evidence. Proposal: `gzip` in place now (≈10–20× reduction), delete
after operator confirms no open question cites them. Same treatment for the
untracked per-ticker logs in `optionsr_logs/pr-q.4.1/` (9.9 MB; only
`driver.sh` + `master_log_row.txt` are tracked — see Phase 1.3).
Verify: `du -sh optionsr_logs/runs`.

**0.7 Untracked stray scripts + Finder " 2" duplicates + v72_workflow.**
- Stray scripts enumerated in `.git/info/exclude` (`_massive_recon.py`,
  `backfill_massive_lake.py`, `cleanup_*.sh`, `diagnose.sh`,
  `probe_massive_flatfiles.py`, `probe_orats_s3.py`, `probe_orats_tables.py`)
  — untracked and unreferenced (verified: `git ls-files 'scripts/cleanup*'`
  empty): delete or relocate outside the repo. NOTE: deleting `cleanup_*.sh`
  is a precondition for Phase 1.1(i)–(j) — they are the only remaining citers
  of two root plan files.
- The `" 2"` Finder duplicates still shown by `git status` (e.g.
  `PROGRESS 2.md`, `docs/charters/* 2.md`, `optionsr_logs/build_2026_07_10/*
  2.*`, `scripts/ingest/backfill_bars_budgeted 2.py`, `".claude/
  scheduled_tasks 2.lock"`) are all UNTRACKED, and no code references a
  `" 2."` filename (grep over src/tests/scripts/config/.github hits only an
  explanatory comment at `tests/sims/zero_dte_study/
  test_no_handrolled_gates.py:35`). For each: `diff` against the original or
  the quarantine copy, then `rm`. EXCEPTION: the 60 `" 2.parquet"` dupes
  inside `data/cache/orats_transcode_staging` are inside a P3-deferred dir —
  do not touch (see §5 Timing).
- `v72_workflow/` (304 KB) is entirely untracked (`git ls-files v72_workflow`
  empty) with zero references (grep over src/tests/scripts/config/.github/
  pyproject empty, verified 2026-08-06): relocate to
  `~/optionsrr_archive/v72_workflow/` (outside the repo).

**0.8 Quarantine + backup disposal — OPERATOR DECISION.** Both untracked
(`git ls-files` empty for each, verified 2026-08-06):
- `optionsr_logs/local_dup2_quarantine_2026-08-03/` (16 files, 744 KB):
  after 0.7's diff pass confirms every quarantined file matches its tracked
  original (incl. `cemetery 2.parquet` vs `data/cemetery.parquet` — the
  cemetery is append-only doctrine, so the diff must show quarantine ⊆
  tracked), delete the dir.
- `optionsr_logs/local_state_backup_2026-06-12/` (10 files, 740 KB): June
  snapshots of MASTER_LOG/PROGRESS/cemetery/trial_manifest, all superseded by
  the live tracked files. Delete after the same diff check. Because
  trial-counter high-water marks are doctrine (LOCK-011/036), the diff check
  for `trial_manifest` copies must confirm the live file's counters ≥ backup's.

Phase 0 verification (once, at end): `git status --porcelain` shows no
regression; `uv run pytest -q` green; `uv run python
scripts/verify_lock_manifest.py` green (nothing pinned was touched).

---

## 3. PHASE 1 — FREE MOVES (tracked; zero machine or immutable-history references)

Rules for every move in this phase:
1. **Pre-move grep gate (mandatory, re-run at execution time):**
   `grep -RIn --exclude-dir=.git -F "<basename>" src tests scripts config .github .claude/hooks pyproject.toml optionsr_logs/decisions docs` must be EMPTY (decisions/ included because pinned history cannot be edited to follow a move). [VERIFIER] `.claude/hooks` + `pyproject.toml` added to the surface (grep is read-only; hooks stay operator-only to edit). [VERIFIER] For any filename containing spaces/em-dashes, ALSO grep a distinctive short token of the name (e.g. `"Data-Sufficiency Audit"`) — the full-basename `-F` grep returns a FALSE EMPTY when a citation line-wraps or normalizes whitespace, which is exactly how this plan's scan missed the LOCK-048 am-002 citation (see 1.1 note).
2. `git mv` only; one commit per numbered item below (abortable via revert).
3. Append the old→new mapping to `optionsr_logs/archive/ARCHIVE_INDEX.md`
   (created in 1.0) in the same commit.
4. **Post-commit verify (every item):** `uv run pytest -q` && `uv run python
   scripts/verify_lock_manifest.py` && `uv run pytest
   tests/test_strategy_charter_drift.py -q` && grep-gate re-run stays empty.

Citation basis: per-file citation scan run 2026-08-06 over
src/tests/scripts/config/.github/optionsr_logs/decisions (+docs for Phase 1
files) — every file below returned zero hits, except where a Phase 0
precondition is noted.

**1.0 Create the index.**
`mkdir -p optionsr_logs/archive/briefs optionsr_logs/archive/pr-q.4.1 optionsr_logs/memos/archive scripts/attic`
Write `optionsr_logs/archive/ARCHIVE_INDEX.md` (header + empty table).
(`optionsr_logs/archive/master_plans/` already exists.)

**1.1 Superseded root plans/briefs → archive (9 files). [VERIFIER-corrected]**
```
git mv optionsr_logs/CLAUDE_CODE_FINAL_BUILD.md                     optionsr_logs/archive/master_plans/
git mv optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md               optionsr_logs/archive/master_plans/
git mv optionsr_logs/INSTITUTIONAL_COMPLETION_PLAN_2026-07-17.md    optionsr_logs/archive/master_plans/
git mv optionsr_logs/PROJECT_COMPLETION_PLAN_2026-07-17.md          optionsr_logs/archive/master_plans/
git mv optionsr_logs/DATA_EDGE_BRIEF_claude_consensus_2026-07-16.md optionsr_logs/archive/briefs/
git mv optionsr_logs/DATA_EDGE_BRIEF_perplexity_wiley_2026-07-16.md optionsr_logs/archive/briefs/
git mv optionsr_logs/SESSION_HANDOFF_2026-07-20.md                  optionsr_logs/archive/briefs/
# (i)/(j) — REQUIRE Phase 0.7 first (sole citers are the untracked cleanup_*.sh relics):
git mv optionsr_logs/OptionsRR_MasterPlan_current.md                optionsr_logs/archive/master_plans/
git mv optionsr_logs/PATH_TO_UNATTENDED_FUND_2026-06-15.md          optionsr_logs/archive/master_plans/
```
[VERIFIER] REJECTED from this item: `optionsr_logs/Data-Sufficiency Audit
Systematic EOD Options Platform.md`. The plan claimed zero hits; in fact it is
cited BY PATH inside immutable `optionsr_logs/decisions/
LOCK-048_amendment_002_derived_chain_features_and_free_mirrors.md:15-16`
("...and `optionsr_logs/Data-Sufficiency Audit / Systematic EOD Options
Platform.md` (Perplexity/Wiley)..." — the citation line-wraps mid-name, so the
full-basename `-F` grep returned a false empty). decisions/ citers can never
be edited to follow a move (X4/X10 rationale), so the file STAYS at root — now
X19. The space-name fix is forfeited with it.
Companion edits: none (grep-gated FREE). Verify: standard block above.
[VERIFIER] Note: the (i)/(j) citers `scripts/cleanup_resume.sh` +
`scripts/cleanup_2026-06-20.sh` are confirmed untracked (`git ls-files
'scripts/cleanup*'` empty; enumerated at `.git/info/exclude:40-44`) but they
sit in `scripts/` ON DISK, so the execution-time grep gate WILL hit them for
(i)/(j) until Phase 0.7 physically deletes them — the 0.7-first ordering is
load-bearing, not optional.

**1.2 Cursor relics — [VERIFIER] REJECTED (demoted to §6 flag 6; no move, no
`git rm`).** The plan's "zero references" claim is FALSE. Verified hits
(2026-08-06 grep over src/tests/scripts/config/.github/.claude/hooks/
pyproject.toml/decisions/docs):
- `.cursorrules`: immutable `optionsr_logs/decisions/
  LOCK-040_amendment_002_fable5_reactivation.md:76-84` — §am-002-4 MANDATES
  that `.cursorrules` carry a doctrine-pointer line ("`.cursorrules` shall
  carry a one-line pointer to this amendment"). LOCK-052 Appendix A
  dispositions am-002 as "mixed (keep: amendment-gated model transitions,
  operator ratification, fallback logging)" without explicitly voiding
  am-002-4, so whether the mandate survives is an open doctrine question no
  LLM may resolve. Also cited: `docs/orchestrator_charter.md:6,20,21,58,135,
  144,171`, `docs/HANDOFF_STATE.md:44,46,67`, and RATIFIED D55 at
  `docs/master_plan/MASTER_PLAN_v2.md:2520` (names `.cursorrules` a doctrine
  surface).
- `.cursorignore`: `docs/HANDOFF_STATE.md:46,67`.
Deleting a file an immutable decision requires to exist is an operator ruling,
not a hygiene move. Both files STAY until the §6 flag is resolved.

**1.3 pr-q.4.1 tracked remnants (2 files).** Only `driver.sh` and
`master_log_row.txt` are tracked (verified); both grep FREE.
```
git mv optionsr_logs/pr-q.4.1/driver.sh          optionsr_logs/archive/pr-q.4.1/
git mv optionsr_logs/pr-q.4.1/master_log_row.txt optionsr_logs/archive/pr-q.4.1/
```
After Phase 0.6 deletes the untracked logs, `rmdir optionsr_logs/pr-q.4.1`.
Verify: standard block.

**1.4 Dead script to attic (1 file).** `scripts/eod_backtester_greenlight.py`
imports the nonexistent `optionsr.strategies.strategy_005_vrp_ic_index`
(four-probe verified in the inventory pass: package dir absent; only
`__init__.py` + `validator.py` under `src/optionsr/strategies/`). No file
references the script itself (grep FREE excluding self, verified 2026-08-06).
`git mv scripts/eod_backtester_greenlight.py scripts/attic/`
Note: `tests/scripts/*` import `scripts.` as a dotted package for OTHER
modules (`tests/scripts/test_rederive_collision_keys.py:21`,
`test_upload_orats_bulk.py:11-12`, `test_pullers_parser_realignment.py:644`)
— none import this one; the move does not touch them.
Verify: standard block + `uv run pytest tests/scripts -q`.
FLAG (not part of this move): `tests/strategies/test_strategy_005_extractors.py`
and `src/optionsr/data/adjusted.py:51` also reference the ghost
`strategy_005_vrp_ic_index` module (the latter behind a guarded import), and
`src/optionsr/strategies/strategy_005_vrp_ic_index/universe.py` is named in
`.github/workflows/universe_lock.yml:76`. Disposition of the ghost-module
references is a separate operator decision, NOT a reorg move.

**1.5 Superseded memos → `memos/archive/` (16 paths). [VERIFIER-corrected]**
Selection rule:
dated ≤ 2026-07-10 (or explicitly superseded drafts) AND citation-free per the
full 52-memo citation scan run 2026-08-06 (each basename grepped across
src/tests/scripts/config/.github/optionsr_logs/decisions). The 9
lock-manifest-pinned `PR-VolSell-*` files (`optionsr_logs/decisions/
lock_manifest.txt`, `../memos/…` lines), all decision-cited memos
(BUILDOUT_PLAN_2026-07-08, COMPLETION_PLAN_2026-07-30_v2_audited,
OptionsRR_BuildCampaign_RESCOPE_v2, OptionsRR_OD_Resolutions_2026-06-25,
PR313_DECISION_PACKET), all code/test-cited memos (COSTS_TIER_PROPOSAL,
LEDGER_POLLUTION_CENSUS, PAPER_FILL_GAP_MAP, SESSION-24_HANDOFF,
SPEND_LEDGER_EXCISION_RECORD, TOS_SYSTEM_DECKS_EXTRACTION), and all live
2026-07-30+ memos/runbooks (incl. `IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md`
— the standing P3 ruling doc) STAY UNMOVED.
```
git mv optionsr_logs/memos/BUILDOUT_SURVEY_2026-07-08.md                       optionsr_logs/memos/archive/
git mv optionsr_logs/memos/OptionsRR_MasterPlan_Deltas_2026-06-25.md           optionsr_logs/memos/archive/
git mv optionsr_logs/memos/OptionsRR_MasterPlan_Deltas_2026-06-25_v2.md        optionsr_logs/memos/archive/
git mv optionsr_logs/memos/OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-25.md optionsr_logs/memos/archive/
git mv optionsr_logs/memos/OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-25_v3.md optionsr_logs/memos/archive/
git mv optionsr_logs/memos/PR-CLEAN-003_body.md                                optionsr_logs/memos/archive/
git mv optionsr_logs/memos/PR-CLEAN-004_impact_probe_2026-07-09.md             optionsr_logs/memos/archive/
git mv optionsr_logs/memos/PR-L3-Risk-001_body.md                              optionsr_logs/memos/archive/
git mv optionsr_logs/memos/PR-L6-Monitor-001_body.md                           optionsr_logs/memos/archive/
git mv optionsr_logs/memos/PR-WaveBeta-init-exports.patch                      optionsr_logs/memos/archive/
git mv optionsr_logs/memos/WaveBeta_review_2026-07-08.md                       optionsr_logs/memos/archive/
git mv optionsr_logs/memos/claude_code_audit_RESCOPE_ORATS.md                  optionsr_logs/memos/archive/
git mv optionsr_logs/memos/PR-CI-BASELINE-001-artifacts                        optionsr_logs/memos/archive/PR-CI-BASELINE-001-artifacts   # dir, 4 files
```
[VERIFIER] REJECTED from this item — 3 memos whose "citation-free" claim is
FALSE (the plan's 52-memo scan omitted `docs/`; the execution-time gate, which
includes docs, would have aborted mid-phase on each). All three are cited in
the RATIFIED doctrine ledger `docs/master_plan/MASTER_PLAN_v2.md`, whose
decision rows and citation chains are frozen history this plan may not edit
(same rationale as X4/X10):
- `fugu_audit_RESCOPE_ORATS.md` — full-path citation inside RATIFIED D56's
  citation chain (`MASTER_PLAN_v2.md:2521`:
  `optionsr_logs/memos/fugu_audit_RESCOPE_ORATS.md:14`).
- `OptionsRR_3Way_Reconciliation_RESCOPE_ORATS.md` — provenance citation in
  the 2026-06-25 status-log row (`MASTER_PLAN_v2.md:2617`).
- `OptionsRR_LOCK009_LOCK014_OwnerField_DeferralLog_2026-06-26.md` — cited in
  the K40 row and the 2026-06-26 status-log row (`MASTER_PLAN_v2.md:2570,2620`).
They STAY in `optionsr_logs/memos/` — now X19. (`claude_code_audit_
RESCOPE_ORATS.md` and the PR-body memos were re-verified clean: the
`PR-L3-Risk-001`/`PR-L6-Monitor-001` strings in docs are PR names, never the
`_body.md` basenames.)
This stays inside the `optionsr_logs/memos/` write_scope prefix
(`scripts/lint_quant_charter.py:94`), so the quant-charter contract is
untouched. Historical intra-log citations (34 refs) remain valid via
ARCHIVE_INDEX.md.
Verify: standard block, with special emphasis on `scripts/verify_lock_manifest.py`
(the 9 pins live in this dir and must hash clean).

**1.6 [VERIFIER — reclassified in from Phase 2.2]
`optionsr_logs/RESEARCH_COMPLETE_EVIDENCE.md` → `optionsr_logs/archive/briefs/`
(1 file), with a NAME-COLLISION WARNING.** Two distinct files share this
basename: this root file (2,016 B, 2026-07-16) and
`optionsr_logs/build_2026_07_10/RESEARCH_COMPLETE_EVIDENCE.md` (14,064 B,
2026-07-14) inside the X5-frozen fleet dir. The ONLY code-surface hits for the
basename are `config/data_coverage.yaml:40,115`, and BOTH cite the
`build_2026_07_10/` sibling, NOT this file. Original Phase 2.2 misread those
hits as citations of the root file and prescribed editing the `source:` lines
— that edit would have corrupted provenance (repointing evidence for the
build-dir document at a 2 KB different document) and collided with today's
iv_surface_v2 evidence PR, which touches `config/data_coverage.yaml`.
Corrected move: `git mv` only, NO companion edit, `config/data_coverage.yaml`
MUST NOT be touched.
Verify: `grep -RIn --exclude-dir=.git -F "optionsr_logs/RESEARCH_COMPLETE_EVIDENCE.md" src tests scripts config .github .claude/hooks pyproject.toml optionsr_logs/decisions docs`
empty (full path, because the bare basename legitimately hits the frozen
sibling's citations); `git diff --stat` for the commit shows zero changes to
`config/data_coverage.yaml` and nothing under `optionsr_logs/build_2026_07_10/`;
standard block.

**Phase 1 total [VERIFIER-corrected]: 29 tracked paths (9 + 0 + 2 + 1 + 16 +
1, incl. the 4-file artifacts dir; was 33 — see 1.1/1.2/1.5/1.6 notes).**

---

## 4. PHASE 2 — COORDINATED MOVES (companion edits enumerated per move)

Each move = ONE commit containing the `git mv` AND its companion edits
(no half-moved states). Standard verify block after each, plus the
move-specific check listed.

**2.1 `optionsr_logs/CONSOLIDATED_PLAN_2026-07-16.md` → `optionsr_logs/archive/master_plans/`**
- Citer: `scripts/research/sigma_trial_baseline.py` (comment citation; found in
  2026-08-06 scan).
- Companion edit: update that path string to the archive path.
- Verify: `grep -RIn --exclude-dir=.git -F "CONSOLIDATED_PLAN_2026-07-16" . | grep -v archive` empty; standard block.

**2.2 — [VERIFIER] WITHDRAWN AS SPECIFIED; move reclassified to Phase 1.6.**
The claimed citer was wrong: `config/data_coverage.yaml:40,115` cites
`optionsr_logs/build_2026_07_10/RESEARCH_COMPLETE_EVIDENCE.md` — a different,
X5-frozen file that merely shares the basename with the root file being moved.
The prescribed companion edit would have rewritten provenance for the frozen
build-dir document to point at the archived root document (a provenance
corruption), on a config file that today's evidence PR also touches. The move
itself is FREE with zero companion edits — executed as Phase 1.6 with a
full-path grep gate and an explicit no-touch assertion on
`config/data_coverage.yaml`.

**2.3 `optionsr_logs/Quantitative Methodology Audit — Meta-Labeled Options-Spread Research Platform.md` → `optionsr_logs/archive/briefs/QUANT_METHODOLOGY_AUDIT_META_LABELED_PLATFORM.md`**
- Citer: `src/optionsr/research_screens/economics_screen.py` (citation string;
  found in 2026-08-06 scan). Space/em-dash name also fixed by the move.
- Companion edit: update the citation in `economics_screen.py` — [VERIFIER]
  TWO lines, not one: `:67` (docstring "Source:") AND `:184` (trailing comment
  `#: optionsr_logs/"Quantitative Methodology Audit ..."md:137`). Both
  re-verified 2026-08-06 as the only code-surface hits.
- Verify: `grep -RIn --exclude-dir=.git -F "Quantitative Methodology Audit" src tests scripts config .github` shows only the new path; standard block + `uv run pytest -q -k economics` if such tests exist (else full suite).

**2.4 `forbidden_imports.yaml` → `config/forbidden_imports.yaml` —
[VERIFIER] approval ESCALATED to explicit operator sign-off (see below).**
- Citers (re-verified 2026-08-06): `tests/test_forbidden_imports_parity.py`
  (path constant at :20; docstring at :1 and :5 which SAYS "repo-root"; assert
  messages at :26,:28 interpolate the constant), `tests/afml/test_power.py:769`
  (docstring), `docs/HANDOFF_STATE.md:41,45` (two rows, not one). Not pinned
  in `lock_manifest.txt`; no hits in `.claude/hooks` or decisions/.
- Companion edits: `_YAML_PATH` at parity test :20 AND its docstring lines
  1/5 (they assert the repo-root location in prose), `test_power.py:769`
  docstring, both `docs/HANDOFF_STATE.md` rows.
- [VERIFIER] ESCALATION: the parity test's docstring records that the
  repo-root placement IS a recorded operator decision — "The repo-root
  forbidden_imports.yaml is the declarative doctrine artifact named by
  docs/HANDOFF_STATE.md TECH DEBT #3 (operator decision 2026-07-08: mirror +
  parity test, no second rule system)". Moving it to `config/` reverses that
  recorded decision. Mechanically safe with the edits above, but it is NOT a
  routine PR: the operator must explicitly approve this line item (or strike
  it — the move is cosmetic).
- Verify: `uv run pytest tests/test_forbidden_imports_parity.py tests/afml/test_power.py -q`; `grep -RIn --exclude-dir=.git -F "forbidden_imports.yaml" . | grep -v "config/forbidden_imports"` returns only ARCHIVE_INDEX/this memo; standard block.

**2.5 `docs/architecture.md` → `docs/architecture/overview.md`**
- Citer: `docs/design/phase8.md` (verified 2026-08-06). Removes the confusing
  file-vs-dir name collision at docs root.
- Companion edit: update the reference in `docs/design/phase8.md`.
- Verify: `grep -RIn --exclude-dir=.git -F "docs/architecture.md" .` empty
  (excluding ARCHIVE_INDEX/this memo); standard block. NOTE:
  `docs/architecture/persistence.md` is named in `evidence_chain.yml:4` as a
  comment only — untouched by this move; do not rename anything else in
  `docs/architecture/`.

**Phase 2 total [VERIFIER-corrected]: 4 moves (2.1, 2.3, 2.4, 2.5), 6
companion-edit files (`sigma_trial_baseline.py`, `economics_screen.py`,
`test_forbidden_imports_parity.py`, `test_power.py`, `HANDOFF_STATE.md`,
`phase8.md`); 2.2 withdrawn → Phase 1.6; 2.4 requires explicit operator
sign-off.**

---

## 5. PHASE X — EXPLICITLY REJECTED (what stays messy, and why)

| # | Candidate | Why it stays |
|---|---|---|
| X1 | `optionsr_logs/decisions/**` | Operator-only (LOCK-040 am-003); 92 bare-name pins hash-verified relative to the dir (`tests/test_strategy_charter_drift.py:9-12,36-43`, `lock_integrity.yml:26`); 5 workflows; S3-mirrored (`persist.py:96`). NEVER moves. |
| X2 | `feature_registry/**` incl. cards-vs-feature_cards and strategy_charter-vs-v2 generation dupes | 41 relative pins (`lock_manifest.txt:25-56…`); `charter-immutable.sh:24,43` blocks edits; 6 three-way byte-identity tests (src spec = etched copy = manifest hash, e.g. `tests/sleeves/H2/test_tenx_spec.py:105-107,127`); `per_ticker_guard.yml:23-24`. The generation duplication is ugly but load-bearing. |
| X3 | `optionsr_logs/audits/` | 13 manifest pins; autoroute daemon default (`autoroute.py:923`), board writer (`board.py:247`), S3 mirror (`persist.py:95`), lake-QA launchd template. |
| X4 | The 9 pinned + 11 decision/code-cited memos + live runbooks | Pins are immutable; decisions/ citers cannot be edited to follow a move. |
| X5 | `optionsr_logs/build_2026_07_10/` | Fleet is WRITING `iv_surface_v2_validation.json` now (`derive_iv_surface_v2.py:73`; file modified in git status); 5 more code defaults + `tests/scripts/test_rederive_collision_keys.py:347` asserts the literal path; 7 provenance cites in `config/data_coverage.yaml`. Re-examine only after fleet completion, and even then cost > benefit. |
| X6 | `optionsr_logs/reports/` | CI promotion-evidence prefix `optionsr_logs/reports/promotion/` hardcoded in `scripts/ci/check_promo_branch.py:47` behind operator-only `promo_branch_guard.yml`; 4 test files; S3 mirror. |
| X7 | `optionsr_logs/research/**` incl. `quant_scratchpads/` (1,350 files) and `artifacts/` | Runtime loop state: KILL sentinel (charter: do not touch), spend ledgers, `campaign_runner.py:78` + launchd-frozen `run_loop_cycle.py:84,1005` defaults, `tests/conftest.py:9,51` ledger-isolation monkeypatch, golden-file fixtures. Scratchpad compaction is a post-KILL-lift proposal, not a move. |
| X8 | `optionsr_logs/handoffs/` | Machine write target (`autoroute.py:925`); 66 intra-log + 29 PROGRESS + 16 MASTER_LOG historical refs — heaviest citation zone; benefit of moving ≈ zero. |
| X9 | `optionsr_logs/{MASTER_LOG.md, trial_manifest.json, generated_trial_manifest.json, chaos/, ship_runs/, discovery_inbox.md}` | Charter-required / CI-guarded by exact path (`trial_manifest_guard.yml:36`, `generated_trial_manifest_guard.yml:38`, `chaos-replay.yml:45-58`, `ship-rule.yml:96-112`); discovery_inbox is charter carry-forward state + help-string cite (`smoke_one_cycle.py:107`). |
| X10 | `optionsr_logs/{MASTER_PLAN.md, INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md, DATA_EDGE_DECISION_claude_consensus_2026-07-16.md, RESTRUCTURE_PLAN_2026-06-09.md, FUGU_TRANSITION_PROMPT_2026-07-19.md}` | Cited by immutable `optionsr_logs/decisions/*.md` (LOCK-035 am-002, LOCK-048 am-002, LOCK-049, LOCK-051, LOCK-034, LOCK-052 am-001 — 2026-08-06 scan) and/or `config/sigma_sr_empirical.yaml` provenance + 4 code/test files (FUGU). Moving them breaks frozen-record citations that can never be repaired. They stay at root. |
| X11 | `memory/` | `memory/glossary.md` is cited by immutable LOCK-040 am-003 and LOCK-042 (2026-08-06 scan). Zero code refs, but the decision citations freeze it in place. |
| X12 | `PROGRESS.md` (862 KB) | Charter REQUIRES appending to this exact file. Rotation (archive pre-2026-07 content, keep live tail) is a content change to a charter surface — offered as a separate operator DECISION (§6), not a move in this plan. |
| X13 | `docs/master_plan/MASTER_PLAN_v2.md`, `docs/indicators/originals/**`, `docs/architecture/rulesets/main-protection.json`, `docs/zero_dte/INDICATOR_SCOREBOARD.md` | CI by name (`lint-doctrine-numbering.yml:25`, `lock-ledger-disk-sync.yml:24`); hash-pinned ground truth (`tests/indicators/test_originals_integrity.py:25-26`); machine path (`scripts/ci/check_ruleset_drift.py:47`); machine WRITE target (`scripts/zero_dte/run_scoreboard.py:34`). |
| X14 | All CI/hook/launchd-named scripts (`promote.py`, `compute_ship_metrics.py`, `per_ticker_lint.py`, `fit_per_ticker_d.py`, `log_trial.py`, `log_generated_trial.py`, `secret_scan.py`, `verify_evidence_chain.py`, `lint_quant_*`, `scripts/ci/check_promo_branch.py`, `run_loop_cycle.py`, `stage_canary_intents.py`, `run_paper_cycle.py`, `preflight_watchdog.py`, `capture_spx.py`, `arm_lake_qa.sh`) + remaining scripts/ root flatness | Renames require operator-only `.github/**`/`.claude/**` edits and/or plist bootout/bootstrap outside the repo. The flat scripts/ root stays messy; the `tests/scripts/*` dotted-package imports additionally pin `scripts/` root modules. |
| X15 | `src/optionsr/**` and `tests/**` layout | `pyproject.toml:90` packages, 9 import-linter contracts (:175-345), mypy strict target, plist `PYTHONPATH=…/src`, pytest `testpaths=["tests"]` (:118), `autonomy_test_label_guard.yml:38` prefix check. |
| X16 | `models/registry.yaml`, `config/**` paths (esp. `config/ship_rule.yaml` — 1 manifest pin at `lock_manifest.txt:141` + 16 refs; `config/costs.yaml` — 46 refs), `data/` proper | promote.py sole-writer + registry_guard.yml; mass code references; no benefit. |
| X17 | `data/cache/**` (orats_lake 156G, orats_transcode_staging 122G incl. its 60 " 2.parquet" dupes, iv_surface_v2_staging, all fleet inputs) | FROZEN by the running fleet until completion, then governed by the standing P3 ruling (`optionsr_logs/memos/IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md:116-127`): operator chooses purge vs re-warm AFTER the evidence PR. This plan takes no data/cache action. |
| X18 | S3-mirrored `optionsr_logs/` subdirs (`reports`, `activity`, `audits`, `research/prereg`, `research/auto_promo`, `research/needs_human_review`, `decisions`) | S3 keys embed the relative path (`persist.py:230`, `_MIRROR_DIRS` :88-97); a move forks the mirror layout and orphans history — operator-level migration only. [VERIFIER] Re-confirmed `memos/` and `archive/` are NOT in `_MIRROR_DIRS` (persist.py:89-97), so Phases 1.1/1.5 do not fork the mirror. |
| X19 | [VERIFIER] `optionsr_logs/Data-Sufficiency Audit  Systematic EOD Options Platform.md`; memos `fugu_audit_RESCOPE_ORATS.md`, `OptionsRR_3Way_Reconciliation_RESCOPE_ORATS.md`, `OptionsRR_LOCK009_LOCK014_OwnerField_DeferralLog_2026-06-26.md` | Originally Phase 1 "FREE" — claim falsified by adversarial re-grep. The audit is cited by path in immutable `LOCK-048_amendment_002…md:15-16` (line-wrapped citation defeated the basename grep); the three memos are cited in the RATIFIED doctrine ledger `docs/master_plan/MASTER_PLAN_v2.md:2521 (D56 citation chain), :2570, :2617, :2620`. Frozen-record citers cannot be edited to follow a move (X4/X10 rationale). All four STAY. |

---

## 6. OPERATOR FLAGS (defects found, NOT fixed by this plan — all on frozen surfaces)

1. **CI ghost:** `.github/workflows/chaos-replay.yml:47` invokes
   `scripts/chaos_replay.py`, which does not exist and never has (four-probe +
   empty `git log` verified in the reference pass). Operator-only workflow —
   operator decides fix or removal.
2. **Ghost module references:** `tests/strategies/test_strategy_005_extractors.py`
   and `src/optionsr/data/adjusted.py:51` reference the nonexistent
   `optionsr.strategies.strategy_005_vrp_ic_index`; `universe_lock.yml:76`
   names a file inside the ghost package. Needs a coordinated operator ruling.
3. **PROGRESS.md rotation** (X12): approve/deny separately.
4. **`docs/charters/` vs the dup2-quarantined charter family** and
   `docs/handoffs` vs `optionsr_logs/handoffs`, `docs/indicators/
   discovery_inbox.md` vs `optionsr_logs/discovery_inbox.md`: content-level
   dedup requires judging which copy is canonical — flagged for an operator
   pass, no move proposed.
5. **16 stashes / 61 merged branches / ~60 stale remote branches / 8
   worktrees:** rosters in Phase 0 await sign-off.
6. **[VERIFIER] Cursor relics `.cursorrules` + `.cursorignore` (ex-Phase
   1.2):** immutable LOCK-040 am-002-4 mandates a doctrine-pointer line in
   `.cursorrules`; LOCK-052's "mixed" disposition of am-002 does not clearly
   void that mandate, and RATIFIED D55 (`MASTER_PLAN_v2.md:2520`) plus
   `docs/orchestrator_charter.md` / `docs/HANDOFF_STATE.md` still name both
   files. Operator rules whether the Cursor-era surfaces are dead (then
   `git rm` + doc cleanup in one ruled PR) or retained. No LLM may resolve
   this.

---

## 7. APPROVAL FORM

| Phase | Item | Approval needed | Approver action |
|---|---|---|---|
| 0.1 | Worktree prune (8.6 GB, `.claude/` surface) | YES — operator-only surface + unmerged branches | Confirm per-worktree roster, run removals |
| 0.2 | 61 merged local branches | Sign-off on roster | Approve command |
| 0.3 | Stale remote branches | YES — remote write | Approve roster, push deletes |
| 0.4 | 16 stashes | YES — per-stash | Review list, drop |
| 0.5 | Cache/litter sweep + .gitignore lines | Routine PR | Merge |
| 0.6 | runs/ + pr-q.4.1 untracked logs (gzip → delete) | Sign-off on delete step | Approve after gzip |
| 0.7 | Untracked strays, " 2" dupes, v72_workflow relocation | Sign-off | Approve diff-then-delete |
| 0.8 | Quarantine + backup dirs | YES — cemetery/trial-manifest diff checks attached | Approve deletion |
| 1.0–1.6 | 29 FREE moves [VERIFIER-corrected; ex-1.2 → §6 flag 6; 4 paths → X19] | Routine PR (grep gates + verify block enforced per commit) | Merge |
| 2.1, 2.3, 2.5 | 3 coordinated moves [VERIFIER: 2.2 withdrawn → 1.6] | Routine PR; none touch operator-only surfaces | Merge |
| 2.4 | forbidden_imports.yaml → config/ | YES — [VERIFIER] reverses recorded operator decision 2026-07-08 (TECH DEBT #3 repo-root placement) | Explicit sign-off or strike |
| X17 | data/cache purges (~278 GB) | **DEFERRED to standing P3 ruling** (`IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md:116-127`): decision comes AFTER fleet completion AND the evidence PR | Separate P3 decision — NOT part of this plan |
| §6 flags | chaos_replay ghost, strategy_005 ghosts, PROGRESS rotation, doc dedup | YES — each individually | Separate rulings |

No item in Phases 0–2 touches `.github/**`, `.claude/**` (beyond
operator-run worktree removal), `CLAUDE.md`, `optionsr_logs/decisions/**`, any
pinned file, any launchd-referenced path, or anything the fleet reads/writes.

---

## 8. TIMING & SEQUENCING

1. **Now (before fleet completion):** Phases 0.2–0.5, 0.7 (except nothing
   under `data/cache/`), 0.8, and all of Phase 1 + Phase 2 — none intersect
   the fleet's read/write set (`derive_iv_surface_v2.py:68-73`:
   `data/cache/{iv_surface_v2_staging, orats_lake, iv_surface_v2_financing,
   orats_smv_strikes, massive_bars}`, `derive_iv_surface_v2_parallel.log`,
   `optionsr_logs/build_2026_07_10/iv_surface_v2_validation.json`).
2. **After fleet completion (~09:00 ET):** Phase 0.1 worktree prune for the
   two `lake/iv-surface-*` worktrees; the `preflight_watchdog` launchd job
   continues to watch the parallel log — do not touch the log even
   post-completion without operator confirmation.
3. **After the iv_surface_v2 evidence PR:** the P3 purge decision
   (orats_lake 156G, orats_transcode_staging 122G incl. its " 2.parquet"
   dupes, stale `derive_v2.log`, superseded `iv_surface_staging` v1) — per the
   standing ruling, operator chooses; this plan only cross-references it.
4. **After KILL lift (operator A1 conditions):** any
   `optionsr_logs/research/` compaction proposal (X7) may be drafted; nothing
   before.
5. **Ordering within this plan:** Phase 0.7 (delete cleanup relics) MUST
   precede Phase 1.1(i)–(j). [VERIFIER] Recommend running ALL of 0.7's
   scripts/-resident stray deletions before ANY Phase 1 item: the grep gates
   scan the working tree, so any untracked stray under a gated dir can
   false-block an otherwise FREE move. [VERIFIER] Phase 1.6 must not touch
   `config/data_coverage.yaml` or `optionsr_logs/build_2026_07_10/` — both in
   today's evidence-PR / fleet write set. Phase 1.0 (index) precedes all
   archive moves.
   Otherwise phases 0/1/2 items are order-independent and individually
   revertible; the repo is fully functional after every commit (each commit =
   move + companion edits + green verify block).

**Standard verify block (run after every Phase 1/2 commit):**
```
uv run pytest -q \
  && uv run python scripts/verify_lock_manifest.py \
  && uv run pytest tests/test_strategy_charter_drift.py -q \
  && git status --porcelain
```
plus the per-move grep gate re-run. Any red result: `git revert` the single
commit; no partial patches (K46/D48 — a revised verdict invalidates the draft).
