> # ⛔ VOID — DO NOT CITE ⛔
>
> **This banner was written by hand on 2026-07-27 and prepended after the fact. It is
> NOT part of what the research loop produced.** Commit B of PR #308 changed this file in
> exactly two ways: it prepended this banner, and it appended a `POST-HOC COMMIT
> PROVENANCE` section at the end. Nothing between them was edited — the diff for this
> file has **0 deletions**. Recover the loop's original output with
> `git show f7de4f0:<this path>` (commit A of PR #308).
>
> **Why this file is stamped VOID:**
>
> - **It is a product of campaign `CAMP-e572eae594284ea7` (edge `GEN-ivrank-elevated-condor-h3`)** — row 2 of the
>   four-campaign VOID table at `optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:51-54`. Those four campaigns were adjudicated
>   between 2026-07-18T08:00Z and 2026-07-21T01:38Z on a checkout of `main` that did
>   **not** contain the DF-1 honest-data gate
>   (`src/optionsr/agents/research/data_gate.py`) — `…LOCK-035_amendment_001….md:43-46`.
>   That record rules on four campaigns "whose substrate is now known to have been
>   dishonest" (`…LOCK-035_amendment_001….md:18`).
> - **It cites a cemetery burial that DOES NOT EXIST.** At **lines 155-158** (§7 "Nearest cemetery analog") — line numbers are
>   those of the **original** artifact, `git show f7de4f0:<this path>`, before this banner
>   shifted them — this file cites
>   `GEN-termslope-calm-condor-01` as *buried* — reproducing a full gate-FAIL `retirement_reason` string for a row that was never written. `data/cemetery.parquet` holds
>   **18 rows** and contains **no row for that edge** — verified by direct read on
>   2026-07-27. The 19th row was deliberately **discarded, never written**:
>   `optionsr_logs/MASTER_LOG.md:1733-1736` (D-R13-2). The only 2027-07-06 moratorium
>   in the cemetery belongs to `GEN-ivstress-pcs-01` (row 17) — a different edge, from a
>   different, non-VOID campaign.
> - **And even if it existed, it could not be cited.** `GEN-termslope-calm-condor-01` is
>   row 1 of the VOID table at `optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:51-54`, and §A1(a) names
>   "cemetery burial" among the products of which "None may be cited ... in a prereg".
>
> **Effect — LOCK-035 amendment 001 §A1(a) (`optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:74-81`):** no gate verdict, DSR,
> path-IC, AUC, Sharpe, PBO, backtest statistic, Board opinion or cemetery burial
> appearing in this file carries **any** adjudicative weight, and none of it may be
> cited — for or against any edge, family, sleeve, indicator or system — in a prereg,
> edge report, Board record, promotion memo, master-plan row, or any later LOCK. The
> file is retained as **history** and is stamped VOID. The multiplicity spend the
> campaign consumed remains COUNTED, permanently (§A1(b)).
>
> **This is not a re-adjudication.** No number below has been revised. Any conclusion
> this file appears to support must be re-derived from scratch on the post-DF-1
> substrate before it may be relied on.

---

# Edge memo — GEN-ivrank-elevated-condor-h3

**Written:** 2026-07-18T08:07:32.847555+00:00
**Correlation id:** CAMP-e572eae594284ea7
**Hypothesis:** H-3dc13796  ·  **Sleeve:** GEN-ivrank-elevated-condor-h3
**Outcome:** UNDERPOWERED (n_events below minBTL; NOT cemeteried, no advancement).

## Executive summary
The edge proposes: (1) Economic mechanism: when a name's 30d implied vol sits high in its own trailing 1-year range (ivrank.iv_rank), the option market is pricing continuation of a stress episode. At the monthly horizon realized vol mean-reverts toward its ba… The deterministic gate returned **UNDERPOWERED** (advanced=False). Per-event Sharpe was -1.283 (95% CI -4.916..-0.634) with a max drawdown of 8598.5625. Recommendation: Hold for more data; the sample is too thin for the gate to rule. Re-run once additional qualifying events accrue.

## 1. Hypothesis & mechanism

(1) Economic mechanism: when a name's 30d implied vol sits high in its own trailing 1-year range (ivrank.iv_rank), the option market is pricing continuation of a stress episode. At the monthly horizon realized vol mean-reverts toward its baseline faster than the implied level decays (vol clustering dissipates over 4–6 weeks), so the volatility risk premium is state-elevated exactly when iv_rank is high. A delta-neutral iron condor (30Δ shorts, 16Δ wings, closest-to-30 DTE in 25–45) sold at crossed-spread credit collects that conditional premium with defined risk on both tails. The trigger is a trailing own-history percentile of the OBSERVED implied level — no forecast model, no model residual, no cross-strike skew measure, no term-structure state. (2) Who is on the losing side and why they transact anyway: hedgers buying protection mid-stress — drawdown-triggered hedging programs, vol-target and risk-parity deleveragers forced to cut exposure or buy optionality when trailing vol is already high, structured-product desks covering short-vol inventory — pay elevated implieds because mandates, VaR limits and career risk force them to transact at the worst point of the vol cycle. They buy insurance, not expectancy. (3) Why it persists: supplying vol when iv_rank is high requires margin and risk capacity precisely when both are scarce; short-vol blowup risk deters entry and arbitrage capital withdraws in stress (limits to arbitrage), while the hedging demand is mandate-driven and inelastic. The conditional premium is compensation for warehousing tail risk in stress states and is not competed away. (4) Falsifiable prediction: conditional on iv_rank ≥ threshold at EOD, 25–45 DTE 30Δ/16Δ iron condors (crossed-spread entry credit, per-leg liquidity gate at all four traded legs, settled at expiry on RAW close) earn positive post-cost expectancy and clear the LOCK-027 gate versus the unconditional condor baseline on the same universe/window; if high-iv_rank events show no premium uplift (post-cost Sharpe ≤ 1.0 or AUC < 0.55), the hypothesis FAILS and FAIL is published. Documented biases: early assignment on short American single-name legs is not modeled (settle-at-expiry engine) — real on dividend-heavy names in this universe; P1.4 frozen-universe liquidity-momentum bias is a standing flag; high-iv_rank events cluster in stress episodes so effective independent event count is below raw count — drift-null and honest √(events/yr) annualization apply; per-ticker attribution will be reported to show the result is not a handful of high-vol names or disguised short-market beta.

## 2. Literature & prior

**Prior strength:** moderate

**Supporting references:**
- Carr & Wu 2009 — variance risk premium is negative and time-varying, larger in magnitude when implied volatility is elevated
- Coval & Shumway 2001 — zero-beta at-the-money straddles earn negative average returns, consistent with volatility risk premium
- Bollerslev, Tauchen & Zhou 2009 — variance risk premium predicts stock returns and is larger during periods of market stress
- Bakshi & Kapadia 2003 — delta-hedged option gains are negative on average, more negative for high-volatility stocks
- Cremers, Halling & Weinbaum 2015 — implied volatility spreads predict lower future returns, evidence of volatility risk premium extraction
- Andersen, Bollerslev, Diebold & Labys 2003 — realized volatility exhibits mean reversion and volatility clustering dissipates over multi-week horizons
- Garleanu, Pedersen & Poteshman 2009 — demand pressure from end-users (hedgers) affects option prices, particularly during stress periods
- Bollen & Whaley 2004 — net demand pressure from index options impacts prices, consistent with inelastic hedging demand
- Duarte & Jones 2007 — volatility arbitrage strategies earn premiums during high-vol regimes but face capital constraints and limits to arbitrage in stress
- Mitchell, Pedersen & Pulvino 2007 — limits to arbitrage become binding during market stress when capital constraints tighten

**Contradicting references:**
- Broadie, Chernov & Johannes 2009 — some variance risk premium variation may reflect time-varying jump risk rather than pure mean reversion dynamics
- Christoffersen, Heston & Jacobs 2013 — GARCH option pricing models show persistence in volatility can be longer than 4-6 weeks for some stocks

**Nearest published analogs:**
- VIX term structure trades conditioning on VXV/VIX ratio (steepness as state variable)
- Volatility risk premium harvesting via systematic short variance swaps
- Conditional option selling strategies based on VIX percentile ranks
- Iron condor strategies in high implied volatility rank environments (retail strategy literature)
- Time-varying risk premium extraction conditioned on market volatility states

The mechanism is well-grounded in the documented negative variance/volatility risk premium and its state-dependent nature. The core claim that volatility risk premium is elevated when implied volatility ranks high in its own history aligns with Carr & Wu (2009), Bollerslev et al. (2009), and Bakshi & Kapadia (2003). The mean reversion of realized volatility over 4-6 week horizons versus slower decay of implied volatility is consistent with volatility clustering literature (Andersen et al. 2003). The counterparty story—inelastic hedging demand from mandate-driven institutional flows—has direct support from Garleanu et al. (2009) and Bollen & Whaley (2004). Persistence via limits to arbitrage during stress is documented by Duarte & Jones (2007) and Mitchell et al. (2007). However, two cautions apply: volatility persistence can exceed 4-6 weeks for individual names (Christoffersen et al. 2013), and some premium variation may reflect jump risk rather than pure mean reversion (Broadie et al. 2009). The iron condor structure is less studied than outright short straddles in academic literature, though the principle of selling wings to cap tail risk is standard. The specific operationalization (30Δ/16Δ, iv_rank threshold, 25-45 DTE) is a practitioner refinement not directly tested in published work, but the economic foundation—conditional volatility premium harvesting with defined risk—has moderate empirical support.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | ivrank.iv_rank >= grid[40.0, 60.0, 80.0] |
| confirmation | Pre-registered before any engine run. Discovery window 2022-01-03→2025-06-30; mandatory disjoint OOS confirmation window 2025-07-01→2026-06-24 for any Stage-A survivor. cemetery_search and retest_queue_check were both consulted this cycle (twice: term-slope sketch and premium-selling condor sketch); collisions acknowledged in cemetery_ack. Universe of record is liquid_priced with W=21 (explicit chain-universe members listed per schema); costs per config/costs.yaml basis, crossed-spread entry fills, net_stopfill for delta-1 gates; bounded grid of 3 cells, every cell counted against the trial manifest with multiplicity deflation per LOCK-035/036. Capacity sketch: 25 highly liquid optionable names, four-leg defined-risk condors gated per-strike (nonzero OI+volume, bid>0, bounded relative spread) — capacity is set by the per-leg liquidity gate, and names failing it are excluded, never filled at fantasy prices. Any memo section whose input was not computed will be written as not computed. |
| structure | iron_condor |
| stops/targets | No intramonth stop; engine holds to expiry and settles on RAW underlying close. Max loss is structurally defined by the 16Δ wings. Engine skips (no eligible expiry, crossed wings, non-positive credit, missing quotes, per-leg liquidity-gate failures) are reported as honest sample loss. |
| sample_target | 500 instances |

## 4. Deterministic gate

**Verdict:** UNDERPOWERED (advanced=False); stage-B UNDERPOWERED; disjoint-OOS delta-1 UNDERPOWERED

| metric | value | ship-rule |
| --- | --- | --- |
| AUC | 0.3611 | ≥ 0.55 |
| path-IC | -0.1657 | ≥ 0.04 |
| DSR | n/a | > 0.95 |
| net Sharpe √(events/yr) | -5.8257 | > 1.0 |
| OOS net Sharpe | n/a | confirm |
| OOS DSR | n/a | confirm |
| minBTL events | 74.5 | n_study=20 |

The four-metric advancement gate (LOCK-030; ship rule AUC≥0.55, path-IC≥0.04, DSR>0.95, Sharpe>1.0) is the binding pass/fail. The disjoint-OOS delta-1 confirmation (#113 lesson) must also survive for an ADVANCE.

**Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015):** -1.2826 on the per-observation (DSR) scale — the observed per-event Sharpe -1.2826 deflated for N = 20 simultaneous trials (Bonferroni; haircut ratio 0.0000, adjusted p = 1.0000). A second multiple-testing lens alongside the DSR; report-only, it does NOT change the gate verdict.

Gate note: n_events < minBTL (no FAIL, no cemetery row) per LOCK-027

## 5. Empirical analysis

### 5.1 PnL distribution

| stat | value |
| --- | --- |
| mean | -335.8825 |
| median | -402.2490 |
| std | 261.8792 |
| skew | 1.5565 |
| kurt | 2.4883 |
| min | -697.1515 |
| max | 411.7940 |
| p5 | -626.7371 |
| p95 | 232.8055 |

![Return histogram](./CAMP-e572eae594284ea7/return_histogram.png)

### 5.2 Equity curve & drawdown

![Equity curve](./CAMP-e572eae594284ea7/equity_curve.png)

![Drawdown](./CAMP-e572eae594284ea7/drawdown.png)

| stat | value |
| --- | --- |
| max_dd | 8598.5625 |
| max_dd_duration_days | 478.0 |
| recovery_days | n/a |

### 5.3 Per-ticker breakdown

![Per ticker](./CAMP-e572eae594284ea7/per_ticker_bar.png)

| ticker | n | mean_pnl | hit_rate | sharpe |
| --- | --- | --- | --- | --- |
| GEN-ivrank-elevated-condor-h3 | 27 | -335.8825 | 0.111 | -1.283 |

_Note: CampaignResult carries no per-event ticker label, so this is a single portfolio bucket, not a fabricated per-name split._

### 5.4 IS vs OOS coherence

| stat | value |
| --- | --- |
| is_sharpe | -1.283 |
| oos_sharpe | 0.000 |
| ratio | -0.000 |
| sign_agreement | 1.0 |

IS and OOS means agree in sign; the OOS/IS Sharpe ratio quantifies how much the edge held out of sample (a ratio near 1.0 is coherent, near 0 is decay).

### 5.5 Cost sensitivity

![Cost sensitivity](./CAMP-e572eae594284ea7/cost_sensitivity.png)

| cost_multiplier | mean_pnl_after_costs |
| --- | --- |
| 0.5 | -296.7730 |
| 1.0 | -335.8825 |
| 1.5 | -374.9920 |
| 2.0 | -414.1015 |

_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an incremental per-event cost proxy is re-deducted (monotone by construction)._

### 5.6 Capacity sketch

| stat | value |
| --- | --- |
| avg_contracts | 1.00 |
| peak_concurrent | 1.0 |
| est_capacity_usd | 10000 |

_Capacity is illustrative (no contract/notional data exists in CampaignResult)._

## 6. Sharpe bootstrap CI

95% CI = (-4.9162, -1.2826, -0.6344); n_bootstrap = 1000; method = stationary block, block_size = sqrt(n).
- **Lo (2002) serial-correlation-adjusted Sharpe (REPORTED — not a gate):** q=12; eta(q)/√q correction factor = 1.0517 (naive √q·SR = -4.4430 → Lo eta(q)·SR = -4.6729); negative serial correlation inflates the annualized Sharpe.

## 7. Nearest cemetery analog

- **signal_id:** GEN-termslope-calm-condor-01
- **retirement_reason:** gate FAIL (research_loop): bh_fdr_pass=1.0000, binom_p_discovery=0.0013, binom_p_oos=0.0026, grid_thr_0.01=0.0195, grid_thr_0.015=0.0456, grid_thr_0.02=0.0497, grid_thr_0.025=0.0013, n_events_discovery=8681.0000, n_events_oos=1285.0000, n_triggers_discovery=11831.0000, n_triggers_oos=1710.0000, selected=1.0000, threshold=0.0250
- **final_sharpe_252d:** nan
- **similarity:** 2 meaningful token(s) shared with this campaign's edge id (stopwords/numerics excluded)

## 8. Board critique

Board did not run: no reviewers available (framing: underpowered).

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 500+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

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
git show f7de4f0:optionsr_logs/research/memos/CAMP-e572eae594284ea7_gate_underpowered.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop quant memo — written by the `_memo` closure in `scripts/research/run_loop_cycle.py` (`memos_dir` at `:996`, `compose_memo(...)` at `:1039`, `path.write_text(...)` at `:1053`) |
| loop wrote this file to **local disk** | 2026-07-18T08:07:32.847555+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | `9fe64f7` (trial manifest n=20) and `5fe1646` (generated manifest n=20), authored 2026-07-18T08:07:29Z / 08:07:32Z and landed on `origin/main` at 2026-07-27T02:47:24Z by the PR #297 rebase-replay — **~3h44m before this file entered git** |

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
