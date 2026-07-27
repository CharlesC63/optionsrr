# PREREG CAMP-23cf1127de354974

**Committed:** 2026-07-22T01:14:49.693835+00:00 — **MISLEADING LABEL, CORRECTED POST HOC 2026-07-27:** this is
the timestamp at which the research loop *wrote this file to the local filesystem*. It
is **not** a git commit and never was. This file first entered git on 2026-07-27; see
"POST-HOC COMMIT PROVENANCE" at the end of this file. The literal label is left in
place only because `src/optionsr/agents/research/dry_guard.py:78` parses the exact
token and the date that follows it; renaming it would silently change that guard's
behaviour.
**Hypothesis:** H-b7fae310
**Sleeve:** GEN-ivrankhigh-condor-01
**Edge:** GEN-ivrankhigh-condor-01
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
(1) ECONOMIC MECHANISM: The single-name volatility risk premium is time-varying and widest when a name's implied vol sits high in its own 1-year distribution. When ivrank.iv_pct >= 70-95, protection demand has been bid procyclically — VaR- and drawdown-rule-driven hedging, recency-anchored insurance buying after realized shocks — while vol supply is procyclically withdrawn (dealer risk budgets contract as margins expand). Implied at the monthly tenor then systematically overshoots subsequently realized vol, and because iv_pct is each name's OWN percentile, the trigger is cross-sectionally normalized (no absolute-vol heterogeneity bias). A delta-neutral iron condor (30-delta shorts, 16-delta wings, 25-45 DTE, closest to 30) sells both overbid wings with strictly capped risk and settles into the reversion of implied toward realized over the 2-6 week horizon. (2) WHO LOSES AND WHY THEY TRANSACT ANYWAY: Reactive, constraint-bound hedgers: institutions whose risk mandates force protection purchases AFTER vol has already risen (breaching the mandate costs more than the premium), and recency-anchored discretionary buyers insuring the move that already happened. Their demand is compulsory and timing-inelastic, so they pay percentile-peak prices knowingly. (3) WHY IT PERSISTS: The losing flow regenerates structurally — procyclical risk rules are not repealed for being expensive — and the natural suppliers of vol are capital-constrained exactly when iv_pct is high (post-shock margin expansion, tighter risk budgets), a limits-to-arbitrage configuration that prevents the premium from being competed away when it is largest. Defined-risk wings cap the tail, which is what lets a systematic seller survive the shocks-that-continue that eliminate naked sellers and thereby preserve the premium. (4) FALSIFIABLE PREDICTION: Across the enumerated liquid single-name universe (liquid_priced filter, W=21), iron condors with 30-delta shorts / 16-delta wings, 25-45 DTE (closest to 30), entered at crossed-spread credit on days where iv_pct >= threshold (grid 70/80/90/95), settled at expiry on the RAW close, will show post-cost expectancy exceeding the unconditional same-structure condor baseline and clear the LOCK-027 gate including the disjoint-OOS delta-1 leg; if high-rank conditional condor P&L does not beat the unconditional baseline, or OOS vol continuation erases the conditional premium, the hypothesis is dead and the FAIL is published. HONESTY NOTES: (a) Early-assignment bias documented per SHARED charter: the condor is short American-style equity options; the engine settles at expiry and does not model early exercise — short calls near ex-dividend and deep-ITM short legs after adverse moves carry unmodeled assignment risk; dividend payers in the universe are flagged for attribution review. (b) Per-symbol materialization of vol columns was unavailable through my query handles this cycle (q1-q3 returned only trade_date/ticker/close); the event-rate band is estimated from inventory distribution stats (reference series iv_pct p50=14.29, p95=87.18, max=100) scaled to ~68 names x 252 days — estimates, not computed counts; if realized counts land below powered-sample guidance the verdict is UNDERPOWERED/parked, not forced. (c) Per-strike liquidity gate applies at ALL FOUR condor legs; engine skips (no eligible expiry, crossed wings, non-positive credit, missing quotes) are honest sample loss and will be reported — high-iv_pct entries have wide markets and the crossed-spread credit must clear the declared cost basis (config/costs.yaml) or the result is FAIL, not excused. (d) Standing P1.4 universe-freeze liquidity-momentum bias acknowledged. (e) The elevated-vol regime restriction IS the prereg trigger, not a post-hoc discovery.

## Params
{'edge_id': 'GEN-ivrankhigh-condor-01', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'ivrank', 'trigger_column': 'iv_pct', 'trigger_op': '>=', 'trigger_threshold': None, 'trigger': 'ivrank.iv_pct >= grid[70.0, 80.0, 90.0, 95.0]', 'structure': 'iron_condor', 'confirmation': '(generated edge — no confirmation declared)', 'stops': 'None. Defined-risk four-leg condor: max loss = wing width minus net credit (credit at crossed spread: short legs at bid, long legs at ask). Hold to expiry; settle at expiry against RAW underlying close per engine. No stop or early exit modeled; net_stopfill not applicable (no delta-1 stop leg).', 'sample_target': 1000, 'universe': ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'META', 'TSLA', 'AVGO', 'AMD', 'JPM', 'BAC', 'GS', 'MS', 'WFC', 'C', 'XOM', 'CVX', 'COP', 'SLB', 'EOG', 'CAT', 'DE', 'HON', 'GE', 'BA', 'LMT', 'RTX', 'UNH', 'LLY', 'JNJ', 'MRK', 'PFE', 'ABBV', 'TMO', 'AMGN', 'WMT', 'COST', 'PG', 'KO', 'PEP', 'MCD', 'HD', 'LOW', 'NKE', 'SBUX', 'DIS', 'NFLX', 'CRM', 'ORCL', 'ADBE', 'INTC', 'QCOM', 'TXN', 'MU', 'CSCO', 'IBM', 'V', 'MA', 'PYPL', 'UPS', 'UNP', 'FDX', 'LIN', 'FCX', 'NEM', 'T', 'VZ', 'TMUS'], 'trigger_threshold_grid': [70.0, 80.0, 90.0, 95.0], 'generated': True, 'title': 'Elevated-IV-rank premium harvest: 25-45 DTE iron condors when 1-year IV percentile is high', 'long_delta': 0.16, 'short_delta': 0.3, 'target_dte': 30, 'target_dte_low': 25, 'target_dte_high': 45, 'book': 'H3', 'cemetery_ack': []}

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
git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-23cf1127de354974.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop pre-registration record (`_write_prereg`, `loop.py:330`) |
| loop wrote this file to **local disk** | 2026-07-22T01:14:49.693835+00:00 |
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
