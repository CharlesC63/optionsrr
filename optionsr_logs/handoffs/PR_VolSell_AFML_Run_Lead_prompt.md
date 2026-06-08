# PR: Vol-Sell AFML Run — Lead-Strategy Prompt
## Strategy 005 (Index Vol-Sell / VRP-IC-Index) — meta-labeler + LOCK-018 AFML Gate

**Branch:** `feat/strategy-005-build-2-afml-run`
**Campaign:** Strategy 005 build (2 of 2)
**Depends on:** PR: Vol-Sell Extractors (`feat/strategy-005-build-1-extractors`) merged first.
**Card:** `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` (hash-pinned, memo-§4-compliant)

---

## Standing rules (verbatim)

- NO `Co-Authored-By: Claude` AND NO `🤖 Generated with Claude Code` in any commit/PR.
- Leave the ~50-file pre-existing formatter drift alone.
- ORATS for options; NEVER Polygon/ThetaData.
- Do NOT modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`.
- Pilot universe = SPY/QQQ/IWM (3 indices from card).
- No emojis unless user asks.
- Open as draft PR; DO NOT merge until user approval.
- `.claude/hooks/ship-rule-check.sh` blocks word starting with "promo" (8 letters). Write "advancement gate" or "LOCK-018 gate" in commits/PR body.
- `.claude/hooks/progress-required.sh` requires `PROGRESS.md` update before closeout.

---

## Objective

Wire Strategy 005's primary-model trigger into the existing **AFML pipeline** (`pipeline/walk_forward.py` + `pipeline/ship_metrics.py` + `promotion/gate.py`), run the CPCV walk-forward, evaluate against the LOCK-018 four-metric gate, and **write the first real AFML verdict in the repo's history** to a decision record.

This is the **campaign closeout PR**. After merge:
- Strategy 005 has a real AFML verdict on disk
- If gate PASSES → card status `paper` → `current_paper` (auto-commit in same PR)
- If gate FAILS → card stays `paper`; decision record documents which threshold(s) failed; PR still merges (the verdict IS the deliverable)

---

## Deliverables

### 1. Meta-labeler module

`src/optionsr/strategies/strategy_005_vrp_ic_index/meta_labeler.py`

Mirror the existing `sleeves/S_FLOW_meta/model.py` pattern. Provide a function:

```python
def build_meta_labeler(random_state: int = 42) -> sklearn.pipeline.Pipeline:
    """
    Returns an sklearn Pipeline that the AFML walk_forward driver can fit.
    
    Pipeline: StandardScaler -> GradientBoostingClassifier
    (Match whatever S_FLOW_meta uses; if it uses LogisticRegression, mirror that.)
    
    The pipeline must accept the 10 meta_label_features from card.meta_label_features
    as input X. Output: probability of class +1 (winning trade).
    """
```

If `S_FLOW_meta/model.py` uses GradientBoosting, use GradientBoosting. If it uses LogisticRegression, use LogisticRegression. Do NOT deviate from the reference template — consistency across strategies is more valuable than per-strategy tuning at this stage.

### 2. TrainingMatrix assembly

`src/optionsr/strategies/strategy_005_vrp_ic_index/training_matrix.py`

Function:

```python
def build_training_matrix(
    panel: pd.DataFrame,
    trigger: pd.Series,
    *,
    k_ahead: int = 5,
    pt_sl: tuple[float, float] = (1.0, 1.0),
    label_horizon: pd.Timedelta = pd.Timedelta(days=5),
) -> TrainingMatrix:
    """
    Build a TrainingMatrix (from src/optionsr/pipeline/models.py) suitable for
    walk_forward().
    
    X = panel.loc[trigger, meta_label_features]   # only trigger rows
    y = triple-barrier labels on forward PnL    (AFML §3, +1/0/-1)
    w = sample weights (AFML §4.5 uniqueness-adjusted)
    events = DataFrame with ['t1', 'pt', 'sl'] columns
    
    Forward PnL proxy: 5-day forward return on the underlying ticker straddle.
    Use ORATS hist-eod-strikes to get ATM straddle prices for each trigger date
    and trigger date + 5 trading days. PnL = -1 * (straddle_T+5 - straddle_T)
    (short straddle = profit when premium decays).
    
    NOTE: This is a PROXY. The card's actual strategy is an iron condor, not a
    straddle. A proper iron-condor PnL simulator is deferred to a follow-up PR
    if the gate fails on the straddle proxy. Document this in code comments.
    """
