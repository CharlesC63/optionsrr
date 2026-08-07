# Edge memo — EDGE-13-squeeze-ultra-system

**Written:** 2026-08-07T23:53:46.303115+00:00
**Correlation id:** CAMP-d969f15d3dc646f9
**Hypothesis:** H-5bede2cd-BACKLOG  ·  **Sleeve:** EDGE-13-squeeze-ultra-system
**Outcome:** UNDERPOWERED (n_events below minBTL; NOT cemeteried, no advancement).

## Executive summary
The edge proposes: Volatility compression (Bollinger inside the Keltner envelope) marks positioning withdrawal; the release resolves directionally because re-leveraging by systematic vol-target and momentum flows is auto-correlated, and the 8/13/21 pullback e… The deterministic gate returned **UNDERPOWERED** (advanced=False). Per-event Sharpe was -0.063 (95% CI -0.146..0.008) with a max drawdown of 261926.5383. Recommendation: Hold for more data; the sample is too thin for the gate to rule. Re-run once additional qualifying events accrue.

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

**Verdict:** UNDERPOWERED (advanced=False); stage-B UNDERPOWERED; disjoint-OOS delta-1 UNDERPOWERED

| metric | value | ship-rule |
| --- | --- | --- |
| AUC | 0.4974 | ≥ 0.55 |
| path-IC | -0.0061 | ≥ 0.04 |
| DSR | 0.0142 | > 0.95 |
| net Sharpe √(events/yr) | -0.8552 | > 1.0 |
| OOS net Sharpe | -0.9072 | confirm |
| OOS DSR | 0.0181 | confirm |
| minBTL events | 7808.6 | n_study=5 |

The four-metric advancement gate (LOCK-030; ship rule AUC≥0.55, path-IC≥0.04, DSR>0.95, Sharpe>1.0) is the binding pass/fail. The disjoint-OOS delta-1 confirmation (#113 lesson) must also survive for an ADVANCE.

_DSR basis: daily-aggregated, HAC-standardized Sharpe (per-trade-date units, Newey-West Bartlett long-run variance at L = 2*H_max — LOCK-027 amendment 003), with estimation-noise sigma_SR (lower-bound hurdle). sigma_SR falls back to the observed Sharpe's own estimation error because the empirical cross-trial dispersion, though plumbed through the gate, is unpopulated (R9(a), LOCK-035 amendment 002; `gates.py` forwards `trial_sharpes` into `deflated_sharpe`, but the `CampaignResult` arrays default to None so the `trial_sharpes is not None` branch is never taken; on the daily-HAC basis that branch additionally RAISES until the activating amendment settles the pool's basis). The selection-bias hurdle is therefore a LOWER bound and this DSR is an UPPER bound on the true deflated value._

**Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015):** -0.0630 on the per-observation (DSR) scale — the observed per-event Sharpe -0.0630 deflated for N = 5 simultaneous trials (Bonferroni; haircut ratio 0.0000, adjusted p = 1.0000). A second multiple-testing lens alongside the DSR; report-only, it does NOT change the gate verdict.

Gate note: n_events < minBTL (no FAIL, no cemetery row) per LOCK-027

## 5. Empirical analysis

### 5.1 PnL distribution

| stat | value |
| --- | --- |
| mean | -28.8424 |
| median | -81.5827 |
| std | 457.9694 |
| skew | 6.8300 |
| kurt | 170.2903 |
| min | -4392.1056 |
| max | 14477.8866 |
| p5 | -519.1949 |
| p95 | 654.9633 |

![Return histogram](./CAMP-d969f15d3dc646f9/return_histogram.png)

### 5.2 Equity curve & drawdown

![Equity curve](./CAMP-d969f15d3dc646f9/equity_curve.png)

![Drawdown](./CAMP-d969f15d3dc646f9/drawdown.png)

| stat | value |
| --- | --- |
| max_dd | 261926.5383 |
| max_dd_duration_days | 478.0 |
| recovery_days | n/a |

### 5.3 Per-ticker breakdown

![Per ticker](./CAMP-d969f15d3dc646f9/per_ticker_bar.png)

| ticker | n | mean_pnl | hit_rate | sharpe |
| --- | --- | --- | --- | --- |
| EDGE-13-squeeze-ultra-system | 7200 | -28.8424 | 0.311 | -0.063 |

_Note: CampaignResult carries no per-event ticker label, so this is a single portfolio bucket, not a fabricated per-name split._

### 5.4 IS vs OOS coherence

| stat | value |
| --- | --- |
| is_sharpe | -0.063 |
| oos_sharpe | -0.039 |
| ratio | 0.620 |
| sign_agreement | 1.0 |

IS and OOS means agree in sign; the OOS/IS Sharpe ratio quantifies how much the edge held out of sample (a ratio near 1.0 is coherent, near 0 is decay).

### 5.5 Cost sensitivity

![Cost sensitivity](./CAMP-d969f15d3dc646f9/cost_sensitivity.png)

| cost_multiplier | mean_pnl_after_costs |
| --- | --- |
| 0.5 | -3.0693 |
| 1.0 | -28.8424 |
| 1.5 | -54.6155 |
| 2.0 | -80.3887 |

_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an incremental per-event cost proxy is re-deducted (monotone by construction)._

### 5.6 Capacity sketch

| stat | value |
| --- | --- |
| avg_contracts | 1.00 |
| peak_concurrent | 119.0 |
| est_capacity_usd | 1190000 |

_Capacity is illustrative (no contract/notional data exists in CampaignResult)._

## 6. Sharpe bootstrap CI

95% CI = (-0.1459, -0.0630, 0.0076); n_bootstrap = 1000; method = stationary block, block_size = sqrt(n).
- **Lo (2002) serial-correlation-adjusted Sharpe (REPORTED — not a gate):** q=12; eta(q)/√q correction factor = 0.7613 (naive √q·SR = -0.2182 → Lo eta(q)·SR = -0.1661); positive serial correlation deflates the annualized Sharpe.

## 7. Nearest cemetery analog

No comparable cemetery entry within similarity threshold.

## 8. Board critique

Board did not run: no reviewers available (framing: underpowered).

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 25+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** Hold for more data; the sample is too thin for the gate to rule. Re-run once additional qualifying events accrue.

---
*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*
