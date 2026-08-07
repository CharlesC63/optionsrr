# Edge memo — GEN-ivstress-pcs-01

**Written:** 2026-08-06T19:40:46.645884+00:00
**Correlation id:** CAMP-ef3488dad3a54804
**Hypothesis:** H-d2342ed2-RETEST  ·  **Sleeve:** GEN-ivstress-pcs-01
**Outcome:** CEMETERIED (deterministic gate FAIL; 252-trading-day moratorium).

## Executive summary
The edge proposes: (1) Economic mechanism: When a liquid name's 30d ATM IV sits in the upper tail of its own 1-year distribution (iv_pctile_1y ≥ 70–95), the front of the vol surface is priced off acute, near-dated hedging demand during drawdowns/stress — the … The deterministic gate returned **FAIL** (advanced=False). Per-event Sharpe was -0.027 (95% CI -0.086..0.065) with a max drawdown of 74018.5722. Recommendation: No re-proposal until the 252-trading-day moratorium lapses; revisit only with a materially different mechanism or data set.

## 1. Hypothesis & mechanism

(1) Economic mechanism: When a liquid name's 30d ATM IV sits in the upper tail of its own 1-year distribution (iv_pctile_1y ≥ 70–95), the front of the vol surface is priced off acute, near-dated hedging demand during drawdowns/stress — the variance risk premium at short tenors is widest precisely in these states because protection buyers demand immediacy. Realized volatility over the following 2–4 sessions systematically undershoots what the stressed front IV implies, and spot tends to stabilize or rebound as forced hedging flow abates. Selling defined-risk OTM put spreads at 3–7 DTE monetizes both the elevated conditional credit and the stabilization. (2) Who loses and why they transact anyway: mandate-constrained institutional hedgers — VaR-limit desks, drawdown-covenant funds, structured-product delta hedgers — who MUST buy near-dated puts into stress regardless of price; they knowingly overpay for immediacy because breaching risk limits is costlier to them than the insurance premium. (3) Persistence: this hedging demand is inelastic and recurrent; the counter-position requires selling downside into visible stress, which carries genuine left-tail risk and margin-spiral exposure, so arbitrage capital supplying it is structurally limited — the edge is compensation for insurance provision at stress points, not a pricing error competition removes. (4) Falsifiable prediction: conditional on EOD iv_pctile_1y ≥ threshold, 3–7 DTE put credit verticals (short ~25Δ / long ~10Δ) held to expiry show positive post-cost expectancy clearing LOCK-027 gates (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, post-cost Sharpe > 1.0 plus disjoint-OOS delta-1 leg); the mechanism is falsified if conditional realized downside over the hold matches or exceeds the credit-implied breakeven rate — i.e., if high front-IV percentile does NOT predict implied-over-realized richness at short tenor. Known biases documented ex ante, not discovered post hoc: (a) high-IV-percentile states coinciding with scheduled earnings are a contamination channel — earnings-aware features are banned (LOCK-045 OD-A) so no earnings filter is applied; universe includes three index ETFs (SPY/QQQ/IWM) with no earnings channel, and earnings contamination can only hurt, not flatter, the hypothesis; (b) short American-style equity puts carry unmodeled early-assignment risk (engine settles at expiry) — bias documented per SHARED charter; (c) frozen-universe liquidity-momentum bias per P1.4 standing flag. Cost realism: entries at crossed spread with the per-strike liquidity gate at both legs; the conditional credit at upper-tail front IV is the explicit margin intended to clear costs at a 2–4 day/expiry hold; no regime restriction beyond the trigger itself.

## 2. Literature & prior

Prior: weak. No published references located.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | iv_surface.iv_pctile_1y >= grid[70.0, 80.0, 90.0, 95.0] |
| confirmation | (generated edge — no confirmation declared) |
| structure | put_credit_vertical |
| stops/targets | Hold to expiry (3-7 DTE nearest expiry ≥ intended 2-4 day hold); no intraperiod stop — engine settles at expiry against RAW underlying close; max loss structurally bounded by vertical width minus credit; early-assignment bias on short American puts documented in mechanism. |
| sample_target | 800 instances |

> **UNPRICED-MANAGEMENT:** This spec pre-registers stop/management rules, but no wired sim prices a stop path: every gate-read series is hold-to-settlement (unmanaged). The series historically named 'oos_net_stopfill' is exactly that unmanaged series (honest alias: 'oos_net_unmanaged'); the stops prose was NOT priced and does not affect any verdict. Flag-only: rejecting such specs instead is an operator option (see research.unpriced_management docstring).

## 4. Deterministic gate

**Verdict:** FAIL (advanced=False); stage-B FAIL; disjoint-OOS delta-1 UNDERPOWERED

| metric | value | ship-rule |
| --- | --- | --- |
| AUC | 0.5150 | ≥ 0.55 |
| path-IC | 0.0218 | ≥ 0.04 |
| DSR | 0.0402 | > 0.95 |
| net Sharpe √(events/yr) | -0.2279 | > 1.0 |
| OOS net Sharpe | 0.8883 | confirm |
| OOS DSR | 0.4231 | confirm |
| minBTL events | 205.2 | n_study=4 |

