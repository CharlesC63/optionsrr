# Edge memo — EDGE-13-squeeze-ultra-system

**Written:** 2026-08-13T02:48:03.343396+00:00
**Correlation id:** CAMP-419977b8d2e34f2f
**Hypothesis:** H-5bede2cd-BACKLOG  ·  **Sleeve:** EDGE-13-squeeze-ultra-system
**Outcome:** pre_gate

## Executive summary
The edge proposes: Volatility compression (Bollinger inside the Keltner envelope) marks positioning withdrawal; the release resolves directionally because re-leveraging by systematic vol-target and momentum flows is auto-correlated, and the 8/13/21 pullback e… The deterministic gate did not run (the campaign was blocked before it). Per-event Sharpe was -0.111 (95% CI -0.186..-0.043) with a max drawdown of 717480.8995. Recommendation: hold for review

## 1. Hypothesis & mechanism

Volatility compression (Bollinger inside the Keltner envelope) marks positioning withdrawal; the release resolves directionally because re-leveraging by systematic vol-target and momentum flows is auto-correlated, and the 8/13/21 pullback entry buys that flow where trend-following funds re-accumulate. Full prereg: sleeves/H3/squeeze_ultra/spec.yaml (etched, hash-pinned).

## 2. Literature & prior

Prior: weak. No published references located.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | system:squeeze_ultra.system_score > grid[50.0, 55.0, 60.0, 65.0, 70.0] |
| confirmation | the score itself composes squeeze release + EMA-stack alignment + entry-zone proximity (70 = release + full alignment exactly; 50 = half-credit on all components); options-data conditioning (S-IV) is the meta-label phase, not this trigger |
| structure | debit_vertical |
| stops/targets | deck: 1/3 off at +1.5x ATR(14), 1/3 at +2.5x ATR(14), conditions-stop on EMA-stack break — DOCUMENTED ONLY; the v1 campaign prices the wired sim's own hold/exit semantics (spec.yaml exit_policy) |
| sample_target | 25 instances |

> **UNPRICED-MANAGEMENT:** This spec pre-registers stop/management rules, but no wired sim prices a stop path: every gate-read series is hold-to-settlement (unmanaged). The series historically named 'oos_net_stopfill' is exactly that unmanaged series (honest alias: 'oos_net_unmanaged'); the stops prose was NOT priced and does not affect any verdict. Flag-only: rejecting such specs instead is an operator option (see research.unpriced_management docstring).

## 4. Deterministic gate

The gate did not run (campaign blocked before evaluation).

## 5. Empirical analysis

### 5.1 PnL distribution

| stat | value |
| --- | --- |
| mean | -53.2784 |
| median | -91.8334 |
| std | 481.4974 |
| skew | 4.2458 |
| kurt | 119.0389 |
| min | -5842.1022 |
| max | 14477.8866 |
| p5 | -572.0380 |
| p95 | 639.9644 |

![Return histogram](./CAMP-419977b8d2e34f2f/return_histogram.png)

### 5.2 Equity curve & drawdown

![Equity curve](./CAMP-419977b8d2e34f2f/equity_curve.png)

![Drawdown](./CAMP-419977b8d2e34f2f/drawdown.png)

| stat | value |
| --- | --- |
| max_dd | 717480.8995 |
| max_dd_duration_days | 844.0 |
| recovery_days | n/a |

### 5.3 Per-ticker breakdown

![Per ticker](./CAMP-419977b8d2e34f2f/per_ticker_bar.png)

| ticker | n | mean_pnl | hit_rate | sharpe |
| --- | --- | --- | --- | --- |
| EDGE-13-squeeze-ultra-system | 12473 | -53.2784 | 0.281 | -0.111 |

_Note: CampaignResult carries no per-event ticker label, so this is a single portfolio bucket, not a fabricated per-name split._

### 5.4 IS vs OOS coherence

| stat | value |
| --- | --- |
| is_sharpe | -0.111 |
| oos_sharpe | -0.039 |
| ratio | 0.353 |
| sign_agreement | 1.0 |

IS and OOS means agree in sign; the OOS/IS Sharpe ratio quantifies how much the edge held out of sample (a ratio near 1.0 is coherent, near 0 is decay).

### 5.5 Cost sensitivity

![Cost sensitivity](./CAMP-419977b8d2e34f2f/cost_sensitivity.png)

| cost_multiplier | mean_pnl_after_costs |
| --- | --- |
| 0.5 | -26.5007 |
| 1.0 | -53.2784 |
| 1.5 | -80.0562 |
| 2.0 | -106.8339 |

_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an incremental per-event cost proxy is re-deducted (monotone by construction)._

### 5.6 Capacity sketch

| stat | value |
| --- | --- |
| avg_contracts | 1.00 |
| peak_concurrent | 119.0 |
| est_capacity_usd | 1190000 |

_Capacity is illustrative (no contract/notional data exists in CampaignResult)._

## 6. Sharpe bootstrap CI

95% CI = (-0.1857, -0.1107, -0.0433); n_bootstrap = 1000; method = stationary block, block_size = sqrt(n).
- **Lo (2002) serial-correlation-adjusted Sharpe (REPORTED — not a gate):** q=12; eta(q)/√q correction factor = 0.7397 (naive √q·SR = -0.3833 → Lo eta(q)·SR = -0.2835); positive serial correlation deflates the annualized Sharpe.

## 7. Nearest cemetery analog

No comparable cemetery entry within similarity threshold.

## 8. Board critique

Board: not requested.

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 25+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** hold for review

---
*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*
