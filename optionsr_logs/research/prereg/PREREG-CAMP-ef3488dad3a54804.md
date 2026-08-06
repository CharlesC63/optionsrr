# PREREG CAMP-ef3488dad3a54804

**Committed:** 2026-08-06T19:25:51.776491+00:00
**Hypothesis:** H-d2342ed2-RETEST
**Sleeve:** GEN-ivstress-pcs-01
**Edge:** GEN-ivstress-pcs-01
**Repo HEAD (campaign start):** f9c53c00fa15a223abcffea4b4007b30ad1b661a
**config/costs.yaml sha256 (LOCK-005):** 3cd35a87bf882c45daca146ec6fd637a0ff5b95c51cf2d770df8cff045f6f379

## Reproducibility manifest (institutional #34/#71 — additive, report-only)
**PYTHONHASHSEED:** unset (hash randomization active; runner determinism does not rely on it)
**Process-global RNG seeding:** none — the research runner sets no process-global numpy/random seed; the pipeline's stochastic steps use explicitly-seeded local generators (``numpy.random.default_rng`` with fixed integer seeds), so results are deterministic without a process seed.
**Python:** 3.12.12
**numpy:** 1.26.4
**pandas:** 2.3.3
**scipy:** 1.17.1
**Coverage snapshot (registry as-of token):** bars:2016-07-05..2026-07-02,cores:2023-01-01..2024-06-30,dailies:2023-01-01..2024-06-30,iv_surface:2007-01-03..2026-06-24,strikes:2007-01-03..2026-06-24,underlying_features:2016-07-11..2026-07-09

Report-only provenance: this manifest pins the seed policy, environment library versions, and the data-coverage snapshot for third-party recreation; it does NOT enter the deterministic four-metric gate and changes no verdict.

## Pre-registered gate parameters (D1.3 — STAGED LOCK-027 amendment 001)
**H_max (max holding horizon, TRADING DAYS):** 21 — DEFAULT — this hypothesis declares none, so the gate applies `gates.DEFAULT_H_MAX_TRADING_DAYS` = 21
**Newey-West bandwidth L = 2 * H_max:** 42
**Use:** both gate legs SUM all events sharing a trade date and annualize the resulting calendar-day series by `sqrt(trade_dates_per_year) * mean / sqrt(LRV)` at that bandwidth, where `trade_dates_per_year` is the MEASURED trade-date rate (`n_trade_dates / span_years`; ~252 for a session-dense campaign, never a hardcoded 252 — D1.2(a)). H_max is DATA declared here in advance; it is never fitted from the campaign's realized returns, and it moves no LOCK-027 threshold.

## Mechanism (required)
(1) Economic mechanism: When a liquid name's 30d ATM IV sits in the upper tail of its own 1-year distribution (iv_pctile_1y ≥ 70–95), the front of the vol surface is priced off acute, near-dated hedging demand during drawdowns/stress — the variance risk premium at short tenors is widest precisely in these states because protection buyers demand immediacy. Realized volatility over the following 2–4 sessions systematically undershoots what the stressed front IV implies, and spot tends to stabilize or rebound as forced hedging flow abates. Selling defined-risk OTM put spreads at 3–7 DTE monetizes both the elevated conditional credit and the stabilization. (2) Who loses and why they transact anyway: mandate-constrained institutional hedgers — VaR-limit desks, drawdown-covenant funds, structured-product delta hedgers — who MUST buy near-dated puts into stress regardless of price; they knowingly overpay for immediacy because breaching risk limits is costlier to them than the insurance premium. (3) Persistence: this hedging demand is inelastic and recurrent; the counter-position requires selling downside into visible stress, which carries genuine left-tail risk and margin-spiral exposure, so arbitrage capital supplying it is structurally limited — the edge is compensation for insurance provision at stress points, not a pricing error competition removes. (4) Falsifiable prediction: conditional on EOD iv_pctile_1y ≥ threshold, 3–7 DTE put credit verticals (short ~25Δ / long ~10Δ) held to expiry show positive post-cost expectancy clearing LOCK-027 gates (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, post-cost Sharpe > 1.0 plus disjoint-OOS delta-1 leg); the mechanism is falsified if conditional realized downside over the hold matches or exceeds the credit-implied breakeven rate — i.e., if high front-IV percentile does NOT predict implied-over-realized richness at short tenor. Known biases documented ex ante, not discovered post hoc: (a) high-IV-percentile states coinciding with scheduled earnings are a contamination channel — earnings-aware features are banned (LOCK-045 OD-A) so no earnings filter is applied; universe includes three index ETFs (SPY/QQQ/IWM) with no earnings channel, and earnings contamination can only hurt, not flatter, the hypothesis; (b) short American-style equity puts carry unmodeled early-assignment risk (engine settles at expiry) — bias documented per SHARED charter; (c) frozen-universe liquidity-momentum bias per P1.4 standing flag. Cost realism: entries at crossed spread with the per-strike liquidity gate at both legs; the conditional credit at upper-tail front IV is the explicit margin intended to clear costs at a 2–4 day/expiry hold; no regime restriction beyond the trigger itself.

## Params
{'edge_id': 'GEN-ivstress-pcs-01', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'iv_surface', 'trigger_column': 'iv_pctile_1y', 'trigger_op': '>=', 'trigger_threshold': None, 'trigger': 'iv_surface.iv_pctile_1y >= grid[70.0, 80.0, 90.0, 95.0]', 'structure': 'put_credit_vertical', 'confirmation': '(generated edge — no confirmation declared)', 'stops': 'Hold to expiry (3-7 DTE nearest expiry ≥ intended 2-4 day hold); no intraperiod stop — engine settles at expiry against RAW underlying close; max loss structurally bounded by vertical width minus credit; early-assignment bias on short American puts documented in mechanism.', 'sample_target': 800, 'universe': ['SPY', 'QQQ', 'IWM', 'AAPL', 'MSFT', 'NVDA', 'AMD', 'AMZN', 'META', 'GOOGL', 'TSLA', 'JPM', 'XOM', 'BAC', 'GS', 'CAT', 'BA', 'NFLX', 'AVGO', 'CRM'], 'trigger_threshold_grid': [70.0, 80.0, 90.0, 95.0], 'generated': True, 'title': 'Front-IV stress percentile → short-dated put credit verticals (stress-premium supply, 2-4 day resolution)', 'long_delta': 0.1, 'short_delta': 0.25, 'target_dte': 5, 'target_dte_low': 3, 'target_dte_high': 7, 'book': 'H1', 'cemetery_ack': []}

Committed FIRST, before the campaign runs (the git-order discipline). The deterministic four-metric advancement gate disposes; the Hypothesis agent has zero trading authority.
