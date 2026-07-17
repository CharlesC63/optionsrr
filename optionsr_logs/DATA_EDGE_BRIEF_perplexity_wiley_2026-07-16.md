# Research brief — Perplexity (use Wiley + all academic connectors)

Copy everything below this line into Perplexity.

---

You are auditing the DATA SUFFICIENCY of a systematic options-research platform. Use your Wiley connector and every other academic connector available (journal archives, SSRN, arXiv q-fin) and cite PRIMARY peer-reviewed sources (Journal of Finance, JFE, RFS, JFQA, Management Science, Journal of Derivatives, Journal of Financial Markets). Grade every claim strong / moderate / thin. Where the literature is silent, say so explicitly instead of extrapolating.

## The platform's frozen data inventory (all point-in-time, end-of-day)

1. Full-market US equity option chains, EOD, 2007 → 2026-06: per-strike bid/ask quotes, volume, open interest, greeks, implied vol, for ~5,800–8,000 optionable names per day.
2. Daily SIP OHLCV bars + corporate actions for ~23,000 US equities, 2016 → 2026 (settlement closes, dollar volume).
3. A derived per-name IV surface: constant-maturity ATM IV (30/60/90d), 25-delta skew (~30d), term slope (90d−30d), and trailing 1-year IV percentile.
4. ~420 price/volume technical indicator sub-features computed from the daily bars (EMA stacks, squeeze/momentum/stochastic families, pivots, channels).

It has NO: intraday data, signed options flow, dealer-positioning feeds, fundamentals, earnings calendar, short interest/borrow data, news/sentiment, 13F/insider feeds.

Constraints that shape any recommendation: strategies are defined-risk vertical spreads and iron condors on liquid names (price ≥ $10, ADV ≥ $10M); signals are EOD with next-day entry; holds 2 days–8 weeks; backtests charge the full quoted spread; the statistical stack is pre-registration + BH-FDR screening + Deflated Sharpe > 0.95 against a growing trial count, so EVERY added feature family has a real multiple-testing cost; no vendor API may be called during research — any purchased data must be available as bulk historical files.

## Questions

**Q1 — What edge is computable from what we already hold?** Enumerate the option-return predictors documented in peer-reviewed journals that are computable from inventory items 1–3 alone, and for each give: the primary citation(s), gross and net-of-cost effect sizes as reported, the horizon it works at, post-publication / post-2015 decay evidence, and replication status. Cover at minimum: the IV−RV gap (Goyal–Saretto class), IV term-structure slope/carry, 25Δ risk-reversal skew, the call−put implied-vol spread ("volatility spread"), butterfly/smile convexity, concave-IV event-risk flags, open-interest-based net gamma exposure, the option-to-stock volume ratio, day-over-day open-interest changes as positioning proxies, put-call ratios, put-call-parity-implied borrow fees, and variance-risk-premium conditioning. Which of these have the strongest documented POST-COST edge for defined-risk spreads at 2-day–8-week horizons?

**Q2 — Redundancy / spanning.** Which of the Q1 signals are subsumed by others in cross-sectional horse races (e.g., does the volatility spread subsume risk-reversal skew? does IV−RV subsume the IV percentile?)? We need the minimal spanning set, because each family costs multiplicity.

**Q3 — What is genuinely missing, ranked by alpha per dollar.** Rank these alternative-data categories by DOCUMENTED incremental alpha at 2d–8wk EOD horizons relative to realistic cost, with primary citations and whether the documented edge survives transaction costs and is exploitable by an EOD-only system: (a) earnings/corporate-event calendars; (b) short interest and stock-borrow fees (FINRA files vs Markit/S3/Ortex); (c) signed options order flow (OPRA trade classification, Unusual-Whales-class vendors); (d) dealer gamma/positioning vendors; (e) intraday options data (CBOE DataShop-class one-time bulk); (f) fundamentals/quality factors; (g) 13F and insider filings (free EDGAR); (h) news/sentiment archives (RavenPack-class); (i) macro series and CBOE index data (FRED, VIX/VVIX/SKEW term structures — free); (j) off-exchange/TRF retail-flow proxies (free FINRA files).

**Q4 — Sample sufficiency.** For the Q1 edge classes, what panel lengths and per-strategy event counts do the published studies actually use to reach significance? Is a 2007–2026 EOD panel over ~8,000 names adequate for cross-sectional option-spread strategies, and where is it structurally thin (e.g., low-frequency single-name premium selling)?

**Q5 — Refute the premise.** Make the strongest evidence-based case that "an EOD IV surface plus daily bars is enough to find durable edge" is WRONG, and the strongest case that it is right. Do not split the difference.

## Required output format

Per-question verdicts with graded evidence; primary-source citations throughout; explicit "literature is silent" flags; finish with a single ranked shortlist table: signal or dataset → derive-now / buy (with cost tier) / skip, with the one citation that most justifies each row.
