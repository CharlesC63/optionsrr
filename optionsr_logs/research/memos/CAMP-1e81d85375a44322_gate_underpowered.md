# Edge memo — GEN-rv10spike-dipbuy-cdv-01

**Written:** 2026-07-18T08:39:45.220339+00:00
**Correlation id:** CAMP-1e81d85375a44322
**Hypothesis:** H-52e7a1d7  ·  **Sleeve:** GEN-rv10spike-dipbuy-cdv-01
**Outcome:** UNDERPOWERED (n_events below minBTL; NOT cemeteried, no advancement).

## Executive summary
The edge proposes: (1) Economic mechanism: vol-target, risk-parity, and margin-based deleveraging rules are keyed to trailing SHORT-WINDOW REALIZED volatility, most commonly ~10-21 trading-day windows. When 10-day realized vol (hvs.hv_10d) on broad index ETFs… The deterministic gate returned **UNDERPOWERED** (advanced=False). Per-event Sharpe was 5.291 (95% CI 4.225..8.380) with a max drawdown of 0.0000. Recommendation: Hold for more data; the sample is too thin for the gate to rule. Re-run once additional qualifying events accrue.

## 1. Hypothesis & mechanism

(1) Economic mechanism: vol-target, risk-parity, and margin-based deleveraging rules are keyed to trailing SHORT-WINDOW REALIZED volatility, most commonly ~10-21 trading-day windows. When 10-day realized vol (hvs.hv_10d) on broad index ETFs and low-volatility mega-caps spikes to >=15-21% annualized — a genuine tail state for THIS low-beta universe (inventory p95 ~0.19) — these mandates mechanically cut equity exposure regardless of price, and margin calls force additional liquidation. hv_10d is not a proxy for the forced flow; it is the input variable of the deleveraging rule itself. The forced selling pushes spot below fair value; as the spike days roll out of the trailing window and mandated selling exhausts, spot mean-reverts over the following 1-2 weeks. A 7-21 DTE call debit vertical (~55-delta long / ~30-delta short, same expiry) monetizes the reversal with defined risk; the long/short legs largely offset the elevated front-month vega, so we are not paying the panic IV the way a naked long call would, and the post-spike IV crush helps the spread converge to intrinsic. (2) Who loses and why they transact anyway: the losing side is the forced sellers of index exposure and the late buyers of near-dated protection — vol-targeters and risk-parity funds whose leverage rule is contractually keyed to trailing realized vol, margin-called leveraged holders, redemption-driven funds, and hedgers whose risk committees demand puts after drawdowns. They transact at these prices because their constraints are mandated, not valuation-driven; the market-maker selling us the call spread is hedged and passes the stress-state risk premium through. (3) Persistence: the deleveraging rules are structural and public, vol-target AUM has grown rather than shrunk, margin/redemption mechanics do not adapt to the anomaly, the flow recurs every vol spike, and arbitrage capital is scarcest precisely in the trigger state (drawdown + spiking realized vol), so the post-capitulation reversal premium is not competed away. (4) Falsifiable prediction: conditional on hv_10d >= threshold (grid 0.15/0.18/0.21 annualized) in this low-vol universe, the 7-21 DTE call debit vertical held to expiry produces positive post-cost expectancy with exit-time distribution centered in the 5-10 trading-day band and survives 2x base costs; flat/negative conditional drift, or an edge existing only below the cost floor, falsifies it. MATERIAL DIFFERENCES from acknowledged burials: GEN-ivstress-pcs-01 was a SHORT-VOL put credit spread on an IMPLIED-vol percentile trigger — different dataset/column (implied percentile vs realized hv_10d), opposite exposure (short-vol premium capture with short-put tail vs directional long-delta defined-risk debit). GEN-termslope-calm-condor-01 was a CALM-regime positive-term-slope iron condor — different dataset/column, opposite regime, short-vol structure. Neither buried edge used realized vol nor a directional debit structure. Cost/tail note: defined-risk debit; per-event max loss = entry debit; per-event distribution and drawdown to be reported from the engine, not asserted ("not computed" until run). Known-debt: frozen as-of-discovery-end universe bias disclosed per P1.4 (residual liquidity-momentum bias); early assignment not applicable (short call covered by same-expiry deeper long call). Absolute hv threshold is intentionally paired with a low-beta ETF/mega-cap universe so the grid encodes genuine systemic stress, not high-beta always-on noise; disclosed, not hidden. Event clustering across correlated index products is acknowledged — the memo's drift-null and per-event distribution must treat clustered trigger days honestly.

