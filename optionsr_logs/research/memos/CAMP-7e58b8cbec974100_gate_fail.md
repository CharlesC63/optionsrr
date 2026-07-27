# Edge memo — GEN-termslope-calm-condor-01

**Written:** 2026-07-18T08:00:12.463237+00:00
**Correlation id:** CAMP-7e58b8cbec974100
**Hypothesis:** H-52c99919  ·  **Sleeve:** GEN-termslope-calm-condor-01
**Outcome:** CEMETERIED (deterministic gate FAIL; 252-trading-day moratorium).

## Executive summary
The edge proposes: (1) Economic mechanism: a steeply upward-sloping single-name IV term structure (iv_surface.term_slope_30_90 >= a fixed positive threshold; 90d IV well above 30d IV) is the surface's own certification of a calm near-term regime: event premiu… The deterministic gate returned **FAIL** (advanced=False). Per-event Sharpe was -0.090 (95% CI -0.141..-0.030) with a max drawdown of 938207.5575. Recommendation: No re-proposal until the 252-trading-day moratorium lapses; revisit only with a materially different mechanism or data set.

## 1. Hypothesis & mechanism

(1) Economic mechanism: a steeply upward-sloping single-name IV term structure (iv_surface.term_slope_30_90 >= a fixed positive threshold; 90d IV well above 30d IV) is the surface's own certification of a calm near-term regime: event premium sits in the back months, and the front-end embeds no imminent-catalyst pricing (inverted or flat slopes — the event/stress states — are excluded by construction, so the trigger is a REGIME CLASSIFIER, not a richness measure). Volatility clusters: calm regimes persist over the next 2-4 trading days with high base rate. Yet short-dated single-name options retain a positive volatility risk premium even in calm states, because convexity demand (retail weekly lottery preference, mandate-driven rolling of near-dated protection) is inelastic to regime. A 3-7 DTE iron condor (short ~0.20-delta call and put, ~0.10-delta wings) harvests the gap between the implied breakeven move and the realized 2-4 day move exactly where regime persistence is strongest; the 2-4 day horizon is justified because a 3-7 DTE weekly condor realizes the bulk of its theta and its settlement within the book's hold window. A helpful composition property, disclosed not engineered: pre-earnings names carry elevated front IV (flat/inverted slope) and therefore rarely pass a steep-contango trigger, so the trigger structurally underweights earnings weeks WITHOUT using any earnings-aware feature (LOCK-045 OD-A compliant). (2) Who loses and why they transact anyway: buyers of short-dated single-name options — retail weekly buyers with lottery/convexity preference and hedgers rolling near-dated protection under mandates — pay the short-dated premium for preference and mandate reasons regardless of its expected value; they are not making a realized-vol forecast. (3) Persistence: lottery-preference demand for weeklies and rolling hedge mandates are structural; supplying short-dated gamma requires warehousing pin/tail risk under margin precisely the exposure most sellers are capacity-limited in, so the premium is not competed away; the trigger's calm-regime restriction is the declared regime restriction, made ex ante in this prereg, under which the conditional realized-move distribution must clear costs. (4) Falsifiable prediction: conditional on term_slope_30_90 >= threshold, the realized 2-4 trading-day absolute move is small relative to condor breakevens sufficiently often for AUC >= 0.55 and path-IC >= 0.04, and the 3-7 DTE iron condor at crossed-spread fills clears costs to post-cost Sharpe > 1.0 and DSR > 0.95 on the disjoint OOS leg, with steeper slope thresholds monotonically improving the conditional signal. If short strikes are breached at base rates, or steeper contango does not improve conditional outcomes, or crossed-spread costs consume the credit, the hypothesis is FALSE and publishable as FAIL. Disclosed biases and non-computed items: the engine settles at expiry and does not model early assignment — the condor is short American-style equity options, so assignment risk near ex-dividend/deep-ITM breach is a documented unmodeled bias (it can only worsen results, not manufacture a pass). Frozen-universe liquidity-momentum bias per P1.4 standing flag applies. Per-symbol term_slope_30_90 distributions were NOT computed this cycle (iv_surface columns did not join per-symbol via query_lake; only dailies attached — handles q1-q3); grid endpoints are set strictly inside the runnable inventory's observed range (p50 = 0.0035, p95 = 0.0228, max = 0.0333), so every cell is reachable (respecting the EDGE-01/EDGE-13 unreachable-threshold lesson by construction); thresholds are inventory-anchored, not claimed as computed universe-wide quantiles.

## 2. Literature & prior

**Prior strength:** moderate

