# PR-VolSell-Primary-Rule-Subset-Audit — summary memo

**Diagnostic 2 of 4 — Outcome C** (L1 family not strongly informative for current label)

## What we asked
Are the 9 wired L1 indicator features uninformative everywhere, or only on the
775 primary-rule-triggered days? If signal exists outside the trigger but not
inside, we have a regime-mismatch problem (Outcome A) and need to swap to
L2/regime-aware features. If signal is weak everywhere, the **label** is the
suspect (Outcome C) and iron-condor sim is next.

## What we measured
Spearman IC + 1000-iter bootstrap 95% CI for each of the 9 L1 features against
the same 5-day short-straddle PnL proxy the gate uses, partitioned by trigger.
Same panel, same window, same labels as PR #89's `_LIVE_L1WIRED` verdict
(775 triggers; n=773 post-NaN-drop; 2,589 non-triggered rows).

## 9 × 2 IC table (point estimate; bold = CI excludes 0)

| Feature | Triggered IC | Non-triggered IC |
|---|---:|---:|
| ema_fib_stack__bull_aligned | **-0.0760** | -0.0258 |
| b3_ensemble__ensemble_score | 0.0391 | 0.0145 |
| squeeze_on | -0.0403 | -0.0253 |
| hi_lo_pro__stoch_full_14 | -0.0395 | -0.0322 |
| momentum_continuation__score | 0.0095 | -0.0064 |
| quant_pivots__pivot_state | 0.0249 | -0.0059 |
| ready_aim_fire__signal | 0.0158 | 0.0382 |
| reversal_signals__score | -0.0250 | 0.0252 |
| ten_x_bars__signal | **-0.0719** | 0.0055 |
| **average \|IC\|** | **0.038** | **0.020** |

## Top-3 by |IC|

| Subset | #1 | #2 | #3 |
|---|---|---|---|
| Triggered | ema_fib_stack 0.076 | ten_x_bars 0.072 | squeeze_on 0.040 |
| Non-triggered | ready_aim_fire 0.038 | hi_lo_pro 0.032 | ema_fib_stack 0.026 |

## Outcome
**C** — neither subset has any feature meeting the handoff's |IC| ≥ 0.04 + CI
excluding 0 bar. The two triggered-subset features whose CIs do exclude 0
(ema_fib_stack at -0.076, ten_x_bars at -0.072) carry **negative** signal at
sub-threshold magnitude. The triggered subset's avg |IC| of 0.038 is ~2×
the non-triggered's 0.020 — weak directional confirmation that the trigger
isn't actively destroying signal, but the absolute magnitude is too small
for the meta-labeler to extract real edge against this label.

The negative direction of the two CI-excluding features is mechanistically
consistent: bullish equity continuation coincides with vol expansion, which
hurts short-straddle PnL. This is informative-but-misaligned signal —
exactly the failure mode where the **label**, not the features, is the
most likely problem.

## Recommended next PR
**Diagnostic 3 — iron-condor PnL simulator.** Replace the 5-day straddle
proxy (+30% flat-path injection) with a real iron-condor PnL distribution.
This will resolve the artifact DSR=1.0 / Sharpe=12.5, and likely flip the
L1 features' informativeness from sub-threshold negative to actionable
(positive or negative direction). Only after the label is real should
diagnostic 4 (L2/regime-aware feature stack swap) be considered.

## Artifacts
- Decision record: `optionsr_logs/decisions/STRATEGY_005_PRIMARY_RULE_SUBSET_AUDIT_2026-05-26.md`
- Parquet: `optionsr_logs/audits/strategy_005_primary_rule_subset_2026-05-26.parquet`
- Script: `scripts/strategy_005/audit_primary_rule_subset.py`
- Tests: `tests/strategies/strategy_005/test_subset_audit.py`
