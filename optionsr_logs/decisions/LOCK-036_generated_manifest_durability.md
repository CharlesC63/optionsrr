# LOCK-036 — The generated-family counter must be git-durable, monotonic, and fail-closed

**Date:** 2026-06-14
**Lock ID:** LOCK-036
**Status:** ACTIVE (mechanism + fail-closed default; ratified by the three-Opus Board on the
PR-GEN-MANIFEST-DURABILITY PR)
**Amends:** LOCK-035 (the generated-family multiplicity deflation) — durability and wiring only.
**No `lib/afml/gates.py` constant, no four-metric threshold (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95,
net Sharpe > 1.0), and no LOCK-035 deflation math is changed.** This record hardens *how the
generated-family count is PERSISTED and READ*, never any gate or deflation math.
**Scope:** `src/optionsr/agents/research/{generated_manifest.py,loop.py}`,
`scripts/log_generated_trial.py` (new sole writer), `scripts/research/run_loop_cycle.py`,
`.github/workflows/generated_trial_manifest_guard.yml` (new CI guard). No change to `lib/afml/**`,
`config/generated_multiplicity.yaml` (the LOCK-035 schedule is unchanged), `scripts/log_trial.py`, or
the LOCK-011 global `trial_manifest.json`.
**Tagline (commit):** LOCK-036 — generated counter is git-durable, monotonic, fail-closed
**Authority:** PR-GEN-MANIFEST-DURABILITY handoff. The three-Opus Board that ratified LOCK-035 named
working-tree-only durability as its top activation-time risk; this record closes it before
PR-HYP-GEN-049 activates generation.

---

## Problem