## 2. Literature & prior

**Prior strength:** moderate

**Supporting references:**
- Moreira & Muir 2017 — volatility-managed equity strategies generate Sharpe improvements by scaling inversely with trailing realized volatility, confirming institutional use of realized vol timing rules
- Barroso & Santa-Clara 2015 — trend-following strategies exhibit crashes during volatility spikes; managing position size by inverse realized volatility improves risk-adjusted returns
- Daniel & Moskowitz 2016 — momentum crashes coincide with volatility spikes and market rebounds; dynamic leverage based on trailing volatility creates predictable flow
- Cheng & Madhavan 2009 — volatility targeting by institutional investors creates mechanical rebalancing flow keyed to realized volatility measures
- Ben-David et al. 2012 — ETF arbitrage and flow-induced price pressure around stress events; mechanical selling by leveraged participants creates short-term dislocations
- Nagel 2012 — limits to arbitrage are most severe during high-volatility states when capital constraints bind, allowing predictable reversals to persist
- Frazzini & Pedersen 2014 — funding constraints tighten during volatile periods, creating excess returns to strategies that provide liquidity during deleveraging episodes

**Contradicting references:**
- Huang et al. 2019 — post-earnings announcement drift and other short-horizon anomalies have decayed significantly with increased arbitrage capital and derivatives market efficiency

**Nearest published analogs:**
- Volatility-managed equity (Moreira & Muir) — inversely scaling exposure to trailing realized vol
- Post-momentum-crash reversal (Daniel & Moskowitz) — rebounds following volatility-spike selloffs
- VIX futures term structure trades following spikes (Simon & Campasano) — mean reversion after volatility shocks
- Gamma hedging flow around large moves (Bouchaud et al.) — dealer rebalancing creating predictable pressure

The mechanism is moderately grounded in published literature documenting that institutional volatility-targeting and risk-parity strategies key position sizing to trailing realized volatility windows (10-21 days), creating predictable deleveraging flow when realized vol spikes. The forced-seller logic, constrained arbitrage during stress, and post-spike mean reversion are all individually documented phenomena. However, the specific implementation—using call debit spreads with 7-21 DTE in low-volatility universe following hv_10d threshold breaches—is a novel synthesis not directly tested in academic work. The persistence argument (structural mandates, growing vol-target AUM, binding constraints during stress) is credible and consistent with limits-to-arbitrage theory. The key empirical question is whether transaction costs and the discrete nature of option strikes leave sufficient edge after implementation, and whether the vega-offset advantage of the debit spread over naked calls is material in practice. The falsifiable prediction is appropriately specified, though the clustering of signals during systemic events may complicate statistical inference about per-event independence.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | hvs.hv_10d >= grid[0.15, 0.18, 0.21] |
| confirmation | Pre-registered before any engine run. cemetery_search and retest_queue_check consulted this cycle; collisions acknowledged in cemetery_ack with material differences stated in the mechanism. Retest-queue items EDGE-01-ivfcst-revert-short and EDGE-13-squeeze-ultra-system use different trigger columns/structures. Mandatory disjoint OOS confirmation window accepted. Cost model per config/costs.yaml, crossed-spread fills, per-strike liquidity gate at actual traded legs; empirics must show survival at 2x base costs per H2 charter. Any memo section whose input was not computed will be written as "not computed", never invented. |
| structure | debit_vertical |
| stops/targets | No intra-trade stop: defined-risk debit vertical, max loss = debit paid; hold to expiry (engine settles at expiry against RAW close); 7-21 DTE band targets exit-time distribution centered in the 5-10 trading-day H2 band |
| sample_target | 1500 instances |

## 4. Deterministic gate

**Verdict:** UNDERPOWERED (advanced=False); stage-B UNDERPOWERED; disjoint-OOS delta-1 UNDERPOWERED

