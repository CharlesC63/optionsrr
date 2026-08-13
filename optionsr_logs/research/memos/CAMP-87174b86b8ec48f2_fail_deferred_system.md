# Edge memo — EDGE-15-weekly-wires-system

**Written:** 2026-08-13T02:24:31.506769+00:00
**Correlation id:** CAMP-87174b86b8ec48f2
**Hypothesis:** H-b2719007-BACKLOG  ·  **Sleeve:** EDGE-15-weekly-wires-system
**Outcome:** fail_deferred_system

## Executive summary
The edge proposes: Completed-period statistical levels (L1/L2) are focal points: dip-buyers, systematic rebalancers, and market-maker inventory mean-reversion supply bounce demand at first tests, while hedgers bid short-dated put premium for protection exactl… The deterministic gate returned **FAIL** (advanced=False). Per-event Sharpe was -0.134 (95% CI -0.196..-0.075) with a max drawdown of 1480113.3422. Recommendation: hold for review

## 1. Hypothesis & mechanism

Completed-period statistical levels (L1/L2) are focal points: dip-buyers, systematic rebalancers, and market-maker inventory mean-reversion supply bounce demand at first tests, while hedgers bid short-dated put premium for protection exactly there; selling the put spread at the first test monetizes that fear premium with defined risk. Full prereg: sleeves/H2/weekly_wires/spec.yaml (etched, hash-pinned).

## 2. Literature & prior

Prior: weak. No published references located.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | system:weekly_wires.system_score > grid[50.0, 55.0, 60.0, 65.0, 70.0] |
| confirmation | the score itself composes weekly-trend qualification + level-test proximity + first-touch ordinal; options-data conditioning (S-IV) is the meta-label phase, not this trigger |
| structure | put_credit_vertical |
| stops/targets | deck: GTC buyback at 80% max profit, out by Wednesday of expiry week, never hold to expiration — DOCUMENTED ONLY; the v1 campaign prices the wired sim's own hold-to-expiry intrinsic settlement (spec.yaml exit_policy) |
| sample_target | 25 instances |

> **UNPRICED-MANAGEMENT:** This spec pre-registers stop/management rules, but no wired sim prices a stop path: every gate-read series is hold-to-settlement (unmanaged). The series historically named 'oos_net_stopfill' is exactly that unmanaged series (honest alias: 'oos_net_unmanaged'); the stops prose was NOT priced and does not affect any verdict. Flag-only: rejecting such specs instead is an operator option (see research.unpriced_management docstring).

## 4. Deterministic gate

**Verdict:** FAIL (advanced=False); stage-B FAIL; disjoint-OOS delta-1 UNDERPOWERED

| metric | value | ship-rule |
| --- | --- | --- |
| AUC | 0.5074 | ≥ 0.55 |
| path-IC | 0.0069 | ≥ 0.04 |
| DSR | 0.0000 | > 0.95 |
| net Sharpe √(events/yr) | -1.6095 | > 1.0 |
| OOS net Sharpe | -1.1603 | confirm |
| OOS DSR | 0.0073 | confirm |
| minBTL events | 13472.8 | n_study=5 |

The four-metric advancement gate (LOCK-030; ship rule AUC≥0.55, path-IC≥0.04, DSR>0.95, Sharpe>1.0) is the binding pass/fail. The disjoint-OOS delta-1 confirmation (#113 lesson) must also survive for an ADVANCE.

_DSR basis: daily-aggregated, HAC-standardized Sharpe (per-trade-date units, Newey-West Bartlett long-run variance at L = 2*H_max — LOCK-027 amendment 003), with estimation-noise sigma_SR (lower-bound hurdle). sigma_SR falls back to the observed Sharpe's own estimation error because the empirical cross-trial dispersion, though plumbed through the gate, is unpopulated (R9(a), LOCK-035 amendment 002; `gates.py` forwards `trial_sharpes` into `deflated_sharpe`, but the `CampaignResult` arrays default to None so the `trial_sharpes is not None` branch is never taken; on the daily-HAC basis that branch additionally RAISES until the activating amendment settles the pool's basis). The selection-bias hurdle is therefore a LOWER bound and this DSR is an UPPER bound on the true deflated value._

**Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015):** -0.1337 on the per-observation (DSR) scale — the observed per-event Sharpe -0.1337 deflated for N = 5 simultaneous trials (Bonferroni; haircut ratio 0.0000, adjusted p = 1.0000). A second multiple-testing lens alongside the DSR; report-only, it does NOT change the gate verdict.

Gate note: stage_b=FAIL, delta1=UNDERPOWERED

## 5. Empirical analysis

### 5.1 PnL distribution

| stat | value |
| --- | --- |
| mean | -63.9271 |
| median | 8.2661 |
| std | 478.0517 |
| skew | -3.0925 |
| kurt | 68.2306 |
| min | -11707.6411 |
| max | 8832.4963 |
| p5 | -712.0612 |
| p95 | 413.5461 |

![Return histogram](./CAMP-87174b86b8ec48f2/return_histogram.png)

### 5.2 Equity curve & drawdown

![Equity curve](./CAMP-87174b86b8ec48f2/equity_curve.png)

![Drawdown](./CAMP-87174b86b8ec48f2/drawdown.png)

| stat | value |
| --- | --- |
| max_dd | 1480113.3422 |
| max_dd_duration_days | 844.0 |
| recovery_days | n/a |

### 5.3 Per-ticker breakdown

![Per ticker](./CAMP-87174b86b8ec48f2/per_ticker_bar.png)

| ticker | n | mean_pnl | hit_rate | sharpe |
| --- | --- | --- | --- | --- |
| EDGE-15-weekly-wires-system | 21889 | -63.9271 | 0.524 | -0.134 |

_Note: CampaignResult carries no per-event ticker label, so this is a single portfolio bucket, not a fabricated per-name split._

### 5.4 IS vs OOS coherence

| stat | value |
| --- | --- |
| is_sharpe | -0.134 |
| oos_sharpe | -0.096 |
| ratio | 0.721 |
| sign_agreement | 1.0 |

IS and OOS means agree in sign; the OOS/IS Sharpe ratio quantifies how much the edge held out of sample (a ratio near 1.0 is coherent, near 0 is decay).

### 5.5 Cost sensitivity

![Cost sensitivity](./CAMP-87174b86b8ec48f2/cost_sensitivity.png)

| cost_multiplier | mean_pnl_after_costs |
| --- | --- |
| 0.5 | -37.6722 |
| 1.0 | -63.9271 |
| 1.5 | -90.1821 |
| 2.0 | -116.4370 |

_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an incremental per-event cost proxy is re-deducted (monotone by construction)._

### 5.6 Capacity sketch

| stat | value |
| --- | --- |
| avg_contracts | 1.00 |
| peak_concurrent | 226.0 |
| est_capacity_usd | 2260000 |

_Capacity is illustrative (no contract/notional data exists in CampaignResult)._

## 6. Sharpe bootstrap CI

95% CI = (-0.1964, -0.1337, -0.0752); n_bootstrap = 1000; method = stationary block, block_size = sqrt(n).
- **Lo (2002) serial-correlation-adjusted Sharpe (REPORTED — not a gate):** q=12; eta(q)/√q correction factor = 0.6695 (naive √q·SR = -0.4632 → Lo eta(q)·SR = -0.3101); positive serial correlation deflates the annualized Sharpe.

## 7. Nearest cemetery analog

No comparable cemetery entry within similarity threshold.

## 8. Board critique

Board did not run: no reviewers available (framing: gate-fail).

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 25+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** hold for review

---
*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*
