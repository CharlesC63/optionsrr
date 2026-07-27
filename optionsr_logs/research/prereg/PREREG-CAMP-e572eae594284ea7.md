> # ⛔ VOID — DO NOT CITE ⛔
>
> **This banner was written by hand on 2026-07-27 and prepended after the fact. It is
> NOT part of what the research loop produced.** Commit B of PR #308 changed this file in
> exactly four ways: it prepended this banner; it added an inline correction to the
> `**Committed:**` line; it struck through the trailing git-order sentence in place; and
> it appended a `POST-HOC COMMIT PROVENANCE` section. Each is labelled where it appears,
> and the diff for this file deletes exactly **2 lines** — the two corrected in place.
> Recover the loop's original output with `git show f7de4f0:<this path>` (commit A of
> PR #308).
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

# PREREG CAMP-e572eae594284ea7

**Committed:** 2026-07-18T08:00:16.330744+00:00 — **MISLEADING LABEL, CORRECTED POST HOC 2026-07-27:** this is
the timestamp at which the research loop *wrote this file to the local filesystem*. It
is **not** a git commit and never was. This file first entered git on 2026-07-27; see
"POST-HOC COMMIT PROVENANCE" at the end of this file. The literal label is left in
place only because `src/optionsr/agents/research/dry_guard.py:78` parses the exact
token and the date that follows it; renaming it would silently change that guard's
behaviour.
**Hypothesis:** H-3dc13796
**Sleeve:** GEN-ivrank-elevated-condor-h3
**Edge:** GEN-ivrank-elevated-condor-h3
**Repo HEAD (campaign start):** 50d2f06f376ac293913a65026504ed33194169ca
**config/costs.yaml sha256 (LOCK-005):** 1736d5d3cc3972da8fc4e3d6cb7862d08e4837ab117a3452b1edc9a137a81a1b

## Reproducibility manifest (institutional #34/#71 — additive, report-only)
**PYTHONHASHSEED:** unset (hash randomization active; runner determinism does not rely on it)
**Process-global RNG seeding:** none — the research runner sets no process-global numpy/random seed; the pipeline's stochastic steps use explicitly-seeded local generators (``numpy.random.default_rng`` with fixed integer seeds), so results are deterministic without a process seed.
**Python:** 3.12.12
**numpy:** 1.26.4
**pandas:** 2.3.3
**scipy:** 1.17.1
**Coverage snapshot (registry as-of token):** bars:2016-07-05..2026-07-02,iv_surface:2007-01-03..2026-06-24,strikes:2007-01-03..2026-06-24

Report-only provenance: this manifest pins the seed policy, environment library versions, and the data-coverage snapshot for third-party recreation; it does NOT enter the deterministic four-metric gate and changes no verdict.

## Mechanism (required)
(1) Economic mechanism: when a name's 30d implied vol sits high in its own trailing 1-year range (ivrank.iv_rank), the option market is pricing continuation of a stress episode. At the monthly horizon realized vol mean-reverts toward its baseline faster than the implied level decays (vol clustering dissipates over 4–6 weeks), so the volatility risk premium is state-elevated exactly when iv_rank is high. A delta-neutral iron condor (30Δ shorts, 16Δ wings, closest-to-30 DTE in 25–45) sold at crossed-spread credit collects that conditional premium with defined risk on both tails. The trigger is a trailing own-history percentile of the OBSERVED implied level — no forecast model, no model residual, no cross-strike skew measure, no term-structure state. (2) Who is on the losing side and why they transact anyway: hedgers buying protection mid-stress — drawdown-triggered hedging programs, vol-target and risk-parity deleveragers forced to cut exposure or buy optionality when trailing vol is already high, structured-product desks covering short-vol inventory — pay elevated implieds because mandates, VaR limits and career risk force them to transact at the worst point of the vol cycle. They buy insurance, not expectancy. (3) Why it persists: supplying vol when iv_rank is high requires margin and risk capacity precisely when both are scarce; short-vol blowup risk deters entry and arbitrage capital withdraws in stress (limits to arbitrage), while the hedging demand is mandate-driven and inelastic. The conditional premium is compensation for warehousing tail risk in stress states and is not competed away. (4) Falsifiable prediction: conditional on iv_rank ≥ threshold at EOD, 25–45 DTE 30Δ/16Δ iron condors (crossed-spread entry credit, per-leg liquidity gate at all four traded legs, settled at expiry on RAW close) earn positive post-cost expectancy and clear the LOCK-027 gate versus the unconditional condor baseline on the same universe/window; if high-iv_rank events show no premium uplift (post-cost Sharpe ≤ 1.0 or AUC < 0.55), the hypothesis FAILS and FAIL is published. Documented biases: early assignment on short American single-name legs is not modeled (settle-at-expiry engine) — real on dividend-heavy names in this universe; P1.4 frozen-universe liquidity-momentum bias is a standing flag; high-iv_rank events cluster in stress episodes so effective independent event count is below raw count — drift-null and honest √(events/yr) annualization apply; per-ticker attribution will be reported to show the result is not a handful of high-vol names or disguised short-market beta.