| metric | value | ship-rule |
| --- | --- | --- |
| AUC | n/a | ≥ 0.55 |
| path-IC | -0.1536 | ≥ 0.04 |
| DSR | n/a | > 0.95 |
| net Sharpe √(events/yr) | 17.2072 | > 1.0 |
| OOS net Sharpe | 96.9953 | confirm |
| OOS DSR | n/a | confirm |
| minBTL events | 40.7 | n_study=23 |

The four-metric advancement gate (LOCK-030; ship rule AUC≥0.55, path-IC≥0.04, DSR>0.95, Sharpe>1.0) is the binding pass/fail. The disjoint-OOS delta-1 confirmation (#113 lesson) must also survive for an ADVANCE.

**Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015):** 1.8163 on the per-observation (DSR) scale — the observed per-event Sharpe 5.2910 deflated for N = 23 simultaneous trials (Bonferroni; haircut ratio 0.6567, adjusted p = 0.0000). A second multiple-testing lens alongside the DSR; report-only, it does NOT change the gate verdict.

Gate note: n_events < minBTL (no FAIL, no cemetery row) per LOCK-027

## 5. Empirical analysis

### 5.1 PnL distribution

| stat | value |
| --- | --- |
| mean | 463.0266 |
| median | 463.9607 |
| std | 87.5129 |
| skew | 0.0160 |
| kurt | 0.6336 |
| min | 302.9605 |
| max | 648.9564 |
| p5 | 316.2595 |
| p95 | 571.9586 |

![Return histogram](./CAMP-1e81d85375a44322/return_histogram.png)

### 5.2 Equity curve & drawdown

![Equity curve](./CAMP-1e81d85375a44322/equity_curve.png)

![Drawdown](./CAMP-1e81d85375a44322/drawdown.png)

| stat | value |
| --- | --- |
| max_dd | 0.0000 |
| max_dd_duration_days | 0.0 |
| recovery_days | 0.0 |

### 5.3 Per-ticker breakdown

![Per ticker](./CAMP-1e81d85375a44322/per_ticker_bar.png)

| ticker | n | mean_pnl | hit_rate | sharpe |
| --- | --- | --- | --- | --- |
| GEN-rv10spike-dipbuy-cdv-01 | 15 | 463.0266 | 1.000 | 5.291 |

_Note: CampaignResult carries no per-event ticker label, so this is a single portfolio bucket, not a fabricated per-name split._

### 5.4 IS vs OOS coherence

| stat | value |
| --- | --- |
| is_sharpe | 5.291 |
| oos_sharpe | 5.323 |
| ratio | 1.006 |
| sign_agreement | 1.0 |

IS and OOS means agree in sign; the OOS/IS Sharpe ratio quantifies how much the edge held out of sample (a ratio near 1.0 is coherent, near 0 is decay).

### 5.5 Cost sensitivity

![Cost sensitivity](./CAMP-1e81d85375a44322/cost_sensitivity.png)

| cost_multiplier | mean_pnl_after_costs |
| --- | --- |
| 0.5 | 509.3293 |
| 1.0 | 463.0266 |
| 1.5 | 416.7240 |
| 2.0 | 370.4213 |

_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an incremental per-event cost proxy is re-deducted (monotone by construction)._

### 5.6 Capacity sketch

| stat | value |
| --- | --- |
| avg_contracts | 1.00 |
| peak_concurrent | 1.0 |
| est_capacity_usd | 10000 |

_Capacity is illustrative (no contract/notional data exists in CampaignResult)._

## 6. Sharpe bootstrap CI

95% CI = (4.2255, 5.2910, 8.3797); n_bootstrap = 1000; method = stationary block, block_size = sqrt(n).
- **Lo (2002) serial-correlation-adjusted Sharpe (REPORTED — not a gate):** q=12; eta(q)/√q correction factor = 1.0197 (naive √q·SR = 18.3284 → Lo eta(q)·SR = 18.6901); negative serial correlation inflates the annualized Sharpe.

## 7. Nearest cemetery analog

No comparable cemetery entry within similarity threshold.

## 8. Board critique

Board did not run: no reviewers available (framing: underpowered).

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 1500+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** Hold for more data; the sample is too thin for the gate to rule. Re-run once additional qualifying events accrue.

---
*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*
