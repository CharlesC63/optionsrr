# Edge memo — GEN-h3-ivfcst-cheapvol-long-01

**Written:** 2026-07-17T22:43:58.224762+00:00
**Correlation id:** CAMP-edb3eccaf02540b9
**Hypothesis:** H-05cc6262  ·  **Sleeve:** GEN-h3-ivfcst-cheapvol-long-01
**Outcome:** BLOCKED-ON-DATA (trigger data not in the historical store) — logged to discovery_inbox.

## Executive summary
The edge proposes: (1) Economic mechanism: when the forecast-to-market IV ratio sits in the TOP of its 1-year percentile range (iv_fcst_ratio_pctile_1y high), the market is quoting implied vol materially BELOW the statistically forecast vol for the tenor — i.… The deterministic gate did not run (the campaign was blocked before it). Recommendation: Eligible again once the trigger data (or the structure's simulator) lands; no fabricated test was run.

## 1. Hypothesis & mechanism

(1) Economic mechanism: when the forecast-to-market IV ratio sits in the TOP of its 1-year percentile range (iv_fcst_ratio_pctile_1y high), the market is quoting implied vol materially BELOW the statistically forecast vol for the tenor — i.e., options are cheap relative to expected realized movement. This state occurs late in quiet regimes, when seller flow and dealer quotes anchor to compressed trailing realized vol and underquote regime-transition risk. A 25-60 DTE ~40-delta long call bought at the crossed spread (ask) then carries positively expectant convexity: if realized/implied vol normalizes toward the forecast over the 2-8 week horizon, the position gains via vega and gamma; in single names the resolution of compressed regimes skews to upside continuation (equity drift plus unwind of overwriting supply), which the call's delta captures. Prereg surface specification: trigger row is the ATM (moneyness=50), ~30-day tenor slice of monies_forecast — one row per name per day, committed here, not selected post hoc. (2) Losing side: systematic premium sellers — covered-call/overwriting funds, income ETFs, short-vol yield programs — who sell exactly when IV is depressed relative to forecast because their mandate is continuous yield harvest regardless of vol-cycle state; and market makers anchoring quotes to trailing realized vol. They transact from mandate flow and inventory recycling, not a vol view. (3) Persistence: overwriting/income AUM is structural and cannot time the vol cycle; realized-vol anchoring is systematic model behavior; the sellers' loss profile (steady small gains, infrequent episodic givebacks) is exactly what their mandates tolerate, so the underpricing at the compressed tail is not competed away. (4) Falsifiable prediction: conditional on iv_fcst_ratio_pctile_1y >= threshold, 25-60 DTE ~40Δ long calls filled at ask and settled at expiry on the RAW close earn positive post-cost expectancy AND beat both the drift-null and the unconditional long-call baseline (explicit non-beta test: if PnL is explained by unconditional equity drift, FAIL; also FAIL if post-trigger realized vol does not exceed what entry IV priced). DISCLOSURES (not computed / bias): per-symbol distribution of iv_fcst_ratio_pctile_1y was NOT computed this cycle (lake joins returned only dailies columns per-symbol; vol-dataset fields did not materialize), so the grid is anchored to inventory stats (p50=48.0, p95=94.9, n=125,832) and expected_events_per_year is an estimate band (percentile construction: threshold t implies ~(100-t)% of days unconditionally, thinned ~4-5x by episode clustering/de-overlap across 40 names) — flagged not computed, to be replaced by engine counts. monies_forecast carries open_gap=true — gap days are honest sample loss. Long premium only: no early-assignment exposure. Standing P1.4 frozen-universe liquidity-momentum bias acknowledged. Per-strike liquidity gate applies at the traded leg.

## 2. Literature & prior

Prior: not requested.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | monies_forecast.iv_fcst_ratio_pctile_1y >= grid[80.0, 85.0, 90.0, 95.0] |
| confirmation | (generated edge — no confirmation declared) |
| structure | long_call |
| stops/targets | None — defined-risk long premium; max loss = debit paid at ask; no intraperiod stop; hold to expiry settlement against RAW underlying close per engine. Per-strike liquidity gate at the actual traded leg (nonzero OI + volume, bid > 0, bounded relative spread); names failing it are honest sample loss, reported not filled. |
| sample_target | 240 instances |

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

The historical gate above is **necessary, not sufficient**. The forward 240+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** Eligible again once the trigger data (or the structure's simulator) lands; no fabricated test was run.

---
*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*
