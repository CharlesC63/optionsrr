# PREREG CAMP-6ec65aa7c1464450

**Committed:** 2026-06-09T04:02:36.207771+00:00
**Hypothesis:** H-81bfd626
**Sleeve:** EDGE-01-ivfcst-revert-short
**Edge:** EDGE-01-ivfcst-revert-short

## Mechanism (required)
## MECHANISM — EDGE-01-ivfcst-revert-short

**(1) The economic mechanism.**
ORATS' IV forecast is a statistical estimate of near-term realized vol conditioned on the underlying's own history. When `iv_30d_smv ÷ iv_forecast > 1.30`, the market is pricing 30-day implied at a 30%+ premium to the model's best guess of forthcoming realized. That gap is the *vol risk premium* in its stretched state. A short-premium structure (iron condor) collects that gap; if implied mean-reverts toward the forecast — or realized simply prints below implied — the seller keeps the decay. The edge is structurally short the variance risk premium precisely when it is fattest.

**(2) WHO is on the losing side and why they transact anyway.**
The natural buyers of this convexity are *mandate-constrained hedgers*: portfolio insurers, risk-parity and vol-target funds covering tail exposure, and structured-product desks laying off the optionality they sold to retail. They are not trying to win the bet on realized vol — they buy protection because a drawdown-control mandate, a margin/VaR constraint, or a hedging policy *requires* coverage regardless of price. They knowingly pay a premium to transfer tail risk; the expected-value loss is the cost of the insurance, not a mistake. That is why the premium persists in their order flow even when it is "rich."

**(3) Why it persists rather than being arbitraged away.**
Selling variance is not riskless arbitrage — it is a short-convexity carry trade with a left tail. The seller is paid to warehouse the exact risk hedgers are fleeing, and the rare large loss (a gap that blows through both wings) deters capital from fully competing the premium away. Capacity is bounded by margin, tail-risk tolerance, and the willingness to hold a position that loses catastrophically in the scenario everyone fears. So the premium compresses but does not vanish — a risk-bearing return, not a free lunch.

**(4) The falsifiable prediction.**
Across ≥25 historical instances where `iv_fcst_ratio > 1.30` (confirmed by elevated `iv_pctile_1y`), iron condors (30Δ short / 16Δ wing, 25–45 DTE, STOP −200% credit, SCALE +50%, force-close 5 DTE) produce **positive net expectancy after costs**, and that expectancy is **higher than a matched control sample of the same structure entered when `iv_fcst_ratio ≈ 1.0`**. If the rich-IV cohort does *not* outperform the neutral-ratio control — i.e. the ratio carries no conditioning information for forward IC P&L — the edge is falsified.

**One caveat to flag for the gate:** the `> 1.30` trigger will cluster in high-stress regimes where the left tail is most active, so the STOP −200% rule and the control-sample comparison are load-bearing — a raw win-rate that looks high can still mask negative expectancy if a few tail events dominate. The report should split P&L by realized-vol outcome to confirm the premium, not just survivorship, drives the result.

## Params
{'edge_id': 'EDGE-01-ivfcst-revert-short', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'monies_forecast', 'trigger_column': 'iv_fcst_ratio', 'trigger_op': '>', 'trigger_threshold': 1.3, 'trigger': 'monies_forecast.iv_fcst_ratio > 1.3', 'structure': 'iron_condor', 'confirmation': 'iv_pctile_1y elevated (cores) agrees with the rich read', 'stops': 'STOP -200% credit; SCALE +50% credit; force-close 5 DTE', 'sample_target': 25, 'universe': ['SPY', 'QQQ', 'IWM', 'DIA']}

Committed FIRST, before the campaign runs (the git-order discipline). The deterministic four-metric advancement gate disposes; the Hypothesis agent has zero trading authority.
