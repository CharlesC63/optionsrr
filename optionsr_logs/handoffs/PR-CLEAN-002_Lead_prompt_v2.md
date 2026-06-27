# PR-CLEAN-002 — Lead prompt v2 (market_state_producer PARK)

**Status**: Supersedes the 2026-06-25 draft (which was authored against `main@ba6e973` and bundled 5 unrelated edits). Repo has since advanced through M1.0–M1.3 + PR-CI-FIX-001. This v2 is **narrowly scoped to the market_state_producer PARK only**, against current HEAD.

---

## §0 — Authority & non-negotiables

1. **No commit by the agent.** Agent prepares the working tree; operator commits at terminal.
2. **No write into `optionsr_logs/decisions/**`** — operator-only per D40. LOCK-046 already documents `data/market_state_producer.py (parked) — not imported, modified, or extended`. This PR makes that documented reality literal.
3. **No banned 8-letter word** in code, comments, or commit message. Use "advancement gate" / "LOCK-N gate". `.claude/hooks/ship-rule-check.sh` enforces.
4. **No AI attribution.** No `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`. Commit message is operator-authored.
5. **GPG signing BROKEN** — operator uses `-c commit.gpgSign=false` on the commit.

---

## §1 — Branch & base

| Field | Value |
|---|---|
| Branch name | `pr/clean-002-market-state-producer-park` |
| Base | `main` @ `8eecc31` (verify: `git log --oneline -1` shows `8eecc31 PR-REGIME-001: regime feature surface (LOCK-046) (#177)`) |
| PR title | `PR-CLEAN-002: park market_state_producer per LOCK-046` |
| Estimated diff | 3 file moves + 1 docstring edit (1–3 lines) |

---

## §2 — Scope (one concept only)

Park `src/optionsr/data/market_state_producer.py` and its two test files per OD-A/D reconciliation and LOCK-046 §"Out of scope" line:

> `data/market_state_producer.py` (parked) — not imported, modified, or extended.

The module currently has **zero live importers in production code** (verified via `grep -rln "market_state_producer" src/`). The only production-tree reference is a docstring phrase in `src/optionsr/sims/zero_dte_study/regime.py` line 56 ("matching the `market_state_producer` convention"), which is descriptive text only — not an import.

### Files moved (git mv preserves history)

| From | To |
|---|---|
| `src/optionsr/data/market_state_producer.py` | `optionsr_logs/handoffs/parked/market_state_producer.py` |
| `tests/data/test_market_state_producer.py` | `optionsr_logs/handoffs/parked/test_market_state_producer.py` |
| `tests/integration/test_market_state_producer_live.py` | `optionsr_logs/handoffs/parked/test_market_state_producer_live.py` |

### Files edited (1 file, ≤3 lines)

| File | Edit |
|---|---|
| `src/optionsr/sims/zero_dte_study/regime.py` line 56 | Rephrase docstring to remove `market_state_producer` reference. Current: `…sqrt(252)), matching the \`\`market_state_producer\`\` convention.` Proposed: `…sqrt(252)), matching the LOCK-010 sqrt(252) realized-vol convention.` (Cite the LOCK directly instead of the parked module.) |

### What this PR does NOT do

- Does **not** edit `optionsr_logs/decisions/**` (operator-only).
- Does **not** edit any LOCK file.
- Does **not** touch `scripts/backfill_massive*.py` (those were in the v1 draft; out of scope here — handle in a separate hygiene PR if needed).
- Does **not** delete the parked file (preserved for forensic reference; lives under `optionsr_logs/handoffs/parked/`).
- Does **not** touch `feature_registry/` (LOCK-046 already swapped the feature card).

---

## §3 — Pre-flight verification (operator runs before starting)

```sh
cd ~/Documents/Projects/optionsrr
git checkout main
git pull --ff-only
git log --oneline -1 | grep -q "8eecc31" || echo "STOP: main not at 8eecc31"
git status --short | grep -E "^[^?]" && echo "STOP: working tree dirty (committed changes pending)" || echo "OK: working tree clean of tracked changes"
grep -rln market_state_producer src/ scripts/ 2>/dev/null | grep -v __pycache__
```

Expected from the grep:
- `src/optionsr/data/market_state_producer.py` (the file itself)
- `src/optionsr/sims/zero_dte_study/regime.py` (docstring reference only)

If anything else appears, **stop** and surface — the importer footprint changed since this prompt was written.

---

## §4 — Agent execution (Claude Code performs these steps in order)

### Step 1: Create branch
```sh
git checkout -b pr/clean-002-market-state-producer-park
```

### Step 2: Create parked directory
```sh
mkdir -p optionsr_logs/handoffs/parked
```

