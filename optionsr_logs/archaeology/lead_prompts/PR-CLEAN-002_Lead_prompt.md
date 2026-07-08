# PR-CLEAN-002 — Lead prompt (M0.2 doctrine + writer hygiene)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Branch:** `pr/clean-002-writer-and-doctrine-hygiene` (off `main` @ `ba6e973`)
**Lead role:** Lead-Platform (per CLAUDE.md §"Authority & write_scope" → LOCK-040 §D4 operator-only path list; all `optionsr_logs/decisions/**` writes are operator-only and excluded from this PR's scope)
**Estimated diff size:** ~50–120 lines across ~8–12 files; pure hygiene PR. No new logic, no new tests beyond doctrine-path corrections.
**Predecessor:** PR-CLEAN-001 (hygiene; merged in Wave α at `ba6e973`)
**Successor:** PR-CI-BASELINE-001 (M0.3; greens the 4 red workflows)
**Master Plan deltas resolved by this PR:** Δ1 (3-Massive-writer disposition), Δ2 (market_state_producer.py PARK per D2), Δ3 (doctrine path desync to actual code paths), Δ5 (K32 K-debt close-out).

---

## §0 — Authority & non-negotiables

1. **No commit by the agent.** All commits in this PR are produced by the operator at the terminal (per project standing rule). The agent's deliverable is a fully prepared working tree + a PR description draft, ready for `git add -A && git commit -m … && gh pr create`.
2. **No write into `optionsr_logs/decisions/**`.** That path is operator-only per LOCK-040 §D4. Any decision-record updates referenced below are **proposed as text fragments in the PR description**, not edited into LOCK files by this PR. The operator commits LOCK edits in the §21 first commit batch (task #21), not here.
3. **No edit into `lib/afml/gates.py`.** Per LOCK-027 §7 single-canonical-helper rule. This PR does not touch the gate.
4. **No banned 8-letter word in code, comments, or commit message.** Use "advancement gate" / "LOCK-N gate". The `.claude/hooks/ship-rule-check.sh` enforces this at commit time.
5. **No AI attribution.** No `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`, no equivalent. Commit message is operator-authored.
6. **CI must pass on this PR before M0.3 starts.** This PR is sequenced *before* PR-CI-BASELINE-001 because PR-CLEAN-002 introduces the doctrine path corrections that several allowlist tests in M0.3 depend on. If a workflow that PR-CI-BASELINE-001 is meant to green also fails on this PR for an unrelated reason, **stop and surface** — do not modify the workflow file inside this PR.

---

## §1 — Scope (what this PR changes)

Five small, independent, file-scoped edits. Treated as one PR because each is one-line-to-one-paragraph in size, and bundling them keeps the M0 git history tight. They are listed in dependency order.

| # | Edit | Files | Risk |
|---|------|-------|------|
| 1.1 | Retire stale Massive writer `scripts/backfill_massive_lake.py` (mark deprecated; no delete) | `scripts/backfill_massive_lake.py` (1 file) | LOW — no production caller |
| 1.2 | Add doctrine banner to `scripts/backfill_massive.py` noting it writes the old `optionsrr-data-569016464204` carve-out, not the bars-lake | `scripts/backfill_massive.py` (1 file) | LOW |
| 1.3 | PARK `src/optionsr/data/market_state_producer.py` → rename to `_dormant_market_state_producer.py`; update 4 importers; preserve git history with `git mv` | `src/optionsr/data/_dormant_market_state_producer.py` (renamed), `src/optionsr/sims/zero_dte_study/regime.py` (docstring), `tests/integration/test_market_state_producer_live.py` (import path), `tests/data/test_market_state_producer.py` (import path) | MEDIUM — touches tests; see §3 |
| 1.4 | Doctrine path desync — amend `docs/master_plan/MASTER_PLAN_v2.md` D33 path + amend `LOCK-040_amendment_001_research_governance.md` paths to match actual code tree | `docs/master_plan/MASTER_PLAN_v2.md` (1 line), `optionsr_logs/decisions/LOCK-040_amendment_001_research_governance.md` (3 paths) | **OPERATOR-ONLY EDITS** — the agent stages the diff as a PR-description fragment for operator paste; agent does **not** commit these files |
| 1.5 | K32 K-debt closeout — append closing paragraph to `optionsr_logs/k_debt.md` under K32 stating path desync resolved by 1.4 | `optionsr_logs/k_debt.md` (~5 lines appended) | **OPERATOR-ONLY EDIT** — same handling as 1.4 |

**Edits 1.1, 1.2, 1.3 ⇒ agent commits these via PR-CLEAN-002. Edits 1.4, 1.5 ⇒ operator commits separately in the §21 first commit batch.** This is reflected in §6 below.

---

## §2 — Edit 1.1 — Retire `scripts/backfill_massive_lake.py`

**Current state (verified on Mac):** writes to `data/cache/massive_lake/historical/{TICKER}/day_aggs/...` — a local-only hardcoded path. Last modified 2026-06-23. The actual operator workflow has migrated to `backfill_massive_bars.py` (S3 bars-lake bucket, operator-gated).

**Action.** Prepend a deprecation banner at the top of the file (after the existing module docstring's closing `"""`) and exit non-zero if invoked without `--allow-legacy`:

```python
# === DEPRECATED by PR-CLEAN-002 (M0.2) ===
#
# This script writes to a local hardcoded path (data/cache/massive_lake/...)
# and is no longer the operator's bulk-write tool. Use:
#
#   scripts/backfill_massive_bars.py --incremental --yes
#
# for daily top-ups (operator-gated bars-lake bucket per
# config/massive_bars_lake.yaml). The S3 carve-out path written by
# scripts/backfill_massive.py is independently maintained as historical
# archive only (see banner in that file).
#
# Invoking this script without --allow-legacy exits non-zero.
# =========================================

import sys as _sys
if "--allow-legacy" not in _sys.argv:
    print(
        "scripts/backfill_massive_lake.py is DEPRECATED by PR-CLEAN-002. "
        "Use scripts/backfill_massive_bars.py for top-ups. "
        "Re-run with --allow-legacy to bypass (not recommended).",
        file=_sys.stderr,
    )
    _sys.exit(2)
# === end PR-CLEAN-002 deprecation guard ===
```

Insert this block immediately after the existing module-level docstring and before the first non-docstring import. Strip `--allow-legacy` from `sys.argv` if present, so downstream argparse does not error on the unknown flag.

**No content delete.** The actual backfill logic remains intact (rollback path = remove the guard).

**Acceptance.**
- Running `.venv/bin/python scripts/backfill_massive_lake.py --start 2026-01 --end 2026-06` exits with code 2 and prints the deprecation message to stderr.
- Running with `--allow-legacy` appended proceeds as before (regression test optional; if added, gate on `--allow-legacy` smoke not real S3 traffic).

---

## §3 — Edit 1.2 — Banner on `scripts/backfill_massive.py`

**Current state (verified):** writes to `s3://optionsrr-data-569016464204/historical/massive/` — the pre-bars-lake carve-out bucket. Last modified 2026-05-21. Production-readable for backwards compatibility; not the M1.1 top-up tool.

**Action.** Append a one-paragraph banner inside the existing module docstring, immediately after the `Key layout within the Massive bucket::` block (line ~5, before line 6 of the current file). Do **not** add a runtime guard. The script remains callable for historical-archive backfills (operator may need to re-run for the legacy bucket).

Banner text:

```
.. note::

   This script writes to the legacy ``optionsrr-data-569016464204``
   carve-out bucket. It is **not** the M1.1 top-up tool. For daily
   top-ups to the bars-lake bucket, use
   ``scripts/backfill_massive_bars.py --incremental --yes``
   (per LOCK-044 §(a) when ratified; per PR-MASSIVE-TOPUP-001 in flight).
   PR-CLEAN-002 added this banner; no runtime behavior changes.
```

**Acceptance.** `grep -n "legacy" scripts/backfill_massive.py` returns the banner line. Module is still importable.

---

## §4 — Edit 1.3 — PARK `market_state_producer.py`

**Operator decision D2 (rescope-v2):** PARK. The file's purpose was to produce live market state against live ORATS endpoints. The reconciled substrate is EOD-only (Massive stocks + indices historical + ORATS bulk EOD). There is nothing operational for this producer to drive. Per the operator's standing terminology, **PARK** = preserved on disk, importable for historical test fidelity, but flagged at the filename level so neither the regime service (M1.3) nor the L6 monitor (M2.6) accidentally takes a dependency on it.

**Action.** Five steps, in order:

1. `git mv src/optionsr/data/market_state_producer.py src/optionsr/data/_dormant_market_state_producer.py` (leading underscore = private-by-convention; the `_dormant_` prefix communicates intent).
2. Prepend a banner comment at the top of `_dormant_market_state_producer.py`:

   ```python
   # === PARKED by PR-CLEAN-002 (M0.2, operator decision D2 in
   # rescope-v2) ===
   #
   # Purpose: produced live market state against live ORATS endpoints.
   # The current substrate is EOD-only (Massive historical + ORATS
   # bulk EOD); there is nothing operational for this module to
   # produce. PARK status preserves the code for test fidelity and
   # historical reproduction; the file is NOT a current dependency
   # of agents/regime/state.json (M1.3) nor of L6 monitor (M2.6).
   #
   # To re-activate: rename back, re-wire importers, and lift the
   # __all__ = [] line below.
   # =================================================================

   __all__ = []  # PARK signal — exports nothing
   ```

3. Update the four importers to the new module name:

   | Importer | Edit |
   |----------|------|
   | `src/optionsr/sims/zero_dte_study/regime.py` line 56 docstring | `market_state_producer` → `_dormant_market_state_producer` |
   | `tests/integration/test_market_state_producer_live.py` line 42 | `from optionsr.data.market_state_producer import build_market_state` → `from optionsr.data._dormant_market_state_producer import build_market_state` |
   | `tests/data/test_market_state_producer.py` lines 31–32 | `from optionsr.data import market_state_producer as _msp_mod` and `from optionsr.data.market_state_produc…` → `_dormant_market_state_producer` |
   | `src/optionsr/data/__init__.py` if it re-exports `market_state_producer` (verify before edit) | Update or remove the re-export line |

4. **Do NOT rename the test files.** `tests/data/test_market_state_producer.py` and `tests/integration/test_market_state_producer_live.py` keep their filenames. The test discovery still works on the underlying module via the new import path. Renaming the test files would change the CI test ID surface and risks invalidating the lock-pinned `pytest_collect.lock` (if present).

5. Verify with `grep -rn "market_state_producer" src/ tests/ scripts/ 2>/dev/null` — every match should now show `_dormant_market_state_producer` except (a) the parked file's banner comment and (b) the literal `sleeve="market_state_producer"` string at line 635 of the parked file (that string is a historical sleeve identifier embedded in a log message; do not edit string literals).

**Acceptance.**
- `python -c "from optionsr.data import _dormant_market_state_producer"` succeeds.
- `python -c "from optionsr.data import market_state_producer"` fails with `ImportError`.
- `pytest tests/data/test_market_state_producer.py tests/integration/test_market_state_producer_live.py --collect-only` finds the tests under their new import paths.
- The 4-workflow CI baseline (which PR-CI-BASELINE-001 will green) is **not regressed** by this PR — i.e. the count of failing workflows on this branch is ≤ the count on `main @ ba6e973`.

---

## §5 — Edit 1.4 — Doctrine path desync (PR-description fragment, operator commits)

**The agent does not commit these edits.** They are inscribed by the operator in the §21 first commit batch (task #21, Δ3 + Δ5). The PR description carries the exact edit text so the operator can apply them in one paste.

### 1.4.a — `docs/master_plan/MASTER_PLAN_v2.md` line 2390

Current text (verified):

> `| D33 | `query_intrinio` is the sole read interface for the Intrinio lake; the advancement gate rejects strategies that import `query_intrinio` inside `src/optionsr/ladder/`. | LOCK-043 §Q | new (LOCK-043) |`

Replacement text:

> `| D33 | `query_intrinio` was the sole read interface for the Intrinio lake; with LOCK-043 PAUSED (Intrinio parked indefinitely per rescope-v2 D1) D33 is dormant. When LOCK-043 is unpaused, the gate will reject strategies that import `query_intrinio` inside `src/optionsr/agents/broker/` (corrected from the original `src/optionsr/ladder/` path — the broker directory is the actual ladder location per the LOCK-040 §A authority map). | LOCK-043 §Q (PAUSED) | dormant |`

Rationale: (i) D33 is bound to LOCK-043 which is PAUSED by rescope-v2 D1; (ii) the path `src/optionsr/ladder/` does not exist — the real path is `src/optionsr/agents/broker/`.

### 1.4.b — `optionsr_logs/decisions/LOCK-040_amendment_001_research_governance.md` line 46

Current text (verified):

> `Every strategy submitted by any quant must register a **hypothesis file** at `src/optionsr/agents/strategies/<strategy_id>/hypothesis.md` **before any backtest result is computed**.`

Replacement text:

> `Every strategy submitted by any quant must register a **hypothesis file** at `src/optionsr/strategies/<strategy_id>/hypothesis.md` **before any backtest result is computed**.`

Rationale: actual directory on disk is `src/optionsr/strategies/`, not `src/optionsr/agents/strategies/`.

### 1.4.c — same file lines 104 and 148

Current text:

> Line 104: `src/optionsr/research/indicators/`
> Line 148: `the indicator file moves from `private_indicators/` to `src/optionsr/research/indicators/<name>_v1.py``

Replacement text:

> Line 104: `src/optionsr/indicators/`
> Line 148: `the indicator file moves from `private_indicators/` to `src/optionsr/indicators/<name>_v1.py``

Rationale: actual directory on disk is `src/optionsr/indicators/`, not `src/optionsr/research/indicators/`.

### 1.4.d — same file line 120

Current text:

> `A quant may invent a strategy-private transformation that lives only in their strategy folder (`src/optionsr/agents/strategies/<id>/private_indicators/`).`

Replacement text:

> `A quant may invent a strategy-private transformation that lives only in their strategy folder (`src/optionsr/strategies/<id>/private_indicators/`).`

Rationale: same as 1.4.b.

**Operator inscription note.** Edits 1.4.a–1.4.d may be applied as a single commit `doctrine: align paths to actual code tree (Δ3)` in the §21 first commit batch. Master Plan §14.5 status-log entry should reference both this PR (`PR-CLEAN-002 §5`) and the rescope-v2 D2 decision as authority.

---

## §6 — Edit 1.5 — K32 closeout (PR-description fragment, operator commits)

**Current K32 (verified to exist in `optionsr_logs/k_debt.md` per Master Plan v2 §13 K-debt table reference — confirm path on Mac if file is missing from listing).** K32 = "doctrine path desync flagged but unresolved; LOCK-040-am-1 and Master Plan D33 cite non-existent directories `src/optionsr/ladder/`, `src/optionsr/research/indicators/`, `src/optionsr/agents/strategies/`."

**Append text (operator commits):**

```markdown
### K32 closeout (2026-06-25)

Resolved by PR-CLEAN-002 §5 (M0.2). Master Plan v2 D33 path corrected from
`src/optionsr/ladder/` to `src/optionsr/agents/broker/`. LOCK-040-am-1 paths
corrected from `src/optionsr/research/indicators/` to `src/optionsr/indicators/`
and from `src/optionsr/agents/strategies/` to `src/optionsr/strategies/`.

The choice to amend doctrine to match code (rather than move code to match
doctrine) was made under rescope-v2 — the diff is ~5 lines across 2 files
vs. ~thousands of lines of code moves + grep churn. Authority: 3-way
reconciliation memo §9 (RED-fix #3).

K32 → CLOSED.
```

If `optionsr_logs/k_debt.md` does not exist yet on Mac, this paragraph is moved to a new section in `OptionsRR_MasterPlan_Deltas_2026-06-25.md` under Δ5; the operator will surface the correct destination at inscription time.

---

## §7 — Non-edits (explicit out-of-scope)

The following are intentionally **not** in PR-CLEAN-002:

1. **No edits to `scripts/backfill_massive_bars.py`.** That file is the M1.1 top-up tool; PR-MASSIVE-TOPUP-001 (task #24) is its PR.
2. **No CI workflow file edits.** Those land in PR-CI-BASELINE-001 (task #23).
3. **No edits to `lib/afml/gates.py`.** LOCK-027 §7 prohibition.
4. **No edits to `optionsr_logs/decisions/**`.** Operator-only path; the operator inscribes 1.4 + 1.5 in the §21 batch.
5. **No edits to ORATS code (`src/optionsr/data/orats*.py` or `src/optionsr/data/query_orats.py`).** Those land in PR-ORATS-LIB-001 (M1.4, task #27).
6. **No edits to regime code (`src/optionsr/agents/regime.py` or any future `src/optionsr/agents/regime/`).** Those land in PR-REGIME-001 (M1.3, task #26).
7. **No new tests.** This is a hygiene PR; existing tests must still pass with the new import paths after Edit 1.3.

---

## §8 — Diff manifest (what the working tree looks like before commit)

After agent work completes, `git status` shows:

```
On branch pr/clean-002-writer-and-doctrine-hygiene
Changes to be committed:
  modified:   scripts/backfill_massive_lake.py        (Edit 1.1, ~25 lines)
  modified:   scripts/backfill_massive.py             (Edit 1.2, ~10 lines)
  renamed:    src/optionsr/data/market_state_producer.py -> src/optionsr/data/_dormant_market_state_producer.py  (Edit 1.3)
  modified:   src/optionsr/data/_dormant_market_state_producer.py  (banner + __all__=[], ~15 lines)
  modified:   src/optionsr/sims/zero_dte_study/regime.py           (docstring, 1 line)
  modified:   tests/integration/test_market_state_producer_live.py (import path, 1 line)
  modified:   tests/data/test_market_state_producer.py             (import paths, 2 lines)
  modified:   src/optionsr/data/__init__.py                        (if re-export exists, 0–1 lines)
```

Total: 8 files changed, ~55 lines net of new content (banners are most of the line count).

---

## §9 — Operator commit instructions (after agent hands back)

```bash
cd ~/Documents/Projects/optionsrr
git checkout -b pr/clean-002-writer-and-doctrine-hygiene
# (agent's tree is already on this branch)
git status                              # verify §8 manifest matches
.venv/bin/pytest tests/data/test_market_state_producer.py \
                 tests/integration/test_market_state_producer_live.py \
                 --collect-only          # verify Edit 1.3 import path
.venv/bin/python scripts/backfill_massive_lake.py --start 2026-01 --end 2026-06
                                          # should exit 2 + deprecation message
git add -A
git commit -m "pr(clean-002): writer + market-state-producer hygiene; doctrine path desync flagged (M0.2)"
git push -u origin pr/clean-002-writer-and-doctrine-hygiene
gh pr create --title "PR-CLEAN-002 — writer & doctrine hygiene (M0.2)" \
             --body "$(cat /Users/charleslyding/Documents/Projects/optionsrr/PR-CLEAN-002_PR_description.md)"
# After PR merges:
# (separate commit, §21 first commit batch)
# Apply §5 + §6 edits manually; commit as:
git commit -m "doctrine(paths): align Master Plan D33 + LOCK-040-am-1 to actual code tree (Δ3, Δ5)"
```

---

## §10 — Acceptance gate (Lead-Platform self-check before opening PR)

- [ ] `git status` matches §8 manifest exactly (8 files, no extras).
- [ ] `grep -rn "market_state_producer" src/ tests/ scripts/` shows only the dormant-prefixed name plus the line-635 sleeve string literal.
- [ ] `.venv/bin/python -c "from optionsr.data import _dormant_market_state_producer"` succeeds.
- [ ] `.venv/bin/python -c "from optionsr.data import market_state_producer"` raises `ImportError`.
- [ ] `.venv/bin/python scripts/backfill_massive_lake.py --start 2026-01 --end 2026-06` exits 2.
- [ ] `.venv/bin/python scripts/backfill_massive_lake.py --start 2026-01 --end 2026-06 --allow-legacy` proceeds (smoke only — kill before real S3 traffic).
- [ ] No commit message references the banned 8-letter word.
- [ ] No commit message contains AI attribution.
- [ ] Working tree has zero `optionsr_logs/**` modifications — those are §5 + §6 operator-commits.
- [ ] CI on branch shows the same failing-workflow set as `main @ ba6e973`, ±0 (this PR is hygiene; PR-CI-BASELINE-001 fixes the 4 reds, not this one).

---

## §11 — Master Plan deltas resolved

| Delta | Surface | Resolution |
|-------|---------|------------|
| Δ1 | 3-Massive-writer disposition | `backfill_massive.py` banner-only (legacy); `backfill_massive_bars.py` untouched (M1.1 tool); `backfill_massive_lake.py` runtime-deprecated |
| Δ2 | market_state_producer.py PARK per operator D2 | renamed → `_dormant_market_state_producer.py`, banner + `__all__ = []`, 4 importers updated |
| Δ3 | Doctrine path desync | PR description fragment for operator: 4 path corrections across Master Plan D33 + LOCK-040-am-1 |
| Δ5 | K32 K-debt closeout | Append to `optionsr_logs/k_debt.md` (or Master Plan Deltas if not yet created); operator commits |

Δ4 (§7.PIVOT closed), Δ6–Δ8 (D38/D39/D40), Δ9 (K30–K39), Δ10 (§14.5 commit), Δ11 (LOCK-043 reconcile), Δ12/13 (YAML owner) are all operator-only commits in the §21 first batch — out of scope here.

---

**End of Lead prompt. Agent reads this, executes §2–§4 edits, leaves §5 + §6 as PR-description fragments for the operator. Operator runs §9 to ship.**
