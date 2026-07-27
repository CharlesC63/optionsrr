# Edge memo — GEN-hvregime-longput-etf-01

**Written:** 2026-07-21T01:38:30.159335+00:00
**Correlation id:** CAMP-9159cf1c124148be
**Hypothesis:** H-1cb5f574  ·  **Sleeve:** GEN-hvregime-longput-etf-01
**Outcome:** UNDERPOWERED (n_events below minBTL; NOT cemeteried, no advancement).

## Executive summary
The edge proposes: (1) Economic mechanism: volatility regimes are persistent at the quarterly scale — when 60-day realized vol (hvs.hv_60d) on broad index ETFs is elevated, the conditional distribution over the next 2-8 weeks carries both higher vol and fatte… The deterministic gate returned **UNDERPOWERED** (advanced=False). Per-event Sharpe was -1.073 (95% CI -6.537..-0.383) with a max drawdown of 86222.8000. Recommendation: Hold for more data; the sample is too thin for the gate to rule. Re-run once additional qualifying events accrue.

## 1. Hypothesis & mechanism

(1) Economic mechanism: volatility regimes are persistent at the quarterly scale — when 60-day realized vol (hvs.hv_60d) on broad index ETFs is elevated, the conditional distribution over the next 2-8 weeks carries both higher vol and fatter left tails (vol clustering + the leverage/feedback effect). The dominant option-supply flows on index products — put-write indices (PUT/WPUT-style), covered-call income ETFs, and short-vol yield overlays — sell premium continuously at prices anchored to long-run average premia and to distribution targets, so monthly-tenor index puts systematically underprice regime persistence once realized vol has shifted up. Buying ~40-delta, 25-60 DTE ETF puts in the elevated-regime state purchases vega and crash convexity below regime-fair value. The universe is deliberately ETF-only so the absolute HV threshold is a coherent cross-sectional regime filter (index-scale vol, matching the observed 0.10-0.23 hv_60d range). (2) Who loses and why they transact anyway: systematic index put-sellers and derivative-income mandates are the counterparties — their charter is continuous premium harvesting on exactly these ETFs, so they keep writing puts through the elevated regime at anchored prices rather than stepping aside; dip-buyers supply the delta on the other side out of anchoring to recent higher prices. Both transact for mandate/behavioral reasons, not because the price is fair for the regime in force. (3) Persistence: the flows are structural — put-write and income products cannot pause selling without abandoning their product; exploiting the underpricing requires holding negative-carry long-vega positions through noisy multi-week windows with lumpy payoffs, which fast capital declines; vol clustering itself is a physical market property that cannot be arbitraged away. (4) Falsifiable prediction: long puts (~40-delta), 25-60 DTE (closest to 45), entered at crossed-spread ask on index/sector ETFs when hvs.hv_60d > threshold (bounded, reachable grid 0.14/0.16/0.18/0.20 within the observed 0.0975-0.2321 range, p95=0.194), settled at expiry on RAW close, beat the drift-null (matched unconditional long-put entries) post-cost and clear LOCK-027 (AUC>=0.55, path-IC>=0.04, DSR>0.95, post-cost Sharpe>1.0, plus disjoint-OOS delta-1 leg). If monthly index IV already fully prices regime persistence (conditional entries do not beat unconditional post-cost), the mechanism is falsified. HONESTY NOTES: conditional event frequencies and the IV-response lag were NOT computed this cycle (vol columns did not materialize on my lake handles; grid and expected-events band derive from inventory percentile stats only); long puts fight positive index drift — the drift-null comparison is exactly the falsification test; long-premium structure has no early-assignment exposure; standing P1.4 frozen-universe liquidity-momentum bias applies; W=21 default liquid_priced universe; ETF-only universe declared in prereg, not discovered post hoc.

## 2. Literature & prior

**Prior strength:** moderate