### Step 3: Move producer + tests with git mv (preserves history)
```sh
git mv src/optionsr/data/market_state_producer.py optionsr_logs/handoffs/parked/market_state_producer.py
git mv tests/data/test_market_state_producer.py optionsr_logs/handoffs/parked/test_market_state_producer.py
git mv tests/integration/test_market_state_producer_live.py optionsr_logs/handoffs/parked/test_market_state_producer_live.py
```

### Step 4: Rewrite docstring reference in regime.py line 56
Locate the line (currently inside a docstring; not a runtime expression):
```python
    sqrt(252)), matching the ``market_state_producer`` convention."""
```
Replace with:
```python
    sqrt(252)), matching the LOCK-010 sqrt(252) realized-vol convention."""
```

Use the K45 FOUR-PROBE RULE to verify the edit:
1. `grep -n "market_state_producer" src/optionsr/sims/zero_dte_study/regime.py` — should return nothing
2. `grep -n "LOCK-010 sqrt(252)" src/optionsr/sims/zero_dte_study/regime.py` — should return the new line
3. `python -c "import ast; ast.parse(open('src/optionsr/sims/zero_dte_study/regime.py').read())"` — should exit 0 (file still parses)
4. `grep -rln market_state_producer src/ scripts/ 2>/dev/null | grep -v __pycache__` — should return nothing (zero live references in production tree)

### Step 5: Verify no broken imports in production tree
```sh
grep -rln "market_state_producer\|build_market_state" src/ scripts/ 2>/dev/null | grep -v __pycache__
```
**Expected: zero output.** If any line appears, stop and surface.

### Step 6: Verify the parked tests aren't collected by pytest
The parked tests now live outside `tests/` so pytest's default collection (rootdir-based) will skip them. Confirm:
```sh
cd ~/Documents/Projects/optionsrr
uv run pytest --collect-only -q 2>&1 | grep -i market_state_producer
```
**Expected: zero output.** If pytest still finds them, check `pyproject.toml` / `pytest.ini` for explicit `testpaths` or `--rootdir` overrides — then surface for operator decision (likely needs an additional `[tool.pytest.ini_options] testpaths` adjustment).

### Step 7: Run import_linter locally
```sh
uv run lint-imports
```
**Expected: exit 0.** The move doesn't break LOCK-007 because the parked module is no longer in `src/`; the importer that referenced it via docstring is now reference-free.

