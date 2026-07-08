# PR-PERSIST-034 — Off-machine durability for research artifacts

**Branch:** `pr/persist-034` off `main` (≥ `29d1eee`). Open as PR vs `main`. Do not self-merge.
**Why:** the FABLE5 audit's #1 operational risk (S6-V5, sustained) + the S2-V6 FAIL:
everything that proves a trial happened — `optionsr_logs/reports/`, `data/cemetery.parquet`,
`optionsr_logs/activity/`, prereg commits — lives only on one Mac's mutable working tree.
Within 24h the audit observed an orphaned prereg commit (reflog-only after a rebase), a lost
trial-manifest increment (working-tree revert), and a ledger gap. An unattended Mac mini
failure silently destroys the governance evidence chain. LOCK-034 explicitly gates the
alpha-mining and trader-agent builds on THIS PR landing.

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- Guild scope: Devs-Infra/Platform surfaces only — `src/optionsr/lib/**`, `scripts/**`,
  CI, hooks. Do NOT touch `sleeves/**`, `signals/**`, `indicators/**`, `lib/afml/gates.py`
  constants, `contracts.py`, `models/registry.yaml`, or any `LOCK-*.md`.
- No `~/.aws/credentials` writes; AWS creds come from the existing env/profile resolution
  used by the lake readers. Secret material never in logs (activity-log redaction stands).
- A mirror/push failure must NEVER crash or block a research cycle — log and continue
  (observability must not take down the path it observes).

## Scope

### 1. S3 mirror of the evidence chain
New module `src/optionsr/lib/persist.py` + operator script `scripts/persist/mirror_research_artifacts.py`:
- Mirrors, incrementally (mtime/size or sha256 manifest, skip-unchanged):
  `optionsr_logs/reports/**`, `optionsr_logs/activity/**`, `optionsr_logs/research/{prereg,auto_promo,needs_human_review}/**`,
  `optionsr_logs/audits/**`, `optionsr_logs/decisions/**`, `optionsr_logs/trial_manifest.json`,
  `data/cemetery.parquet`.
- Destination: `s3://optionsrr-data-569016464204/research_mirror/<hostname>/...` (existing
  bucket; no new infra/Terraform in this PR). Layout mirrors the repo paths 1:1.
- Append-only posture: never delete remote objects; cemetery/trial-manifest get
  timestamp-versioned keys (`.../cemetery/cemetery_<utc-iso>.parquet`) PLUS a `latest`
  pointer object, so a bad local overwrite can never destroy remote history.
- Emits `persist.mirror_ok` / `persist.mirror_failed` activity events (domain `persist`)
  with object counts + bytes; failure event carries the error string (redacted).

### 2. Post-cycle hook
`run_loop_cycle.py` calls the mirror best-effort at the end of every cycle (after the
report write), wrapped so any exception logs `persist.mirror_failed` and the cycle still
returns its outcome. A `RESEARCH_MIRROR_DISABLED=1` env kill-switch skips it.

### 3. Auto-push the evidence commits
Extend the loop's `prereg_commit_fn` path (`run_loop_cycle.py:_make_prereg_commit_fn`):
after a successful prereg/cemetery/trial-manifest commit, `git push origin HEAD:refs/heads/research-evidence`
(a dedicated, append-only evidence branch; never force-push, never push `main`). Failure =
log `persist.push_failed`, continue. This closes the orphaned-prereg-commit leg of S2-V6:
every prereg commit becomes reachable from a pushed ref within its own cycle.

### 4. Tests (hermetic — no AWS, no network)
- `tests/lib/test_persist.py`: stub S3 client injected; skip-unchanged logic; append-only
  (no delete calls ever issued); versioned cemetery keys; redaction of error strings;
  failure never raises to the caller.
- Loop integration: a stub mirror hook wired into the existing loop tests proves a raising
  mirror does not change the cycle outcome and the `persist.mirror_failed` event lands.
- Push helper: subprocess stub asserting the exact ref (`refs/heads/research-evidence`),
  no force flag, failure swallowed + logged.

### 5. Docs
Short `docs/architecture/persistence.md` (what is mirrored, where, the evidence-branch
convention, the kill-switch) + one PROGRESS.md dated section.

## Acceptance criteria
1. All existing CI green; new tests green; ruff/format clean.
2. `mypy --strict` untouched-clean on `contracts.py` (this PR must not touch it).
3. Operator can run `python scripts/persist/mirror_research_artifacts.py --dry-run` and see
   the exact object list with zero writes.
4. A simulated cycle with S3 unreachable completes normally with a `persist.mirror_failed`
   ledger event (test-proven).
5. PR body summarizes: what is now durable, what still is not (AUDIT-DURABILITY's
   trial-increment/reset-proofing follows in its own PR), and cites audit findings
   S6-V5 / S2-V6.

**Out of scope:** Terraform/new buckets, AUDIT-DURABILITY's HEAD-ancestry trial guard,
launchd scheduling, the Mac mini deployment, anything in `agents/research/loop.py`'s
disposition logic.

**End of PR-PERSIST-034 handoff.**
