# Edge memo — EDGE-TEST-memo

**Written:** 2026-06-09T12:00:00+00:00
**Correlation id:** CAMP-FIXED-0001
**Hypothesis:** H-fixed  ·  **Sleeve:** EDGE-TEST-memo
**Outcome:** CEMETERIED (deterministic gate FAIL; 252-trading-day moratorium).

## Executive summary
The edge proposes: Short the variance risk premium via iron condors when implied runs rich. The deterministic gate returned **FAIL** (advanced=False). Per-event Sharpe was 0.360 (95% CI -0.100..0.820) with a max drawdown of 14.0000. Recommendation: No re-proposal until the 252-trading-day moratorium lapses; revisit only with a materially different mechanism or data set.

## 1. Hypothesis & mechanism

Short the variance risk premium via iron condors when implied runs rich.

## 2. Literature & prior

**Prior strength:** moderate

**Supporting references:**
- Bakshi & Kapadia 2003 — index variance risk premium is negative

**Contradicting references:**
- Some 2019 — VRP compresses post-2010

**Nearest published analogs:**
- short straddle carry
- VIX futures roll-down

The variance risk premium is a documented, durable premium.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | monies_forecast.iv_fcst_ratio > 1.15 |
| confirmation | iv_pctile_1y elevated |
| structure | iron_condor |
| stops/targets | STOP -200% credit; SCALE +50% credit; force-close 5 DTE |
| sample_target | 25 instances |

> **UNPRICED-MANAGEMENT:** This spec pre-registers stop/management rules, but no wired sim prices a stop path: every gate-read series is hold-to-settlement (unmanaged). The series historically named 'oos_net_stopfill' is exactly that unmanaged series (honest alias: 'oos_net_unmanaged'); the stops prose was NOT priced and does not affect any verdict. Flag-only: rejecting such specs instead is an operator option (see research.unpriced_management docstring).

## 4. Deterministic gate

**Verdict:** FAIL (advanced=False); stage-B FAIL; disjoint-OOS delta-1 FAIL

| metric | value | ship-rule |
| --- | --- | --- |
| AUC | 0.6900 | ≥ 0.55 |
| path-IC | 0.4900 | ≥ 0.04 |
| DSR | n/a | > 0.95 |
| net Sharpe √(events/yr) | 0.2100 | > 1.0 |
| OOS net Sharpe | 1.2600 | confirm |
| OOS DSR | 0.8300 | confirm |
| minBTL events | N/A (n_study=1) | n_study=1 |

The four-metric advancement gate (LOCK-030; ship rule AUC≥0.55, path-IC≥0.04, DSR>0.95, Sharpe>1.0) is the binding pass/fail. The disjoint-OOS delta-1 confirmation (#113 lesson) must also survive for an ADVANCE.

_DSR basis: daily-aggregated, HAC-standardized Sharpe (per-trade-date units, Newey-West Bartlett long-run variance at L = 2*H_max — LOCK-027 amendment 003), with estimation-noise sigma_SR (lower-bound hurdle). sigma_SR falls back to the observed Sharpe's own estimation error because the empirical cross-trial dispersion, though plumbed through the gate, is unpopulated (R9(a), LOCK-035 amendment 002; `gates.py` forwards `trial_sharpes` into `deflated_sharpe`, but the `CampaignResult` arrays default to None so the `trial_sharpes is not None` branch is never taken; on the daily-HAC basis that branch additionally RAISES until the activating amendment settles the pool's basis). The selection-bias hurdle is therefore a LOWER bound and this DSR is an UPPER bound on the true deflated value._

**Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015):** 0.0000 on the per-observation (DSR) scale — the observed per-event Sharpe 0.0000 deflated for N = 1 simultaneous trials (Bonferroni; haircut ratio 0.0000, adjusted p = 0.5000). A second multiple-testing lens alongside the DSR; report-only, it does NOT change the gate verdict.

Gate note: discovery DSR nan; net Sharpe below 1.0

## 5. Empirical analysis

### 5.1 PnL distribution

| stat | value |
| --- | --- |
| mean | 1.5000 |
| median | 1.0000 |
| std | 4.2000 |
| skew | 0.3000 |
| kurt | -0.5000 |
| min | -8.0000 |
| max | 12.0000 |
| p5 | -6.0000 |
| p95 | 9.5000 |

![Return histogram](./CAMP-FIXED-0001/return_histogram.png)

### 5.2 Equity curve & drawdown

![Equity curve](./CAMP-FIXED-0001/equity_curve.png)

![Drawdown](./CAMP-FIXED-0001/drawdown.png)

| stat | value |
| --- | --- |
| max_dd | 14.0000 |
| max_dd_duration_days | 21.0 |
| recovery_days | 9.0 |

### 5.3 Per-ticker breakdown

![Per ticker](./CAMP-FIXED-0001/per_ticker_bar.png)

| ticker | n | mean_pnl | hit_rate | sharpe |
| --- | --- | --- | --- | --- |
| AAA | 12 | 3.2000 | 0.600 | 0.400 |
| BBB | 9 | -1.1000 | 0.440 | -0.200 |

### 5.4 IS vs OOS coherence

| stat | value |
| --- | --- |
| is_sharpe | 0.360 |
| oos_sharpe | 0.300 |
| ratio | 0.830 |
| sign_agreement | 1.0 |

IS and OOS means agree in sign; the OOS/IS Sharpe ratio quantifies how much the edge held out of sample (a ratio near 1.0 is coherent, near 0 is decay).

### 5.5 Cost sensitivity

![Cost sensitivity](./CAMP-FIXED-0001/cost_sensitivity.png)

| cost_multiplier | mean_pnl_after_costs |
| --- | --- |
| 0.5 | 2.0000 |
| 1.0 | 1.5000 |
| 1.5 | 1.0000 |
| 2.0 | 0.5000 |

_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an incremental per-event cost proxy is re-deducted (monotone by construction)._

### 5.6 Capacity sketch

| stat | value |
| --- | --- |
| avg_contracts | 1.00 |
| peak_concurrent | 2.0 |
| est_capacity_usd | 20000 |

_Capacity is illustrative (no contract/notional data exists in CampaignResult)._

## 6. Sharpe bootstrap CI

95% CI = (-0.1000, 0.3600, 0.8200); n_bootstrap = 1000; method = stationary block, block_size = sqrt(n).
- **Lo (2002) serial-correlation-adjusted Sharpe (REPORTED — not a gate):** q=12; eta(q)/√q correction factor = 0.9000 (naive √q·SR = 1.2471 → Lo eta(q)·SR = 1.1224); positive serial correlation deflates the annualized Sharpe.

## 7. Nearest cemetery analog

- **signal_id:** EDGE-01-ivfcst-revert-short
- **retirement_reason:** gate FAIL (research_loop)
- **final_sharpe_252d:** nan
- **similarity:** 2 shared edge-id token(s) with this campaign's sleeve

## 8. Board critique

### 8.1 Auditor — PASS

AFML clean.

### 8.2 Tester — CONCERNS

Thin sample.

### 8.3 Risk — PASS

Risk bounded.

**Unanimous PASS:** False

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 25+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** No re-proposal until the 252-trading-day moratorium lapses; revisit only with a materially different mechanism or data set.

---
*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*
