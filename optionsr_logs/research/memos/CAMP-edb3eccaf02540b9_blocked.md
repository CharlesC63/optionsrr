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

---

## POST-HOC COMMIT PROVENANCE — added 2026-07-27; NOT part of the original artifact

**This section is not pre-registration and must never be read as any.** It was written
by hand on 2026-07-27, after the campaign had already run, and appended to a file the
research loop had already produced. Every hand-written addition to this file — this
section, and the banner at the top where one is present — is labelled as such where it
appears; nothing the loop wrote was edited or deleted. Recover the loop's original
output with:

```
git show f7de4f0:optionsr_logs/research/memos/CAMP-edb3eccaf02540b9_blocked.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop quant memo — written by the `_memo` closure in `scripts/research/run_loop_cycle.py` (`memos_dir` at `:996`, `compose_memo(...)` at `:1039`, `path.write_text(...)` at `:1053`) |
| loop wrote this file to **local disk** | 2026-07-17T22:43:58.224762+00:00 |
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
