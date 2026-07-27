# PREREG CAMP-edb3eccaf02540b9

**Committed:** 2026-07-17T22:41:11.054751+00:00 — **MISLEADING LABEL, CORRECTED POST HOC 2026-07-27:** this is
the timestamp at which the research loop *wrote this file to the local filesystem*. It
is **not** a git commit and never was. This file first entered git on 2026-07-27; see
"POST-HOC COMMIT PROVENANCE" at the end of this file. The literal label is left in
place only because `src/optionsr/agents/research/dry_guard.py:78` parses the exact
token and the date that follows it; renaming it would silently change that guard's
behaviour.
**Hypothesis:** H-05cc6262
**Sleeve:** GEN-h3-ivfcst-cheapvol-long-01
**Edge:** GEN-h3-ivfcst-cheapvol-long-01
**Repo HEAD (campaign start):** 5f2c82b6f18d8742e23a50ad166209a081e729f8
**config/costs.yaml sha256 (LOCK-005):** 1736d5d3cc3972da8fc4e3d6cb7862d08e4837ab117a3452b1edc9a137a81a1b

## Mechanism (required)
(1) Economic mechanism: when the forecast-to-market IV ratio sits in the TOP of its 1-year percentile range (iv_fcst_ratio_pctile_1y high), the market is quoting implied vol materially BELOW the statistically forecast vol for the tenor — i.e., options are cheap relative to expected realized movement. This state occurs late in quiet regimes, when seller flow and dealer quotes anchor to compressed trailing realized vol and underquote regime-transition risk. A 25-60 DTE ~40-delta long call bought at the crossed spread (ask) then carries positively expectant convexity: if realized/implied vol normalizes toward the forecast over the 2-8 week horizon, the position gains via vega and gamma; in single names the resolution of compressed regimes skews to upside continuation (equity drift plus unwind of overwriting supply), which the call's delta captures. Prereg surface specification: trigger row is the ATM (moneyness=50), ~30-day tenor slice of monies_forecast — one row per name per day, committed here, not selected post hoc. (2) Losing side: systematic premium sellers — covered-call/overwriting funds, income ETFs, short-vol yield programs — who sell exactly when IV is depressed relative to forecast because their mandate is continuous yield harvest regardless of vol-cycle state; and market makers anchoring quotes to trailing realized vol. They transact from mandate flow and inventory recycling, not a vol view. (3) Persistence: overwriting/income AUM is structural and cannot time the vol cycle; realized-vol anchoring is systematic model behavior; the sellers' loss profile (steady small gains, infrequent episodic givebacks) is exactly what their mandates tolerate, so the underpricing at the compressed tail is not competed away. (4) Falsifiable prediction: conditional on iv_fcst_ratio_pctile_1y >= threshold, 25-60 DTE ~40Δ long calls filled at ask and settled at expiry on the RAW close earn positive post-cost expectancy AND beat both the drift-null and the unconditional long-call baseline (explicit non-beta test: if PnL is explained by unconditional equity drift, FAIL; also FAIL if post-trigger realized vol does not exceed what entry IV priced). DISCLOSURES (not computed / bias): per-symbol distribution of iv_fcst_ratio_pctile_1y was NOT computed this cycle (lake joins returned only dailies columns per-symbol; vol-dataset fields did not materialize), so the grid is anchored to inventory stats (p50=48.0, p95=94.9, n=125,832) and expected_events_per_year is an estimate band (percentile construction: threshold t implies ~(100-t)% of days unconditionally, thinned ~4-5x by episode clustering/de-overlap across 40 names) — flagged not computed, to be replaced by engine counts. monies_forecast carries open_gap=true — gap days are honest sample loss. Long premium only: no early-assignment exposure. Standing P1.4 frozen-universe liquidity-momentum bias acknowledged. Per-strike liquidity gate applies at the traded leg.

