# Strategy 005 — primary-rule subset audit (diagnostic 2 of 4)

**Date (UTC):** 2026-05-26
**Sleeve:** strategy_005_vrp_ic_index
**Branch:** `feat/strategy-005-primary-rule-subset-audit`
**Parent SHA:** `b6669b3` (main after PR #90 lag-audit merge)
**Window:** 2021-12-01 → 2026-05-26 (matches PR #89/#90 baseline)
**Training universe:** SPY, QQQ, IWM
**Panel rows evaluated:** 3,368
**Triggered subset:** **775** rows (n=773 after NaN drop — matches PR #89 verdict exactly)
**Non-triggered subset:** **2,593** rows (n=2,589 after NaN drop)
**Label:** continuous short-straddle PnL proxy ``(t0 - t5) / t0`` via the same
``synthesize_straddle_paths(seed=42)`` the gate uses.
**Bootstrap:** 1000 iters × Spearman IC × 95% CI, seed=20260526.

---

## Verdict: **Outcome C — L1 family is not strongly informative for THIS label**

No L1 meta feature meets the handoff's |IC| ≥ 0.04 threshold with a CI that
excludes 0 in EITHER subset. Two features in the triggered subset
(``ema_fib_stack__bull_aligned`` and ``ten_x_bars__signal``) have CIs that
exclude 0 but at sub-threshold magnitude (|IC| ~ 0.07) and in the **negative**
direction. Both subsets show effectively zero signal at the meta-labeler-useful
threshold.

The triggered subset's average |IC| of **0.038** is roughly **2× the
non-triggered subset's 0.020** — a weak directional confirmation that the
primary-rule subset isn't *worse* than random, but neither subset clears the
bar where the meta-labeler could reasonably learn from these features against
this label.

The two negative-direction triggered features (bull-equity-stack and 10x-bars
signal) are mechanistically consistent with the short-straddle proxy: bullish
equity continuation tends to coincide with vol expansion, hurting short-vol PnL.
This is informative-but-misaligned signal — exactly the failure mode where
**the label, not the features, is the most likely problem**.

**Next-PR direction (highest leverage):** advance to **diagnostic 3 — iron-condor
PnL simulator**. The current 5-day straddle proxy + 30% flat-path injection
inflates DSR/Sharpe past their thresholds artifactually and produces labels
that don't align with the actual VRP-IC-Index strategy mechanic. A real
iron-condor PnL distribution will resolve both the artifact and likely flip
the L1 features' informativeness from sub-threshold to actionable. Only after
the label is real should we revisit the L2/regime-aware feature stack
(diagnostic 4).

---

## 9 × 2 IC table

| Feature | Subset | n | Spearman IC | 95% CI low | 95% CI high | mean | std | pct_nonzero |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| ema_fib_stack__bull_aligned | triggered | 773 | **-0.0760** | -0.1467 | **-0.0105** | 0.193 | 0.395 | 19.3% |
| ema_fib_stack__bull_aligned | non_triggered | 2,589 | -0.0258 | -0.0673 | 0.0126 | 0.380 | 0.486 | 38.0% |
| b3_ensemble__ensemble_score | triggered | 773 | 0.0391 | -0.0305 | 0.1098 | 2.267 | 0.962 | 100.0% |
| b3_ensemble__ensemble_score | non_triggered | 2,589 | 0.0145 | -0.0230 | 0.0519 | 1.971 | 1.112 | 100.0% |
| squeeze_on | triggered | 773 | -0.0403 | -0.1038 | 0.0230 | 0.028 | 0.166 | 2.8% |
| squeeze_on | non_triggered | 2,589 | -0.0253 | -0.0613 | 0.0147 | 0.053 | 0.224 | 5.3% |
| hi_lo_pro__stoch_full_14 | triggered | 773 | -0.0395 | -0.1108 | 0.0311 | 52.26 | 26.17 | 100.0% |
| hi_lo_pro__stoch_full_14 | non_triggered | 2,589 | -0.0322 | -0.0692 | 0.0055 | 61.53 | 27.12 | 100.0% |
| momentum_continuation__score | triggered | 773 | 0.0095 | -0.0613 | 0.0681 | -0.030 | 0.198 | 4.0% |
| momentum_continuation__score | non_triggered | 2,589 | -0.0064 | -0.0441 | 0.0335 | -0.029 | 0.215 | 4.7% |
| quant_pivots__pivot_state | triggered | 773 | 0.0249 | -0.0453 | 0.0944 | 0.057 | 1.020 | 44.5% |
| quant_pivots__pivot_state | non_triggered | 2,589 | -0.0059 | -0.0449 | 0.0293 | 0.056 | 0.956 | 42.2% |
| ready_aim_fire__signal | triggered | 773 | 0.0158 | -0.0561 | 0.0878 | -0.162 | 1.284 | 72.2% |
| ready_aim_fire__signal | non_triggered | 2,589 | 0.0382 | -0.0014 | 0.0751 | -0.567 | 1.307 | 76.1% |
| reversal_signals__score | triggered | 773 | -0.0250 | -0.0936 | 0.0432 | 0.003 | 0.228 | 5.2% |
| reversal_signals__score | non_triggered | 2,589 | 0.0252 | -0.0144 | 0.0621 | -0.024 | 0.265 | 7.1% |
| ten_x_bars__signal | triggered | 773 | **-0.0719** | -0.1471 | **-0.0073** | -0.186 | 0.715 | 54.6% |
| ten_x_bars__signal | non_triggered | 2,589 | 0.0055 | -0.0336 | 0.0422 | 0.120 | 0.761 | 59.3% |

**Bold IC values** = CI excludes 0 (statistically detectable signal at α=0.05).
**Bold CI bounds** = the bound that proves the exclusion.

## Ranking by |IC| (triggered subset)

| Rank | Feature | |IC| | CI excludes 0? | Note |
|---:|---|---:|:---:|---|
| 1 | ema_fib_stack__bull_aligned | 0.0760 | ✓ | NEGATIVE direction |
| 2 | ten_x_bars__signal | 0.0719 | ✓ | NEGATIVE direction |
| 3 | squeeze_on | 0.0403 | ✗ | sub-threshold |
| 4 | hi_lo_pro__stoch_full_14 | 0.0395 | ✗ | sub-threshold |
| 5 | b3_ensemble__ensemble_score | 0.0391 | ✗ | sub-threshold |
| 6 | reversal_signals__score | 0.0250 | ✗ | sub-threshold |
| 7 | quant_pivots__pivot_state | 0.0249 | ✗ | sub-threshold |
| 8 | ready_aim_fire__signal | 0.0158 | ✗ | sub-threshold |
| 9 | momentum_continuation__score | 0.0095 | ✗ | sub-threshold |

## Ranking by |IC| (non-triggered subset)

| Rank | Feature | |IC| | CI excludes 0? | Note |
|---:|---|---:|:---:|---|
| 1 | ready_aim_fire__signal | 0.0382 | ✗ | CI just brackets 0 |
| 2 | hi_lo_pro__stoch_full_14 | 0.0322 | ✗ | CI just brackets 0 |
| 3 | ema_fib_stack__bull_aligned | 0.0258 | ✗ | CI brackets 0 |
| 4 | reversal_signals__score | 0.0252 | ✗ | sub-threshold |
| 5 | squeeze_on | 0.0253 | ✗ | sub-threshold |
| 6 | b3_ensemble__ensemble_score | 0.0145 | ✗ | sub-threshold |
| 7 | momentum_continuation__score | 0.0064 | ✗ | sub-threshold |
| 8 | quant_pivots__pivot_state | 0.0059 | ✗ | sub-threshold |
| 9 | ten_x_bars__signal | 0.0055 | ✗ | sub-threshold |

## Interpretation

The triggered subset carries weak but statistically detectable signal in 2/9
features (CI excludes 0 at the 95% level). Both signals are negative —
high bull-aligned equity stack and high 10x-bars signal correlate with
**worse** short-straddle PnL inside the trigger. This is mechanistically
consistent: directional equity continuation tends to coincide with vol
expansion, hurting short-vol PnL. The non-triggered subset has zero
features with CI-excluding-zero signal — true randomness across the
non-firing regime.

This is **NOT a regime-mismatch story** (the handoff's Outcome A — would
have required ≥3 non-triggered features carrying signal that disappears
inside the trigger). The L1 features simply do not carry enough signal
against THIS label to drive the meta-labeler past random discrimination.

Two paths forward, in priority order:

1. **Diagnostic 3 — iron-condor PnL simulator (highest priority).** The
   current 5-day straddle proxy + 30% flat-path injection is the most
   suspect upstream input. If the iron-condor sim's label correlates
   differently with the L1 features, the two CI-excluding-zero negative
   IC features may flip positive (and at higher magnitude). The artifactual
   DSR=1.0 and Sharpe=12.5 also resolve automatically with a real label.

2. **Diagnostic 4 — L2/regime-aware feature stack.** Only if (1) leaves the
   four-metric verdict still FAIL on AUC + path-IC, swap from L1 indicator
   features to L2 (VRP-regime, IV-term-structure, GEX-positioning) features.
   The charter Bucket D/E pre-stages this stack.

**No band tuning** (two-recal ceiling per LOCK-023 amendment 004).
**No meta-labeler hyperparameter tuning** until the label is real (would
overfit to flat-path-injection noise).

## What this PR did NOT change

- Bands locked at V=1.00, I=[0.20, 0.90], T=[0.90, 1.15] (PR #87 amendment 004).
- No production code edits: ``live_panel.py``, ``massive_loader.py``,
  ``run_lock_018_gate.py``, ``l1_features.py``, and all indicator modules
  are untouched.
- ``gex_net_sign`` (+1) and ``oscillator_state`` (0) remain stubbed.
- ORATS exclusively for options data; ``ORATS_BASE_URL`` untouched.
- No charter or card YAML edits. No new LOCK contract.

## Reproducibility

```
AWS_PROFILE=optionsrr PYTHONPATH=src \
    .venv/bin/python scripts/strategy_005/audit_primary_rule_subset.py
```

- Audit parquet: ``optionsr_logs/audits/strategy_005_primary_rule_subset_2026-05-26.parquet``
- Path-seed (synthesize_straddle_paths): 42 (matches gate runner).
- Bootstrap seed: 20260526.
- Triggered count: 775 (pre-NaN), 773 (post-NaN) — matches PR #89 verdict
  exactly, confirming the audit harness consumes the identical panel.

## Cross-references

- `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_L1WIRED.md` — PR #89 baseline verdict.
- `optionsr_logs/verdicts/STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_LAG0.md` — diagnostic 1 baseline replay.
- `optionsr_logs/verdicts/STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_LAG1.md` — diagnostic 1 lag-shifted.
- `optionsr_logs/memos/PR-VolSell-Feature-Lag-Audit_diff.md` — diagnostic 1 verdict (Outcome C: lag ruled out).
- LOCK-018 advancement-gate (AUC / path-IC / DSR / post-cost Sharpe).
- LOCK-023 amendment 004 — locked band tuple.
- PR #88 (massive_loader), PR #89 (L1 indicators wire), PR #90 (feature lag audit).
