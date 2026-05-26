# PR-VolSell-Walk-Forward-Expanded-Universe — summary

**Branch:** `feat/strategy-005-walk-forward-expanded`
**Diagnostic:** 3.9 — universe-expansion follow-up to PR #95 (diagnostic 3.8).
**Variant under test (frozen):** `wing_delta=0.08, target_dte=21, management_style=close_at_30pct`
**Universe:** PILOT_UNIVERSE_23 (all 23 pilot ETFs) — expanded from PR #95's TRAINING_UNIVERSE_3 (SPY/QQQ/IWM)

## Outcome: **D — Catastrophic. LOCK-024 INDEFINITELY BLOCKED.**

The variant is profitable on SPY/QQQ/IWM and loss-making on the broader
23-ETF pilot universe. Every Sharpe number flipped sign:
- In-sample: +1.94 → **-1.86**
- Pooled OOS: +1.12 → **-1.89**
- Every per-fold Sharpe below 0.5 (the strongest possible D signal)

The PR #95 noise hypothesis is decisively rejected. The 3-ETF
result was a **universe-selection artifact**, not small-sample noise.

## Side-by-side per-fold Sharpe (PR #95 vs this PR)

| fold_id | OOS window | PR #95 (3 ETFs) | this PR (23 ETFs) | Δ |
|---|---|---:|---:|---:|
| in_sample_ref | 2021-12 → 2026-05 | +1.9395 | **-1.8630** | -3.80 |
| f1 | 2023-06 → 2024-05 | +2.0348 | **+0.1625** | -1.87 |
| f2 | 2024-06 → 2025-05 | +0.4874 | **-1.6582** | -2.15 |
| f3 | 2025-06 → 2026-05 | +1.3193 | **-3.3537** | -4.67 |
| pooled_oos | 2023-06 → 2026-05 | +1.1159 | **-1.8883** | -3.00 |

Every row flips sign. Trade count grew 7-8× as expected (handoff sanity
gate ≥1.8× → actual 7.21×, passes); the variance-reduction lever did
fire, but the mean PnL collapsed harder than variance shrank.

## Bootstrap 95% CI on f2 Sharpe

`bootstrap_sharpe_ci(f2_pnl, span_years=1.00, n_iters=1000, seed=20260526)`:
- point estimate: **-1.659**
- 95% CI: **[-3.390, +0.100]**

CI upper bound is well below 0.5; CI barely crosses zero. The PR #95
borderline (0.487) was not noise-bound — it was masking a universe-
generalisation failure.

## Shuffle-control fingerprint (sharp contrast with PR #95)

| | PR #95 (3 ETFs) | this PR (23 ETFs) |
|---|---|---|
| shuffle range | 0.73 → 1.77 (factor 2.4) | -1.16 → -0.96 (factor 1.2) |
| shuffle mean | 1.16 | **-1.07** |
| reading | small-sample noise | **uniformly loss-making across all random partitions** |

No lucky bucket exists on the broader universe. The variant is loss-making
on every reasonable random slice.

## Pooled OOS Sharpe + recommended forward-expectation Sharpe

- Pooled OOS Sharpe (23 ETFs) = **-1.89**
- Forward-expectation Sharpe on any reasonable production deployment universe = **negative** with high confidence
- The +1.92 in-sample number and the +1.12 PR #95 OOS number are both **specific to SPY/QQQ/IWM** and do not generalise

## Does the noise hypothesis from PR #95 hold up?

**No.** The hypothesis predicted that adding ~3× more trades per fold
would tighten Sharpe standard error and pull f2 above 0.5. Instead it
revealed that the entire variant is loss-making outside the
SPY/QQQ/IWM cohort. Sample-size expansion did not reveal a noise-bound
version of the 3-ETF result — it revealed a fundamentally different
result. The mean of the underlying PnL distribution is different across
universes, not the standard error of its estimate.

This is a **survivorship-bias-by-universe-construction** finding. The
training universe was chosen at the start of the campaign to be the 3
most-liquid index ETFs because they would yield the cleanest signal. The
"cleanest signal" turned out to be specific to those three names: 8Δ wings
work on broad-index ETFs because their realised tail moves are tame, and
the close_at_30pct exit captures large credits relative to actual realised
moves. On sector / industry / single-theme ETFs the wings get tagged and
the early exit rarely fires before a loss.

## Recommended next-PR direction

Not another structural sweep. The next PR is a thesis review. Three
options for the operator to choose between:

1. **Restrict Strategy 005 to the 3-ETF basket** by an explicit charter
   amendment, and accept the variance of a 3-name basket. The 3-ETF
   result is real for those names.
2. **Retire the (0.08, 21, close_at_30pct) tuple** for the broad universe
   and re-explore the structural grid against the 23-ETF panel from
   scratch (acknowledging that everything in PRs #93-#94-#95 was tuned
   to the 3-ETF cohort).
3. **Revisit the primary VRP+IV+Term trigger rule.** It is possible the
   bands themselves are tuned to SPY/QQQ/IWM's regime shape; if so the
   band work in earlier PRs needs OOS replication on the 23-ETF panel
   before any LOCK proceeds.

The handoff's suggested "conservative-variant tweak (back off toward
0.12Δ / close_at_25pct)" **does not address this finding** and should
not be the next PR.

## Artifacts

- Decision record: `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_EXPANDED_2026-05-26.md`
- Per-fold summary parquet: `optionsr_logs/audits/strategy_005_walk_forward_expanded_summary_2026-05-26.parquet`
- Shuffle-control parquet: `optionsr_logs/audits/strategy_005_walk_forward_expanded_shuffle_2026-05-26.parquet`
- Per-event long frame: `optionsr_logs/audits/strategy_005_walk_forward_expanded_events_2026-05-26.parquet`
- Driver: `scripts/strategy_005/run_walk_forward_expanded.py`
- New helper: `bootstrap_sharpe_ci` in `src/optionsr/strategies/strategy_005_vrp_ic_index/walk_forward.py`
- Tests: `tests/strategies/strategy_005/test_walk_forward_expanded.py` (4/4 pass; PR #95 suite 5/5 still passes)
