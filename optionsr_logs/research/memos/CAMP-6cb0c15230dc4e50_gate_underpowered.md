# Edge memo — GEN-skewrich-putcredit-h2-01

**Written:** 2026-07-17T22:41:10.033563+00:00
**Correlation id:** CAMP-6cb0c15230dc4e50
**Hypothesis:** H-9d30a468  ·  **Sleeve:** GEN-skewrich-putcredit-h2-01
**Outcome:** UNDERPOWERED (n_events below minBTL; NOT cemeteried, no advancement).

## Executive summary
The edge proposes: (1) ECONOMIC MECHANISM: iv_surface.skew_30d measures the richness of the 30d put wing over ATM. Its normal state is modestly positive (inventory: p50 = 0.0263); when it pushes into its upper tail (p95 = 0.0619, max = 0.0710) the market is i… The deterministic gate returned **UNDERPOWERED** (advanced=False). Per-event Sharpe was -41.148 (95% CI -155.001..-34.883) with a max drawdown of 5.4269. Recommendation: Hold for more data; the sample is too thin for the gate to rule. Re-run once additional qualifying events accrue.

## 1. Hypothesis & mechanism

(1) ECONOMIC MECHANISM: iv_surface.skew_30d measures the richness of the 30d put wing over ATM. Its normal state is modestly positive (inventory: p50 = 0.0263); when it pushes into its upper tail (p95 = 0.0619, max = 0.0710) the market is in acute stress: hedgers are bidding short-dated downside protection so hard that OTM put IV embeds a panic premium above subsequently realized downside — the same episodes in which the IV term structure inverts (term_slope_30_90 p5 = −0.0397 vs p50 = +0.0035). Skew richness mean-reverts within days-to-weeks as forced hedging flow abates. Selling a defined-risk ~25Δ/~10Δ put credit vertical at 7-17 DTE sells the exact overpriced wing and harvests (a) elevated short-dated put IV, (b) the skew premium between the 25Δ short and 10Δ long strikes, and (c) theta/vol-crush of normalization — a horizon matching the weekly cycle with expiry exits in the 5-10 trading-day band. Trigger is expressed as skew_30d ≥ threshold per the conservative largest-survivor rule. (2) WHO LOSES AND WHY THEY TRANSACT ANYWAY: Institutional hedgers, vol-targeting funds, and margin/VaR-constrained desks who MUST buy short-dated OTM puts during drawdowns — mandate rules, risk limits, and redemption exposure force them to pay the skew premium; the career/mandate cost of being unhedged in a further crash exceeds the known premium bleed, so they overpay knowingly and repeatedly. (3) WHY IT PERSISTS: The natural arbitrageurs (vol sellers) face the same balance-sheet and drawdown constraints and withdraw precisely when skew is richest; the premium is compensation for bearing left-tail risk when risk capital is scarce, so unconstrained capital to compete it away does not exist in stress. The long ~10Δ wing makes the exposure survivable for a bounded book where naked sellers cannot stay. (4) FALSIFIABLE PREDICTION: Conditional on skew_30d ≥ threshold at EOD, selling ~25Δ/10Δ put credit verticals at 7-17 DTE at crossed-spread fills, held to expiry, yields positive post-cost expectancy surviving 2× the base cost model; the edge FAILS if conditional put-wing IV does not exceed subsequently realized downside vol in the trigger set, or if the per-event P&L distribution shows the worst 5% of events (gap losses) erasing cumulative profits — memo empirics MUST publish the per-event distribution and max drawdown per the H2 anti-pattern rule. HONESTY NOTES: exploratory research seam materialized only daily-bar columns for my handles; conditional stats beyond inventory-level column distributions were NOT COMPUTED at prereg — grid placement is grounded solely in inventory quantiles of iv_surface.skew_30d (p50 0.0263, p95 0.0619, max 0.0710), spanning roughly the top 40% down to the top ~5% of the distribution. Structure is short American-style equity puts: early assignment is not modeled by the engine — bias disclosed. Frozen-universe liquidity-momentum bias (P1.4) acknowledged as standing debt. Regime note declared up-front: events cluster in stress episodes; counts are clustered, not i.i.d., and annualization must use honest √(events/yr).

## 2. Literature & prior

