# Edge memo — GEN-ivstress-pcs-01

**Written:** 2026-07-17T22:18:52.314013+00:00
**Correlation id:** CAMP-6b6a0dc05fcd4eca
**Hypothesis:** H-d2342ed2  ·  **Sleeve:** GEN-ivstress-pcs-01
**Outcome:** CEMETERIED (deterministic gate FAIL; 252-trading-day moratorium).

## Executive summary
The edge proposes: (1) Economic mechanism: When a liquid name's 30d ATM IV sits in the upper tail of its own 1-year distribution (iv_pctile_1y ≥ 70–95), the front of the vol surface is priced off acute, near-dated hedging demand during drawdowns/stress — the … The deterministic gate returned **FAIL** (advanced=False). Per-event Sharpe was -0.006 (95% CI -0.086..0.081) with a max drawdown of 52914.2819. Recommendation: No re-proposal until the 252-trading-day moratorium lapses; revisit only with a materially different mechanism or data set.

## 1. Hypothesis & mechanism

(1) Economic mechanism: When a liquid name's 30d ATM IV sits in the upper tail of its own 1-year distribution (iv_pctile_1y ≥ 70–95), the front of the vol surface is priced off acute, near-dated hedging demand during drawdowns/stress — the variance risk premium at short tenors is widest precisely in these states because protection buyers demand immediacy. Realized volatility over the following 2–4 sessions systematically undershoots what the stressed front IV implies, and spot tends to stabilize or rebound as forced hedging flow abates. Selling defined-risk OTM put spreads at 3–7 DTE monetizes both the elevated conditional credit and the stabilization. (2) Who loses and why they transact anyway: mandate-constrained institutional hedgers — VaR-limit desks, drawdown-covenant funds, structured-product delta hedgers — who MUST buy near-dated puts into stress regardless of price; they knowingly overpay for immediacy because breaching risk limits is costlier to them than the insurance premium. (3) Persistence: this hedging demand is inelastic and recurrent; the counter-position requires selling downside into visible stress, which carries genuine left-tail risk and margin-spiral exposure, so arbitrage capital supplying it is structurally limited — the edge is compensation for insurance provision at stress points, not a pricing error competition removes. (4) Falsifiable prediction: conditional on EOD iv_pctile_1y ≥ threshold, 3–7 DTE put credit verticals (short ~25Δ / long ~10Δ) held to expiry show positive post-cost expectancy clearing LOCK-027 gates (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, post-cost Sharpe > 1.0 plus disjoint-OOS delta-1 leg); the mechanism is falsified if conditional realized downside over the hold matches or exceeds the credit-implied breakeven rate — i.e., if high front-IV percentile does NOT predict implied-over-realized richness at short tenor. Known biases documented ex ante, not discovered post hoc: (a) high-IV-percentile states coinciding with scheduled earnings are a contamination channel — earnings-aware features are banned (LOCK-045 OD-A) so no earnings filter is applied; universe includes three index ETFs (SPY/QQQ/IWM) with no earnings channel, and earnings contamination can only hurt, not flatter, the hypothesis; (b) short American-style equity puts carry unmodeled early-assignment risk (engine settles at expiry) — bias documented per SHARED charter; (c) frozen-universe liquidity-momentum bias per P1.4 standing flag. Cost realism: entries at crossed spread with the per-strike liquidity gate at both legs; the conditional credit at upper-tail front IV is the explicit margin intended to clear costs at a 2–4 day/expiry hold; no regime restriction beyond the trigger itself.

## 2. Literature & prior

**Prior strength:** moderate

**Supporting references:**
- Bollerslev, Tauchen & Zhou 2009 — variance risk premium predicts equity returns; hedgers overpay for volatility insurance
- Carr & Wu 2009 — variance risk premium is negative (implied exceeds realized) due to insurance demand against downside jumps
- Gârleanu, Pedersen & Poteshman 2009 — demand pressure from portfolio insurers drives option prices; supply of crash insurance is limited
- Coval & Shumway 2001 — index put options earn negative returns on average, consistent with insurance premium embedded in volatility
- Doran, Peterson & Tarrant 2007 — front-month options exhibit higher implied-over-realized volatility spreads than far-dated options
- Driessen, Maenhout & Vilkov 2009 — individual equity options also earn negative returns, driven by volatility risk premium at short maturities
- Frazzini & Pedersen 2012 — betting-against-beta strategy; low-risk assets outperform; hedging frictions create premium in volatility-selling
- Santa-Clara & Saretto 2009 — selling deep out-of-the-money puts is profitable; crash insurance is overpriced relative to realized crash frequency
- Broadie, Chernov & Johannes 2009 — model-free evidence that variance risk premium is time-varying and elevated during stress periods
- Bollen & Whaley 2004 — net buying pressure in index options significantly impacts prices independent of fundamentals

