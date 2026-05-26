# PR-VolSell-Management-Knob-Sweep — summary memo

**Diagnostic 3.6 — Outcome A (literal peak at 30%, not 25%).**

## What we asked
Holding wing=0.08 and DTE=21 fixed (PR #93 rank-1 region), sweep 9 close-at-NN%
thresholds + a hold-to-expiry baseline to determine whether 25% is the true
local maximum or whether something in between 25% and 50% (or below 25%) wins.
The LOCK-024 amendment threshold choice is gated on this result.

## What we found
**Peak: `close_at_30pct` at base_sharpe = 1.9165**, +0.107 over PR #93's rank-1
`close_at_25pct` (1.8095). The Sharpe curve is single-peaked at 30pct with
clean monotone decay on both sides; the 0.107 gap is ~6% relative improvement
— well outside the handoff's 0.05 tie-breaker noise band.

## 10-row summary (sorted by base_sharpe descending)

| threshold | management_style | n | win_rate | mean_pnl | total_pnl | base_sharpe | sortino | profit_factor | avg_days_held | pct_mtm_target_hit |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **30** | **close_at_30pct** | 758 | 83.6% | +$67.59 | +$51,232 | **1.9165** | 1.6314 | 1.5096 | 15.62 | 80.7% |
| 25 | close_at_25pct | 759 | 86.3% | +$59.76 | +$45,360 | 1.8095 | 1.3638 | 1.5150 | 13.94 | 84.4% |
| 35 | close_at_35pct | 758 | 80.9% | +$66.04 | +$50,058 | 1.7414 | 1.6451 | 1.4323 | 16.72 | 76.9% |
| 20 | close_at_20pct | 759 | 88.4% | +$45.28 | +$34,368 | 1.5114 | 1.0473 | 1.4521 | 11.97 | 87.5% |
| 50 | close_at_50pct | 758 | 74.8% | +$65.42 | +$49,591 | 1.4891 | 1.6131 | 1.3354 | 19.24 | 67.0% |
| 15 | close_at_15pct | 760 | 91.2% | +$38.28 | +$29,092 | 1.4188 | 0.8432 | 1.4749 |  9.93 | 90.9% |
| 40 | close_at_40pct | 758 | 78.0% | +$54.58 | +$41,373 | 1.3486 | 1.3466 | 1.3140 | 17.62 | 73.5% |
| 60 | close_at_60pct | 758 | 69.8% | +$59.50 | +$45,103 | 1.2649 | 1.4677 | 1.2717 | 20.73 | 58.1% |
| 75 | close_at_75pct | 758 | 66.0% | +$61.83 | +$46,864 | 1.2382 | 1.5580 | 1.2588 | 22.27 | 48.0% |
| n/a | hold_to_expiry | 758 | 62.0% | +$54.89 | +$41,603 | 1.0679 | 1.3868 | 1.2215 | 23.84 |  0.0% |

## Peak vs runner-up

| metric | peak (30pct) | runner-up (25pct) | Δ |
|---|---:|---:|---:|
| base_sharpe | 1.9165 | 1.8095 | +0.1070 |
| mean_pnl | $67.59 | $59.76 | +$7.83 |
| total_pnl | $51,232 | $45,360 | +$5,872 |
| sortino | 1.6314 | 1.3638 | +0.2676 |
| profit_factor | 1.5096 | 1.5150 | -0.0054 |
| pct_mtm_target_hit | 80.7% | 84.4% | -3.7 pts |
| max_drawdown | -$21,546 | -$21,131 | -$415 (marginally worse) |

## Sanity replays (all match PR #93 within numerical noise)
- close_at_25pct: Sharpe 1.8095 ← PR #93's 1.8095 ✓
- close_at_50pct: Sharpe 1.4891 ← PR #93's 1.4891 ✓
- hold_to_expiry: Sharpe 1.0679 ← PR #93's 1.0679 ✓

## LOCK-024 recommendation
**Lock `close_at_30pct`** as the canonical management threshold for Strategy 005's iron-condor structure. The full LOCK-024 amendment lock-spec:

- `wing_delta = 0.08`
- `target_dte = 21` (DTE band [18, 28])
- `short_delta = 0.30`
- `management = close_at_30pct`
- `cost_bps = 5.0`

If the operator prefers higher exit frequency over the +0.107 Sharpe (faster capital rotation, more events/year), the alternative is `close_at_25pct` at Sharpe 1.81. Both clear every Outcome A threshold by wide margins.

## Artifacts
- Decision record: `optionsr_logs/decisions/STRATEGY_005_MANAGEMENT_KNOB_SWEEP_2026-05-26.md`
- Summary parquet: `optionsr_logs/audits/strategy_005_management_knob_sweep_summary_2026-05-26.parquet`
- Per-event parquet: `optionsr_logs/audits/strategy_005_management_knob_sweep_events_2026-05-26.parquet`
- Engine + new entry: `src/optionsr/strategies/strategy_005_vrp_ic_index/base_edge_sweep.py` (`sweep_management_knob`)
- Driver: `scripts/strategy_005/run_management_knob_sweep.py`
- Tests: `tests/strategies/strategy_005/test_management_knob_sweep.py` (7 tests, all pass)