LOCK-035 introduced `optionsr_logs/generated_trial_manifest.json` as the generated-family trial
counter that floors a GENERATED edge's effective `n_study` (`n_study = max(local_grid,
generated_family_count)`), and thus the DSR / minBTL deflation. In LOCK-035 it was an atomic
working-tree file with no git durability. A `git reset --hard`, a fresh clone, or the Mac-mini
redeploy **zeros the count → the `n_study` floor collapses → generated edges are UNDER-deflated and
the false-discovery protection silently weakens** — precisely when 049 is running generation at
volume. The deflation is only as honest as the counter is durable.

## Decision

### D1 — The counter is git-durable under a sole writer (mirror LOCK-011)

`generated_trial_manifest.json` is put on the same footing as the LOCK-011 global
`trial_manifest.json`: written ONLY by `scripts/log_generated_trial.py`, each increment committed with
the required trailer `X-Generated-Trial-Logged-By: log_generated_trial.py`, advancing and pushing the
local `refs/heads/research-evidence` ref so the committed file travels with every clone and the mini
deploy. The counting math (atomic tempfile + `os.replace`, the aggregation rule) stays in
`generated_manifest.py`; the script adds the lock, the high-water belt, the commit, the ref update,
and the push. It is the SEPARATE counter from the global manifest — `log_trial.py` and
`trial_manifest.json` are untouched, so curated-human trials still never inflate the generated family.

### D2 — A new CI guard rejects out-of-band edits

`.github/workflows/generated_trial_manifest_guard.yml` mirrors `trial_manifest_guard.yml`: any commit
in a PR that touches `generated_trial_manifest.json` without the
`X-Generated-Trial-Logged-By: log_generated_trial.py` trailer fails the check. The manifest is only
ever writable via its sole writer.

### D3 — The count is a monotonic high-water mark; reads are FAIL-CLOSED

The count is a **monotonic, non-decreasing high-water mark**. The committed high-water mark is the
element-wise max of `n_campaigns` / `n_configurations` across the durable refs (`HEAD`,
`refs/heads/research-evidence`, `origin/research-evidence`). On read-before-gate, if EITHER
working-tree counter is below that committed mark — a reset / fresh clone / drift —
`generated_manifest.check_not_regressed` raises `GeneratedManifestResetError`; the loop records a
**CRITICAL anomaly** via `AnomalyMonitor` (`controls.py`) and **HALTS the cycle** rather than gating
against an under-deflated `n_study`. The committed mark is authoritative; the loop never proceeds on a
stale, too-low working-tree value. The sole writer runs the same belt before every increment
(`check=True` in the loop's seam), so a write-time regression is a hard cycle error, exactly as the
global `log_trial.py` path. A reset weakens nothing silently.

Graceful tolerances (the legitimate states that must NOT halt): git unavailable, no durable ref yet
carries the manifest (pre-first-commit), or a legitimately-missing manifest with no committed mark —
all proceed. A present-but-corrupt manifest still raises (LOCK-035 honest-failure-over-undercount).

### D4 — Inert and byte-identical until 049 marks edges generated

`family_count_including(..., repo_root=None)` (hermetic unit callers) skips the git belt entirely and
is byte-identical to LOCK-035. With no generated edge in existence (today), the loop's `campaign.generated`
guard is never true, the manifest is never created or read, and every non-generated campaign's
`n_study` and gate verdict are unchanged (golden-pinned). The machinery is installed honest but
dormant; it activates only when 049 marks an edge `generated`.

## Invariants

- `lib/afml/gates.py` and `lib/afml/**` are untouched; the four-metric thresholds and the minBTL /
  DSR functions are unchanged. The LOCK-035 deflation math and `config/generated_multiplicity.yaml`
  schedule are unchanged.
- Non-generated campaigns are byte-identical (`n_study` + gate verdict golden-pinned).
- The generated-family count is monotonic non-decreasing; a working-tree value below the committed
  high-water mark HALTS the loop with a critical anomaly (read) or fails the increment (write) —
  never a silent under-deflation.
- The generated manifest is SEPARATE from the LOCK-011 global trial manifest;
  `scripts/log_trial.py` remains the sole writer of the global manifest and is unchanged;
  `scripts/log_generated_trial.py` is the sole writer of the generated manifest.
- The production read seam binds `repo_root` to the repo and the manifest path to the dedicated
  `generated_trial_manifest.json`, NOT the global `trial_manifest.json`.

## Manifest re-pins (governance)

- This record, `LOCK-036_generated_manifest_durability.md`, is appended to
  `optionsr_logs/decisions/lock_manifest.txt` (sha256, two-space sha256sum-style) in this same PR, as
  `lock_integrity.yml` requires for every new `LOCK-*.md`.
- No existing LOCK file or hash-pinned source is modified, so no other re-pin is required (LOCK-035's
  pinned hash is untouched).

## Cross-references

- LOCK-035 — the generated-family multiplicity deflation (the mechanism this record makes durable).
- LOCK-011 — the global `trial_manifest.json` + `log_trial.py` sole-writer + evidence-ref durability
  pattern this record mirrors (deliberately a SEPARATE counter).
- LOCK-030 — autonomous research loop; LOCK-027 — the binding four-metric / DSR / minBTL gate.
- `optionsr_logs/handoffs/PR-GEN-MANIFEST-DURABILITY_Lead_prompt.md` — the build spec.
- PR-HYP-GEN-049 — the generative discovery PR this durability is a prerequisite for (lands AFTER).

## Conditions (revoke / amend if)

- If the evidence-ref witness is ever replaced by a stronger durability substrate (e.g. an external
  durable store), that arrives via a LOCK-036 amendment; the monotonic + fail-closed invariant stays.
- If Option B (cross-edge BH-FDR, the LOCK-035 deferred backstop) is adopted, its own ledger inherits
  the same durability + fail-closed posture by amendment.

## Rollback plan

Single-commit revert: drop `scripts/log_generated_trial.py`, the CI guard workflow, the
`GeneratedManifestResetError` / `committed_high_water` / `check_not_regressed` additions and the
`repo_root` parameter in `generated_manifest.py`, the loop's 5c fail-closed try/except, the
`run_loop_cycle.py` seam rewiring (back to the in-process increment), and this file's line from
`lock_manifest.txt`. The change is additive and dormant (every guard is `if campaign.generated …`
and `if repo_root is not None …`), so the revert is mechanical and cannot affect any non-generated
campaign, sleeve, the LOCK-035 deflation math, or the gate.
