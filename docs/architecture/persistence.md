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

Bucket: `s3://optionsrr-data-569016464204` (existing; no new Terraform required).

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

## What is NOT covered by this PR

The HEAD-ancestry trial-increment guard (ensuring `trial_manifest.json`
increments live on a reachable commit) follows in **AUDIT-DURABILITY**.
Launchd scheduling and Mac mini deployment are out of scope here.
