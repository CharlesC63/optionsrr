# PR-Strategy-005-unhold — Lead-Strategy Prompt

**Branch:** `feat/strategy-005-unhold`
**Lock ID:** N/A (un-hold, not a numbered LOCK)
**Type:** Strategy un-hold + drift-patch
**Memo refs:** `PHASE9_reconciliation_memo.md §4` (Board-approved 2026-05-24 09:07 EDT, D1-D7)
**Card source:** `/home/user/workspace/feature_registry/feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` (zip card, 105 lines — selectively import per memo §5 Option C)
**Existing on-hold handoff (TO PATCH IN PLACE, NOT REPLACE):** `optionsr_logs/handoffs/Strategy_005_VRP-IC-Index_Lead-Strategy_prompt.md`
**Lock dependencies (final):** `[LOCK-006, LOCK-017, LOCK-018, LOCK-019, LOCK-020, LOCK-022]` — LOCK-021 deferred per Option C (no top-10 strategy hard-depends on `nip`/`c_dpx`; revisit if/when UW infrastructure lands on main)

---

## Objective

Un-hold Strategy 005 (VRP-IC-Index — Variance-Risk-Premium / Implied-Correlation Index) by applying **8 drift patches** from the reconciliation memo §4. This is the **Phase 9 v2 campaign closeout PR**. After merge, the campaign hits 100% (9/9).

The strategy was placed on hold during the v2 audit due to drift between:
- The zip card (`strategy_005_vrp_ic_index.yaml`)
- The existing on-hold handoff prompt (`Strategy_005_VRP-IC-Index_Lead-Strategy_prompt.md`)
- The Board-locked memo §LOCK-009→015 contracts (now re-stamped through LOCK-016 through LOCK-022)

All 8 mismatches must be resolved before un-hold. Do NOT add new strategy logic — this PR is a reconciliation pass only.

---

## Standing rules (verbatim, preserve)