**Supporting references:**
- Bollerslev et al. 1992 — GARCH models: volatility clustering is pervasive in equity index returns
- French et al. 1987 — expected stock returns are positively related to predictable volatility
- Bekaert & Wu 2000 — asymmetric volatility is stronger for indices than individual stocks (leverage effect)
- Coval & Shumway 2001 — expected option returns are negative for at-the-money puts and calls on the S&P 500
- Bondarenko 2014 — variance risk premium exists but option returns depend on moneyness and horizon
- Ni et al. 2008 — individual investors are net buyers of index options while institutions sell; flow imbalances predict returns
- Gârleanu et al. 2009 — demand pressure from end users (hedgers) causes persistent mispricing in option markets
- Baltussen et al. 2021 — trend following in volatility works across asset classes (regime persistence)
- Israelov & Nielsen 2015 — selling put options earns risk premium but exhibits tail risk and momentum/clustering
- Moskowitz et al. 2012 — time series momentum persists at multi-week to multi-month horizons

**Contradicting references:**
- Broadie et al. 2009 — index option markets are highly liquid and price volatility risk efficiently
- Constantinides et al. 2013 — much of the variance risk premium compensates for jump and tail risk, not mispricing
- Goyal & Saretto 2009 — option mispricing is corrected within weeks by cross-sectional arbitrage capital

**Nearest published analogs:**
- Volatility timing strategies (Fleming et al. 2001, 2003) — switching equity exposure based on realized vol regimes
- Variance risk premium harvesting (Carr & Wu 2009) — but here inverted, buying protection when VRP may underprice regime shift
- Trend-following in VIX/volatility (Gao et al. 2018) — exploiting persistence in volatility levels
- Conditional put-selling strategies (Israelov & Nielsen 2015) — opposite position but acknowledges regime structure

The mechanism rests on well-documented phenomena: volatility clustering (GARCH literature), asymmetric volatility/leverage effects on indices, and structural supply from put-writing mandates (covered call/put-write ETFs, derivative income products). The novelty is buying rather than selling volatility, conditional on elevated realized vol regimes, betting that systematic sellers anchored to long-run premia underprice regime persistence at multi-week horizons. The core tension is real: Coval & Shumway (2001) and others document that index options earn negative returns on average (buyers lose to sellers), so this edge fights the unconditional drift. The claim depends on (1) regime persistence at 2-8 week horizons being stronger than monthly IV reflects, and (2) derivative-income flows being large and mechanical enough to sustain mispricing. The volatility-clustering and demand-pressure papers support plausibility, but empirical option studies show mixed evidence that such mispricings survive transaction costs and selection biases. The falsification is correctly specified: if conditional entries do not beat unconditional (drift-null) post-cost, the regime signal adds no value and the structural-seller story is insufficient.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | hvs.hv_60d > grid[0.14, 0.16, 0.18, 0.2] |
| confirmation | Discovery window 2022-01-03 → 2025-06-30 on the frozen liquid_priced universe (W=21); mandatory disjoint OOS confirmation window 2025-07-01 → 2026-06-24 including the delta-1 leg (net_stopfill), per LOCK-027. Drift-null binomial vs matched unconditional long-put entries; BH-FDR across the 4-cell grid; UNDERPOWERED parking if any cell < 60 events. |
| structure | long_put |
| stops/targets | No intraday stops; defined-risk long premium — max loss is the debit paid at crossed-spread entry (long fills at ask). Hold to expiry, settle against RAW underlying close per engine. De-overlap entries per name (one open position per ETF at a time). Per-strike liquidity gate at the traded leg (nonzero OI+volume, bid>0, bounded relative spread); failures are honest skips. |
| sample_target | 240 instances |

## 4. Deterministic gate

**Verdict:** UNDERPOWERED (advanced=False); stage-B UNDERPOWERED; disjoint-OOS delta-1 UNDERPOWERED

| metric | value | ship-rule |
| --- | --- | --- |
| AUC | 0.8557 | ≥ 0.55 |
| path-IC | 0.1075 | ≥ 0.04 |
| DSR | 0.0000 | > 0.95 |
| net Sharpe √(events/yr) | -9.7478 | > 1.0 |
| OOS net Sharpe | -95.8572 | confirm |
| OOS DSR | 0.0000 | confirm |
| minBTL events | 339.9 | n_study=27 |

