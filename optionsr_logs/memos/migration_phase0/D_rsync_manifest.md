# TASK D (2) — Rsync overlay manifest (what `git clone` will NOT carry)

Source: `git status --porcelain=v1 --ignored=matching` in `~/Documents/Projects/optionsrr`
(312 lines total: 3 untracked `??`, ~309 ignored `!!`), plus targeted `du`.
Overlay = copy onto the fresh clone at `~/optionsrr` AFTER laptop launchd bootout (C3),
staged via `/Volumes/ORR-DATA/staging/`.

## A. Untracked (`??`) — statistical record, NEVER re-derived — INCLUDE all 3

```
optionsr_logs/local_dup2_quarantine_2026-08-03/          (760K — deliberate quarantine of iCloud " 2" dup files; carry AS-IS despite the global " 2" exclude — it IS the record of the incident)
optionsr_logs/runtime/shadow/2026-08-07.jsonl            (today's shadow record)
optionsr_logs/runtime/strategies/canary-spy-vertical-01/intents/2026-08-07.jsonl
```
(These grow daily until cutover — the overlay rsync must run at cutover, not before, or run with a final delta pass.)

## B. Ignored (`!!`) — INCLUDE (record/runtime/config state)

Sizes from per-dir du (optionsr_logs total ex-runs ≈ 100 MB; runs 5.9 G):

```
.env                                              (288 B — credentials; SECURE channel, not plaintext on unencrypted drive)
.claude/settings.local.json                       (469 B)
.python-version
optionsr_logs/**  — the whole tree EXCEPT the exclusions below. Notable ignored/untracked members:
  runtime/**                (76K: notify_state.json, shadow/ incl. launchd logs, strategies/ intents)
  handoffs/**               (808K — gitignored by design; SESSION-26 handoff lives only here)
  research/**               (15M: ENABLED, CREDIT_HALT + notice, KILL, llm_spend_ledger.jsonl + pre-excision copy, quant_scratchpads/, launchd/, edge13 dispatch logs, generated_edges.json.lock)
  reports/**                (23M: EDGE-13/GEN reports, ECON_SCREEN_2026-07-31 parquets)
  promotions/**             (20K — canary allowlist promotion records)
  local_dup2_quarantine_2026-08-03/, local_state_backup_2026-06-12/ (740K)
  build_2026_07_10/         (30M build logs)
  audits/, board_reports/, activity/, pr-q.4.1/ (9.9M), sleeve_A_trend_metalabel/ (332K parquets),
  smokes/, swarm/, work_orders/, archaeology/ (2.9M), audit_2026_07_10_fugu/ (1.8M),
  zero_dte_study/ (5.7M), top-level ignored .md briefs (NOTICES.md, discovery_inbox.md, etc.)
  runs/**                   (5.9G — INCLUDE but see decision D-runs below)
data/capture/**                                   (684K — zero_dte capture record)
data/tos/**                                       (8K)
src/optionsr/agents/broker/state.db{,-shm,-wal}   (73K+32K — broker runtime SQLite; copy quiesced, post-bootout)
v72_workflow/                                     (424K — untracked workflow dir; include, cheap)
```

## C. EXCLUDE (rebuilt, cache, or junk)

```
.venv/                       (1.7G — rebuilt from pins: py3.12.12/numpy1.26.4/pandas2.3.3/scipy1.17.1, C5)
data/cache/                  (281G — local lake/derive cache; S3 canonical. ⚠ DECISION D-v2: iv_surface_v2_staging + iv_surface_v2_financing may be needed to finish the ~90% v2 publish — operator rules before excluding)
**/__pycache__/              (~170 dirs)
.mypy_cache/ .pytest_cache/ .ruff_cache/ .grimp_cache/ .import_linter_cache/
.coverage
.DS_Store  **/.DS_Store
"* 2.*" / "* 2" conflict files OUTSIDE the quarantine dir
   (found live: "optionsr_logs/smokes/.last_log_path 2", "optionsr_logs/work_orders/_locks 2")
.claude/worktrees/           (worktrees don't survive clone; resolve via C2 merge, not rsync)
.claude/scheduled_tasks.lock, .claude/session_start_marker (ephemeral)
scripts/**/__pycache__, src/**, tests/** ignored entries other than broker state.db (all caches)
optionsr_logs/runs decision D-runs: 5.6G is 4 phase9v2 ingest logs from 2026-05 —
   recommend tar.zst to /Volumes/ORR-DATA/backups/ instead of live overlay; keep the small runs/ logs inline.
Loose ignored helper scripts in scripts/ (cleanup_*.sh, probe_*.py, diagnose.sh, _massive_recon.py, backfill_massive_lake.py):
   INCLUDE (tiny, historical) — cheap insurance, listed here only to note they are ignored, not tracked.
```

## D. Draft rsync invocation (from staging onto fresh clone)

```
rsync -avh --progress \
  --exclude='.venv/' --exclude='__pycache__/' --exclude='.DS_Store' \
  --exclude='.mypy_cache/' --exclude='.pytest_cache/' --exclude='.ruff_cache/' \
  --exclude='.grimp_cache/' --exclude='.import_linter_cache/' --exclude='.coverage' \
  --exclude='.claude/worktrees/' --exclude='data/cache/' \
  --exclude='* 2' --exclude='* 2.*' \
  --include='optionsr_logs/local_dup2_quarantine_2026-08-03/**' \
  <staging>/optionsrr-overlay/  ~/optionsrr/
```
(Note: rsync include/exclude order matters — place the quarantine `--include` BEFORE the `* 2` excludes in the final script; the sketch above is the intent, the Phase-1 script is the authority. Verify by count+bytes per plan §1 note.)

## E. Verification after overlay

1. `git status --porcelain` on the mini clone shows the SAME ?? set (3 entries + whatever accrued by cutover day).
2. Byte totals per optionsr_logs top-level dir match the du table in D_homecfg.md.
3. Broker `state.db` opens clean (`sqlite3 ... 'PRAGMA integrity_check;'`).
4. `.env` present with mode 600; never landed on unencrypted media.
```