```

Use `optionsr.lib.afml.labels` for triple-barrier labels — do NOT inline the algorithm. Use `optionsr.lib.afml.sample_weights` (or equivalent) for the `w` vector.

### 3. AFML Gate runner script

`scripts/strategy_005/run_lock_018_gate.py`

CLI:

```
python scripts/strategy_005/run_lock_018_gate.py [--synthetic | --live] [--start YYYY-MM-DD] [--end YYYY-MM-DD]
```

Workflow:

1. Load the card YAML.
2. Call `build_feature_panel(trade_dates, universe=card.universe)` from PR-1.
3. Call `apply_primary_rule(panel)` from PR-1.
4. Call `build_training_matrix(panel, trigger, k_ahead=card.path_ic_config.k_ahead)`.
5. Call `optionsr.pipeline.walk_forward.walk_forward(matrix, model_factory=build_meta_labeler, ...)` with CPCV params from `config/ship_rule.yaml` (6 splits, 2 test groups, 0.01 embargo, min 30 trades).
6. Call `optionsr.pipeline.ship_metrics.ship_metrics(walk_forward_report, training_matrix)` → produces `ShipMetricsReport` with AUC, path_IC, DSR, post_cost_sharpe.
7. Call `optionsr.promotion.gate.PromotionGate.evaluate(card, ship_metrics_report)` → returns `PromotionVerdict` with PASS/FAIL + per-threshold breakdown.
8. Write decision record at `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_<DATE>.md` containing:
   - Verdict (PASS/FAIL)
   - All four metrics + thresholds
   - Per-fold breakdown (5 paths × Sharpe)
   - Raw `ShipMetricsReport` JSON appended at the bottom
   - Hash-pin the record in `lock_manifest.txt`
9. If PASS:
   - Patch `card.status: paper → current_paper` (one-line YAML edit)
   - Re-pin card hash in `lock_manifest.txt`
   - Commit as `strategy-005: advancement gate PASS — promote to current_paper`
10. If FAIL:
   - Card stays `paper`
   - Print which thresholds failed
   - Suggest next-step diagnostic (e.g., "AUC < 0.55 → meta-labeler under-fit; try more features or different model family")

### 4. Tests

`tests/strategies/test_strategy_005_meta_labeler.py`
- Synthetic feature matrix (100 rows × 10 features), assert pipeline fits and predicts.
- Assert pipeline has `StandardScaler` step before classifier (per S_FLOW_meta template).

`tests/strategies/test_strategy_005_training_matrix.py`
- Synthetic ORATS rows + trigger Series.
- Assert returned `TrainingMatrix` has correct shape, `events` has tz-aware `t1`, `w` sums to expected value.
- Assert triple-barrier labels are in `{-1, 0, +1}`.

`tests/strategies/test_strategy_005_gate_smoke.py`
- End-to-end with synthetic data (use `--synthetic` flag).
- Run `scripts/strategy_005/run_lock_018_gate.py --synthetic`.
- Assert a decision record file is created with the expected structure (verdict, four metrics, JSON appendix).
- Assert exit code == 0 regardless of PASS/FAIL.

### 5. CI / acceptance

- `pytest tests/strategies/ -v` green (PR-1 tests + 3 new tests).
- `pytest tests/promotion/test_lock_018_promotion_gate.py -v` green (no gate regressions).
- `pytest tests/ -v` full suite green.
- `python scripts/strategy_005/run_lock_018_gate.py --synthetic` runs to completion and writes a decision record.
- `lock_manifest.txt` verifies with `shasum -c`.
- `PROGRESS.md` updated.

### 6. Live-data run (optional, Charles's call before merge)

If Charles wants a real verdict before merging (recommended): run `python scripts/strategy_005/run_lock_018_gate.py --live --start 2024-01-01 --end 2025-12-31` and attach the resulting decision record to the PR description.

The PR can merge with EITHER:
- Just the `--synthetic` smoke test verdict (proves pipeline works), OR
- A real `--live` verdict (proves Strategy 005 actually works or actually fails)

Default workflow: ship the synthetic smoke. Charles runs `--live` manually in real Terminal before approval if he wants real numbers.

---

## Acceptance criteria

1. New modules: `meta_labeler.py`, `training_matrix.py`, `scripts/strategy_005/run_lock_018_gate.py`.
2. 3 new test files in `tests/strategies/` (meta_labeler, training_matrix, gate_smoke).
3. Full pytest suite green.
4. `--synthetic` run writes a decision record (PASS or FAIL — doesn't matter for PR merge).
5. If a `--live` run was performed, decision record is attached to PR description.
6. `lock_manifest.txt` verifies.
7. `PROGRESS.md` updated with Strategy 005 build campaign closeout (2/2).
8. PR description includes the campaign progress block:
   ```
   Strategy 005 build campaign:  2 of 2 — CLOSEOUT
     ✅ PR: Vol-Sell Extractors           merged PR #??
     ✅ PR: Vol-Sell AFML Run             ← this PR
   
   First real AFML verdict on disk: STRATEGY_005_LOCK_018_GATE_<DATE>.md
   ```
9. No `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` trailers.
10. Draft PR; do NOT merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR-1 (extractors) is merged on `main`.
2. Branch `feat/strategy-005-build-2-afml-run`.
3. Implement `meta_labeler.py` first. Test fit/predict on synthetic data. Commit:
   - `strategy-005: meta-labeler (sklearn pipeline, mirrors S_FLOW_meta)`
4. Implement `training_matrix.py`. Use AFML lib for triple-barrier + sample weights. Commit:
   - `strategy-005: TrainingMatrix builder (5-day straddle PnL proxy)`
5. Implement `scripts/strategy_005/run_lock_018_gate.py`. End-to-end wiring. Commit:
   - `strategy-005: AFML Gate runner script`
6. Write all 3 test files. Commit:
   - `strategy-005: meta-labeler + training-matrix + gate-smoke tests`
7. Run `python scripts/strategy_005/run_lock_018_gate.py --synthetic` locally. Inspect output. Commit:
   - `strategy-005: synthetic AFML Gate verdict + decision record`
8. Update `PROGRESS.md`. Commit:
   - `strategy-005: PROGRESS.md — build campaign 2/2 closeout`
9. Push branch.
10. `gh pr create --draft --title "Strategy 005 AFML Run: meta-labeler + LOCK-018 verdict"`.
11. CI must pass.
12. Report back: PR URL, CI status, the verdict (synthetic), and the path to the decision record.
13. STOP. Await approval.

---

## Verification checklist

```bash
pytest tests/strategies/ -v
pytest tests/promotion/ -v
pytest tests/pipeline/ -v
pytest tests/ -v

cd optionsr_logs/decisions/
shasum -c lock_manifest.txt
cd -

python scripts/strategy_005/run_lock_018_gate.py --synthetic
ls -la optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_*.md

git log feat/strategy-005-build-2-afml-run --pretty=format:'%B' | grep -i -E "claude|co-authored|generated with" && echo "FAIL" || echo "OK"
```

---

## DO NOT

- Do NOT modify the strategy card unless the gate PASSES (then only the `status:` field).
- Do NOT modify any LOCK contract or ship_rule.yaml.
- Do NOT modify the `PromotionGate`, `walk_forward`, or `ship_metrics` modules.
- Do NOT tune hyperparameters to make the gate pass. The baseline meta-labeler config (mirror of S_FLOW_meta) is the contract. If it fails, that's the verdict.
- Do NOT include `Co-Authored-By: Claude` or `🤖 Generated with Claude Code`.
- Do NOT merge. Await approval.
