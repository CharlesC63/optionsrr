# Strategy 005 Build Campaign — Scoping Document

**Created:** 2026-05-24
**Parent campaign:** Phase 9 v2 (closed 9/9 at PR #76 `ce80bc4`)
**Strategy card:** `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` (memo-§4-compliant, all 8 patches applied)
**Status target:** Pass LOCK-018 advancement gate → promote `paper` → `current_paper`

---

## Goal

Build the **runtime** for Strategy 005 (VRP-IC-Index, sleeve D, triple-stack confluence) and run it through the LOCK-018 four-metric advancement gate. Strategy 005 is the first card built against the post-Phase-9-v2 governance regime; success validates that the LOCKs 016-022 contracts actually compose into a working strategy.

---

## What already exists on `main` (do NOT rebuild)

| Component | Path | Used by |
|---|---|---|
| **PromotionGate** (LOCK-018) | `src/optionsr/promotion/gate.py` | reads `config/ship_rule.yaml`, enforces grade caps + DSR |
| **CPCV driver** | `src/optionsr/pipeline/walk_forward.py` (PR-K) | 6 splits / 2 test / 15 folds / 5 paths |
| **`PurgedCPCV`** | `src/optionsr/lib/afml/cpcv.py` | AFML §7 embargoed cross-val |
| **Ship-metrics aggregator** | `src/optionsr/pipeline/ship_metrics.py` (PR-L) | AUC / path-IC / DSR / post-cost Sharpe → `ShipMetricsReport` |
| **DSR** | `src/optionsr/lib/afml/dsr.py` | Bailey-LdP 2014 |
| **TrainingMatrix** | `src/optionsr/pipeline/models.py` (PR-J) | `(X, y, w, events)` contract |
| **AFML labels** (triple-barrier + meta) | `src/optionsr/lib/afml/labels.py` | meta-label sample-weight calc |
| **Meta-labeler reference** | `src/optionsr/sleeves/S_FLOW_meta/model.py` | template to mirror |
| **TS-VRP indicator** | `src/optionsr/indicators/ts_vrp.py` (LOCK-019) | produces `vrp_adj`, `ts_vrp_ratio` |
| **S-SKEW indicator** | `src/optionsr/indicators/s_skew.py` (LOCK-020) | produces `dlt25Iv30d` features |
| **DISP indicator** | `src/optionsr/indicators/disp.py` (LOCK-022) | panel-shaped sector dispersion |
| **Strategy validator** | `src/optionsr/strategies/validator.py` | card schema check |
| **ORATS schema bible** | `tests/data/orats_schema.md` (LOCK-ORATS-AUDIT) | source-of-truth for raw column names |
| **Universal drift gate** | `tests/test_orats_schema_drift.py` | column-name CI |
| **Visual-demote linter** | LOCK-016 test (`tests/promotion/...`) | gate on `meta_label_features` |
| **Feature-slot ledger** | `config/feature_slots.yml` | LOCK-017 5-feature cap accounting |
| **Ship-rule config** | `config/ship_rule.yaml` | LOCK-018 thresholds (0.55 AUC, 0.04 path-IC, 0.95 DSR, 1.0 Sharpe) |

---

## What needs to be built (campaign scope)

### PR-005-build-1 — Signal extractors + primary-model rule

**Branch:** `feat/strategy-005-build-1-extractors`

**Adds:**

1. **`src/optionsr/strategies/strategy_005_vrp_ic_index/__init__.py`** — package skeleton.
2. **`src/optionsr/strategies/strategy_005_vrp_ic_index/extractors.py`** — function `build_feature_panel(trade_dates, universe=("SPY","QQQ","IWM")) -> pd.DataFrame` that produces the 5 primary features + the 10 meta-label features on a `(trade_date, ticker)` MultiIndex.
   - Inputs by source:
     - **ORATS summaries:** `iv_30d_smv`, `hv_30d`, `atm_iv_30d`, `atm_iv_60d`, `dlt25Iv30d` (use bible-canonical column names from `tests/data/orats_schema.md`).
     - **ORATS ivrank:** `ivRank1y` (raw camelCase preserved).
     - **TS-VRP indicator** (LOCK-019): call `TSVRPIndicator.compute(panel)` → produces `vrp_adj`, `ts_vrp_ratio`.
     - **S-SKEW indicator** (LOCK-020): call for any `dlt25Iv30d`-derived features.
     - **DISP indicator** (LOCK-022): sector-ETF dispersion column on the panel.
     - **GEX endpoint** (S_GEX sleeve): `gex_net_sign` — sign of dealer net gamma.
     - **L1 chart features (9 of them):** `ema_fib_stack__bull_aligned`, `b3_ensemble__ensemble_score`, `squeeze_on`, `hi_lo_pro__stoch_full_14`, `momentum_continuation__score`, `quant_pivots__pivot_state`, `ready_aim_fire__signal`, `reversal_signals__score`, `ten_x_bars__signal` — load from `src/optionsr/indicators/{name}.py`.
3. **`src/optionsr/strategies/strategy_005_vrp_ic_index/primary_rule.py`** — function `apply_primary_rule(panel) -> pd.Series[bool]` that implements the entry-filter binary AND from card `signal_formula.entry_filters`:
   ```python
   trigger = (
       (vrp_adj >= 1.10)
       & ivRank1y.between(0.30, 0.80)
       & ts_vrp_ratio.between(0.95, 1.10)
       & (gex_net_sign == 1)
       & (oscillator_state == NEUTRAL)
   )
   ```
4. **Tests:**
   - `tests/strategies/test_strategy_005_extractors.py` — fixture-driven panel test (synthetic ORATS rows, validate output schema + shape).
   - `tests/strategies/test_strategy_005_primary_rule.py` — boundary tests on all 5 filters (1.09/1.10/1.11, 0.29/0.30/0.80/0.81, etc.).
   - `tests/strategies/test_strategy_005_card_runtime_consistency.py` — load the card YAML and assert that thresholds in code match thresholds in card (no drift).
5. **CI hooks:** all three new tests in `tests/strategies/`. Existing LOCK-016/017/ORATS-drift tests must remain green.

**Out of scope for PR-1:** meta-labeler training, CPCV run, gate evaluation. Those land in PR-2.

**Acceptance:**
- `pytest tests/strategies/ -v` green
- `pytest tests/ -v` full suite green (no regressions)
- No new ORATS column names not in `tests/data/orats_schema.md`
- No Claude trailers on commits
- Draft PR opened; do NOT merge

---

### PR-005-build-2 — Meta-labeler + LOCK-018 gate run

**Branch:** `feat/strategy-005-build-2-gate`

**Adds:**

1. **`src/optionsr/strategies/strategy_005_vrp_ic_index/meta_labeler.py`** — mirrors `sleeves/S_FLOW_meta/model.py` pattern. Wires the 10 `meta_label_features` from PR-1's extractor into a sklearn pipeline (LogisticRegression or GradientBoosting — match the S_FLOW_meta choice).
2. **`src/optionsr/strategies/strategy_005_vrp_ic_index/training_matrix.py`** — assembles a `TrainingMatrix` (PR-J contract) from:
   - `X` = the 10 meta-label features (NOT the 5 primary features — meta-labeler operates on filtered trigger events only)
   - `y` = triple-barrier labels from `lib/afml/labels.py` on 1-week (`k_ahead=5`) forward returns of an iron-condor PnL proxy (use SPY/QQQ/IWM straddle PnL as a placeholder if Strategy-005's option-leg simulator isn't built — flag this as a TODO for PR-3 if needed)
   - `w` = sample weights from AFML §4.5 (uniqueness-adjusted)
   - `events` = trigger rows from `apply_primary_rule()` with `t1 = trade_date + 5 trading days`
3. **`scripts/strategy_005/run_lock_018_gate.py`** — CLI: loads card, builds extractor panel, applies primary rule, builds TrainingMatrix, calls `walk_forward()`, calls `ship_metrics()`, calls `PromotionGate.evaluate()`, writes:
   - `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_<DATE>.md` — verdict + four metrics + raw `ShipMetricsReport` JSON appended.
   - On PASS: card `status: paper` → `current_paper` (one-line YAML patch + manifest re-pin).
   - On FAIL: card stays `paper`; decision record documents which threshold(s) failed.
4. **Tests:**
   - `tests/strategies/test_strategy_005_meta_labeler.py` — fixture-driven smoke (does it fit/predict on synthetic data without exploding).
   - `tests/strategies/test_strategy_005_lock_018_gate_smoke.py` — end-to-end with synthetic ORATS panel, assert decision record is written and the structure matches.
5. **Decision record:** the gate-run artifact itself is the decision record. Hash-pin it in `lock_manifest.txt` regardless of PASS/FAIL.

**Acceptance:**
- All new tests + full suite green
- `python scripts/strategy_005/run_lock_018_gate.py --dry-run --synthetic` runs to completion and writes a decision record
- If live data is available (Charles's call in PR review), run with `--live` and attach the resulting decision record to the PR description
- On PASS: card status change committed in the same PR
- On FAIL: card stays `paper`, but the PR still merges (the decision record is the deliverable; iterating on features happens in subsequent PRs)
- No Claude trailers; draft PR; await approval

---

## Standing rules (preserve verbatim across all PRs)

- NO `Co-Authored-By: Claude` AND NO `🤖 Generated with Claude Code` in any commit/PR.
- Leave the ~50-file pre-existing formatter drift alone.
- ORATS for options; NEVER Polygon/ThetaData.
- Do NOT modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`.
- Pilot universe = SPY/QQQ/IWM (the 3 indices in the card's `universe` block).
- No emojis unless user asks.
- AWS commands must run in real Terminal (sandbox blocks `~/.aws/`).
- Open as draft PR; DO NOT merge until user approval.
- `.claude/hooks/ship-rule-check.sh` blocks the word that starts with "promo" (8 letters). Write "advancement gate" or "LOCK-018 gate" in commits/PR bodies.

---

## Order of operations

1. Charles: kicks off PR-005-build-1 via the hook-safe kickoff (handoff file ships separately).
2. Claude Code: implements + tests + opens draft PR.
3. Charles: reviews + "merge it".
4. Charles: kicks off PR-005-build-2.
5. Claude Code: implements + tests + opens draft PR. If `--live` data available, runs the gate and attaches the decision record.
6. Charles: reviews + "merge it".
7. Campaign closes with a `STRATEGY_005_LOCK_018_GATE_*.md` decision record on `main`.

---

## Risks / open questions for Board review

1. **Option-PnL simulator scope.** PR-2 needs a forward-PnL proxy for triple-barrier labels. Options:
   - (a) **Iron-condor PnL simulator** — proper but additional ~200 LOC; possibly a PR-005-build-3.
   - (b) **Straddle PnL proxy on SPY/QQQ/IWM** — simpler; uses `live-strikes-monthly` rolls. Adequate for proof-of-concept.
   - (c) **Direct ATM-call short PnL** — simplest; uses `delayed-cores.iv30d` decay vs realized.
   **Default unless Board overrides:** (b). Lowest-risk path to a meaningful gate run. If gate fails on (b), upgrade to (a) in a follow-up PR.
2. **Live data vs synthetic for the gate run.** PR-2 ships both code paths (`--live` and `--synthetic`). Default to `--synthetic` in CI; Charles runs `--live` manually before merge if data is available.
3. **`gex_net_sign` source.** Card references it as L3 dealer positioning. Source endpoint is presumably `S_GEX` sleeve — confirm during PR-1 that the endpoint persists a usable column.
4. **`oscillator_state == NEUTRAL` source.** Card references it as L1 price gate. Need to confirm which indicator persists this state (likely one of the 9 L1 chart features; possibly `momentum_continuation` or `quant_pivots`).
5. **History minimum.** `history_min_days: 252` from card — need at least 1 year of ORATS data on SPY/QQQ/IWM. Confirm the Phase-9-v2 Sleeve A backfill (PR-Q.2.5 / PR-Q.2.6) covered enough range.

---

## Campaign progress display

```
Strategy 005 build campaign:  0 of 2

PENDING:
  ⏳ PR-005-build-1 (extractors + primary rule)
  ⏳ PR-005-build-2 (meta-labeler + LOCK-018 gate run)

PARENT CAMPAIGN (closed):
  ✅ Phase 9 v2 — 9/9 100% (PR #68-#76)
```