## Params
{'edge_id': 'GEN-ivrank-elevated-condor-h3', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'ivrank', 'trigger_column': 'iv_rank', 'trigger_op': '>=', 'trigger_threshold': None, 'trigger': 'ivrank.iv_rank >= grid[40.0, 60.0, 80.0]', 'structure': 'iron_condor', 'confirmation': 'Pre-registered before any engine run. Discovery window 2022-01-03→2025-06-30; mandatory disjoint OOS confirmation window 2025-07-01→2026-06-24 for any Stage-A survivor. cemetery_search and retest_queue_check were both consulted this cycle (twice: term-slope sketch and premium-selling condor sketch); collisions acknowledged in cemetery_ack. Universe of record is liquid_priced with W=21 (explicit chain-universe members listed per schema); costs per config/costs.yaml basis, crossed-spread entry fills, net_stopfill for delta-1 gates; bounded grid of 3 cells, every cell counted against the trial manifest with multiplicity deflation per LOCK-035/036. Capacity sketch: 25 highly liquid optionable names, four-leg defined-risk condors gated per-strike (nonzero OI+volume, bid>0, bounded relative spread) — capacity is set by the per-leg liquidity gate, and names failing it are excluded, never filled at fantasy prices. Any memo section whose input was not computed will be written as not computed.', 'stops': 'No intramonth stop; engine holds to expiry and settles on RAW underlying close. Max loss is structurally defined by the 16Δ wings. Engine skips (no eligible expiry, crossed wings, non-positive credit, missing quotes, per-leg liquidity-gate failures) are reported as honest sample loss.', 'sample_target': 500, 'universe': ['SPY', 'QQQ', 'IWM', 'AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'META', 'TSLA', 'JPM', 'BAC', 'GS', 'XOM', 'CVX', 'CAT', 'BA', 'UNH', 'LLY', 'PFE', 'WMT', 'COST', 'KO', 'DIS', 'NFLX'], 'trigger_threshold_grid': [40.0, 60.0, 80.0], 'generated': True, 'title': 'State-elevated monthly VRP: 25–45 DTE delta-neutral iron condors conditioned on high own-history IV rank', 'long_delta': 0.16, 'short_delta': 0.3, 'target_dte': 30, 'target_dte_low': 25, 'target_dte_high': 45, 'book': 'H3', 'cemetery_ack': ["EDGE-01-ivfcst-revert-short (moratorium-active until 2027-05-27; also FAIL-PROVISIONAL in retest queue): EDGE-01 shorted premium on an IV-FORECAST reversion residual (monies_forecast.iv_fcst_ratio — implied rich vs a model forecast). Material difference: this memo's trigger is a trailing own-history percentile of the OBSERVED implied level (ivrank.iv_rank), a state indicator requiring no forecast model and no model-relative rich/cheap residual; the gate compares against the unconditional condor baseline, and if the trigger proves to collapse into the forecast-residual signal that is a FAIL, not a workaround.", 'GEN-ivstress-pcs-01 (moratorium-active burial): that edge sold a DIRECTIONAL put credit vertical under IV stress — delta-positive, harvesting downside skew. Material difference: this memo is a delta-neutral both-tail iron condor at the H3 monthly horizon targeting the level volatility risk premium, not skew, with no directional delta and defined risk on both wings.', 'Surfaced-but-non-colliding matches from cemetery_search (named for completeness): 0dte_delta1_MomentumContinuation_15m_* and 0dte_nearmiss_* (EmaFibStack/KdeSupportResistance/GannSwing/ChandeAdaptiveDonchian/MaLines/C1_confluence/C2_mtf) are 0DTE intraday delta-1 and IC-screen indicator burials — different book, horizon (minutes vs 2–8 weeks), structure family, and trigger domain; no mechanism overlap with a monthly VRP condor.']}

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
git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-e572eae594284ea7.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop pre-registration record (`_write_prereg`, `loop.py:330`) |
| loop wrote this file to **local disk** | 2026-07-18T08:00:16.330744+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | `9fe64f7` (trial manifest n=20) and `5fe1646` (generated manifest n=20), authored 2026-07-18T08:07:29Z / 08:07:32Z and landed on `origin/main` at 2026-07-27T02:47:24Z by the PR #297 rebase-replay — **~3h44m before this file entered git** |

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