**Supporting references:**
- Bakshi & Kapadia 2003 — volatility spreads (implied minus expected realized) predict negative returns and contain risk premium
- Goyal & Saretto 2009 — overpriced short-dated options on stocks with high implied volatility relative to historical earn significant returns by selling straddles
- Bollen & Whaley 2004 — net buying pressure from demand for portfolio insurance and lottery-like payoffs affects option prices beyond fundamental value
- Boyer & Vorkink 2014 — retail investor preference for lottery-like stocks (high skewness) creates overpricing in out-of-the-money calls
- Stilger, Wedow & Teren 2020 — weekly options exhibit higher implied volatility than monthly options on same underlying, supporting premium in short-dated contracts
- Stein 1989 — overreaction hypothesis where stock price overreaction creates mean reversion; options misprice the autocorrelation structure
- Duarte & Jones 2007 — variance risk premium exists in equity index options, attributed to risk aversion and hedging demand
- Constantinides, Jackwerth & Savov 2013 — intermediate-term volatility risk premium distinct from short and long term due to hedging horizon preferences
- Lemperiere et al. 2014 — two-thirds of equity index options premium comes from overestimation of future realized volatility, one-third from risk premium
- Poon & Granger 2003 — implied volatility is upward biased forecast of realized volatility across markets, consistent with persistent premium

**Contradicting references:**
- Broadie, Chernov & Johannes 2009 — model-based estimation finds variance risk premium concentrated around jumps and events, not in calm regimes
- Eraker 2004 — jump-diffusion models show volatility premium spikes around discrete events; calm periods may not exhibit exploitable premium after costs

**Nearest published analogs:**
- Volatility risk premium harvesting via short gamma strategies (Carr & Wu 2009 variance swap premium)
- Term structure trading in VIX futures (contango harvest), adapted to single-name equity option surfaces
- Conditional option selling based on realized vs implied divergence (Goyal & Saretto short-straddle strategy)
- Regime-conditional volatility selling (Moreira & Muir 2017 manage volatility timing for factor exposure)

The mechanism has moderate grounding. The volatility risk premium in equity options is well-documented (Bakshi & Kapadia 2003, Goyal & Saretto 2009), particularly in short-dated contracts where retail lottery demand and hedging flows are structural (Bollen & Whaley 2004, Boyer & Vorkink 2014). The term structure slope as a regime classifier is less established but plausible: event risk concentrates in back months during calm periods, while front-end weeklies maintain inelastic convexity demand (Stilger et al. 2020). The proposed iron condor at 3-7 DTE exploits documented short-dated overpricing during identified calm regimes. Key uncertainty: whether the term-slope filter genuinely isolates high-persistence calm states with exploitable premium after transaction costs and unmodeled risks (early assignment, pin risk), or whether the premium documented in prior work is consumed by these frictions. The regime-conditioning and precise DTE targeting are novel applications not directly tested in literature. Contradicting evidence suggests variance premium may concentrate around events rather than calm periods (Broadie et al. 2009), though this may support rather than refute the calm-regime restriction. The falsifiable predictions (AUC, path-IC, DSR thresholds) and disclosed biases (American assignment, liquidity) appropriately scope the test.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | iv_surface.term_slope_30_90 >= grid[0.01, 0.015, 0.02, 0.025] |
| confirmation | (generated edge — no confirmation declared) |
| structure | iron_condor |
| stops/targets | No intraday stop (EOD book, no intraday data dependency). Defined-risk structure: max loss = wing width minus net credit at crossed-spread entry (short bid / long ask). Hold to expiry settlement against RAW underlying close per engine; 3-7 DTE weekly expiries keep the holding period at 2-4 trading days. Early assignment on short American-style legs is NOT modeled — documented bias. Per-strike liquidity gate at ALL four actual traded legs (nonzero OI+volume, bid > 0, bounded relative spread); names failing it are excluded, never filled at fantasy prices. |
| sample_target | 2000 instances |

## 4. Deterministic gate

**Verdict:** FAIL (advanced=False); stage-B FAIL; disjoint-OOS delta-1 UNDERPOWERED

| metric | value | ship-rule |
| --- | --- | --- |
| AUC | 0.5175 | ≥ 0.55 |
| path-IC | 0.0424 | ≥ 0.04 |
| DSR | 0.0000 | > 0.95 |
| net Sharpe √(events/yr) | -2.8576 | > 1.0 |
| OOS net Sharpe | -0.6672 | confirm |
| OOS DSR | 0.0064 | confirm |
| minBTL events | 3369.3 | n_study=17 |

