# Board Tester Report — PR #163 (PR-HYP-GEN-049)

**Role:** Group C Governance Board — Tester (independent reproduction)
**Verdict:** **PASS**
**Date:** 2026-06-15

## Subject

- **PR:** https://github.com/CharlesC63/optionsrr/pull/163 — "Generative hypothesis mode" (PR-HYP-GEN-049)
- **Branch:** `pr/hyp-gen-049` vs `main`
- **Commit SHA tested:** `874e899e662f3c7e68b9269bee0cd41acdf10f52` (PR head)
  PR commits: `ad3c227` (deterministic generative-edge admission core) → `d155e0e`
  (wire generative seam into ClaudeHypothesisAgent + loop) → `bae9c51` (hermetic
  generative suite) → `874e899` (decision record + PROGRESS).
- **Merge-base with main:** `cc2a78b` (Merge #162, gen-manifest-durability).
- **Worktree (read-only, untouched):** `/Users/charleslyding/Documents/Projects/optionsrr/worktrees/pr-hyp-gen-049`

## Scope note

This is **not** a four-metric sleeve promotion — no new sleeve with
AUC/path-IC/DSR/Sharpe to reproduce. PR-HYP-GEN-049 ships the generative-discovery
machinery (deterministic generated-edge admission core + the generative seam in the
hypothesis agent/loop). The reproduction target is therefore the **safety / invariant
test surface**: switch-off byte-identity, the column-level moratorium (incl. LIVE +
buried generated siblings), `lib/afml/gates.py` untouched, no-execution of generated
text, and the lint/contracts gates. Each is reproduced below.

## Environment fingerprint

- Python: **3.12.12** (`macOS-26.5.1-arm64`)
- numpy 1.26.4 · scipy 1.17.1 · scikit-learn 1.8.0 · lightgbm 4.6.0 · pandas 2.3.3
- pytest 8.4.2 · ruff 0.6.9 · import-linter 2.11
- Environment provisioned via `uv sync --extra dev` against the PR branch's lock
  ("Resolved 167 packages … Checked 161 packages"). Generative suite is hermetic
  (no real lake, no network, no broker); determinism is asserted *inside* the suite
  (`switch_off` byte-identity + admission-core fingerprint tests).

## 1. Switch-off byte-identical regression — PASS

`uv run pytest tests/agents/research/test_generated_hypothesis.py -q -k "switch_off"`
→ **2 passed, 47 deselected**.

Both named tests confirmed by full-name selection:
- `test_switch_off_is_curated_only_and_touches_nothing` — PASS
- `test_switch_off_empty_backlog_returns_none` — PASS

generative=False produces no cadence/registry/inventory writes and no `generated`
param key — byte-identical to the pre-PR curated-only path.

## 2. Column-level moratorium incl. LIVE generated edges — PASS

`uv run pytest tests/agents/research/test_generated_hypothesis.py -q -k
"moratorium or occupied or live_generated or buried or duplicate"`
→ **7 passed, 42 deselected**.

The three adversarial-review pins reproduced by full-name selection (all PASS):
- `test_live_generated_column_blocks_fresh_gen_id`
- `test_occupied_seeds_every_registry_entry_even_if_not_in_ids`
- `test_agent_rejects_duplicate_of_live_generated_edge`

A fresh `GEN-` id cannot reuse a **live OR buried** generated sibling's
dataset+column+op-direction.

## 3. lib/afml/gates.py untouched — PASS (EMPTY)

`git diff --stat main...HEAD -- src/optionsr/lib/afml/` → **empty output** (`[]`).
`git diff main...HEAD -- src/optionsr/lib/afml/gates.py | wc -l` → **0**.

The four-metric ship-rule constants (LOCK-027, gates.py) are bit-for-bit unmodified
by this PR. No re-litigation of the locked gate.

## 4. Full generative + research suites — PASS (exact counts)

- `uv run pytest tests/agents/research/test_generated_hypothesis.py -q`
  → **49 passed in 1.46s** (matches PR's expected ~49; file collects 49 items).
- `uv run pytest tests/agents/research/ -q`
  → **352 passed, 2 skipped in 17.12s** (matches PR's expected ~352 passed / 2 skipped).

## 5. S7-V5 no-execution — PASS

`uv run pytest ... -k "test_generated_text_is_never_executed or
test_metachar_edge_id_is_rejected_before_any_subprocess"` → **2 passed, 47 deselected**.

Generated hypothesis text is never executed, and a metachar-bearing edge id is
rejected **before any subprocess** is spawned.

## 6. Lint / contracts gates — PASS

- `uv run ruff check src/optionsr/agents/research/ tests/.../test_generated_hypothesis.py
  scripts/research/run_loop_cycle.py` → **All checks passed!** (exit 0).
- `uv run ruff format --check` on the 7 changed files → **7 files already formatted**
  (exit 0).
- `lint-imports` → **Contracts: 7 kept, 0 broken** (Three-groups isolation, strategy
  sleeve independence, signals never depend on strategy, pipeline layer isolation,
  S_FLOW_meta carve-out, labels-writer internal, dashboard read-only — all KEPT;
  291 files / 450 dependencies analyzed).
  - *Local-only artifact (documented, NOT a defect):* a bare `uv run lint-imports`
    prints "Could not find package 'optionsr'". The repo uses a `src` layout with
    `[tool.pytest.ini_options] pythonpath = ["src"]`; pytest resolves `optionsr` via
    that path (proving import health — 352 research tests import & pass), and `uv run`
    resyncs away the local `uv pip install -e .`. Running with the package resolvable
    (`PYTHONPATH=src uv run lint-imports`, exactly what CI's `uv sync --extra dev`
    provides by installing the package) yields the clean 7-kept/0-broken result above.

## Reproduced results table (claimed vs reproduced)

| # | Check | PR claim | Reproduced | Match |
|---|---|---|---|:--:|
| 1 | switch_off subset | 2 PASS | 2 passed, 47 deselected | OK |
| 2 | moratorium subset | PASS (3 named pins) | 7 passed, 42 deselected | OK |
| 3 | afml diff --stat | EMPTY | EMPTY (`[]`); gates.py 0-line diff | OK |
| 4 | generative file | ~49 passed | 49 passed | OK |
| 4 | research suite | ~352 passed / 2 skipped | 352 passed, 2 skipped | OK |
| 5 | no-execution pins | 2 PASS | 2 passed, 47 deselected | OK |
| 6 | ruff check | clean | All checks passed | OK |
| 6 | ruff format --check | clean | 7 files already formatted | OK |
| 6 | lint-imports | contracts kept | 7 kept, 0 broken | OK |

**Largest discrepancy vs claim: none.** All reproduced counts equal the PR's exact
expected counts (49; 352/2); the only "delta" is the documented local-only
`lint-imports` path quirk, which resolves to a clean pass once the package is
importable (CI condition).

## Run log paths

- Worktree (read-only): `/Users/charleslyding/Documents/Projects/optionsrr/worktrees/pr-hyp-gen-049`
- This report: `/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/board_reports/BOARD-tester-PR163.md`
- All pytest/ruff/lint-imports invocations run in-place against the worktree above; no
  artifacts written into the repo. No source files modified; no commits; no push.

## Verdict rationale

Every verification claim in the PR reproduces on a clean dev sync of the PR head:
the switch-off path is byte-identical (no writes, no `generated` param key when off),
the column-level moratorium blocks fresh `GEN-` ids that collide with live OR buried
generated siblings (adversarial-review fix holds), `lib/afml/gates.py` and the entire
`lib/afml/` tree are untouched (locked four-metric rule intact), generated text is
never executed (metachar ids rejected pre-subprocess), the full suites are green at
the exact claimed counts (49; 352/2), and ruff + import-linter contracts are clean
(7 kept, 0 broken). The lone "Could not find package" line is the documented local
src-layout artifact and passes once the package is on the path, as in CI.

**VERDICT: PASS**
