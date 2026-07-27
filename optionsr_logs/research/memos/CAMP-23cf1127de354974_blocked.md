# Edge memo — GEN-ivrankhigh-condor-01

**Written:** 2026-07-22T01:20:37.225943+00:00
**Correlation id:** CAMP-23cf1127de354974
**Hypothesis:** H-b7fae310  ·  **Sleeve:** GEN-ivrankhigh-condor-01
**Outcome:** BLOCKED-ON-DATA (trigger data not in the historical store) — logged to discovery_inbox.

## Executive summary
The edge proposes: (1) ECONOMIC MECHANISM: The single-name volatility risk premium is time-varying and widest when a name's implied vol sits high in its own 1-year distribution. When ivrank.iv_pct >= 70-95, protection demand has been bid procyclically — VaR- … The deterministic gate did not run (the campaign was blocked before it). Recommendation: Eligible again once the trigger data (or the structure's simulator) lands; no fabricated test was run.

## 1. Hypothesis & mechanism

(1) ECONOMIC MECHANISM: The single-name volatility risk premium is time-varying and widest when a name's implied vol sits high in its own 1-year distribution. When ivrank.iv_pct >= 70-95, protection demand has been bid procyclically — VaR- and drawdown-rule-driven hedging, recency-anchored insurance buying after realized shocks — while vol supply is procyclically withdrawn (dealer risk budgets contract as margins expand). Implied at the monthly tenor then systematically overshoots subsequently realized vol, and because iv_pct is each name's OWN percentile, the trigger is cross-sectionally normalized (no absolute-vol heterogeneity bias). A delta-neutral iron condor (30-delta shorts, 16-delta wings, 25-45 DTE, closest to 30) sells both overbid wings with strictly capped risk and settles into the reversion of implied toward realized over the 2-6 week horizon. (2) WHO LOSES AND WHY THEY TRANSACT ANYWAY: Reactive, constraint-bound hedgers: institutions whose risk mandates force protection purchases AFTER vol has already risen (breaching the mandate costs more than the premium), and recency-anchored discretionary buyers insuring the move that already happened. Their demand is compulsory and timing-inelastic, so they pay percentile-peak prices knowingly. (3) WHY IT PERSISTS: The losing flow regenerates structurally — procyclical risk rules are not repealed for being expensive — and the natural suppliers of vol are capital-constrained exactly when iv_pct is high (post-shock margin expansion, tighter risk budgets), a limits-to-arbitrage configuration that prevents the premium from being competed away when it is largest. Defined-risk wings cap the tail, which is what lets a systematic seller survive the shocks-that-continue that eliminate naked sellers and thereby preserve the premium. (4) FALSIFIABLE PREDICTION: Across the enumerated liquid single-name universe (liquid_priced filter, W=21), iron condors with 30-delta shorts / 16-delta wings, 25-45 DTE (closest to 30), entered at crossed-spread credit on days where iv_pct >= threshold (grid 70/80/90/95), settled at expiry on the RAW close, will show post-cost expectancy exceeding the unconditional same-structure condor baseline and clear the LOCK-027 gate including the disjoint-OOS delta-1 leg; if high-rank conditional condor P&L does not beat the unconditional baseline, or OOS vol continuation erases the conditional premium, the hypothesis is dead and the FAIL is published. HONESTY NOTES: (a) Early-assignment bias documented per SHARED charter: the condor is short American-style equity options; the engine settles at expiry and does not model early exercise — short calls near ex-dividend and deep-ITM short legs after adverse moves carry unmodeled assignment risk; dividend payers in the universe are flagged for attribution review. (b) Per-symbol materialization of vol columns was unavailable through my query handles this cycle (q1-q3 returned only trade_date/ticker/close); the event-rate band is estimated from inventory distribution stats (reference series iv_pct p50=14.29, p95=87.18, max=100) scaled to ~68 names x 252 days — estimates, not computed counts; if realized counts land below powered-sample guidance the verdict is UNDERPOWERED/parked, not forced. (c) Per-strike liquidity gate applies at ALL FOUR condor legs; engine skips (no eligible expiry, crossed wings, non-positive credit, missing quotes) are honest sample loss and will be reported — high-iv_pct entries have wide markets and the crossed-spread credit must clear the declared cost basis (config/costs.yaml) or the result is FAIL, not excused. (d) Standing P1.4 universe-freeze liquidity-momentum bias acknowledged. (e) The elevated-vol regime restriction IS the prereg trigger, not a post-hoc discovery.

## 2. Literature & prior

Prior: not requested.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | ivrank.iv_pct >= grid[70.0, 80.0, 90.0, 95.0] |
| confirmation | (generated edge — no confirmation declared) |
| structure | iron_condor |
| stops/targets | None. Defined-risk four-leg condor: max loss = wing width minus net credit (credit at crossed spread: short legs at bid, long legs at ask). Hold to expiry; settle at expiry against RAW underlying close per engine. No stop or early exit modeled; net_stopfill not applicable (no delta-1 stop leg). |
| sample_target | 1000 instances |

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

The historical gate above is **necessary, not sufficient**. The forward 1000+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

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
git show f7de4f0:optionsr_logs/research/memos/CAMP-23cf1127de354974_blocked.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop quant memo — written by the `_memo` closure in `scripts/research/run_loop_cycle.py` (`memos_dir` at `:996`, `compose_memo(...)` at `:1039`, `path.write_text(...)` at `:1053`) |
| loop wrote this file to **local disk** | 2026-07-22T01:20:37.225943+00:00 |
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
