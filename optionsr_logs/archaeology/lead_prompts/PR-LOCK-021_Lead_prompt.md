# PR-LOCK-021 — STOP, DO NOT EXECUTE

**Status:** BLOCKED — awaiting Charles decision

This prompt file is a placeholder. The handoff for memo §LOCK-011
(S-FLOW-PERSIST) is on hold pending Board direction on a separate
Unusual Whales endpoint audit.

## Why this is blocked

Per `optionsr_logs/decisions/ORATS_AUDIT_2026-05-24.md` §4 (PR #73), the
memo's `nip` / `c_dpx` / directional sweep flow fields are sourced from
**Unusual Whales, not ORATS**. The ORATS audit confirmed:

- All five S-* signal sleeves declare `data_source: unusual_whales` in
  their `spec.yaml`
- `nip` / `c_dpx` / `dpx` have **zero hits** in `src/`, meaning they are
  not currently ingested by the repo
- LOCK-021 cannot ratify the S-FLOW-PERSIST indicator until a separate
  UW endpoint audit (mirror of the ORATS audit) establishes:
  1. Which UW endpoints expose these fields
  2. Whether the persisted parquet layer needs to be built (currently
     `src/optionsr/data/uw.py` exists only in worktrees, not on `main`)
  3. The canonical column names + units + sign conventions

## Pre-existing UW infrastructure (worktree only — not on `main`)

A 395-line `UwClient` exists in two worktrees
(`worktrees/registry-writepath/`, `worktrees/gex-resilience/`):

- `httpx.Client` against `https://api.unusualwhales.com`
- Sleeve-scoped endpoint allow-list (hallucination guard)
- S3 snapshot writer (`optionsr-uw` bucket)
- Per-endpoint TTL caching

These worktrees were never merged. They may or may not cover the
S-FLOW-PERSIST endpoints — that's exactly what the UW audit would
determine.

## Required next step (NOT in this PR's scope)

Charles must decide between three paths before LOCK-021 can be drafted:

### Option A — Full UW endpoint audit (mirror of PR #73)
Audit every UW endpoint touched by any S-* sleeve, build
`tests/data/uw_schema.md` bible + universal drift gate. Same pattern
that worked for ORATS. Then draft LOCK-021 against audit-confirmed
columns.

### Option B — Merge worktree UW infrastructure first
Bring the worktree `uw.py` to `main` as a standalone infra PR; then
run the audit against the merged code; then LOCK-021.

### Option C — Defer LOCK-021 indefinitely
Skip LOCK-021 and move directly to Strategy 005 un-hold. The
S-FLOW-PERSIST sleeve has no strategy in the top-10 that hard-depends
on it shipping this campaign.

## Action for the Lead reading this

**STOP. Do NOT proceed with any LOCK-021 work.** Report this back to
Charles and wait for direction on Option A / B / C.

No branch creation, no code changes, no PR.