**Contradicting references:**
- Duarte & Jones 2007 — volatility arbitrage strategies can exhibit fragility and severe left-tail risk in crises, eroding risk-adjusted returns
- Liu & Pan 2003 — variance risk premium may reflect rational pricing of jump risk rather than pure mispricing available for arbitrage

**Nearest published analogs:**
- Variance risk premium harvesting (Bollerslev et al., Carr & Wu)
- Put-writing / crash insurance premium strategies (Coval & Shumway, Santa-Clara & Saretto)
- Demand-based option pricing / limits-to-arbitrage in derivatives (Gârleanu et al.)
- Volatility term structure exploitation (Doran et al.)

The mechanism is moderately grounded in volatility risk premium literature. Multiple studies document that implied volatility systematically exceeds realized volatility, particularly for short-dated index and equity options, due to inelastic hedging demand from institutional investors facing drawdown constraints, VaR limits, and portfolio insurance mandates. This demand-driven mispricing is well-established especially during stress periods when the front of the volatility surface steepens. The strategy's focus on high IV-percentile regimes and short-tenor put selling aligns with evidence that variance risk premium is time-varying, elevated during stress, and concentrated at short maturities where immediacy demand is strongest. The documented counter-party (mandate-constrained hedgers overpaying for immediacy) matches the demand-pressure mechanisms in Gârleanu et al. and Bollen & Whaley. However, the literature also highlights left-tail fragility and debate over whether premia reflect mispricing versus rational compensation for jump risk, which aligns with the edge's explicit acknowledgment of tail risk and margin-spiral exposure as limiting arbitrage capital. The falsifiable prediction (implied-over-realized richness conditional on high front-IV percentile) is directly testable against the variance risk premium findings.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | iv_surface.iv_pctile_1y >= grid[70.0, 80.0, 90.0, 95.0] |
| confirmation | (generated edge — no confirmation declared) |
| structure | put_credit_vertical |
| stops/targets | Hold to expiry (3-7 DTE nearest expiry ≥ intended 2-4 day hold); no intraperiod stop — engine settles at expiry against RAW underlying close; max loss structurally bounded by vertical width minus credit; early-assignment bias on short American puts documented in mechanism. |
| sample_target | 800 instances |

## 4. Deterministic gate

**Verdict:** FAIL (advanced=False); stage-B FAIL; disjoint-OOS delta-1 UNDERPOWERED

| metric | value | ship-rule |
| --- | --- | --- |
| AUC | 0.4954 | ≥ 0.55 |
| path-IC | 0.0066 | ≥ 0.04 |
| DSR | 0.0408 | > 0.95 |
| net Sharpe √(events/yr) | -0.0743 | > 1.0 |
| OOS net Sharpe | 1.8350 | confirm |
| OOS DSR | 0.4311 | confirm |
| minBTL events | 332.1 | n_study=9 |

