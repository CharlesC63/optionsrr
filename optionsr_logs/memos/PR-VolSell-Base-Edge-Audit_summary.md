# PR-VolSell-Base-Edge-Audit — summary memo

**Diagnostic 3.5 — Outcome A** (profitable variant found; base strategy DOES have edge when structurally well-parameterized).

## What we asked
Does any iron-condor structural variant (3 wing × 3 DTE × 3 management = 27
variants) produce positive base-Sharpe on the VRP-IC-Index triggered subset?
If yes → unblocks diagnostic 4 (L2/regime feature stack). If no → VRP-IC-Index
thesis needs revision.

## What we found
**Yes — 8 of 27 variants clear `base_sharpe ≥ 0.5`** (the Outcome A threshold).
**13 of 27** clear `base_sharpe > 0` outright. The winning variant:

| Variant | n | win_rate | mean_pnl | total_pnl | max_drawdown | base_sharpe | profit_factor |
|---|---:|---:|---:|---:|---:|---:|---:|
| **w08_d21_close_at_25pct** | 759 | 86.3% | +$59.76 | +$45,360 | -$21,131 | **1.81** | 1.515 |

## Top-3 by base_sharpe

| Variant | base_sharpe | win_rate | mean_pnl |
|---|---:|---:|---:|
| w08_d21_close_at_25pct | 1.81 | 86.3% | +$59.76 |
| w12_d21_close_at_25pct | 1.69 | 84.0% | +$45.99 |
| w08_d30_close_at_25pct | 1.50 | 85.9% | +$54.85 |

All three combine **tight wings (8-12Δ) + early management (close at 25%)** — the structural pattern that resolves PR #92's negative-Sharpe verdict.

## Baseline-vs-best comparison

| Metric | PR #92 baseline (16Δ/30/hold) | Winner (8Δ/21/close25%) | Δ |
|---|---:|---:|---:|
| base_sharpe | -0.19 | **+1.81** | **+2.00** |
| win_rate | 55.9% | **86.3%** | +30.4 pts |
| mean PnL/event | -$7.90 | **+$59.76** | +$67.66 |
| total PnL (775 events) | -$5,874 | **+$45,360** | +$51,234 |
| max drawdown | -$36,551 | **-$21,131** | improved |
| mean DTE held | 29.6 | 13.9 | -15.7 |

## Mechanism

Three independent knobs all favor "shorter, tighter, exit-early":
- **Tighter wings (8Δ)** cap tail losses sooner — the 16Δ wings PR #92 ran were wide enough that breached events lost ~2× credit.
- **Shorter DTE (21)** captures most theta in the first 20 days; the last 10 days add tail risk without proportional gain.
- **Close-at-25%** captures the most-common theta-decay path and avoids the long-tail loss path inherent to short-vol.

## Caveat
Close-at-* MTM uses Black-Scholes with per-leg IV back-solved from entry chain
mids (intermediate-day ORATS chains not pulled — ~10k extra chain pulls to
keep the PR tractable). A separate validation PR should spot-check ~50 events
against real intermediate-day chain mids before live trading.

## Recommended next PR
**LOCK-024 amendment: lock 8Δ/21-DTE/close-at-25%-of-credit as the canonical
IC structure**, then re-run LOCK-018 gate on the winning variant's labels.
The 759 priced events at base Sharpe 1.81 give the meta-labeler real signal
to learn against. If AUC/path-IC still FAIL despite a Sharpe-positive base,
THEN proceed to diagnostic 4 (L2/regime feature stack). Base-strategy edge
audit is now closed (positive); meta-labeler audit can resume on a footing
that wasn't possible before.

## Artifacts
- Decision record: `optionsr_logs/decisions/STRATEGY_005_BASE_EDGE_SWEEP_2026-05-26.md`
- Summary parquet: `optionsr_logs/audits/strategy_005_base_edge_sweep_summary_2026-05-26.parquet`
- Per-event parquet (all 27 variants): `optionsr_logs/audits/strategy_005_base_edge_sweep_events_2026-05-26.parquet`
- Engine: `src/optionsr/strategies/strategy_005_vrp_ic_index/base_edge_sweep.py`
- Driver: `scripts/strategy_005/run_base_edge_sweep.py`
- Tests: `tests/strategies/strategy_005/test_base_edge_sweep.py`
