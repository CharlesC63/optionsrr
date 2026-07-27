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