The four-metric advancement gate (LOCK-030; ship rule AUC≥0.55, path-IC≥0.04, DSR>0.95, Sharpe>1.0) is the binding pass/fail. The disjoint-OOS delta-1 confirmation (#113 lesson) must also survive for an ADVANCE.
Gate note: stage_b=FAIL, delta1=UNDERPOWERED

## 5. Empirical analysis

### 5.1 PnL distribution

| stat | value |
| --- | --- |
| mean | -4.2887 |
| median | 62.9639 |
| std | 691.8090 |
| skew | -5.1027 |
| kurt | 50.4023 |
| min | -9512.1129 |
| max | 3155.8377 |
| p5 | -813.3493 |
| p95 | 743.9356 |

![Return histogram](./CAMP-6b6a0dc05fcd4eca/return_histogram.png)

### 5.2 Equity curve & drawdown

![Equity curve](./CAMP-6b6a0dc05fcd4eca/equity_curve.png)

![Drawdown](./CAMP-6b6a0dc05fcd4eca/drawdown.png)

| stat | value |
| --- | --- |
| max_dd | 52914.2819 |
| max_dd_duration_days | 2576.0 |
| recovery_days | n/a |

### 5.3 Per-ticker breakdown

![Per ticker](./CAMP-6b6a0dc05fcd4eca/per_ticker_bar.png)

| ticker | n | mean_pnl | hit_rate | sharpe |
| --- | --- | --- | --- | --- |
| GEN-ivstress-pcs-01 | 1227 | -4.2887 | 0.779 | -0.006 |

_Note: CampaignResult carries no per-event ticker label, so this is a single portfolio bucket, not a fabricated per-name split._

### 5.4 IS vs OOS coherence

| stat | value |
| --- | --- |
| is_sharpe | -0.006 |
| oos_sharpe | 0.190 |
| ratio | -30.638 |
| sign_agreement | 0.0 |

IS and OOS means DISAGREE in sign — the edge did not hold out of sample, a strong signal of overfit or regime dependence (#113 lesson).

### 5.5 Cost sensitivity

![Cost sensitivity](./CAMP-6b6a0dc05fcd4eca/cost_sensitivity.png)

| cost_multiplier | mean_pnl_after_costs |
| --- | --- |
| 0.5 | 26.2705 |
| 1.0 | -4.2887 |
| 1.5 | -34.8479 |
| 2.0 | -65.4071 |

_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an incremental per-event cost proxy is re-deducted (monotone by construction)._

### 5.6 Capacity sketch

| stat | value |
| --- | --- |
| avg_contracts | 1.00 |
| peak_concurrent | 19.0 |
| est_capacity_usd | 190000 |

_Capacity is illustrative (no contract/notional data exists in CampaignResult)._

## 6. Sharpe bootstrap CI

95% CI = (-0.0861, -0.0062, 0.0815); n_bootstrap = 1000; method = stationary block, block_size = sqrt(n).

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

---

## POST-HOC COMMIT PROVENANCE — added 2026-07-27; NOT part of the original artifact

**This section is not pre-registration and must never be read as any.** It was written
by hand on 2026-07-27, after the campaign had already run, and appended to a file the
research loop had already produced. Every hand-written addition to this file — this
section, and the banner at the top where one is present — is labelled as such where it
appears; nothing the loop wrote was edited or deleted. Recover the loop's original
output with:

```
git show f7de4f0:optionsr_logs/research/memos/CAMP-6b6a0dc05fcd4eca_gate_fail.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop quant memo — written by the `_memo` closure in `scripts/research/run_loop_cycle.py` (`memos_dir` at `:996`, `compose_memo(...)` at `:1039`, `path.write_text(...)` at `:1053`) |
| loop wrote this file to **local disk** | 2026-07-17T22:18:52.314013+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | `1170903` (trial manifest n=17, authored 2026-07-17T22:18:47Z), `61b7a00` (generated manifest n=9, 2026-07-17T22:18:51Z) and `b6f0a96` (the `GEN-ivstress-pcs-01` cemetery burial + 2027-07-06 moratorium, committed 2026-07-18T00:49:52Z) — **all three on `origin/main` nine days before this file entered git** |

**Why this matters.** `optionsr_logs/decisions/LOCK-034_charter_v2.md:186` names
"prereg-first commits" in the charter's **Append-only evidence** invariant — bullet 7
under the heading at `:172`. Check it with
`grep -Hn "prereg-first commits" optionsr_logs/decisions/LOCK-034_charter_v2.md`.
The invariant names *preregs*, so it does not bind this file directly — this file is not
a prereg. What it establishes is that the loop's evidence was meant to reach git as it
was produced. This file did not: it sat untracked on the machine that wrote it and first
reached git on 2026-07-27. Recording that here is the honest disclosure of a gap — it is
**not** a retroactive claim that any control held.

**On the file's own last line of loop output, "Generated by
reports.write_edge_report".** That string is hard-coded at
`src/optionsr/agents/research/memo/composer.py:146` and misnames the producer.
`reports.write_edge_report` writes a *different* artifact, into its own
`reports_dir` under a name derived from the **edge id and the date** (`edge_report_path`,
`src/optionsr/agents/research/reports.py:66-71`) — not into `research/memos/`, and not
this file. The artifact-class row above states the actual writer.

**What was NOT changed.** Every value the loop reported in this memo — including any
gate verdict, AUC, path-IC, DSR, Sharpe, bootstrap CI, event count or per-ticker table it
contains — is exactly as the loop emitted it. Nothing in this remediation revises, softens or re-adjudicates a single result;
the banner (where present) governs how the numbers may be *used*, not what they are.