The four-metric advancement gate (LOCK-030; ship rule AUC≥0.55, path-IC≥0.04, DSR>0.95, Sharpe>1.0) is the binding pass/fail. The disjoint-OOS delta-1 confirmation (#113 lesson) must also survive for an ADVANCE.

_DSR basis: daily-aggregated, HAC-standardized Sharpe (per-trade-date units, Newey-West Bartlett long-run variance at L = 2*H_max — LOCK-027 amendment 003), with estimation-noise sigma_SR (lower-bound hurdle). sigma_SR falls back to the observed Sharpe's own estimation error because the empirical cross-trial dispersion, though plumbed through the gate, is unpopulated (R9(a), LOCK-035 amendment 002; `gates.py` forwards `trial_sharpes` into `deflated_sharpe`, but the `CampaignResult` arrays default to None so the `trial_sharpes is not None` branch is never taken; on the daily-HAC basis that branch additionally RAISES until the activating amendment settles the pool's basis). The selection-bias hurdle is therefore a LOWER bound and this DSR is an UPPER bound on the true deflated value._

**Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015):** -0.0265 on the per-observation (DSR) scale — the observed per-event Sharpe -0.0265 deflated for N = 4 simultaneous trials (Bonferroni; haircut ratio 0.0000, adjusted p = 1.0000). A second multiple-testing lens alongside the DSR; report-only, it does NOT change the gate verdict.

Gate note: stage_b=FAIL, delta1=UNDERPOWERED

## 5. Empirical analysis

### 5.1 PnL distribution

| stat | value |
| --- | --- |
| mean | -26.4027 |
| median | 70.7647 |
| std | 996.2524 |
| skew | -7.2482 |
| kurt | 81.6838 |
| min | -14394.1448 |
| max | 3155.8377 |
| p5 | -873.0153 |
| p95 | 919.4272 |

![Return histogram](./CAMP-ef3488dad3a54804/return_histogram.png)

### 5.2 Equity curve & drawdown

![Equity curve](./CAMP-ef3488dad3a54804/equity_curve.png)

![Drawdown](./CAMP-ef3488dad3a54804/drawdown.png)

| stat | value |
| --- | --- |
| max_dd | 74018.5722 |
| max_dd_duration_days | 1056.0 |
| recovery_days | n/a |

### 5.3 Per-ticker breakdown

![Per ticker](./CAMP-ef3488dad3a54804/per_ticker_bar.png)

| ticker | n | mean_pnl | hit_rate | sharpe |
| --- | --- | --- | --- | --- |
| GEN-ivstress-pcs-01 | 1584 | -26.4027 | 0.770 | -0.027 |

_Note: CampaignResult carries no per-event ticker label, so this is a single portfolio bucket, not a fabricated per-name split._

### 5.4 IS vs OOS coherence

| stat | value |
| --- | --- |
| is_sharpe | -0.027 |
| oos_sharpe | 0.140 |
| ratio | -5.274 |
| sign_agreement | 0.0 |

IS and OOS means DISAGREE in sign — the edge did not hold out of sample, a strong signal of overfit or regime dependence (#113 lesson).

### 5.5 Cost sensitivity

![Cost sensitivity](./CAMP-ef3488dad3a54804/cost_sensitivity.png)

| cost_multiplier | mean_pnl_after_costs |
| --- | --- |
| 0.5 | 11.1430 |
| 1.0 | -26.4027 |
| 1.5 | -63.9484 |
| 2.0 | -101.4941 |

_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an incremental per-event cost proxy is re-deducted (monotone by construction)._

### 5.6 Capacity sketch

| stat | value |
| --- | --- |
| avg_contracts | 1.00 |
| peak_concurrent | 19.0 |
| est_capacity_usd | 190000 |

_Capacity is illustrative (no contract/notional data exists in CampaignResult)._

## 6. Sharpe bootstrap CI

95% CI = (-0.0861, -0.0265, 0.0655); n_bootstrap = 1000; method = stationary block, block_size = sqrt(n).
- **Lo (2002) serial-correlation-adjusted Sharpe (REPORTED — not a gate):** q=12; eta(q)/√q correction factor = 0.7241 (naive √q·SR = -0.0918 → Lo eta(q)·SR = -0.0665); positive serial correlation deflates the annualized Sharpe.

## 7. Nearest cemetery analog

- **signal_id:** GEN-ivstress-pcs-01
- **retirement_reason:** gate FAIL (research_loop): bh_fdr_pass=1.0000, binom_p_discovery=0.0000, binom_p_oos=0.0000, grid_thr_70=0.0000, grid_thr_80=0.0000, grid_thr_90=0.0000, grid_thr_95=0.0000, n_events_discovery=1227.0000, n_events_oos=92.0000, n_triggers_discovery=2082.0000, n_triggers_oos=180.0000, selected=1.0000, threshold=95.0000
- **final_sharpe_252d:** nan
- **similarity:** 3 meaningful token(s) shared with this campaign's edge id (stopwords/numerics excluded)

## 8. Board critique

Board did not run: no reviewers available (framing: gate-fail).

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 800+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** No re-proposal until the 252-trading-day moratorium lapses; revisit only with a materially different mechanism or data set.

---
*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*
