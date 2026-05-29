# PR-VolSell-Walk-Forward-Validation — summary

**Branch:** `feat/strategy-005-walk-forward-validation`
**Diagnostic:** 3.8 — walk-forward OOS validation of the in-sample best variant
from PRs #93 + #94: (wing_delta=0.08, target_dte=21, management_style=close_at_30pct).

## Outcome: **C — Marginal. LOCK-024 BLOCKED.**

f2 (2024-06-01 → 2025-05-31) Sharpe = **0.487** trips the "any single fold
below 0.5" rule of Outcome C, even though pooled OOS Sharpe (1.116) sits in
Outcome B's "soft pass" band. The 0.487 is 0.013 below the cutoff; the rule
was set in advance and is binding.

## Per-fold + pooled OOS

| fold_id | n_events | win_rate | base_sharpe | sortino | mean_pnl | total_pnl |
|---|---:|---:|---:|---:|---:|---:|
| in_sample_ref | 758 | 0.8364 | **1.9395** | 1.651 | 67.59 | 51,232 |
| f1 (2023-06 → 2024-05) | 203 | 0.8374 | **2.0348** | 3.167 | 45.98 | 9,334 |
| f2 (2024-06 → 2025-05) | 166 | 0.8313 | **0.4874** | 0.393 | 23.70 | 3,934 |
| f3 (2025-06 → 2026-05) | 174 | 0.7816 | **1.3193** | 1.483 | 51.30 | 8,926 |
| pooled_oos (2023-06 → 2026-05) | 543 | 0.8177 | **1.1159** | 1.003 | 40.87 | 22,194 |

## In-sample → OOS Sharpe degradation

- pooled_oos / in_sample_ref = **0.575** (fails Outcome A ratio threshold of 0.65)
- worst time fold / in_sample_ref = **0.251**

## Shuffle-control fingerprint (K=3, stratified by ticker)

| bucket | base_sharpe |
|---|---:|
| shuffle_b1 | 1.7724 |
| shuffle_b2 | 0.7288 |
| shuffle_b3 | 0.9789 |
| shuffle_mean | 1.1601 |

Shuffle range 0.73–1.77 is approximately the same magnitude as the
time-ordered range 0.49–2.03. Shuffle mean (1.16) is within 0.04 of pooled
OOS (1.12). This is the **small-sample-noise** fingerprint, not regime
shift. n ≈ 170-250 per fold/bucket is too small to discriminate genuine
performance from sampling noise at this level of per-event tail variance
(std_pnl = $322 to $627 across folds).

## Forward-expectation Sharpe (replacement for the in-sample 1.92)

If LOCK-024 were forced through anyway (not recommended), the honest
forward-expectation Sharpe would be the **pooled OOS = 1.12**, not the
in-sample 1.92. But the per-fold dispersion (0.49 → 2.03) and the
shuffle dispersion (0.73 → 1.77) argue for treating the forward Sharpe
as a wide distribution centered around 0.7-1.2, not a point estimate
at 1.12.

## Recommended next-PR direction

Per Outcome C rubric:
1. Widen the variant toward less-tuned values (16Δ wings, hold-to-expiry).
2. Expand from TRAINING_UNIVERSE_3 to PILOT_UNIVERSE_23 to ~6× the trigger
   count and halve per-fold standard error.
3. Combine (1) and (2): re-run the walk-forward on the 23-ETF pilot
   universe with a small conservative-variant grid and pick the variant
   whose pooled OOS Sharpe clears Outcome B (≥1.0 per fold, no fold < 0.5).

## Should LOCK-024 proceed?

**No.** Per the standing rule added in this PR
(`optionsr_logs/policies/CAMPAIGN_STANDING_RULES.md` § Walk-forward gate),
no charter amendment may lock structural parameters without an Outcome A
or Outcome B walk-forward pass on record. This PR returned Outcome C.
LOCK-024 is blocked pending a re-run that clears the gate.

## Artifacts

- Decision record: `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_VALIDATION_2026-05-26.md`
- Per-fold summary parquet: `optionsr_logs/audits/strategy_005_walk_forward_summary_2026-05-26.parquet`
- Shuffle-control parquet: `optionsr_logs/audits/strategy_005_walk_forward_shuffle_2026-05-26.parquet`
- Per-event long frame: `optionsr_logs/audits/strategy_005_walk_forward_events_2026-05-26.parquet`
- Standing-rule update: `optionsr_logs/policies/CAMPAIGN_STANDING_RULES.md`
- Harness: `src/optionsr/strategies/strategy_005_vrp_ic_index/walk_forward.py`
- Driver: `scripts/strategy_005/run_walk_forward_validation.py`
- Tests: `tests/strategies/strategy_005/test_walk_forward.py` (5/5 pass)
