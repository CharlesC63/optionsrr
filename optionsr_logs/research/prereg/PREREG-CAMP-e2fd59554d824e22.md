> # ⚠️ CITATION CORRECTION — ONE CITED BURIAL DOES NOT EXIST ⚠️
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
> **This file is NOT stamped VOID, and this banner does not void it.** `CAMP-e2fd59554d824e22` is
> **not** one of the four campaigns in the LOCK-035 amendment 001 VOID table
> (`optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:51-54` — rows: `CAMP-7e58b8cbec974100`, `CAMP-e572eae594284ea7`,
> `CAMP-1e81d85375a44322`, `CAMP-9159cf1c124148be`), so §A1(a) does not reach it. The
> campaign was BLOCKED-ON-DATA and the deterministic gate never ran, so this file carries
> no gate verdict and no DSR, AUC, path-IC, Sharpe or backtest statistic *produced by* the
> campaign; where a prereg names such a figure at all it is an ex-ante threshold, not a
> result.
> It also consumed no LOCK-035 multiplicity spend: `grep -c e2fd59554d824e22
> optionsr_logs/trial_manifest.json optionsr_logs/generated_trial_manifest.json` returns
> `0` for both, and §A1(b) counts only "The +14 configurations / +4 campaigns and the
> global trial-manifest entries n=19…22" (`optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:83-84`).
>
> **What IS wrong with this file — one citation, not the file.** At **line 25**
> (`cemetery_ack`) — line numbers are those of the **original** artifact,
> `git show f7de4f0:<this path>`, before this banner shifted them — it cites
> `GEN-termslope-calm-condor-01` as *buried*; verbatim: `'GEN-termslope-calm-condor-01: buried term-slope calm-regime iron condor. Material difference: opposite regime …'`. It asserts the burial but names no moratorium date.
> `data/cemetery.parquet` holds **18 rows** and contains **no row for that edge** —
> verified by direct read on 2026-07-27. The 19th row was deliberately **discarded,
> never written**: `optionsr_logs/MASTER_LOG.md:1733-1736` (D-R13-2). The only
> `2027-07-06` moratorium in the cemetery belongs to `GEN-ivstress-pcs-01` (row 17) —
> a different edge, from a different, non-VOID campaign.
>
> **And the edge it names is itself VOID.** `GEN-termslope-calm-condor-01` is row 1 of
> the VOID table cited above, and §A1(a) (`optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:74-81`) names "cemetery burial"
> among the products of which "None may be cited … in a prereg". So the citation would
> be barred even if the burial existed.
>
> **Scope of this correction: the citation is void; the file is not.** No number in this
> file has been revised, and nothing here re-adjudicates the campaign.

---

# PREREG CAMP-e2fd59554d824e22

**Committed:** 2026-07-22T00:03:47.989741+00:00 — **MISLEADING LABEL, CORRECTED POST HOC 2026-07-27:** this is
the timestamp at which the research loop *wrote this file to the local filesystem*. It
is **not** a git commit and never was. This file first entered git on 2026-07-27; see
"POST-HOC COMMIT PROVENANCE" at the end of this file. The literal label is left in
place only because `src/optionsr/agents/research/dry_guard.py:78` parses the exact
token and the date that follows it; renaming it would silently change that guard's
behaviour.
**Hypothesis:** H-4f2eae99
**Sleeve:** GEN-etf-volflush-pcs-01
**Edge:** GEN-etf-volflush-pcs-01
**Repo HEAD (campaign start):** 0e812d10d9049321314a5d4b87949049f29295cd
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
(1) Economic mechanism: extreme share volume in broad index/sector ETFs marks forced-flow days — vol-target and risk-parity deleveraging, margin and stop liquidations, and hedging cascades that transact through the ETF wrapper because it is the fastest liquidity venue. Elevated ETF volume is empirically concentrated on down/stress days (the volume-volatility-negative-return nexus), and dealers who absorb this one-sided flow mark down spot and mark up short-dated put premium to get paid for inventory risk. The forced flow is finite: once mandates are rebalanced and margin calls are met, the pressure exhausts over the next 2-4 trading days, spot partially reverts, and the dealer risk premium embedded in 3-7 DTE downside options decays. A defined-risk put credit vertical (short ~30-delta, long ~15-delta) entered at the close of the volume-spike day monetizes both the reversion and the premium decay at exactly the book's horizon. The ETF-only universe makes the trigger structurally non-earnings-adjacent (ETFs have no earnings), complying with LOCK-045 OD-A without any earnings feature. (2) Who loses and why they transact anyway: vol-target/risk-parity funds whose mandates force selling into volume spikes; margin-called and stopped-out leveraged holders; asset owners whose IPS forces post-drawdown protection buying — all price-insensitive at the moment of trade because mandate, margin, or career risk binds harder than price. (3) Persistence: the losing flow is constraint-driven and renews every stress episode; monetizing it requires selling downside premium into visible panic, when risk capital is scarcest and tail risk most salient — a compensated risk premium, not an arbitrage, so it is not competed away. (4) Falsifiable prediction: conditional on daily ETF volume >= threshold in this universe, a 3-7 DTE put credit vertical entered at crossed-spread fills and held to expiry produces positive post-cost expectancy with win rate above the credit-implied breakeven; if the conditional expiry P&L fails the gate (post-cost Sharpe <= 1.0 or DSR <= 0.95, or the disjoint-OOS leg fails), the hypothesis is false. Biases disclosed: absolute share-volume thresholds are scale-heterogeneous across ETFs — the universe is deliberately restricted to the highest-volume ETF wrappers so each grid cell selects genuine flow extremes, and share-count regime drift (volume trends over the decade) is a known confound the discovery/OOS split must survive, stated ex ante, not tuned post hoc; frozen liquid_priced universe as-of discovery end (P1.4 standing flag); early assignment of short American-style ETF puts not modeled (small at 3-7 DTE, defined risk); conditional event counts by threshold not computed from the lake this cycle (compute exposes no threshold-count op) — expected_events_per_year is an ex-ante band from the inventory volume quantiles (p50~76M, p95~116M on the sample symbol) and is flagged as estimate; all four grid cells counted in the trial manifest; capacity: SPY/QQQ/IWM-class chains at 3-7 DTE are the deepest listed option markets, not binding at book size; cost model per config/costs.yaml, crossed-spread entries; per-strike liquidity gate applies at actual traded legs.

