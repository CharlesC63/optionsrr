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
> - **It is a product of campaign `CAMP-7e58b8cbec974100` (edge `GEN-termslope-calm-condor-01`)** — row 1 of the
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

# PREREG CAMP-7e58b8cbec974100

**Committed:** 2026-07-18T07:06:31.277599+00:00 — **MISLEADING LABEL, CORRECTED POST HOC 2026-07-27:** this is
the timestamp at which the research loop *wrote this file to the local filesystem*. It
is **not** a git commit and never was. This file first entered git on 2026-07-27; see
"POST-HOC COMMIT PROVENANCE" at the end of this file. The literal label is left in
place only because `src/optionsr/agents/research/dry_guard.py:78` parses the exact
token and the date that follows it; renaming it would silently change that guard's
behaviour.
**Hypothesis:** H-52c99919
**Sleeve:** GEN-termslope-calm-condor-01
**Edge:** GEN-termslope-calm-condor-01
**Repo HEAD (campaign start):** 41515142141e77990b00e7039d65b6ab78bbc1a1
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
(1) Economic mechanism: a steeply upward-sloping single-name IV term structure (iv_surface.term_slope_30_90 >= a fixed positive threshold; 90d IV well above 30d IV) is the surface's own certification of a calm near-term regime: event premium sits in the back months, and the front-end embeds no imminent-catalyst pricing (inverted or flat slopes — the event/stress states — are excluded by construction, so the trigger is a REGIME CLASSIFIER, not a richness measure). Volatility clusters: calm regimes persist over the next 2-4 trading days with high base rate. Yet short-dated single-name options retain a positive volatility risk premium even in calm states, because convexity demand (retail weekly lottery preference, mandate-driven rolling of near-dated protection) is inelastic to regime. A 3-7 DTE iron condor (short ~0.20-delta call and put, ~0.10-delta wings) harvests the gap between the implied breakeven move and the realized 2-4 day move exactly where regime persistence is strongest; the 2-4 day horizon is justified because a 3-7 DTE weekly condor realizes the bulk of its theta and its settlement within the book's hold window. A helpful composition property, disclosed not engineered: pre-earnings names carry elevated front IV (flat/inverted slope) and therefore rarely pass a steep-contango trigger, so the trigger structurally underweights earnings weeks WITHOUT using any earnings-aware feature (LOCK-045 OD-A compliant). (2) Who loses and why they transact anyway: buyers of short-dated single-name options — retail weekly buyers with lottery/convexity preference and hedgers rolling near-dated protection under mandates — pay the short-dated premium for preference and mandate reasons regardless of its expected value; they are not making a realized-vol forecast. (3) Persistence: lottery-preference demand for weeklies and rolling hedge mandates are structural; supplying short-dated gamma requires warehousing pin/tail risk under margin precisely the exposure most sellers are capacity-limited in, so the premium is not competed away; the trigger's calm-regime restriction is the declared regime restriction, made ex ante in this prereg, under which the conditional realized-move distribution must clear costs. (4) Falsifiable prediction: conditional on term_slope_30_90 >= threshold, the realized 2-4 trading-day absolute move is small relative to condor breakevens sufficiently often for AUC >= 0.55 and path-IC >= 0.04, and the 3-7 DTE iron condor at crossed-spread fills clears costs to post-cost Sharpe > 1.0 and DSR > 0.95 on the disjoint OOS leg, with steeper slope thresholds monotonically improving the conditional signal. If short strikes are breached at base rates, or steeper contango does not improve conditional outcomes, or crossed-spread costs consume the credit, the hypothesis is FALSE and publishable as FAIL. Disclosed biases and non-computed items: the engine settles at expiry and does not model early assignment — the condor is short American-style equity options, so assignment risk near ex-dividend/deep-ITM breach is a documented unmodeled bias (it can only worsen results, not manufacture a pass). Frozen-universe liquidity-momentum bias per P1.4 standing flag applies. Per-symbol term_slope_30_90 distributions were NOT computed this cycle (iv_surface columns did not join per-symbol via query_lake; only dailies attached — handles q1-q3); grid endpoints are set strictly inside the runnable inventory's observed range (p50 = 0.0035, p95 = 0.0228, max = 0.0333), so every cell is reachable (respecting the EDGE-01/EDGE-13 unreachable-threshold lesson by construction); thresholds are inventory-anchored, not claimed as computed universe-wide quantiles.