**Prior strength:** moderate

**Supporting references:**
- Bakshi & Kapadia 2003 — Delta-hedged equity put returns are negative on average, indicating persistent overpricing of crash insurance
- Bollen & Whaley 2004 — Net buying pressure from hedgers systematically raises implied volatility of index puts above realized levels
- Coval & Shumway 2001 — Zero-beta at-the-money straddles earn large negative returns; put selling collects compensation for crash risk exposure
- Garleanu, Pedersen & Poteshman 2009 — Demand pressure from end-users (hedgers) moves option prices; intermediaries require risk premia to accommodate imbalanced flow
- Frazzini & Pedersen 2012 — Leverage-constrained institutional investors overpay for embedded leverage in options during stress periods
- Christoffersen, Heston & Jacobs 2013 — Volatility risk premium is largest for short-dated out-of-the-money puts on equity indices
- Hu, Pan & Wang 2013 — Tail risk concerns during crises cause investors to overpay for crash protection, generating predictable mean reversion
- Cremers, Halling & Weinbaum 2015 — Aggregate implied-realized volatility spreads predict index returns, particularly pronounced in the put wing during high-skew regimes
- Israelov & Tummala 2017 — Systematic put-write strategies extract volatility risk premium but exhibit left-tail fragility; defined-risk structures reduce blowup risk

**Contradicting references:**
- Broadie, Chernov & Johannes 2009 — Model estimation shows jump risk is genuinely priced; some apparent overpricing reflects correct compensation for rare disasters
- Santa-Clara & Saretto 2009 — Naked put selling exhibits severe negative skewness; strategies without tail protection show lottery-like payoffs inconsistent with rational pricing

**Nearest published analogs:**
- Variance risk premium harvesting (Carr & Wu 2009)
- Volatility term structure trades during inversion episodes
- CBOE PutWrite index (systematic at-the-money put selling)
- Crash-neutral credit spread strategies conditioned on VIX elevation
- Skew-driven dispersion trades between OTM and ATM volatility

The proposed mechanism has moderate grounding in the options risk premium literature. Multiple papers document that institutional hedgers systematically overpay for short-dated OTM index puts during stress, creating negative delta-hedged returns (Bakshi & Kapadia 2003, Bollen & Whaley 2004). The demand-pressure channel is well-established (Garleanu et al. 2009), and the volatility risk premium is empirically largest for short-dated puts (Christoffersen et al. 2013). The conditioning on elevated skew aligns with evidence that crash concerns during crises generate predictable mean reversion (Hu et al. 2013). However, key risks remain under-theorized: some papers argue jump premiums reflect genuine disaster risk rather than mispricing (Broadie et al. 2009), and the left-tail fragility of put-selling is well-documented (Santa-Clara & Saretto 2009). The defined-risk vertical structure addresses blow-up concerns raised in the literature (Israelov & Tummala 2017), but the mechanism memo's honesty notes reveal critical gaps—no conditional realized-vs-implied analysis was performed, early assignment is unmodeled, and event clustering violates i.i.d. assumptions. The prior supports the economic intuition but does not validate the specific trigger thresholds, trade construction, or post-cost survivability claims, which remain empirical questions.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | iv_surface.skew_30d >= grid[0.03, 0.04, 0.05, 0.06] |
| confirmation | Mandatory disjoint OOS confirmation window after discovery for any Stage-A survivor; LOCK-027 gates computed by lib/afml/gates.py only, including the delta-1 leg. Cost grid must show survival at 2× base costs per H2 charter. cemetery_search and retest_queue_check consulted this cycle; collisions acknowledged in cemetery_ack. |
| structure | put_credit_vertical |
| stops/targets | No intraperiod stop; defined-risk vertical held to expiry (engine settles at expiry vs RAW close). Max loss = width − credit, capped by the long 10Δ wing. One entry per symbol per week (dedup) to keep exit-time distribution centered in the 5-10 trading-day band. |
| sample_target | 600 instances |

## 4. Deterministic gate

**Verdict:** UNDERPOWERED (advanced=False); stage-B UNDERPOWERED; disjoint-OOS delta-1 UNDERPOWERED