### Step 8: Run pytest locally (smoke)
```sh
uv run pytest -x --timeout=60 2>&1 | tail -30
```
**Expected: green.** Verify no test names referencing `market_state_producer` appear in the summary (they shouldn't be collected).

### Step 9: Stage and verify the diff
```sh
git status
git diff --stat
git diff HEAD -- src/optionsr/sims/zero_dte_study/regime.py
```
Expected diff:
- 3 file renames (R100) under `optionsr_logs/handoffs/parked/`
- 1 modification to `src/optionsr/sims/zero_dte_study/regime.py` (single docstring line)

### Step 10: Hand off to operator
**Do NOT commit.** Output the proposed commit message to stdout for operator review:

```
PR-CLEAN-002: park market_state_producer per LOCK-046

LOCK-046 §"Out of scope" documents data/market_state_producer.py as parked
and not imported, modified, or extended. This PR makes that documented
reality literal by moving the module and its two test files to
optionsr_logs/handoffs/parked/ via git mv (history preserved).

The module had zero live importers in production code at HEAD 8eecc31.
The sole production-tree reference was a docstring phrase in
src/optionsr/sims/zero_dte_study/regime.py line 56; rephrased to cite
LOCK-010 directly.

Files moved (git mv, R100):
  src/optionsr/data/market_state_producer.py
    -> optionsr_logs/handoffs/parked/market_state_producer.py
  tests/data/test_market_state_producer.py
    -> optionsr_logs/handoffs/parked/test_market_state_producer.py
  tests/integration/test_market_state_producer_live.py
    -> optionsr_logs/handoffs/parked/test_market_state_producer_live.py

Files modified:
  src/optionsr/sims/zero_dte_study/regime.py (1 line, docstring only)

Verification (K45 FOUR-PROBE RULE):
  - grep -rln market_state_producer src/ scripts/ -> zero matches
  - pytest --collect-only -> parked tests not collected
  - lint-imports -> exit 0
  - pytest -x -> green

Closes OD-A/D reconciliation overhang.
```

---

## §5 — Operator commit (terminal)

After agent finishes and surfaces the prepared tree:

```sh
cd ~/Documents/Projects/optionsrr
git status
git diff --stat
# review the diff
git -c commit.gpgSign=false commit -a -F /tmp/pr_clean_002_msg.txt
git push -u origin pr/clean-002-market-state-producer-park
gh pr create --base main --head pr/clean-002-market-state-producer-park \
  --title "PR-CLEAN-002: park market_state_producer per LOCK-046" \
  --body-file /tmp/pr_clean_002_msg.txt
```

(Where `/tmp/pr_clean_002_msg.txt` is the commit message from Step 10 above, written by the agent to `/tmp/` since the agent cannot write to the repo root.)

---

## §6 — CI expectations

| Workflow | Expected result | Why |
|---|---|---|
| autonomy_test_label_guard | SUCCESS | No autonomy label changes |
| contract-compat | SUCCESS (skip step 9) | No `contracts.py` diff |
| evidence_chain | SUCCESS | No evidence-chain artifacts |
| generated_trial_manifest_guard | SUCCESS | No trial-manifest changes |
| guild_hook | SUCCESS | Not touching guild-relevant paths |
| import_linter | SUCCESS | Module removed from `src/`; no new contracts violated |
| lock_integrity | SUCCESS | No LOCK files touched |
| per_ticker_guard | SUCCESS | No per-ticker artifacts |
| pytest | SUCCESS | Parked tests not collected; remaining tests unaffected |
| quant-write-scope | SUCCESS | Touches `optionsr_logs/handoffs/parked/` (handoffs is operator-write but not LOCK-protected; verify by reading `.github/workflows/quant-write-scope.yml`) |
| registry_guard | SUCCESS | No `feature_registry/` changes |
| secret_scan | SUCCESS | No new secrets |
| ship-rule | SUCCESS | No banned word in diff or commit message |
| trial_manifest_guard | SUCCESS | No trial-manifest paths touched |
| universe_lock | SUCCESS | No universe-relevant changes |

**Risk flag: `quant-write-scope`** — confirm `optionsr_logs/handoffs/parked/` is writeable by Lead-Platform per the workflow's allowlist before pushing. If not, the alternative target is `src/optionsr/_parked/market_state_producer.py` (still under `src/` but outside the LOCK-007 DAG) — surface for operator decision.

---

## §7 — fugu R1 audit handoff

Once CI is green on the PR, the operator hands off to fugu for R1 audit with this prompt:

> Audit PR-CLEAN-002 (commit SHA: <ACTUAL_SHA>) against the following invariants:
> 1. LOCK-046 §"Out of scope" parked-status realized: producer + tests no longer in `src/` or `tests/`.
> 2. No live importer of `market_state_producer` or `build_market_state` remains in production tree (`src/`, `scripts/`).
> 3. Docstring edit in `regime.py` is non-functional (no runtime behavior change).
> 4. `git mv` preserved history (R100 in `git diff --stat -M`).
> 5. No edits into `optionsr_logs/decisions/**`.
> 6. No banned 8-letter word in diff or commit message.
> 7. CI 15/15 green at <ACTUAL_SHA>.
>
> Return verdict: PASS / R1-BLOCK / R1-CONCERN.

Path 2a (Lead builds, fugu audits) — matches established pattern. Path 2b (fugu-as-builder) reserved for M1.4 per DEC-047.

---

## §8 — Success criteria

1. PR merges to main with squash strategy (`gh pr merge <num> --squash --delete-branch`)
2. `grep -rln market_state_producer src/` returns zero matches on main
3. LOCK-046 §"Out of scope" claim becomes literally true at the filesystem level
4. M1.4 dispatch is unblocked (no more OD-A/D overhang on the agenda)

---

## Notes for the agent

- **You cannot write to `~/Documents/Projects/optionsrr/` from a sandbox bash session.** Use `pc files write` to drop the commit-message file to `/tmp/`, then surface the full prepared tree state for the operator. All actual `git` commands run via `pc bash` against the local repo.
- **Use K45 FOUR-PROBE RULE at every verification step.** Pay particular attention to Step 4 probe 4 and Step 5.
- **Use K46 dual-lens at build phase.** This PR's only architectural risk is the production-tree docstring reference; verify both build-perspective ("does the docstring still make sense?") and boundary-perspective ("does any import path actually break?").
- **Do not bundle other concerns.** If you notice the 31 untracked root files, the masterplan path desyncs from the v1 prompt, or anything else — surface them but do not touch them in this PR. They belong in PR-HYGIENE-001 / PR-DOC-001 / future PRs.
- **The 2026-06-25 v1 prompt (`PR-CLEAN-002_Lead_prompt.md` at repo root) is OBSOLETE.** Ignore it. This v2 supersedes.
