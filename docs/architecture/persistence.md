# Research Artifact Persistence — off-machine durability (LOCK-034)

Every artifact that proves a research trial happened — prereg commits, cemetery
rows, activity ledgers, and trial-manifest increments — previously lived only on
one Mac's mutable working tree.  PR-PERSIST-034 adds an S3 mirror and an
append-only evidence branch so the proof chain survives local catastrophe.

> **Append-only invariant.** No S3 delete or overwrite call is ever issued.
> `cemetery.parquet` and `trial_manifest.json` receive timestamp-versioned copies
> on every change, so a bad local overwrite can never destroy remote history.

## Components

| Module | Role |
|---|---|
| `optionsr.lib.persist` | Core mirror logic: incremental sha256 diff, versioned uploads, `MirrorResult`, `push_evidence_ref`. |
| `scripts/persist/mirror_research_artifacts.py` | Operator CLI (`--dry-run`, `--hostname`, `--state-path`). |
| `scripts/research/run_loop_cycle.py::_mirror_after_cycle` | Post-cycle hook: calls `mirror_artifacts` best-effort, logs `persist.mirror_failed` on any error. |
| `scripts/research/run_loop_cycle.py::_push_evidence_ref` | Evidence-branch push helper: `git push origin HEAD:refs/heads/research-evidence`, no force. |
| `optionsr.lib.activity_log` | Durable JSONL sink for `persist.mirror_ok` / `persist.mirror_failed` / `persist.push_failed`. |

## What is mirrored

| Source path | S3 key pattern | Versioned? |
|---|---|---|
| `optionsr_logs/reports/**` | `research_mirror/<host>/optionsr_logs/reports/...` | No (latest only) |
| `optionsr_logs/activity/**` | `research_mirror/<host>/optionsr_logs/activity/...` | No |
| `optionsr_logs/research/prereg/**` | `research_mirror/<host>/optionsr_logs/research/prereg/...` | No |
| `optionsr_logs/research/auto_promo/**` | `research_mirror/<host>/optionsr_logs/research/auto_promo/...` | No |
| `optionsr_logs/research/needs_human_review/**` | `research_mirror/<host>/optionsr_logs/research/needs_human_review/...` | No |
| `optionsr_logs/audits/**` | `research_mirror/<host>/optionsr_logs/audits/...` | No |
| `optionsr_logs/decisions/**` | `research_mirror/<host>/optionsr_logs/decisions/...` | No |
| `optionsr_logs/trial_manifest.json` | `research_mirror/<host>/optionsr_logs/trial_manifest_<UTC>.json` + `.latest` pointer | **Yes** |
| `data/cemetery.parquet` | `research_mirror/<host>/data/cemetery_<UTC>.parquet` + `.latest` pointer | **Yes** |

Bucket: `s3://optionsrr-703-research-569016464204` (canonical per LOCK-045 am-003; predecessor `optionsrr-data-569016464204` deleted 2026-07-04).

The `.latest` pointer object contains the S3 key of the most recent versioned
copy as UTF-8 text, so recovery is always one `GET` away.

## Evidence branch convention

After every successful prereg commit, `_push_evidence_ref` runs:

```bash
git push origin HEAD:refs/heads/research-evidence
```

`research-evidence` is a dedicated remote ref that accumulates every prereg
commit even if the local branch is rebased or reset.  It is never force-pushed.
A push failure emits `persist.push_failed` and the cycle continues normally.

## Incremental state file

`optionsr_logs/.persist_mirror_state.json` — a JSON map of
`repo-relative-path -> sha256hex` — tracks what was last uploaded.  Files are
skipped when their hash is unchanged.  The file is **never mirrored** and is
listed in `.gitignore` (machine-local runtime state, like
`optionsr_logs/research/promotion_cap_state.json`).

## Kill-switch

```bash
export RESEARCH_MIRROR_DISABLED=1   # accepts 1 / true / yes
```

When set, `_mirror_after_cycle` returns immediately without constructing an S3
client or issuing any network call.  Useful during local development or when
the `optionsrr` AWS profile is unavailable.

## Operator usage

```bash
# Dry run — print exact upload plan, zero writes, no AWS creds needed:
uv run python scripts/persist/mirror_research_artifacts.py --dry-run

# Live mirror (requires the optionsrr AWS named profile):
uv run python scripts/persist/mirror_research_artifacts.py

# Override the hostname segment of the S3 key:
uv run python scripts/persist/mirror_research_artifacts.py --hostname mac-mini
```

## Observability

All mirror events land in `optionsr_logs/activity/persist/<YYYY-MM-DD>.jsonl`
(domain `persist`, env `research`, actor `persist`).

