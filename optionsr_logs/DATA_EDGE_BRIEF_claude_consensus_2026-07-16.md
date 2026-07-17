# Research brief — Claude co-work (use Consensus + all academic connectors)

Copy everything below this line into a Claude conversation with the Consensus, alphaXiv, and any other academic connectors enabled.

---

You are the prioritization arm of a two-track research effort (a parallel Perplexity track is doing the literature census; your job is the DECISION MATRIX and the adversarial check). Use Consensus and every other academic connector available; cite papers inline; grade every claim strong / moderate / thin; where evidence is absent, say "literature is silent."

## The platform (context)

An autonomous options-research platform mines a FROZEN point-in-time lake: (a) EOD full-market US equity option chains 2007→2026 (per-strike bid/ask, volume, open interest, greeks, IV; ~5,800–8,000 optionable names/day); (b) daily OHLCV bars + corporate actions for ~23,000 US equities 2016→2026; (c) a derived per-name IV surface (const-maturity ATM IV 30/60/90d, 25Δ skew, term slope, 1y IV percentile); (d) ~420 price/volume technical sub-features. It has NO intraday data, signed flow, dealer positioning, fundamentals, earnings calendar, short interest, or news.

Strategies: defined-risk verticals and iron condors on liquid names (price ≥ $10, ADV ≥ $10M), EOD signals with t+1 entry, 2-day–8-week holds, full-quoted-spread fills. Statistical regime: pre-registration, BH-FDR screening, Deflated Sharpe > 0.95 against a growing trial count — every feature family added has a hard multiplicity cost, so FEWER, better-anchored families beat many. New data can only enter as bulk historical files (no research-path API calls); Unusual Whales has no historical API (forward-capture only from subscription date).

## Your five deliverables

**D1 — The minimal feature-family set.** Propose the ≤8 feature families (computable from the existing lake OR from one cheap purchase) that maximize the probability of at least one TRUE post-cost edge surviving our gates. Justify each with peer-reviewed evidence via Consensus; rank by: evidence strength × capacity in a liquid-universe × post-2015 survival × implementability. Candidate pool to draw from (add or drop with justification): IV−RV gap, term-structure slope/carry, 25Δ risk reversal, call−put IV spread, butterfly convexity, concave-IV event flags, OI-based net gamma exposure, option/stock volume ratio, ΔOI positioning proxies, parity-implied borrow fee, put-call ratios, VRP conditioning, turnover-conditioned short-horizon momentum from bars.

**D2 — Power per family.** For each family in D1: the minimum detectable effect and roughly how many independent events a strategy needs to clear post-cost Sharpe > 1.0 with DSR > 0.95, given per-event returns of a credit/debit vertical (negatively skewed, bounded). Flag families where an EOD 2007–2026 panel is structurally underpowered.

**D3 — Alternative data: buy / mirror / derive / skip.** For each category — earnings calendars; short interest & borrow (free FINRA vs paid Markit/S3/Ortex); signed options flow; dealer-positioning vendors; intraday options history (CBOE DataShop-class); fundamentals; 13F/insider (free EDGAR); news/sentiment; macro & CBOE indices (free); TRF retail proxies (free) — give ONE verdict: BUY NOW (with cost tier), MIRROR FREE SOURCE, DERIVE PROXY FROM CHAINS, or SKIP, each with citations. Call out explicitly where a free derivation captures most of a paid product's documented alpha (e.g., OI-based gamma proxy vs vendor GEX; parity-implied borrow vs securities-lending feeds).

**D4 — Event timing without a calendar.** How much of the documented earnings-vol edge (pre-announcement straddle drift, post-announcement crush, concave-smile flags) can be recovered by INFERRING event dates from IV term-structure kinks and smile shape alone? Cite what exists; estimate the residual value of a paid calendar.

**D5 — Adversarial pass.** (a) The strongest evidence-based case that we should buy NOTHING and mine the surface we have. (b) The strongest case that exactly one purchase is decisive, and which. (c) Anything in D1–D4 where you contradicted the Perplexity track's likely conclusions — flag it for reconciliation.

End with a one-page decision matrix: rows = feature families + data categories; columns = evidence grade, post-2015 survival, cost, verdict, single best citation.
