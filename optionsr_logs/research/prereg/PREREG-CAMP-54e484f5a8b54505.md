# PREREG CAMP-54e484f5a8b54505

**Committed:** 2026-07-10T16:40:16.557961+00:00 — **MISLEADING LABEL, CORRECTED POST HOC 2026-07-27:** this is
the timestamp at which the research loop *wrote this file to the local filesystem*. It
is **not** a git commit and never was. This file first entered git on 2026-07-27; see
"POST-HOC COMMIT PROVENANCE" at the end of this file. The literal label is left in
place only because `src/optionsr/agents/research/dry_guard.py:78` parses the exact
token and the date that follows it; renaming it would silently change that guard's
behaviour.
**Hypothesis:** H-42dc821f
**Sleeve:** GEN-h3-elevated-iv-downdrift-pdv
**Edge:** GEN-h3-elevated-iv-downdrift-pdv

## Mechanism (required)
(1) Economic mechanism: a name whose 30-day ATM implied vol sits in the upper tail of the panel distribution (cores atm_iv_30d, observed inventory stats p50=0.126, p95=0.198) is a name the option market itself flags as undergoing a distress or information event (guidance cut, leverage stress, litigation/regulatory overhang) and/or subject to lottery demand. Two documented forces align at the 25-45 day horizon: (a) post-event underreaction — institutions unwind losing positions slowly to control impact and analyst revisions lag, so the initial bad news keeps propagating into price for weeks; (b) the idiosyncratic-vol/lottery-demand effect — high-IV names are systematically overpriced by lottery-seeking buyers and subsequently underperform at the monthly horizon. We express long the downside drift with a 25-45 DTE put debit vertical (long ~0.45-delta / short ~0.25-delta): the short skew-rich lower-strike put finances part of the debit and caps vega, so we are NOT net buyers of the very premium richness that the trigger selects — the position monetizes direction, not vol level. (2) Who loses and why they transact anyway: lottery-demand buyers of the stock and of upside optionality who overpay for volatile names (preference for skewness, not information); dip-buyers anchored to pre-event prices supplying liquidity into institutional unwinds; and put overwriters selling downside premium into these names for income mandates — all transact for reasons orthogonal to the event's information content. (3) Persistence: shorting distressed high-IV names in delta-1 requires scarce borrow and carries squeeze risk, so the drift is structurally under-arbitraged; lottery preference and anchoring are stable behavioral regularities; institutional unwind pacing is deliberate by design; and the defined-risk spread expression is less crowded than short-stock or naked-put expressions. (4) Falsifiable prediction: conditional on cores atm_iv_30d >= threshold (grid below) for a universe name on day t (liquid_priced predicate, W=21 default), a put debit vertical opened t+1 at crossed spread (35 DTE target, 25-45 window, per-strike liquidity gate at both legs, engine skips = honest sample loss) has positive post-cost expectancy and passes LOCK-027; if conditional 25-45 day forward returns are flat/positive or the structure fails the gate including the disjoint-OOS delta-1 leg, the hypothesis FAILS. Distinction from EDGE-01 (moratorium): EDGE-01 SOLD IV-forecast reversion premium (short-vol carry); this memo takes no net short-vol carry — it is a directional, defined-risk, capped-vega debit structure whose P&L comes from underlying drift, not vol reversion. Distinction from EDGE-13 (parked): that is pre-breakout LOW-vol compression; this triggers on the opposite tail (elevated IV, post-event). Bias note: the short American lower-strike put can be assigned early if the underlying collapses through it; engine settles at expiry only — bounded, documented bias on a max-loss-capped position. Discovery 2022-01-03..2024-12-31; disjoint OOS 2025-01-02..2026-07-01. Events-per-year band is a prereg estimate from the inventory tail frequencies (p75→deep-tail thresholds across a 25-name roster), not computed engine counts; not computed: per-cell engine event counts.

## Params
{'edge_id': 'GEN-h3-elevated-iv-downdrift-pdv', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'cores', 'trigger_column': 'atm_iv_30d', 'trigger_op': '>=', 'trigger_threshold': None, 'trigger': 'cores.atm_iv_30d >= grid[0.15, 0.18, 0.22, 0.3]', 'structure': 'put_debit_vertical', 'confirmation': 'Mandatory disjoint OOS: discovery 2022-01-03..2024-12-31, confirmation 2025-01-02..2026-07-01; both LOCK-027 legs including disjoint-OOS delta-1 leg via lib/afml/gates.py.', 'stops': 'None intraday; defined-risk structure, max loss = debit paid; hold to expiry, settle on RAW underlying close.', 'sample_target': 240, 'universe': ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'META', 'TSLA', 'AMD', 'NFLX', 'JPM', 'BAC', 'XOM', 'CVX', 'UNH', 'LLY', 'CAT', 'BA', 'COST', 'WMT', 'DIS', 'CRM', 'ORCL', 'INTC', 'QCOM', 'GE'], 'trigger_threshold_grid': [0.15, 0.18, 0.22, 0.3], 'generated': True, 'title': 'Elevated 30d ATM IV as a distress flag: put debit verticals into 2-8 week downside drift', 'long_delta': 0.45, 'short_delta': 0.25, 'target_dte': 35, 'target_dte_low': 25, 'target_dte_high': 45, 'book': 'H3', 'cemetery_ack': ['0dte_delta1_MomentumContinuation_* and 0DTE near-miss IC-screen burials: intraday 0DTE signals, different book/horizon/mechanism (intraday momentum vs multi-week post-event institutional unwind); named for completeness.', 'EDGE-01-ivfcst-revert-short (moratorium until 2027-05-27): that edge SOLD IV-forecast reversion premium (short-vol carry); this memo is a directional, defined-risk DEBIT vertical with capped vega — P&L source is underlying downside drift, not vol reversion; no net short-premium carry.', 'EDGE-13-squeeze-ultra-system (FAIL-PROVISIONAL, retest queue): that edge conditions on LOW-vol compression anticipating breakout; this memo conditions on the opposite tail (ELEVATED IV, post-event distress) with a directional drift mechanism — different conditioning and different P&L source.']}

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
git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-54e484f5a8b54505.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop pre-registration record (`_write_prereg`, `loop.py:330`) |
| loop wrote this file to **local disk** | 2026-07-10T16:40:16.557961+00:00 |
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