| Event | When |
|---|---|
| `persist.mirror_ok` | All planned uploads completed; includes `uploaded`, `skipped`, `total_bytes`. |
| `persist.mirror_failed` | Any error during the mirror run; `error` field is fully redacted. |
| `persist.push_failed` | `git push` to the evidence branch failed; `error` field is redacted. |

## Trial / ledger durability (AUDIT-DURABILITY)

PR-AUDIT-DURABILITY closes two durability holes identified in the FABLE5 audit
(S2-V6):

1. **Lost trial-manifest increments** — a `git checkout` or `reset --hard` could
   revert the manifest to an older `n`, so a subsequent increment re-uses the
   same `N` and the DSR deflation count becomes wrong.
2. **Worktree ledger gap** — activity JSONL written inside a git worktree is
   deleted with it; the main repo's durable ledger never sees it.

### HEAD-ancestry guard

`scripts/log_trial.py --increment` now performs two checks **inside the
advisory lock, before any write**:

- **Ancestry check**: the last history entry's `git_commit` must be an ancestor
  of current `HEAD` (`git merge-base --is-ancestor`).  If `HEAD` has been reset
  past a counted trial the increment is refused with a clear message and a
  non-zero exit.
- **Regression belt**: the maximum committed `n` across three durable refs —
  `HEAD`, the local `refs/heads/research-evidence` (kept fresh by a local
  `git update-ref` after every trial commit), and `origin/research-evidence`
  (remote-tracking, no fetch) — is compared against the working-tree manifest's
  `n`. If any durable ref holds a higher `n`, the increment is refused.
  This catches both the literal S2-V6 signature (the manifest file silently
  reverted while HEAD stayed put) **and** the canonical `git reset --hard`,
  where HEAD and the working tree rewind together but the local evidence ref
  still points at the most recent trial commit.

Graceful tolerances (guard always proceeds): empty history, `git_commit ==
'unknown'`, git unavailable, no committed copy of the manifest.

### Reconciliation procedure

When the ancestry guard or regression belt fires:

```bash
# 1. Fetch the evidence branch (no --force, append-only):
git fetch origin refs/heads/research-evidence:refs/heads/research-evidence

# 2. Inspect the manifest's history on the evidence branch:
git log research-evidence -- optionsr_logs/trial_manifest.json

# 3. Recover the latest correct manifest:
git show research-evidence:optionsr_logs/trial_manifest.json \
  > optionsr_logs/trial_manifest.json

# 4. Verify the working-tree manifest is consistent, then re-run the increment.
python scripts/log_trial.py --read
```

### Increment commits

After every successful manifest write, `log_trial.py` commits just the manifest
path with the message:

```
trial: n=<N> (<cid>)

X-Trial-Logged-By: log_trial.py
```

The `X-Trial-Logged-By: log_trial.py` trailer satisfies `trial_manifest_guard.yml`.
After a successful commit, `persist.push_evidence_ref` pushes `HEAD` to
`refs/heads/research-evidence` (best-effort; failure is ledgered as
`persist.trial_commit_failed` and the increment exits 0).

### Canonical activity root convention

`optionsr.lib.activity_log.ACTIVITY_ROOT` is derived from `__file__`.  When a
process runs inside a git worktree, `__file__` resolves into the disposable
worktree tree — so activity writes land there and are lost on worktree deletion.

The env var `OPTIONSRR_ACTIVITY_ROOT` overrides the root at **write/read time**
(not import time) so subprocess env-injection and `monkeypatch.setenv` both work.
The swarm launcher (`optionsr.agents.swarm.launcher`) sets this var to the main
repo's `optionsr_logs/activity/` in every Lead subprocess's env (resolved via
`git rev-parse --path-format=absolute --git-common-dir`).

### Evidence-chain verifier

`scripts/verify_evidence_chain.py` is the loud, operator/CI-runnable audit tool:

```bash
# Point at the main checkout:
python scripts/verify_evidence_chain.py \
  --repo-root /path/to/optionsrr

# Default (uses the repo containing the script):
python scripts/verify_evidence_chain.py
```

Checks:

| Check | What it flags |
|---|---|
| (a) Manifest N vs `trial_logged` events | Duplicate-N events (S2-V6), lost increments, stale manifest |
| (b) Prereg-commit reachability | Prereg paths not reachable from `research-evidence` or `main` |
| (c) Cemetery row count vs `cemetery_write` events | Event sum > parquet rows (accounting error) |

Pre-ledger cemetery rows (written before the activity log existed) are reported
as `INFO`, not `FINDING`.  Exit 0 = clean; exit 1 = one or more divergences.

A CI job (`.github/workflows/evidence_chain.yml`) runs the verifier on every
push and PR in **report-only mode** (`continue-on-error: true`); flipping to
blocking is a later operator decision.