| metric | value | ship-rule |
| --- | --- | --- |
| AUC | n/a | ≥ 0.55 |
| path-IC | -0.8000 | ≥ 0.04 |
| DSR | n/a | > 0.95 |
| net Sharpe √(events/yr) | -63.3187 | > 1.0 |
| OOS net Sharpe | n/a | confirm |
| OOS DSR | n/a | confirm |
| minBTL events | 6.9 | n_study=13 |

The four-metric advancement gate (LOCK-030; ship rule AUC≥0.55, path-IC≥0.04, DSR>0.95, Sharpe>1.0) is the binding pass/fail. The disjoint-OOS delta-1 confirmation (#113 lesson) must also survive for an ADVANCE.
Gate note: n_events < minBTL (no FAIL, no cemetery row) per LOCK-027

## 5. Empirical analysis

### 5.1 PnL distribution

| stat | value |
| --- | --- |
| mean | -1.8273 |
| median | -1.8223 |
| std | 0.0444 |
| skew | -0.4816 |
| kurt | -1.6995 |
| min | -1.8824 |
| max | -1.7823 |
| p5 | -1.8764 |
| p95 | -1.7853 |

![Return histogram](./CAMP-6cb0c15230dc4e50/return_histogram.png)

### 5.2 Equity curve & drawdown

![Equity curve](./CAMP-6cb0c15230dc4e50/equity_curve.png)

![Drawdown](./CAMP-6cb0c15230dc4e50/drawdown.png)

| stat | value |
| --- | --- |
| max_dd | 5.4269 |
| max_dd_duration_days | 617.0 |
| recovery_days | n/a |

### 5.3 Per-ticker breakdown

![Per ticker](./CAMP-6cb0c15230dc4e50/per_ticker_bar.png)

| ticker | n | mean_pnl | hit_rate | sharpe |
| --- | --- | --- | --- | --- |
| GEN-skewrich-putcredit-h2-01 | 4 | -1.8273 | 0.000 | -41.148 |

_Note: CampaignResult carries no per-event ticker label, so this is a single portfolio bucket, not a fabricated per-name split._

### 5.4 IS vs OOS coherence

| stat | value |
| --- | --- |
| is_sharpe | -41.148 |
| oos_sharpe | 0.000 |
| ratio | -0.000 |
| sign_agreement | 0.0 |

IS and OOS means DISAGREE in sign — the edge did not hold out of sample, a strong signal of overfit or regime dependence (#113 lesson).

### 5.5 Cost sensitivity

![Cost sensitivity](./CAMP-6cb0c15230dc4e50/cost_sensitivity.png)

| cost_multiplier | mean_pnl_after_costs |
| --- | --- |
| 0.5 | -1.6446 |
| 1.0 | -1.8273 |
| 1.5 | -2.0101 |
| 2.0 | -2.1928 |

_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an incremental per-event cost proxy is re-deducted (monotone by construction)._

### 5.6 Capacity sketch

| stat | value |
| --- | --- |
| avg_contracts | 1.00 |
| peak_concurrent | 1.0 |
| est_capacity_usd | 10000 |

_Capacity is illustrative (no contract/notional data exists in CampaignResult)._

## 6. Sharpe bootstrap CI

95% CI = (-155.0012, -41.1481, -34.8827); n_bootstrap = 1000; method = stationary block, block_size = sqrt(n).

## 7. Nearest cemetery analog

No comparable cemetery entry within similarity threshold.

## 8. Board critique

Board did not run: no reviewers available (framing: underpowered).

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 600+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** Hold for more data; the sample is too thin for the gate to rule. Re-run once additional qualifying events accrue.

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
git show f7de4f0:optionsr_logs/research/memos/CAMP-6cb0c15230dc4e50_gate_underpowered.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop quant memo — written by the `_memo` closure in `scripts/research/run_loop_cycle.py` (`memos_dir` at `:996`, `compose_memo(...)` at `:1039`, `path.write_text(...)` at `:1053`) |
| loop wrote this file to **local disk** | 2026-07-17T22:41:10.033563+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | `f3412c4` (trial manifest n=18, authored 2026-07-17T22:41:07Z) and `5f2c82b` (generated manifest n=13, 2026-07-17T22:41:09Z) — **both on `origin/main` nine days before this file entered git** |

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
