# Indicator Discovery Inbox

> Source: `OptionsRR_CLAUDE_MANUAL.md` §4.3 (candidate seed ideas) and §4.2 (workflow). Every entry below is `status: pending` until the Indicator-Discovery Swarm researches it.
>
> **Workflow trigger.** Charles says **"run the indicator-discovery swarm"** (or `/indicator-swarm` in Claude Code). Coordinator (Sonnet) opens this file, lists pending candidates, and dispatches Opus Researcher Quants per §4.2.
>
> **Promotion rate cap.** No more than 5 new indicators promoted to candidate pool per week. The discovery swarm runs as fast as Charles wants; the **promotion rate** is rate-limited because every new indicator inflates the trial count N for DSR.

## Microstructure / price-action

- [ ] VPIN (Volume-Synchronised Probability of Informed Trading, Easley-Lopez de Prado-O'Hara) — `status: pending`
- [ ] Kyle's λ (price impact estimator) — `status: pending`
- [ ] Roll spread estimator on tick data — `status: pending`
- [ ] Hasbrouck information share (multi-venue) — `status: pending`
- [ ] Cumulative depth imbalance from L2 quotes — `status: pending`
- [ ] Tick-rule order-flow imbalance — `status: pending`
- [ ] Realised semivariance (upside vs downside variance separation) — `status: pending`

## Volatility surface (complement S-IV)

- [ ] ATM IV term-structure slope (front vs 30d vs 90d) — `status: pending`
- [ ] Risk-reversal skew (25d call IV − 25d put IV) / ATM IV — `status: pending`
- [ ] Butterfly (10d wings vs ATM) — convexity premium — `status: pending`
- [ ] IV-rank vs IV-percentile spread — `status: pending`
- [ ] Realised-vs-implied spread by tenor (VRP curve) — `status: pending`
- [ ] Variance-risk-premium term structure — `status: pending`

## Options flow (complement S-FLOW)

- [ ] Net delta flow (signed Δ × premium × side) — `status: pending`
- [ ] Net gamma flow — `status: pending`
- [ ] Net vega flow — `status: pending`
- [ ] Multi-leg flow detection (vertical / butterfly / strangle identification) — `status: pending`
- [ ] Repeat-flow persistence over N days — `status: pending`
- [ ] Flow-to-OI ratio at strike level — `status: pending`

## Dealer positioning (complement S-GEX)

- [ ] Charm exposure (Δ decay near expiry) — `status: pending`
- [ ] Vanna exposure (Δ sensitivity to IV) — `status: pending`
- [ ] Zero-vanna level — `status: pending`
- [ ] Speed / colour (higher-order dealer hedging) — `status: pending`

## Cross-asset

- [ ] Equity-bond return correlation regime — `status: pending`
- [ ] DXY momentum + USD-funding-stress composite — `status: pending`
- [ ] Credit-spread-Z (HY / IG OAS Z-score) — `status: pending`
- [ ] VIX-VVIX divergence — `status: pending`
- [ ] Sector dispersion (cross-sectional realised vol) — `status: pending`

## Behavioural / sentiment

- [ ] Put-call ratio Z-score (multiple lookbacks) — `status: pending`
- [ ] Retail-flow share (TRF off-exchange share as proxy) — `status: pending`
- [ ] News sentiment via UW headline classifier — `status: pending`
- [ ] Search-volume Z (FRED / Google Trends — defer if no clean data) — `status: pending`

## ML-derived (compositional, not raw)

- [ ] PCA loadings 1–3 on the 73 sub-parts (orthogonalise the indicator block) — `status: pending`
- [ ] t-SNE / UMAP cluster ID of recent regimes (regime fingerprinting) — `status: pending`
- [ ] Symbolic-regression-discovered indicators (use `gplearn` or `PySR`, audit every survivor) — `status: pending`

## Immediate disqualifiers (§4.4)

A proposal is rejected at intake — no Opus subagent dispatched — if:

- It uses future bars (any indicator referencing `t+k` where `k≥0` against the labelled bar `t`).
- It uses survivorship-biased data (e.g., current S&P 500 constituents for historical backtests).
- It is mathematically identical to an existing sub-part up to a constant or monotonic transform.
- It cannot be implemented in pure pandas / numpy (or with a single bounded numerical optimisation per row).
- Its computation depends on data not in the OptionsRR data lake.
