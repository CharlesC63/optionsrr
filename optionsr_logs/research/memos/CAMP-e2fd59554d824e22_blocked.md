# Edge memo — GEN-etf-volflush-pcs-01

**Written:** 2026-07-22T00:03:48.086053+00:00
**Correlation id:** CAMP-e2fd59554d824e22
**Hypothesis:** H-4f2eae99  ·  **Sleeve:** GEN-etf-volflush-pcs-01
**Outcome:** BLOCKED-ON-DATA (trigger data not in the historical store) — logged to discovery_inbox.

## Executive summary
The edge proposes: (1) Economic mechanism: extreme share volume in broad index/sector ETFs marks forced-flow days — vol-target and risk-parity deleveraging, margin and stop liquidations, and hedging cascades that transact through the ETF wrapper because it is… The deterministic gate did not run (the campaign was blocked before it). Recommendation: Eligible again once the trigger data (or the structure's simulator) lands; no fabricated test was run.

## 1. Hypothesis & mechanism

(1) Economic mechanism: extreme share volume in broad index/sector ETFs marks forced-flow days — vol-target and risk-parity deleveraging, margin and stop liquidations, and hedging cascades that transact through the ETF wrapper because it is the fastest liquidity venue. Elevated ETF volume is empirically concentrated on down/stress days (the volume-volatility-negative-return nexus), and dealers who absorb this one-sided flow mark down spot and mark up short-dated put premium to get paid for inventory risk. The forced flow is finite: once mandates are rebalanced and margin calls are met, the pressure exhausts over the next 2-4 trading days, spot partially reverts, and the dealer risk premium embedded in 3-7 DTE downside options decays. A defined-risk put credit vertical (short ~30-delta, long ~15-delta) entered at the close of the volume-spike day monetizes both the reversion and the premium decay at exactly the book's horizon. The ETF-only universe makes the trigger structurally non-earnings-adjacent (ETFs have no earnings), complying with LOCK-045 OD-A without any earnings feature. (2) Who loses and why they transact anyway: vol-target/risk-parity funds whose mandates force selling into volume spikes; margin-called and stopped-out leveraged holders; asset owners whose IPS forces post-drawdown protection buying — all price-insensitive at the moment of trade because mandate, margin, or career risk binds harder than price. (3) Persistence: the losing flow is constraint-driven and renews every stress episode; monetizing it requires selling downside premium into visible panic, when risk capital is scarcest and tail risk most salient — a compensated risk premium, not an arbitrage, so it is not competed away. (4) Falsifiable prediction: conditional on daily ETF volume >= threshold in this universe, a 3-7 DTE put credit vertical entered at crossed-spread fills and held to expiry produces positive post-cost expectancy with win rate above the credit-implied breakeven; if the conditional expiry P&L fails the gate (post-cost Sharpe <= 1.0 or DSR <= 0.95, or the disjoint-OOS leg fails), the hypothesis is false. Biases disclosed: absolute share-volume thresholds are scale-heterogeneous across ETFs — the universe is deliberately restricted to the highest-volume ETF wrappers so each grid cell selects genuine flow extremes, and share-count regime drift (volume trends over the decade) is a known confound the discovery/OOS split must survive, stated ex ante, not tuned post hoc; frozen liquid_priced universe as-of discovery end (P1.4 standing flag); early assignment of short American-style ETF puts not modeled (small at 3-7 DTE, defined risk); conditional event counts by threshold not computed from the lake this cycle (compute exposes no threshold-count op) — expected_events_per_year is an ex-ante band from the inventory volume quantiles (p50~76M, p95~116M on the sample symbol) and is flagged as estimate; all four grid cells counted in the trial manifest; capacity: SPY/QQQ/IWM-class chains at 3-7 DTE are the deepest listed option markets, not binding at book size; cost model per config/costs.yaml, crossed-spread entries; per-strike liquidity gate applies at actual traded legs.

## 2. Literature & prior

Prior: not requested.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | dailies.volume >= grid[90000000.0, 110000000.0, 130000000.0, 150000000.0] |
| confirmation | cemetery_search and retest_queue_check consulted this cycle; all surfaced collisions acknowledged in cemetery_ack with material differences. Prereg committed before any engine run. Stage-A survivor requires disjoint OOS confirmation window per SHARED charter. |
| structure | put_credit_vertical |
| stops/targets | Defined-risk structure; no intra-trade stop. Hold to expiry at 3-7 DTE (engine settles at expiry vs RAW close), matching the 2-4 day book horizon; max loss capped at spread width minus credit received. |
| sample_target | 300 instances |

## 4. Deterministic gate

The gate did not run (campaign blocked before evaluation).

## 5. Empirical analysis

Empirical analysis not computed (no campaign series).

## 6. Sharpe bootstrap CI

Not computed (no campaign series).

## 7. Nearest cemetery analog

No comparable cemetery entry within similarity threshold.

## 8. Board critique

Board: not requested.

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 300+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** Eligible again once the trigger data (or the structure's simulator) lands; no fabricated test was run.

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
git show f7de4f0:optionsr_logs/research/memos/CAMP-e2fd59554d824e22_blocked.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop quant memo — written by the `_memo` closure in `scripts/research/run_loop_cycle.py` (`memos_dir` at `:996`, `compose_memo(...)` at `:1039`, `path.write_text(...)` at `:1053`) |
| loop wrote this file to **local disk** | 2026-07-22T00:03:48.086053+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | not applicable — the deterministic gate never ran for this campaign (BLOCKED-ON-DATA), so it produced no trial-manifest or cemetery entry. The campaign nonetheless ran, and blocked, before this file entered git. |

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