## Params
{'edge_id': 'GEN-etf-volflush-pcs-01', 'family': 'dealer_flow', 'readiness': 'runnable', 'dataset': 'dailies', 'trigger_column': 'volume', 'trigger_op': '>=', 'trigger_threshold': None, 'trigger': 'dailies.volume >= grid[90000000.0, 110000000.0, 130000000.0, 150000000.0]', 'structure': 'put_credit_vertical', 'confirmation': 'cemetery_search and retest_queue_check consulted this cycle; all surfaced collisions acknowledged in cemetery_ack with material differences. Prereg committed before any engine run. Stage-A survivor requires disjoint OOS confirmation window per SHARED charter.', 'stops': 'Defined-risk structure; no intra-trade stop. Hold to expiry at 3-7 DTE (engine settles at expiry vs RAW close), matching the 2-4 day book horizon; max loss capped at spread width minus credit received.', 'sample_target': 300, 'universe': ['SPY', 'QQQ', 'IWM', 'EEM', 'XLF', 'XLE', 'FXI', 'EWZ', 'HYG', 'KRE', 'GDX', 'XBI'], 'trigger_threshold_grid': [90000000.0, 110000000.0, 130000000.0, 150000000.0], 'generated': True, 'title': 'ETF capitulation-volume reversion: 3-7 DTE put credit vertical after a forced-flow volume spike', 'long_delta': 0.15, 'short_delta': 0.3, 'target_dte': 5, 'target_dte_low': 3, 'target_dte_high': 7, 'book': 'H1', 'cemetery_ack': ["EDGE-01-ivfcst-revert-short: parked FAIL-PROVISIONAL (data coverage) IV-forecast reversion short. Material difference: no monies_forecast dependency — trigger uses the fully covered dailies dataset, so that edge's data-coverage failure mode does not apply; mechanism is flow reversion, not model-implied IV mispricing.", 'EDGE-13-squeeze-ultra-system: retest-queued system edge. Material difference: no system score dependency; different family, dataset, column, structure; the EDGE-13 reachable-grid lesson is respected — all four volume cells lie inside the observed inventory range (max ~196M).', 'GEN-ivstress-pcs-01: buried IMPLIED-vol-stress-triggered put credit spread (moratorium 2027-07-06). Material difference: my trigger is raw ETF share volume (dailies.volume >=), a flow-quantity observable, not any implied-vol level/stress column; the mechanism is forced-flow exhaustion and dealer inventory-premium decay, not IV-richness reversion; the column/op key is fully disjoint from that burial.', 'GEN-termslope-calm-condor-01: buried term-slope calm-regime iron condor. Material difference: opposite regime (post-flush stress vs calm), different structure (put credit vertical vs condor), different dataset/column (dailies.volume vs iv_surface.term_slope_30_90).']}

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
git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-e2fd59554d824e22.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop pre-registration record (`_write_prereg`, `loop.py:330`) |
| loop wrote this file to **local disk** | 2026-07-22T00:03:47.989741+00:00 |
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
