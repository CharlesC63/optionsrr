# PREREG CAMP-6cb0c15230dc4e50

**Committed:** 2026-07-17T22:18:56.613847+00:00 — **MISLEADING LABEL, CORRECTED POST HOC 2026-07-27:** this is
the timestamp at which the research loop *wrote this file to the local filesystem*. It
is **not** a git commit and never was. This file first entered git on 2026-07-27; see
"POST-HOC COMMIT PROVENANCE" at the end of this file. The literal label is left in
place only because `src/optionsr/agents/research/dry_guard.py:78` parses the exact
token and the date that follows it; renaming it would silently change that guard's
behaviour.
**Hypothesis:** H-9d30a468
**Sleeve:** GEN-skewrich-putcredit-h2-01
**Edge:** GEN-skewrich-putcredit-h2-01
**Repo HEAD (campaign start):** 61b7a005c9b6107db81c8e2b42b0c2f2f22d5872
**config/costs.yaml sha256 (LOCK-005):** 1736d5d3cc3972da8fc4e3d6cb7862d08e4837ab117a3452b1edc9a137a81a1b

## Mechanism (required)
(1) ECONOMIC MECHANISM: iv_surface.skew_30d measures the richness of the 30d put wing over ATM. Its normal state is modestly positive (inventory: p50 = 0.0263); when it pushes into its upper tail (p95 = 0.0619, max = 0.0710) the market is in acute stress: hedgers are bidding short-dated downside protection so hard that OTM put IV embeds a panic premium above subsequently realized downside — the same episodes in which the IV term structure inverts (term_slope_30_90 p5 = −0.0397 vs p50 = +0.0035). Skew richness mean-reverts within days-to-weeks as forced hedging flow abates. Selling a defined-risk ~25Δ/~10Δ put credit vertical at 7-17 DTE sells the exact overpriced wing and harvests (a) elevated short-dated put IV, (b) the skew premium between the 25Δ short and 10Δ long strikes, and (c) theta/vol-crush of normalization — a horizon matching the weekly cycle with expiry exits in the 5-10 trading-day band. Trigger is expressed as skew_30d ≥ threshold per the conservative largest-survivor rule. (2) WHO LOSES AND WHY THEY TRANSACT ANYWAY: Institutional hedgers, vol-targeting funds, and margin/VaR-constrained desks who MUST buy short-dated OTM puts during drawdowns — mandate rules, risk limits, and redemption exposure force them to pay the skew premium; the career/mandate cost of being unhedged in a further crash exceeds the known premium bleed, so they overpay knowingly and repeatedly. (3) WHY IT PERSISTS: The natural arbitrageurs (vol sellers) face the same balance-sheet and drawdown constraints and withdraw precisely when skew is richest; the premium is compensation for bearing left-tail risk when risk capital is scarce, so unconstrained capital to compete it away does not exist in stress. The long ~10Δ wing makes the exposure survivable for a bounded book where naked sellers cannot stay. (4) FALSIFIABLE PREDICTION: Conditional on skew_30d ≥ threshold at EOD, selling ~25Δ/10Δ put credit verticals at 7-17 DTE at crossed-spread fills, held to expiry, yields positive post-cost expectancy surviving 2× the base cost model; the edge FAILS if conditional put-wing IV does not exceed subsequently realized downside vol in the trigger set, or if the per-event P&L distribution shows the worst 5% of events (gap losses) erasing cumulative profits — memo empirics MUST publish the per-event distribution and max drawdown per the H2 anti-pattern rule. HONESTY NOTES: exploratory research seam materialized only daily-bar columns for my handles; conditional stats beyond inventory-level column distributions were NOT COMPUTED at prereg — grid placement is grounded solely in inventory quantiles of iv_surface.skew_30d (p50 0.0263, p95 0.0619, max 0.0710), spanning roughly the top 40% down to the top ~5% of the distribution. Structure is short American-style equity puts: early assignment is not modeled by the engine — bias disclosed. Frozen-universe liquidity-momentum bias (P1.4) acknowledged as standing debt. Regime note declared up-front: events cluster in stress episodes; counts are clustered, not i.i.d., and annualization must use honest √(events/yr).

## Params
{'edge_id': 'GEN-skewrich-putcredit-h2-01', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'iv_surface', 'trigger_column': 'skew_30d', 'trigger_op': '>=', 'trigger_threshold': None, 'trigger': 'iv_surface.skew_30d >= grid[0.03, 0.04, 0.05, 0.06]', 'structure': 'put_credit_vertical', 'confirmation': 'Mandatory disjoint OOS confirmation window after discovery for any Stage-A survivor; LOCK-027 gates computed by lib/afml/gates.py only, including the delta-1 leg. Cost grid must show survival at 2× base costs per H2 charter. cemetery_search and retest_queue_check consulted this cycle; collisions acknowledged in cemetery_ack.', 'stops': 'No intraperiod stop; defined-risk vertical held to expiry (engine settles at expiry vs RAW close). Max loss = width − credit, capped by the long 10Δ wing. One entry per symbol per week (dedup) to keep exit-time distribution centered in the 5-10 trading-day band.', 'sample_target': 600, 'universe': ['SPY', 'QQQ', 'IWM', 'DIA', 'AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'META', 'TSLA', 'AMD', 'JPM', 'BAC', 'XOM', 'CVX', 'UNH', 'LLY', 'AVGO', 'NFLX', 'CRM', 'COST', 'WMT', 'DIS', 'INTC'], 'trigger_threshold_grid': [0.03, 0.04, 0.05, 0.06], 'generated': True, 'title': 'Weekly put-credit-vertical premium capture when put skew is stress-rich (panic hedging premium)', 'long_delta': -0.1, 'short_delta': -0.25, 'target_dte': 10, 'target_dte_low': 7, 'target_dte_high': 17, 'book': 'H2', 'cemetery_ack': ['0dte_KdeSupportResistance_long_OPEN_5_credit_vertical: buried 0DTE intraday KDE support/resistance credit vertical — different book (0DTE vs weekly 7-17 DTE), different trigger family (intraday price-level KDE vs EOD IV-surface skew), different mechanism (level defense vs stress hedging premium).', '0dte_KdeSupportResistance_long_OPEN_60_credit_vertical: same as above — 0DTE intraday KDE trigger, no overlap with EOD skew-richness trigger at weekly holding period.', 'EDGE-01-ivfcst-revert-short: moratorium-active and parked in retest queue — that edge shorts vol on monies_forecast iv_fcst_ratio mean-reversion (a model-forecast-vs-implied dislocation signal, coverage-limited); materially different here: trigger is the OBSERVED market put-skew richness (iv_surface.skew_30d upper tail), a structural stress state driven by forced hedging demand for downside protection, not a forecast-vs-implied ratio; different dataset, different mechanism (inelastic hedging demand vs forecast reversion), and a defined-risk 7-17 DTE put credit vertical selling the specific overpriced wing rather than a generic short-vol expression.']}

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
git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-6cb0c15230dc4e50.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop pre-registration record (`_write_prereg`, `loop.py:330`) |
| loop wrote this file to **local disk** | 2026-07-17T22:18:56.613847+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | `f3412c4` (trial manifest n=18, authored 2026-07-17T22:41:07Z) and `5f2c82b` (generated manifest n=13, 2026-07-17T22:41:09Z) — **both on `origin/main` nine days before this file entered git** |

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
