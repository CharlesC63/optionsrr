# ORATS Products Investigation Prompt for Claude Cowork (drafted 2026-08-05)

Operator is considering: ORATS AI Agents (orats.com/ai-agents), ORATS
Trading Tools (orats.com/trading-tools), and the Live/Intraday Data API
(orats.com/docs/live-intraday-api). Prompt below is self-contained.
Repo context baked in: we already own ORATS historical SMV strikes bulk
(2007→2026-06); the UW token is dead (renewal deferred ~$400/yr); the
live-API lane is execution/discretionary only (LOCK-048 forbids vendor
calls on the research path — research ingests via operator bulk mirrors).

---

I already subscribe to ORATS historical bulk data (SMV strikes: full US
equity options chains with quotes, greeks, and smoothed IV, 2007-present,
delivered as daily files). I'm now evaluating three more ORATS products
and I want a deep, cited investigation of each — what it actually is,
what it costs, and what it would do for me. Browse each product page AND
its documentation sub-pages (API docs, endpoint lists, field
descriptions, pricing pages, FAQ, any demo/video content descriptions):

1. **ORATS AI Agents** — https://orats.com/ai-agents
2. **ORATS Trading Tools** — https://orats.com/trading-tools
3. **ORATS Live/Intraday Data API** — https://orats.com/docs/live-intraday-api

## My two use lanes — evaluate every capability against BOTH

**Lane 1 — my systematic options platform.** Automated paper-trading
pipeline (moving to live): stages option spread orders, checks risk
gates, routes to a broker API. Its RESEARCH side reads only my own
historical data lake (no live API calls allowed there by design). But its
EXECUTION side could legitimately use live data for: re-pricing staged
spreads at order time (my limit prices are set from stale snapshots
today), arrival-quote capture for transaction-cost analysis, liquidity/
spread checks before routing, and a live IV-surface reference to sanity-
check my own derived surfaces. Separately, my research lake has gaps in
ORATS' OWN derived datasets — hvs, ivrank, summaries, monies/forecast
endpoints (my bulk subscription covered strikes only) — so also check:
does any of these three products (or the underlying API subscription
they ride on) include HISTORICAL access to those derived endpoints, and
can it do BULK historical pulls (that would fill a known gap in my lake
via my normal bulk-download path)?

**Lane 2 — discretionary trading.** I trade options manually as well:
credit spreads, verticals, condors on liquid US names, weekly-to-monthly
timeframes, plus occasional 0DTE index trades. For each product: what
would I actually look at day-to-day? Scanner quality, trade scoring,
expected-move calculations, earnings tools, alerting, charting — how do
they compare to a serious retail/pro discretionary workflow?

## Product-specific questions

**AI Agents (1):** What IS it concretely — an MCP server, a chat
interface over their data, prebuilt agent tools, an API for LLM function
calling? Which data/endpoints can the agent reach? Can it be wired into
MY OWN agents (Claude API / MCP integration), or is it a closed chat
product? Rate limits, what subscription it requires, pricing. If it is
MCP-compatible, that is a big deal for me — say exactly what the
integration surface is.

**Trading Tools (2):** Full feature inventory — scanners, trade finder,
backtester (how does THEIR backtester compare to rolling my own — what
does it let you test, what costs does it assume?), earnings/vol tools,
watchlists, alerts. Which tier, what price. Is the backtest engine's
methodology documented (fills, spreads, greeks source)?

**Live/Intraday API (3):** Endpoint-by-endpoint list from the docs:
live chains? live smoothed IV/greeks? one-minute snapshots? intraday
history depth? summaries/monies/derived endpoints live? Websocket or
REST polling? Rate limits per tier, latency claims, pricing. CRITICAL
detail: does the live subscription also unlock HISTORICAL API endpoints
(hist/hvs, hist/ivrank, hist/summaries, hist/monies-forecast), at what
history depth, and with what bulk-export limits — that determines
whether it fills my research-lake gaps or only serves live use.

## Complement/overlap analysis — SpotGamma and Unusual Whales

I use or have used: **SpotGamma** (dealer positioning, GEX levels, HIRO
flow) and **Unusual Whales** (options flow, unusual activity alerts,
Greek exposure tools; my subscription lapsed ~$400/yr and I'm deciding
whether to renew). Produce an honest three-way comparison:

- What does ORATS give that NEITHER SpotGamma nor UW has? (My prior:
  rigorous vol-surface analytics, theoretical pricing, backtesting,
  earnings-vol methodology — verify against their actual pages.)
- What do SpotGamma/UW have that ORATS lacks? (Dealer positioning
  models, real-time flow tape, sweep/block detection?)
- Where do they OVERLAP enough that paying for both is redundant?
- For MY 0DTE index-trade interest specifically: which of the three
  covers intraday index-options state best (GEX/gamma levels vs flow
  vs vol surface), and could the ORATS live API replace what my lapsed
  UW subscription was capturing (SPX stock-state snapshots for a 0DTE
  study) — feature-for-feature, what would I lose and gain in that swap?
- A recommendation matrix: if I could only pay for ONE alongside my
  existing ORATS bulk data, which one for the systematic lane, which
  for the discretionary lane, and why.

## Constraints

- Cite the specific page/doc URL for every factual claim; where pricing
  isn't public, say so and note where to get it.
- Note licensing terms for systematic/automated use of the live API
  (retail vs professional vs redistribution).
- I will NOT wire any live vendor call into my research pipeline — only
  execution-time and discretionary use, plus bulk historical downloads.
  Flag which uses fit which lane.

## Deliverable

One markdown report: (1) per-product deep dive (what it is, endpoint/
feature inventory, pricing/tier, integration surface, verdict for Lane 1
and Lane 2 separately); (2) the historical-endpoints answer (does any
tier fill my hvs/ivrank/summaries/monies lake gaps in bulk?); (3) the
three-way ORATS vs SpotGamma vs UW comparison with the recommendation
matrix; (4) open questions I should ask ORATS sales directly; (5) an
unchecked list for anything you couldn't verify.