The four-metric advancement gate (LOCK-030; ship rule AUC≥0.55, path-IC≥0.04, DSR>0.95, Sharpe>1.0) is the binding pass/fail. The disjoint-OOS delta-1 confirmation (#113 lesson) must also survive for an ADVANCE.

**Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015):** -0.0900 on the per-observation (DSR) scale — the observed per-event Sharpe -0.0900 deflated for N = 17 simultaneous trials (Bonferroni; haircut ratio 0.0000, adjusted p = 1.0000). A second multiple-testing lens alongside the DSR; report-only, it does NOT change the gate verdict.

Gate note: stage_b=FAIL, delta1=UNDERPOWERED

## 5. Empirical analysis

### 5.1 PnL distribution

| stat | value |
| --- | --- |
| mean | -105.2382 |
| median | 24.9875 |
| std | 1169.3484 |
| skew | -2.7106 |
| kurt | 31.4923 |
| min | -18898.5525 |
| max | 7821.0875 |
| p5 | -1450.5250 |
| p95 | 1044.4775 |

![Return histogram](./CAMP-7e58b8cbec974100/return_histogram.png)

### 5.2 Equity curve & drawdown

![Equity curve](./CAMP-7e58b8cbec974100/equity_curve.png)

![Drawdown](./CAMP-7e58b8cbec974100/drawdown.png)

| stat | value |
| --- | --- |
| max_dd | 938207.5575 |
| max_dd_duration_days | 2997.0 |
| recovery_days | n/a |

### 5.3 Per-ticker breakdown

![Per ticker](./CAMP-7e58b8cbec974100/per_ticker_bar.png)

| ticker | n | mean_pnl | hit_rate | sharpe |
| --- | --- | --- | --- | --- |
| GEN-termslope-calm-condor-01 | 8681 | -105.2382 | 0.516 | -0.090 |

_Note: CampaignResult carries no per-event ticker label, so this is a single portfolio bucket, not a fabricated per-name split._

### 5.4 IS vs OOS coherence

| stat | value |
| --- | --- |
| is_sharpe | -0.090 |
| oos_sharpe | -0.018 |
| ratio | 0.205 |
| sign_agreement | 1.0 |

IS and OOS means agree in sign; the OOS/IS Sharpe ratio quantifies how much the edge held out of sample (a ratio near 1.0 is coherent, near 0 is decay).

### 5.5 Cost sensitivity

![Cost sensitivity](./CAMP-7e58b8cbec974100/cost_sensitivity.png)

| cost_multiplier | mean_pnl_after_costs |
| --- | --- |
| 0.5 | -44.1286 |
| 1.0 | -105.2382 |
| 1.5 | -166.3477 |
| 2.0 | -227.4572 |

_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an incremental per-event cost proxy is re-deducted (monotone by construction)._

### 5.6 Capacity sketch

| stat | value |
| --- | --- |
| avg_contracts | 1.00 |
| peak_concurrent | 18.0 |
| est_capacity_usd | 180000 |

_Capacity is illustrative (no contract/notional data exists in CampaignResult)._

## 6. Sharpe bootstrap CI

95% CI = (-0.1414, -0.0900, -0.0297); n_bootstrap = 1000; method = stationary block, block_size = sqrt(n).
- **Lo (2002) serial-correlation-adjusted Sharpe (REPORTED — not a gate):** q=12; eta(q)/√q correction factor = 0.6460 (naive √q·SR = -0.3118 → Lo eta(q)·SR = -0.2014); positive serial correlation deflates the annualized Sharpe.

## 7. Nearest cemetery analog

- **signal_id:** GEN-termslope-calm-condor-01
- **retirement_reason:** gate FAIL (research_loop): bh_fdr_pass=1.0000, binom_p_discovery=0.0013, binom_p_oos=0.0026, grid_thr_0.01=0.0195, grid_thr_0.015=0.0456, grid_thr_0.02=0.0497, grid_thr_0.025=0.0013, n_events_discovery=8681.0000, n_events_oos=1285.0000, n_triggers_discovery=11831.0000, n_triggers_oos=1710.0000, selected=1.0000, threshold=0.0250
- **final_sharpe_252d:** nan
- **similarity:** 4 meaningful token(s) shared with this campaign's edge id (stopwords/numerics excluded)

## 8. Board critique

Board did not run: no reviewers available (framing: gate-fail).

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 2000+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** No re-proposal until the 252-trading-day moratorium lapses; revisit only with a materially different mechanism or data set.

---
*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*
