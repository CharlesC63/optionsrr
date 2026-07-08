# PR-005-build-1 — Lead-Strategy Prompt
## Strategy 005 extractors + primary-model rule

**Branch:** `feat/strategy-005-build-1-extractors`
**Campaign:** Strategy 005 build (1 of 2)
**Card:** `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` (memo-§4-compliant, hash-pinned)
**Scope doc:** `optionsr_logs/handoffs/Strategy_005_build_campaign_scope.md`
**Lock dependencies satisfied:** LOCK-006, LOCK-017, LOCK-018, LOCK-019, LOCK-020, LOCK-022 (all on main)

---

## Standing rules (verbatim, preserve)

- NO `Co-Authored-By: Claude` AND NO `🤖 Generated with Claude Code` in any commit/PR.
- Leave the ~50-file pre-existing formatter drift alone.
- ORATS for options; NEVER Polygon/ThetaData.
- Do NOT modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`.
- Pilot universe = SPY/QQQ/IWM (from card `universe` block).
- No emojis unless user asks.
- Open as draft PR; DO NOT merge until user approval.
- `.claude/hooks/ship-rule-check.sh` blocks the word starting with "promo" (8 letters). In commits/PR body use "advancement gate" or "LOCK-018 gate".
- `.claude/hooks/progress-required.sh` requires `PROGRESS.md` update before closeout.

---

## Objective

Build the Strategy 005 **signal extractor** + **primary-model rule**. This is the first of 2 PRs in the Strategy 005 build campaign. PR-2 (meta-labeler + LOCK-018 gate run) ships separately.

**No model training, no CPCV, no gate evaluation in this PR.** This PR just materializes the feature panel and the binary trigger.

---

## Deliverables

### 1. Package skeleton

`src/optionsr/strategies/strategy_005_vrp_ic_index/__init__.py`

```python
"""Strategy 005 — VRP-IC-Index (sleeve D, triple-stack confluence).

See feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml.
"""
from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
    build_feature_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.primary_rule import (
    apply_primary_rule,
)