- **NO `Co-Authored-By: Claude` AND NO `🤖 Generated with Claude Code` in any commit/PR.**
- Leave ~50-file pre-existing formatter drift alone.
- ORATS for options; NEVER Polygon/ThetaData.
- Do NOT modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`.
- Pilot universe = tier 1+2+3 ETFs (23 tickers).
- No emojis unless user asks.
- AWS commands must run in real Terminal (sandbox blocks `~/.aws/`).
- **DO NOT merge.** Open as draft PR. User will issue per-PR approval ("merge it" / "approved" / "merge PR #N") after CI is green and review passes.

---

## The 8 drift patches (apply ALL)

### Patch 1 — `bar_resolution: daily` (LOCK-009-v2 §1)
**File:** card `path_ic_config` block
**Change:** `bar_resolution: 5min` → `bar_resolution: daily`
**Rationale:** LOCK-009-v2 §1 daily-only mandate. Path-IC is computed on daily bars across the constituent panel; 5min is a phantom carryover from an earlier draft.

### Patch 2 — `ivRank1y` single canonical range
**Files:** card + handoff prompt
**Change:** Resolve all `ivRank1y` references to `[0.30, 0.80]` everywhere. **DELETE** the line `ivRank1y ≥ 0.40` from `card.signal_formula.equations` (line 17 of the zip card).
**Rationale:** Memo §4 — single canonical range. The `≥ 0.40` line is a stale stricter override from an earlier eq-spec draft and contradicts the `[0.30, 0.80]` band used everywhere else.

### Patch 3 — `iv30d_ratio_min: 1.10`
**Files:** card + handoff prompt
**Change:** Both the card's `R ≥ 1.10` and any handoff-prompt `iv30d_ratio_min: 1.05` → unify on **1.10**.
**Rationale:** Board D5 approved 2026-05-24. The card's tighter `1.10` is the locked value (Bollerslev/AFML §18 calibration on the pilot universe). The prompt's looser `1.05` is stale.

### Patch 4 — `lock_dependencies` final list
**Files:** card + handoff prompt
**Change:** Set `lock_dependencies: [LOCK-006, LOCK-017, LOCK-018, LOCK-019, LOCK-020, LOCK-022]`
**Rationale:** LOCK-021 (S-FLOW-PERSIST) deferred per Option C. No top-10 strategy hard-depends on `nip`/`c_dpx`. Excluding LOCK-021 from the deps list prevents Strategy 005 from being permanently blocked on a deferred LOCK.

### Patch 5 — `AUC ≥ 0.55` (one-char fix)
**File:** handoff prompt line 296
**Change:** `AUC ≥ 0.56` → `AUC ≥ 0.55`
**Rationale:** Memo pp. 101-102. The card and the §LOCK-014 ≤5-feature cap both use 0.55 as the meta-label promotion floor. The 0.56 in the handoff prompt is a typo.

### Patch 6 — DROP `position_sizing.confluence_weights`
**File:** card `position_sizing` block
**Change:** Remove the entire `confluence_weights:` sub-block (whatever lines define per-feature weights).
**Rationale:** Board D6 approved 2026-05-24. The reconciliation memo treats confluence grade as **binary** (`hit / miss` against the binary trigger panel), not as a weighted-sum score. Carrying `confluence_weights` invites silent weighting drift.

### Patch 7 — Field-naming reconciliation against ORATS bible
**File:** card (and handoff prompt where applicable)
**Reference:** `tests/data/orats_schema.md` (canonical bible from LOCK-ORATS-AUDIT, PR #73, squash `2f006d2`)
**Change:**
- **Preserve camelCase** for raw ORATS columns: `dlt25Iv30d`, `dlt75Iv30d`, `ivRank1y` (these are bible-canonical camelCase per `summaries` schema, despite snake_case neighbors).
- **Use snake_case** for derived/computed columns: `atm_iv_30d` (alias of `iv30d`), `iv_30d_smv` (smoothed-vol mid), `hv_30d` (realized).
- Replace any mixed-case variants that don't match either rule above.
**Rationale:** Mixed casing in the card (`ivRank1y` next to `iv_rank_min`) breaks the universal drift gate `tests/test_orats_schema_drift.py`. The bible is the SoT; preserve raw column names verbatim, snake-case only what's derived in repo code.

### Patch 8 — LOCK-016 linter check on `meta_label_features`
**File:** card lines 67-77 (`meta_label_features` list — 10 features)
**Action:** Run the LOCK-016 visual-only-demotion linter (`tests/test_lock_016_visual_demotion.py` or equivalent — find via `rg "visual.*demote\|LOCK-016" tests/`).
**Specific suspects (memo §4 flag):**
- `squeeze_ultra.squeeze_type` — likely classified visual-only (squeeze bands are price-derived chart constructs). REMOVE or replace with a binary numeric (`squeeze_on: bool`).
- `hi_lo_pro.stoch_full_14` — Stochastic %K/%D may be in the demote family. If linter flags, replace with `rsi_14` or drop.
**Other 8 features:** Run the linter against all 10. Any failures → remove or replace with non-visual equivalents BEFORE merging.
**Rationale:** LOCK-016 (PR #68, squash `2383789`) enforced visual-only demotion. Strategy 005's `meta_label_features` block was authored pre-LOCK-016 and may contain banned families. The linter is the gate, not human judgment.

---

## Acceptance criteria

1. All 8 patches applied to **both** the card AND the handoff prompt (where applicable).
2. Strategy 005 zip card imported to repo at `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` (selective per memo §5 Option C — copy fields verbatim except the 8 patched values).
3. Card passes:
   - LOCK-016 visual-only linter (`pytest tests/test_lock_016_visual_demotion.py -v`)
   - LOCK-017 ≤5-feature cap linter (`pytest tests/test_lock_017_feature_cap.py -v`)
   - Universal ORATS drift gate (`pytest tests/test_orats_schema_drift.py -v`)
4. `lock_manifest.txt`: append a new line for `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` with `shasum -a 256` hash. Verify `shasum -c lock_manifest.txt` passes (run from `optionsr_logs/decisions/`).
5. `optionsr_logs/decisions/STRATEGY_005_UNHOLD_2026-05-24.md` decision record created. Must reference:
   - Memo §4 (all 8 patches)
   - Board D1-D7 approval timestamp (2026-05-24 09:07 EDT)
   - Final `lock_dependencies` list (LOCK-021 excluded, with rationale)
   - LOCK-016 linter result (which features were dropped/replaced, if any)
6. Handoff prompt diff is line-targeted (do NOT rewrite full sections — minimal patches per the 8 items above).
7. `PROGRESS.md` updated with un-hold entry (campaign 9/9).
8. PR description includes the campaign progress block (see "Campaign progress" below) so the reviewer sees closeout context.

---

## Hook-aware notes

- `.claude/hooks/progress-required.sh` blocks closeout without `PROGRESS.md` update — update it as part of this PR, not after.
- `.claude/hooks/ship-rule-check.sh` blocks user prompts containing the word that starts with "promo" (8 letters). When referencing the gate concept in commit messages or PR body, write "LOCK-018 gate" or "advancement gate", not the blocked word.

---

## Campaign progress (include in PR body)

```
Phase 9 v2 campaign:  9 of 9   [█████████] 100%

