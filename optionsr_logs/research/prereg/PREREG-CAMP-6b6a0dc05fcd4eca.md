# PREREG CAMP-6b6a0dc05fcd4eca

**Committed:** 2026-07-17T22:10:40.246435+00:00 — **MISLEADING LABEL, CORRECTED POST HOC 2026-07-27:** this is
the timestamp at which the research loop *wrote this file to the local filesystem*. It
is **not** a git commit and never was. This file first entered git on 2026-07-27; see
"POST-HOC COMMIT PROVENANCE" at the end of this file. The literal label is left in
place only because `src/optionsr/agents/research/dry_guard.py:78` parses the exact
token and the date that follows it; renaming it would silently change that guard's
behaviour.
**Hypothesis:** H-d2342ed2
**Sleeve:** GEN-ivstress-pcs-01
**Edge:** GEN-ivstress-pcs-01
**Repo HEAD (campaign start):** d712a20f47b882841af3b54625ec7996b805936f
**config/costs.yaml sha256 (LOCK-005):** 1736d5d3cc3972da8fc4e3d6cb7862d08e4837ab117a3452b1edc9a137a81a1b

## Mechanism (required)
(1) Economic mechanism: When a liquid name's 30d ATM IV sits in the upper tail of its own 1-year distribution (iv_pctile_1y ≥ 70–95), the front of the vol surface is priced off acute, near-dated hedging demand during drawdowns/stress — the variance risk premium at short tenors is widest precisely in these states because protection buyers demand immediacy. Realized volatility over the following 2–4 sessions systematically undershoots what the stressed front IV implies, and spot tends to stabilize or rebound as forced hedging flow abates. Selling defined-risk OTM put spreads at 3–7 DTE monetizes both the elevated conditional credit and the stabilization. (2) Who loses and why they transact anyway: mandate-constrained institutional hedgers — VaR-limit desks, drawdown-covenant funds, structured-product delta hedgers — who MUST buy near-dated puts into stress regardless of price; they knowingly overpay for immediacy because breaching risk limits is costlier to them than the insurance premium. (3) Persistence: this hedging demand is inelastic and recurrent; the counter-position requires selling downside into visible stress, which carries genuine left-tail risk and margin-spiral exposure, so arbitrage capital supplying it is structurally limited — the edge is compensation for insurance provision at stress points, not a pricing error competition removes. (4) Falsifiable prediction: conditional on EOD iv_pctile_1y ≥ threshold, 3–7 DTE put credit verticals (short ~25Δ / long ~10Δ) held to expiry show positive post-cost expectancy clearing LOCK-027 gates (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, post-cost Sharpe > 1.0 plus disjoint-OOS delta-1 leg); the mechanism is falsified if conditional realized downside over the hold matches or exceeds the credit-implied breakeven rate — i.e., if high front-IV percentile does NOT predict implied-over-realized richness at short tenor. Known biases documented ex ante, not discovered post hoc: (a) high-IV-percentile states coinciding with scheduled earnings are a contamination channel — earnings-aware features are banned (LOCK-045 OD-A) so no earnings filter is applied; universe includes three index ETFs (SPY/QQQ/IWM) with no earnings channel, and earnings contamination can only hurt, not flatter, the hypothesis; (b) short American-style equity puts carry unmodeled early-assignment risk (engine settles at expiry) — bias documented per SHARED charter; (c) frozen-universe liquidity-momentum bias per P1.4 standing flag. Cost realism: entries at crossed spread with the per-strike liquidity gate at both legs; the conditional credit at upper-tail front IV is the explicit margin intended to clear costs at a 2–4 day/expiry hold; no regime restriction beyond the trigger itself.

## Params
{'edge_id': 'GEN-ivstress-pcs-01', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'iv_surface', 'trigger_column': 'iv_pctile_1y', 'trigger_op': '>=', 'trigger_threshold': None, 'trigger': 'iv_surface.iv_pctile_1y >= grid[70.0, 80.0, 90.0, 95.0]', 'structure': 'put_credit_vertical', 'confirmation': '(generated edge — no confirmation declared)', 'stops': 'Hold to expiry (3-7 DTE nearest expiry ≥ intended 2-4 day hold); no intraperiod stop — engine settles at expiry against RAW underlying close; max loss structurally bounded by vertical width minus credit; early-assignment bias on short American puts documented in mechanism.', 'sample_target': 800, 'universe': ['SPY', 'QQQ', 'IWM', 'AAPL', 'MSFT', 'NVDA', 'AMD', 'AMZN', 'META', 'GOOGL', 'TSLA', 'JPM', 'XOM', 'BAC', 'GS', 'CAT', 'BA', 'NFLX', 'AVGO', 'CRM'], 'trigger_threshold_grid': [70.0, 80.0, 90.0, 95.0], 'generated': True, 'title': 'Front-IV stress percentile → short-dated put credit verticals (stress-premium supply, 2-4 day resolution)', 'long_delta': 0.1, 'short_delta': 0.25, 'target_dte': 5, 'target_dte_low': 3, 'target_dte_high': 7, 'book': 'H1', 'cemetery_ack': []}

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
git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-6b6a0dc05fcd4eca.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop pre-registration record (`_write_prereg`, `loop.py:330`) |
| loop wrote this file to **local disk** | 2026-07-17T22:10:40.246435+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | `1170903` (trial manifest n=17, authored 2026-07-17T22:18:47Z), `61b7a00` (generated manifest n=9, 2026-07-17T22:18:51Z) and `b6f0a96` (the `GEN-ivstress-pcs-01` cemetery burial + 2027-07-06 moratorium, committed 2026-07-18T00:49:52Z) — **all three on `origin/main` nine days before this file entered git** |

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
