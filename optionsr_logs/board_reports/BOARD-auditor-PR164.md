# Board Report — Auditor (Group C) — PR #164

- **PR:** #164 `pr/gen-handshake-fixes` — "feat(research): arm generative hypothesis mode — handshake, anthropic extra, rejection log (PR-GEN-HANDSHAKE-FIXES)"
- **HEAD:** `b97bef2` (parent `da8fda4` = Merge #163)
- **Worktree:** `/Users/charleslyding/Documents/Projects/optionsrr/worktrees/pr-gen-handshake-fixes` (read-only)
- **Reviewer:** Auditor — AFML methodology + three-group invariants
- **Source of truth:** `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §5, §6.3; `docs/architecture/three_groups.md`; LOCK-027 (gates), LOCK-034 (charter v2)
- **Date:** 2026-06-15

## VERDICT: PASS

All AFML checks and all three-group invariants were walked. No checks skipped. Zero violations.

---

## Scope of change (6 files, +453 / −16)

```
 pyproject.toml                                     |  14 ++
 scripts/research/run_loop_cycle.py                 |   9 +-
 src/optionsr/agents/research/generated_hypothesis.py | 134 +++++++++++++++--
 src/optionsr/agents/research/hypothesis.py         |  85 ++++++++++-
 tests/agents/research/test_generated_hypothesis.py | 158 +++++++++++++++++++++
 uv.lock                                            |  69 ++++++++-
```

All source edits live in the **Devs-Runtime lane** (`src/optionsr/agents/research/**`) plus
`scripts/research/**`, `pyproject.toml`, `uv.lock`, and tests. No Quants-allow path, no
`contracts.py`, no `infra/**`, no `models/registry.yaml`.

---

## AFML checklist (manual §5, as amended by LOCK-027)

- **[✓] Four-metric gate sacrosanct (LOCK-027).** `git diff origin/main...HEAD -- src/optionsr/lib/`
  is **EMPTY**. `lib/afml/**` and `gates.py` are byte-for-byte untouched. The gate constants
  (AUC 0.55 / path-IC 0.04 / DSR 0.95 / Sharpe 1.0) remain solely in `lib/afml/gates.py`.
- **[✓] No hand-rolled gate-threshold literals in the diff.** The only `<1.0` / `0.40` hits in
  added lines are the SemVer bound on the optional SDK (`anthropic>=0.40,<1.0` in pyproject + the
  matching `uv.lock` requires-dist entry). These are package-version bounds, not metric thresholds.
  No `0.55`, no `0.04`, no `0.95`, and no gate-shaped `1.0` introduced.
- **[✓] Validation pipeline order preserved.** The handshake canonicalisation runs at the TOP of
  `validate_generated_proposal` (before the id check and the inventory lookup), so every downstream
  syntactic/substantive check operates on the canonical bare column. No CV / labelling / DSR / path-IC
  logic was touched — this PR is entirely pre-validation column normalisation, optional-dependency
  packaging, and a rejection audit log.
- **[✓] Canonicalisation correctness.** `canonicalize_trigger_column` strips ONLY the proposal's own
  `"<dataset>."` prefix; a mismatched prefix (`hvs.` on `dataset="cores"`) is left untouched and still
  rejects as `unknown_column` (test `test_canonicalize_leaves_mismatched_prefix_untouched` +
  `test_validate_rejects_mismatched_dataset_prefix`). It is idempotent
  (`test_canonicalize_is_idempotent_and_leaves_bare_unchanged`) and refuses to strip to empty (guarded
  `if bare:`). The bare name flows into `EdgeSpec(trigger_column=proposal.trigger_column)` →
  params → registry → backlog (end-to-end test asserts `gen_test_col`, no `cores.cores.gen_test_col`
  echo), so the campaign runner resolves the real lake column.
- **[✓] Repair-pass feedback is non-leaking.** The enriched `unknown_column` message lists the valid
  BARE columns for the chosen dataset (or valid datasets if the dataset is unknown). This is inventory
  metadata only — no labels, no out-of-fold predictions, no future data. No look-ahead introduced.
- **[✓] GEN- id stays regex-pinned.** `GEN_ID_RE = ^GEN-[a-z0-9][a-z0-9-]{2,63}$` is unchanged and is
  still enforced before any downstream use of the id.

## Three-group / layer-isolation checklist (manual §6.3, three_groups.md)

- **[✓] Guild allow/deny respected.** No edits under `sleeves/**`, `signals/**`, `indicators/**`,
  `feature_registry/**`, or `notebooks/research/**` (Quants), and none to `infra/**` or
  `models/registry.yaml`. Edits are Devs-Runtime (`agents/research/**`) + research scripts + platform
  packaging files.
- **[✓] New `agents → lib` import is layer-legal.** `generated_hypothesis.append_rejected_proposal`
  lazy-imports `optionsr.lib.activity_log.redact`; `hypothesis.py` already imports from
  `optionsr.lib.activity_log`. Agents → lib is allowed.
- **[✓] import-linter stays 7/7 KEPT.** `PYTHONPATH=src uv run --no-sync lint-imports` →
  "Contracts: 7 kept, 0 broken" (Three-groups isolation; strategy sleeves mutually independent; signal
  sleeves never depend on strategy sleeves; pipeline layer isolation; only S_FLOW_meta imports
  pipeline; labels writer pipeline-internal; dashboard read-only).
- **[✓] Cross-group interfaces unchanged.** `contracts.py` not touched → no `@stable_contract` change →
  no new LOCK file required and none claimed. `models/registry.yaml` untouched.

## Contract stability

- **[✓] No `contracts.py` change** ⇒ no LOCK obligation. The PR correctly references the
  PR-GEN-HANDSHAKE-FIXES work item rather than minting a spurious LOCK.

## Off-by-default / byte-identical-when-off invariant

- **[✓] Rejection log inert when unwired.** `_persist_rejection` early-returns when
  `_rejection_log_path is None` (test `test_agent_rejection_log_inert_when_unwired` confirms no file
  written). Wrapped in `try/except Exception: pass` — an audit-write failure can never take down the
  research cycle.
- **[✓] Generative path still gated on `generative=True`.** `propose()` only computes the cadence and
  calls `_try_generate` (the sole caller of `_persist_rejection`) inside `if self._generative:`. With
  the default `generative=False`, the curated path and `spec_to_params` non-generated branch are
  reached identically to pre-PR. The only `spec_to_params` diff is a cosmetic f-string line-join
  (semantically identical output).

## Zero-trading-authority / S7-V5 no-execution

- **[✓] Audit writer is a pure filesystem append.** `append_rejected_proposal` uses
  `os.open(O_WRONLY|O_CREAT|O_APPEND)` + `fcntl.flock` (advisory lock) + `os.write` + `os.fsync` —
  the same durability discipline as `lib.activity_log`. No `subprocess`, `eval`, `exec`, `os.system`,
  `popen`, or `shell=True` anywhere in the added lines (grep of `^+` lines returns NONE).
- **[✓] Secret-leak guard.** The full record is passed through `redact()` before the write. `redact`
  value-scrubs every string for secret-shaped substrings (`sk-`, `Bearer`, `AKIA`, `token=`, …)
  independent of key name, so model-authored `raw`/`detail` text cannot leak a secret-shaped value
  (test `test_append_rejected_proposal_is_append_only_and_redacts` confirms `sk-ant-…` is scrubbed).
  The writer defensively falls back to the unredacted record only if `redact` ever returns a non-dict
  (it cannot for a dict input — recursion preserves the dict), which is a belt-and-suspenders branch.

## anthropic optional-extra packaging

- **[✓] Optional, not core.** `anthropic` appears only in the `[project.optional-dependencies] research`
  extra (and the matching `uv.lock` `extra == 'research'` marker). It is NOT in core
  `[project.dependencies]`. `provides-extras = ["dev", "research"]`.
- **[✓] httpx pin unchanged.** uv.lock still resolves `httpx == 0.27.2`; the spec stays
  `httpx>=0.27,<0.28`. anthropic 0.109.1 + its transitive deps (anyio, distro, docstring-parser, jiter,
  pydantic, sniffio, typing-extensions) resolved cleanly under the data-stack httpx cap. The CI
  hermetic suites stub the client, so the SDK stays optional at test time.

## Tests

- `PYTHONPATH=src uv run --no-sync python -m pytest tests/agents/research/test_generated_hypothesis.py -q`
  → **62 passed**. New coverage exercises: own-prefix strip, idempotency, mismatched-prefix rejection,
  admit-with-bare-column, enriched feedback, prompt instructs bare column, full-payload audit write,
  append-only + redaction, substantive/malformed-json persistence, and the unwired-inert path.

## Violations

None.

## Required fixes

None — PASS as-is on the Auditor lane. Merge still requires Tester PASS (re-run four ship-rule metrics
on a clean clone) and Risk-Reviewer PASS.

---

*Read-only audit. No source modified, no commits pushed, no PR merged.*