The four-metric advancement gate (LOCK-030; ship rule AUC≥0.55, path-IC≥0.04, DSR>0.95, Sharpe>1.0) is the binding pass/fail. The disjoint-OOS delta-1 confirmation (#113 lesson) must also survive for an ADVANCE.

**Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015):** -1.0731 on the per-observation (DSR) scale — the observed per-event Sharpe -1.0731 deflated for N = 27 simultaneous trials (Bonferroni; haircut ratio 0.0000, adjusted p = 1.0000). A second multiple-testing lens alongside the DSR; report-only, it does NOT change the gate verdict.

Gate note: n_events < minBTL (no FAIL, no cemetery row) per LOCK-027

## 5. Empirical analysis

### 5.1 PnL distribution

| stat | value |
| --- | --- |
| mean | -567.8833 |
| median | -696.9900 |
| std | 529.1895 |
| skew | 3.1496 |
| kurt | 9.7160 |
| min | -1011.9900 |
| max | 1935.0100 |
| p5 | -924.5400 |
| p95 | 735.7600 |

![Return histogram](./CAMP-9159cf1c124148be/return_histogram.png)

### 5.2 Equity curve & drawdown

![Equity curve](./CAMP-9159cf1c124148be/equity_curve.png)

![Drawdown](./CAMP-9159cf1c124148be/drawdown.png)

| stat | value |
| --- | --- |
| max_dd | 86222.8000 |
| max_dd_duration_days | 621.0 |
| recovery_days | n/a |

### 5.3 Per-ticker breakdown

![Per ticker](./CAMP-9159cf1c124148be/per_ticker_bar.png)

| ticker | n | mean_pnl | hit_rate | sharpe |
| --- | --- | --- | --- | --- |
| GEN-hvregime-longput-etf-01 | 150 | -567.8833 | 0.087 | -1.073 |

_Note: CampaignResult carries no per-event ticker label, so this is a single portfolio bucket, not a fabricated per-name split._

### 5.4 IS vs OOS coherence

| stat | value |
| --- | --- |
| is_sharpe | -1.073 |
| oos_sharpe | -6.121 |
| ratio | 5.704 |
| sign_agreement | 1.0 |

IS and OOS means agree in sign; the OOS/IS Sharpe ratio quantifies how much the edge held out of sample (a ratio near 1.0 is coherent, near 0 is decay).

### 5.5 Cost sensitivity

![Cost sensitivity](./CAMP-9159cf1c124148be/cost_sensitivity.png)

| cost_multiplier | mean_pnl_after_costs |
| --- | --- |
| 0.5 | -493.5042 |
| 1.0 | -567.8833 |
| 1.5 | -642.2625 |
| 2.0 | -716.6417 |

_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an incremental per-event cost proxy is re-deducted (monotone by construction)._

### 5.6 Capacity sketch

| stat | value |
| --- | --- |
| avg_contracts | 1.00 |
| peak_concurrent | 1.0 |
| est_capacity_usd | 10000 |

_Capacity is illustrative (no contract/notional data exists in CampaignResult)._

## 6. Sharpe bootstrap CI

95% CI = (-6.5373, -1.0731, -0.3831); n_bootstrap = 1000; method = stationary block, block_size = sqrt(n).
- **Lo (2002) serial-correlation-adjusted Sharpe (REPORTED — not a gate):** q=12; eta(q)/√q correction factor = 0.3607 (naive √q·SR = -3.7174 → Lo eta(q)·SR = -1.3410); positive serial correlation deflates the annualized Sharpe.

## 7. Nearest cemetery analog

No comparable cemetery entry within similarity threshold.

## 8. Board critique

Board did not run: no reviewers available (framing: underpowered).

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 240+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** Hold for more data; the sample is too thin for the gate to rule. Re-run once additional qualifying events accrue.

---
*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*
