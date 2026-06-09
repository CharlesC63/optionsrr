# PREREG CAMP-1787a8f15e3d40d7

**Committed:** 2026-06-09T22:02:29.260864+00:00
**Hypothesis:** H-57ffe7e7
**Sleeve:** EDGE-01-ivfcst-revert-short
**Edge:** EDGE-01-ivfcst-revert-short

## Mechanism (required)
## MECHANISM — EDGE-01-ivfcst-revert-short

**(1) The economic mechanism.**
Implied volatility embeds a *variance risk premium* (VRP): on average, options price in more variance than subsequently realizes. The ORATS `iv_forecast` is a realized-vol estimate; when `iv_30d_smv ÷ iv_forecast > 1.15`, implied is running ~15%+ above the model's expectation of realized. That gap is the VRP stretched to an extreme. An iron condor is short that gap — it collects the inflated premium on both wings and profits as implied decays toward (and realized undershoots) the forecast. The mechanism is *vol overpricing*, not direction.

**(2) WHO is on the losing side, and why they transact anyway.**
The systematic premium-payers are **convexity hedgers under mandate**: portfolio insurers, risk-parity/vol-target funds buying downside, and structured-product desks hedging short-gamma books. They are not trying to beat the VRP — they are buying *insurance* whose expected cost is negative but whose payoff is convex in a tail. They transact at rich IV because the alternative (carrying unhedged tail risk against a mandate or a margin/VaR constraint) is worse for them than the expected bleed. Their utility is not E[P&L]; it's constraint satisfaction. That makes them price-insensitive sellers of the premium I'm buying — a durable counterparty.

**(3) Why it persists rather than being arbitraged away.**
Harvesting the VRP requires *being short convexity*, which is capital-intensive, path-dependent, and carries fat left-tail risk (the −200% credit stop is the tell — losses are unbounded relative to credit). Arbitrage capital is limited by margin, drawdown tolerance, and the fact that the strategy periodically takes large losses precisely when capital is scarcest (correlated crash risk). You cannot "arb away" a risk premium that compensates a real, undiversifiable risk — you can only *bear* it. So it compresses but does not vanish.

**(4) The falsifiable prediction.**
Across ≥25 instances where `iv_fcst_ratio > 1.15` at entry, the 30Δ/16Δ iron condor (25–45 DTE) yields **positive mean P&L after costs**, and that mean is **statistically distinguishable from the same structure entered on random/all dates** in the same names. Concretely: subsequent realized vol over the hold window comes in **below** the entry-implied level more often than not, and the entry IV mean-reverts toward the forecast. **Falsified if** mean post-cost P&L ≤ 0, OR if it is indistinguishable from the unconditioned baseline (i.e., the ratio adds no information beyond always-short-vol), OR if tail losses at the −200% stop erase the harvested premium over the sample.

This is a real mechanism. Proceed to historical gate.

## Params
{'edge_id': 'EDGE-01-ivfcst-revert-short', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'monies_forecast', 'trigger_column': 'iv_fcst_ratio', 'trigger_op': '>', 'trigger_threshold': 1.15, 'trigger': 'monies_forecast.iv_fcst_ratio > 1.15', 'structure': 'iron_condor', 'confirmation': 'iv_pctile_1y elevated (cores) agrees with the rich read', 'stops': 'STOP -200% credit; SCALE +50% credit; force-close 5 DTE', 'sample_target': 25, 'universe': ['SPY', 'QQQ', 'IWM', 'DIA']}

Committed FIRST, before the campaign runs (the git-order discipline). The deterministic four-metric advancement gate disposes; the Hypothesis agent has zero trading authority.