## Params
{'edge_id': 'GEN-h3-ivfcst-cheapvol-long-01', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'monies_forecast', 'trigger_column': 'iv_fcst_ratio_pctile_1y', 'trigger_op': '>=', 'trigger_threshold': None, 'trigger': 'monies_forecast.iv_fcst_ratio_pctile_1y >= grid[80.0, 85.0, 90.0, 95.0]', 'structure': 'long_call', 'confirmation': '(generated edge — no confirmation declared)', 'stops': 'None — defined-risk long premium; max loss = debit paid at ask; no intraperiod stop; hold to expiry settlement against RAW underlying close per engine. Per-strike liquidity gate at the actual traded leg (nonzero OI + volume, bid > 0, bounded relative spread); names failing it are honest sample loss, reported not filled.', 'sample_target': 240, 'universe': ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'META', 'GOOGL', 'AMD', 'JPM', 'GS', 'BAC', 'XOM', 'CVX', 'CAT', 'DE', 'HON', 'UNH', 'LLY', 'JNJ', 'PG', 'KO', 'COST', 'WMT', 'HD', 'NKE', 'CRM', 'ORCL', 'ADBE', 'QCOM', 'AVGO', 'INTC', 'MU', 'FDX', 'UPS', 'LMT', 'BA', 'DIS', 'NFLX', 'GE', 'MRK', 'TXN'], 'trigger_threshold_grid': [80.0, 85.0, 90.0, 95.0], 'generated': True, 'title': 'Underpriced-vol long premium: buy 25-60 DTE ~40Δ calls when the IV-forecast/market-IV ratio is in its top 1-year percentile band (options cheap vs forecast)', 'long_delta': 0.4, 'target_dte': 45, 'target_dte_low': 25, 'target_dte_high': 60, 'book': 'H3', 'cemetery_ack': ['EDGE-01-ivfcst-revert-short: moratorium acknowledged and named. Material difference: EDGE-01 was the SHORT premium trade on the OPPOSITE tail of this signal family — it sold IV-forecast reversion (market IV rich vs forecast, condors, short vega). This memo is LONG premium on the top tail of iv_fcst_ratio_pctile_1y (market IV CHEAP vs forecast): opposite signal tail (>= high percentile, not the rich-IV side), opposite trade direction (long vega/convexity, not short), opposite structure class (single long call, no premium sold anywhere), and the losing counterparty is the premium SELLER community rather than premium buyers. It is not a re-proposal of short IV-forecast reversion in any form, and it is not a retest of the parked EDGE-01 queue entry.', 'EDGE-13-squeeze-ultra-system: parked FAIL-PROVISIONAL (data coverage) in retest queue; named for completeness because both concern quiet-regime compression. Material difference: EDGE-13 is the price-band compression composite (system:squeeze_ultra score); this memo triggers on an options-pricing state variable (forecast/market IV ratio percentile from monies_forecast) — different dataset, different column, options-priced rather than price-band compression — and is not a retest of the parked system.']}

~~Committed FIRST, before the campaign runs (the git-order discipline).~~ **STRUCK POST HOC 2026-07-27 — FALSE FOR THIS FILE:** this artifact was not committed to git until 2026-07-27, after the campaign had already run; see "POST-HOC COMMIT PROVENANCE" below. The deterministic four-metric advancement gate disposes; the Hypothesis agent has zero trading authority.

---

## POST-HOC COMMIT PROVENANCE — added 2026-07-27; NOT part of the original artifact

**This section is not pre-registration and must never be read as any.** It was written
by hand on 2026-07-27, after the campaign had already run, and appended to a file the
research loop had already produced. Every hand-written change to this file — this
section, the banner at the top where one is present, the inline correction on the
`**Committed:**` line, and the struck-through git-order sentence — is labelled as such
where it appears. Those two corrections are the only lines of the loop's output that
were touched. Recover the loop's original output with:

```
git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-edb3eccaf02540b9.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop pre-registration record (`_write_prereg`, `loop.py:330`) |
| loop wrote this file to **local disk** | 2026-07-17T22:41:11.054751+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | not applicable — the deterministic gate never ran for this campaign (BLOCKED-ON-DATA), so it produced no trial-manifest or cemetery entry. The campaign nonetheless ran, and blocked, before this file entered git. |

**Why this matters.** `optionsr_logs/decisions/LOCK-034_charter_v2.md:186` names
"prereg-first commits" in the charter's **Append-only evidence** invariant — bullet 7
under the heading at `:172`. Check it with
`grep -Hn "prereg-first commits" optionsr_logs/decisions/LOCK-034_charter_v2.md`.
That invariant was **not** satisfied for this artifact: the file sat untracked on the
machine that wrote it while its campaign ran, and reached git only on 2026-07-27, after
the campaign had finished. Committing it now is the honest disclosure of a control that
was already broken — it is **not** a retroactive claim that the control held.

**What was NOT changed.** The `## Mechanism` and `## Params` sections — the
experimental design — are untouched, and so is every field the replication parser
reads (`src/optionsr/agents/research/replication.py:249` `parse_prereg`). Nothing in
this remediation revises, softens or re-adjudicates a single number. The only prose
altered above is the trailing git-order sentence, which is struck through in place
rather than deleted, and the `Committed:` line, which keeps its original value and its
machine-readable token and gains an inline correction.
