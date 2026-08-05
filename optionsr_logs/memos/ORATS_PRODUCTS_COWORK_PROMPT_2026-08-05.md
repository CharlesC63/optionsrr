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

---

## ADDENDUM (operator directive 2026-08-05 ~16:35 ET) — live-site research
via Chrome, thinkorswim context, and the desk-setup deliverable

Paste-ready addition below the line.

---

Three additions to the investigation:

**1. Research SpotGamma and Unusual Whales through the Chrome browser
connector — live sites, not from memory.** Use the Chrome connector to
actually browse spotgamma.com and unusualwhales.com: product pages,
feature/pricing pages, documentation, and — if I am logged in to either
in this browser — the real dashboards themselves. Build the three-way
comparison from what the products actually show today, citing the pages
you visited. If a login wall blocks something, note exactly what you
could not see rather than guessing. Do the same Chrome-based verification
for the three ORATS pages.

**2. My discretionary charting/execution hub is thinkorswim.** I run a
custom thinkscript indicator suite there: squeeze/momentum studies,
price-channel breakout arrow systems (close-above-high-of-low-bar style),
colored-bar trend systems, relative-volume and expected-move studies. My
discretionary entries and exits are taken off these TOS charts. Factor
this in everywhere: which ORATS/SpotGamma/UW capabilities COMPLEMENT a
TOS-indicator-driven workflow (vol context, dealer levels, flow
confirmation that my charts cannot show) vs which merely DUPLICATE what
TOS + my studies already give me (scanners, basic charting, standard
greeks). Where a product has TOS integration or exportable
levels/watchlists that can feed TOS, flag it.

**3. Design my trading desk.** Given: thinkorswim + my indicator suite
(execution + charts), my existing ORATS historical data, and whichever of
ORATS live/tools/agents + SpotGamma + UW you end up recommending —
produce a concrete desk-setup recommendation:

- **Layout**: what lives on which screen (assume 2-4 monitors — give a
  2-monitor minimum and a 4-monitor ideal): TOS charts/DOM, vol-context
  panel, dealer-levels panel, flow tape, alerting.
- **Daily workflow by session phase**: pre-market prep (what I check, in
  what order, from which tool), intraday monitoring for my
  weekly-to-monthly credit-spread book, the separate 0DTE routine
  (which intraday levels/flows matter and from which source), and
  end-of-day review/journaling.
- **Role assignment**: one sentence per tool — what it is THE authority
  for on my desk, so nothing overlaps ambiguously (e.g. "SpotGamma owns
  index dealer levels; TOS owns entry timing; ORATS owns vol
  fairness/edge context; UW owns flow confirmation" — validate or
  correct this split against what you actually find).
- **Alerting architecture**: which tool pushes alerts for what, so I am
  not drowning in three overlapping alert streams.
- **The subscription bottom line**: the minimal stack that covers the
  desk without redundancy, with monthly cost; then the "fully loaded"
  stack and what the extra spend actually buys in the daily workflow.