## Params
{'edge_id': 'GEN-termslope-calm-condor-01', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'iv_surface', 'trigger_column': 'term_slope_30_90', 'trigger_op': '>=', 'trigger_threshold': None, 'trigger': 'iv_surface.term_slope_30_90 >= grid[0.01, 0.015, 0.02, 0.025]', 'structure': 'iron_condor', 'confirmation': '(generated edge — no confirmation declared)', 'stops': 'No intraday stop (EOD book, no intraday data dependency). Defined-risk structure: max loss = wing width minus net credit at crossed-spread entry (short bid / long ask). Hold to expiry settlement against RAW underlying close per engine; 3-7 DTE weekly expiries keep the holding period at 2-4 trading days. Early assignment on short American-style legs is NOT modeled — documented bias. Per-strike liquidity gate at ALL four actual traded legs (nonzero OI+volume, bid > 0, bounded relative spread); names failing it are excluded, never filled at fantasy prices.', 'sample_target': 2000, 'universe': ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'META', 'GOOGL', 'TSLA', 'JPM', 'XOM', 'AMD', 'BA', 'GS', 'CAT', 'NFLX', 'LLY', 'UNH', 'COST', 'AVGO', 'CRM', 'WMT'], 'trigger_threshold_grid': [0.01, 0.015, 0.02, 0.025], 'generated': True, 'title': 'Steep 30-90d IV contango as calm-regime certifier: 3-7 DTE iron condor premium harvest over 2-4 day horizon', 'long_delta': 0.1, 'short_delta': 0.2, 'target_dte': 5, 'target_dte_low': 3, 'target_dte_high': 7, 'book': 'H1', 'cemetery_ack': ['0dte_KdeSupportResistance_*, 0dte_delta1_MomentumContinuation_*, 0dte_nearmiss_* families: all H0 intraday (3m/5m/15m bars, same-day holds). Materially different book and cadence: EOD daily-bar signal, 2-4 trading-day hold at 3-7 DTE, no intraday dependency, no support/resistance or momentum-continuation indicator logic.', 'EDGE-01-ivfcst-revert-short: buried/parked IV-forecast reversion short (moratorium 2027-05-27; retest queue FAIL-PROVISIONAL). Materially different: no monies_forecast/iv_fcst_ratio input anywhere; my trigger is the implied term-structure shape, and my falsifiable claim is about realized 2-4d moves vs breakevens, not implied-vs-forecast convergence.', 'EDGE-13-squeeze-ultra-system (retest queue FAIL-PROVISIONAL): parked system-score vol-compression squeeze edge (long-vol breakout logic). Materially different: no system score input; my trigger is a surface-shape calm classifier and my position is SHORT premium, the opposite exposure to a squeeze-breakout system.', 'GEN-ivstress-pcs-01: buried IV-STRESS put credit spread (moratorium to 2027-07-06); trigger fired on HIGH implied-vol stress percentiles (thr 70/80/90/95) and sold puts into stress. Materially different: my trigger is the 30-90d term-structure SLOPE at its STEEP-CONTANGO (calm) pole — the opposite regime, a different column and canonical key (term_slope_30_90, not an IV level/percentile) — and my structure is a delta-neutral iron condor in certified-calm states, not a directional put spread sold into stress; the mechanism is regime-conditioned VRP harvest against inelastic convexity demand, not stress-premium selling.']}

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
git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-7e58b8cbec974100.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop pre-registration record (`_write_prereg`, `loop.py:330`) |
| loop wrote this file to **local disk** | 2026-07-18T07:06:31.277599+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | `18945ef` (trial manifest n=19) and `38ed37f` (generated manifest n=17), authored 2026-07-18T08:00:08Z / 08:00:11Z and landed on `origin/main` at 2026-07-27T02:47:24Z by the PR #297 rebase-replay — **~3h44m before this file entered git** |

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