__all__ = ["build_feature_panel", "apply_primary_rule"]
```

### 2. Signal extractor — `extractors.py`

`src/optionsr/strategies/strategy_005_vrp_ic_index/extractors.py`

Function signature:
```python
def build_feature_panel(
    trade_dates: pd.DatetimeIndex,
    universe: tuple[str, ...] = ("SPY", "QQQ", "IWM"),
    *,
    orats_summaries: pd.DataFrame | None = None,
    orats_ivrank: pd.DataFrame | None = None,
    gex_panel: pd.DataFrame | None = None,
    l1_features_panel: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """
    Returns a DataFrame with MultiIndex (trade_date, ticker) and columns:

    PRIMARY-MODEL FEATURES (5, from card.primary_features):
      - vrp_adj             # iv_30d_smv / hv_30d  (LOCK-019 TS-VRP)
      - ts_vrp_ratio        # atm_iv_30d / atm_iv_60d  (LOCK-019)
      - ivRank1y            # raw ORATS column, camelCase preserved
      - gex_net_sign        # sign of dealer net gamma (L3)
      - oscillator_state    # L1 price gate (categorical/int)

    META-LABEL FEATURES (10, from card.meta_label_features):
      - ema_fib_stack__bull_aligned
      - b3_ensemble__ensemble_score
      - squeeze_on
      - hi_lo_pro__stoch_full_14
      - momentum_continuation__score
      - quant_pivots__pivot_state
      - ready_aim_fire__signal
      - reversal_signals__score
      - ten_x_bars__signal
      - dlt25Iv30d          # raw ORATS column

    Inputs default to None for testability; in production they're loaded
    from the ORATS sleeves + S_GEX sleeve + indicator outputs.
    """
```

**Implementation rules:**

- Use **bible-canonical column names** from `tests/data/orats_schema.md`. The card's Patch-7 rule is:
  - Raw ORATS columns (summaries/ivrank): camelCase preserved → `dlt25Iv30d`, `dlt75Iv30d`, `ivRank1y`.
  - Derived/computed columns: snake_case → `vrp_adj`, `ts_vrp_ratio`, `iv_30d_smv`, `hv_30d`, `atm_iv_30d`, `atm_iv_60d`.
- Call `optionsr.indicators.ts_vrp.TSVRPIndicator` to compute `vrp_adj` and `ts_vrp_ratio`. Do NOT inline the formula.
- For `gex_net_sign`: take the sign of `net_gex` (or whatever the S_GEX sleeve persists — confirm during impl). If S_GEX is not yet on main with a usable persistence path, raise `NotImplementedError` with a clear TODO message and add a `pytest.mark.xfail` test stub. Do NOT block this PR on S_GEX; flag it for PR-2 instead.
- For `oscillator_state`: this is L1 price-state gate. Look in the 9 L1 indicator modules (`momentum_continuation`, `quant_pivots`, `ready_aim_fire`, etc.) — one of them should expose a state. If not present, raise `NotImplementedError` with TODO and `xfail` stub, same pattern as `gex_net_sign`.
- The 9 L1 chart features come from `src/optionsr/indicators/<name>.py` — each indicator class has a `.compute()` method that takes a price-bar DataFrame. Call them; concatenate results into the panel.
- `dlt25Iv30d` is a direct passthrough from ORATS summaries; just `.loc[:, "dlt25Iv30d"]`.
- Panel must have NO NaNs on the 5 primary features for the gate to be evaluable later. Use `.dropna(subset=primary_features, how="any")` at the end. Document any rows dropped.

### 3. Primary-model rule — `primary_rule.py`

`src/optionsr/strategies/strategy_005_vrp_ic_index/primary_rule.py`

Function signature:
```python
def apply_primary_rule(panel: pd.DataFrame, *, neutral_value: int = 0) -> pd.Series:
    """
    Apply the card's signal_formula.entry_filters as a boolean AND.

    Returns a boolean Series indexed identically to panel.

    Filters (from card.signal_formula.entry_filters):
      - vrp_adj >= 1.10                     # iv30d_ratio_min
      - 0.30 <= ivRank1y <= 0.80            # ivRank1y_band
      - 0.95 <= ts_vrp_ratio <= 1.10        # ts_vrp_ratio_band
      - gex_net_sign == 1                   # stable positive dealer GEX
      - oscillator_state == neutral_value   # L1 NEUTRAL gate

    `neutral_value` is parameterized so the actual encoding of "NEUTRAL"
    (which depends on the L1 indicator persisting `oscillator_state`)
    can be wired in by the caller without code change. Document the
    chosen encoding in the call site.
    """
```

**Hard constraints (verify with a test):**
- The thresholds 1.10 / [0.30, 0.80] / [0.95, 1.10] / 1 / `neutral_value` MUST match the card YAML verbatim. Read them from the card at import time (don't hardcode); have a runtime assertion `assert _card["signal_formula"]["entry_filters"]["iv30d_ratio_min"] == 1.10`.

### 4. Tests

`tests/strategies/test_strategy_005_extractors.py`

- Synthetic ORATS summaries fixture with 30 trade dates × 3 tickers.
- Assert output shape (90 rows × 15 columns: 5 primary + 10 meta).
- Assert MultiIndex names `("trade_date", "ticker")`.
- Assert no NaNs on the 5 primary features.
- Assert `vrp_adj` and `ts_vrp_ratio` match a hand-computed reference from the synthetic ORATS rows (one or two rows).
- Assert raw ORATS columns kept their bible-canonical camelCase (`ivRank1y`, `dlt25Iv30d` present; no `iv_rank_1y` or `dlt_25_iv_30d`).

`tests/strategies/test_strategy_005_primary_rule.py`

- Boundary tests for all 5 filters:
  - `vrp_adj`: 1.09 (FAIL), 1.10 (PASS), 1.11 (PASS).
  - `ivRank1y`: 0.29 (FAIL), 0.30 (PASS), 0.80 (PASS), 0.81 (FAIL).
  - `ts_vrp_ratio`: 0.94 (FAIL), 0.95 (PASS), 1.10 (PASS), 1.11 (FAIL).
  - `gex_net_sign`: -1 (FAIL), 0 (FAIL), 1 (PASS).
  - `oscillator_state`: pass `neutral_value=0`, then test 0 (PASS), 1 (FAIL), -1 (FAIL).
- AND-composition test: assert one row passes ALL five → True; one row failing any → False.

`tests/strategies/test_strategy_005_card_runtime_consistency.py`

- Load `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`.
- For each threshold in `signal_formula.entry_filters`, assert that the corresponding constant in `primary_rule.py` (read via module attr or AST) matches. This is the no-drift gate.
- Assert `card["primary_features"]` is a 5-element list (LOCK-017 §4: at_cap).
- Assert `card["meta_label_features"]` is a 10-element list and each name appears in the extractor's output columns.

`tests/strategies/__init__.py` — empty marker file if not already present.

### 5. CI integration

- Add the three new test files to whatever pytest collection is auto-discovered (no separate registration needed if `tests/strategies/` already collects).
- All existing tests (LOCK-016, LOCK-017, LOCK-018, ORATS drift, indicators) MUST stay green.

---

## Out of scope for PR-1 (defer to PR-2)

- Meta-labeler model (sklearn pipeline) — PR-2 §1.
- TrainingMatrix assembly with sample weights — PR-2 §2.
- `walk_forward()` / CPCV invocation — PR-2.
- LOCK-018 gate evaluation — PR-2 §3.
- Card status change `paper` → `current_paper` — PR-2 (only if gate passes).
- Live data wiring (S_GEX, oscillator) — confirm during PR-1, fix in PR-2 if blocked.

---

## Acceptance criteria

1. New module at `src/optionsr/strategies/strategy_005_vrp_ic_index/` with `__init__.py`, `extractors.py`, `primary_rule.py`.
2. `pytest tests/strategies/ -v` green (3 new test files).
3. `pytest tests/ -v` full suite green (no regressions on LOCK tests, indicators, etc.).
4. `python -c "from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel, apply_primary_rule"` succeeds.
5. `lock_manifest.txt` unchanged (no new locks; card already pinned).
6. `PROGRESS.md` updated with Strategy 005 build campaign entry (PR-1 of 2).
7. PR description includes campaign progress block:
   ```
   Strategy 005 build campaign:  1 of 2 (this PR)
     ✅ PR-005-build-1 (extractors + primary rule)  ← this PR
     ⏳ PR-005-build-2 (meta-labeler + LOCK-018 gate run)
   ```
8. No `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` trailers.
9. Draft PR opened; do NOT merge. Await user approval.

---

## Workflow

1. Check out `main`, pull latest, confirm HEAD is at the Strategy 005 un-hold merge commit (`ce80bc4`).
2. Create branch `feat/strategy-005-build-1-extractors`.
3. Scaffold package skeleton + write tests FIRST (TDD: extractor + primary-rule tests). Commit:
   - `strategy-005: scaffold package + extractor/primary-rule test skeletons`
4. Implement `primary_rule.py` to make boundary tests + card-consistency test pass. Commit:
   - `strategy-005: primary-model rule from card.signal_formula.entry_filters`
5. Implement `extractors.py` to make extractor test pass. Use indicators + bible-canonical ORATS columns. Commit:
   - `strategy-005: feature panel extractor (5 primary + 10 meta features)`
6. If `gex_net_sign` or `oscillator_state` source is not yet present on main, add `pytest.mark.xfail` stubs documenting the blocker and a clear TODO comment pointing to PR-2. Commit:
   - `strategy-005: xfail stubs for gex_net_sign / oscillator_state sources (PR-2 wiring)`
7. Update `PROGRESS.md`. Commit:
   - `strategy-005: PROGRESS.md — build campaign PR-1`
8. Run full `pytest tests/ -v` locally. Must be green.
9. Push branch.
10. `gh pr create --draft --title "Strategy 005 build PR-1: extractors + primary-model rule"`.
11. Wait for CI green.
12. Report back with PR URL, CI status, and any TODO/xfail items surfaced.
13. STOP. Await user approval before any merge.

---

## Verification checklist (run before opening PR)

```bash
# from repo root, .venv active
pytest tests/strategies/ -v
pytest tests/promotion/ -v       # LOCK-016, LOCK-017, LOCK-018 — must stay green
pytest tests/test_orats_schema_drift.py -v
pytest tests/ -v                 # full suite

# manifest unchanged
cd optionsr_logs/decisions/
shasum -c lock_manifest.txt
cd -

# import sanity
python -c "from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel, apply_primary_rule; print('OK')"

# no trailers
git log feat/strategy-005-build-1-extractors --pretty=format:'%B' | grep -i -E "claude|co-authored|generated with" && echo "FAIL" || echo "OK"
```

All checks must pass before pushing.

---

## DO NOT

- Do NOT modify the strategy card. The card is hash-pinned. This PR is read-only against the card.
- Do NOT modify any indicator (`ts_vrp.py`, `s_skew.py`, `disp.py`, etc.). They are hash-pinned LOCK contracts.
- Do NOT modify `config/ship_rule.yaml` or `config/feature_slots.yml`.
- Do NOT touch any other strategy. Strategy 005 ONLY.
- Do NOT include `Co-Authored-By: Claude` or `🤖 Generated with Claude Code`.
- Do NOT merge. Await explicit approval.