DONE:
  LOCK-016 (§LOCK-012 visual demote)        PR #68 squash 2383789
  LOCK-017 (§LOCK-014 ≤5-feat cap)          PR #69 squash 318676b
  LOCK-018 (§LOCK-015 advancement gate)     PR #70 squash 6531ef1
  LOCK-019 (§LOCK-013 TS-VRP)               PR #71 squash d77302c
  LOCK-019 schema resolution                 PR #72 squash e02455f
  ORATS-AUDIT (schema bible + drift gate)   PR #73 squash 2f006d2
  LOCK-020 (§LOCK-010 S-SKEW)               PR #74 squash 60ead32
  LOCK-022 (§LOCK-009 DISP, Tier 3)         PR #75 squash 5492b64
  Strategy 005 un-hold (8 drift patches)    PR #?? ← this PR

DEFERRED (Option C):
  LOCK-021 (§LOCK-011 S-FLOW-PERSIST)       STOP-gate shipped — UW audit needed
```

---

## Workflow

1. Create branch `feat/strategy-005-unhold` off `main` (HEAD `5492b64`).
2. Import the zip card to `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` (selective copy per memo §5 Option C).
3. Apply patches 1-8 in order. Commit each as a separate logical commit (so reviewer can step through):
   - `strategy-005: P1 bar_resolution daily (LOCK-009-v2 §1)`
   - `strategy-005: P2 ivRank1y canonical [0.30, 0.80]`
   - `strategy-005: P3 iv30d_ratio_min 1.10 (Board D5)`
   - `strategy-005: P4 lock_dependencies final list`
   - `strategy-005: P5 AUC ≥ 0.55 (memo pp. 101-102)`
   - `strategy-005: P6 drop confluence_weights (Board D6)`
   - `strategy-005: P7 ORATS field-naming reconciliation`
   - `strategy-005: P8 LOCK-016 linter cleanup of meta_label_features`
4. Add decision record `optionsr_logs/decisions/STRATEGY_005_UNHOLD_2026-05-24.md`.
5. Append card to `lock_manifest.txt`; verify `shasum -c` from `optionsr_logs/decisions/`.
6. Update `PROGRESS.md` (closeout entry, 9/9).
7. Run full local test suite: `pytest tests/ -v` — must be green.
8. Push branch, open **draft** PR titled `Strategy 005 un-hold: campaign closeout (memo §4, 8 patches)`.
9. **STOP — DO NOT MERGE.** Await user approval.

---

## Verification checklist (run before opening PR)

```bash
# from repo root, .venv active
pytest tests/test_lock_016_visual_demotion.py -v
pytest tests/test_lock_017_feature_cap.py -v
pytest tests/test_orats_schema_drift.py -v
pytest tests/ -v  # full suite

# manifest verification
cd optionsr_logs/decisions/
shasum -c lock_manifest.txt
cd -

# confirm 8 patches landed
grep -n "bar_resolution" feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml  # should show 'daily'
grep -n "ivRank1y" feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml  # all should be [0.30, 0.80]
grep -n "iv30d_ratio_min\|R ≥" feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml  # all 1.10
grep -n "lock_dependencies" feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml  # LOCK-021 ABSENT
grep -n "AUC" optionsr_logs/handoffs/Strategy_005_VRP-IC-Index_Lead-Strategy_prompt.md  # 0.55, not 0.56
grep -n "confluence_weights" feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml  # NO MATCHES
```

All checks must pass before pushing.

---

## DO NOT (closeout discipline)

- Do NOT add new features/signals beyond the 10 already in `meta_label_features` (subject to LOCK-016 culling).
- Do NOT modify any other strategy cards (001-004, 006-010). This PR touches Strategy 005 ONLY.
- Do NOT alter `ORATS_BASE_URL` or any LOCK-019/020/022 indicator code.
- Do NOT include `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` in commits.
- Do NOT merge. Await explicit approval.
