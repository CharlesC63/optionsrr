# WRDS Data-Discovery Prompt for Claude Cowork (drafted 2026-08-05)

Paste everything below the line into Cowork. Context baked in: the verified
gap list from the 2026-08-04 data-gap verification (PROGRESS addendum 23),
the coverage registry, and the LOCK-048 ingress rules. The prompt is
self-contained — the Cowork agent needs no repo access.

---

I have institutional access to WRDS (Wharton Research Data Services,
wrds-www.wharton.upenn.edu) through UPenn. I run a quantitative options
research platform and I want a rigorous, cited catalog of which WRDS
datasets could fill my specific data gaps or add high-value coverage.
Browse the WRDS website (dataset catalog, product pages, variable
descriptions, coverage/update pages) and produce the deliverable described
at the end. Do not just list products — verify each claim about coverage,
granularity, and update frequency against the actual WRDS product pages,
and cite the page you got it from.

## What I already have (do not shop for these)

- US equity options chains with quotes, greeks, and smoothed IV per strike:
  2007-01-03 → 2026-06-24, ~12,000 underliers (ORATS SMV strikes bulk).
- A derived implied-vol surface dataset on that same window (ATM IV by
  tenor, term slope, skew, IV percentile) — in final derivation now.
- US equity daily + minute bars: 2016-07 → 2026-07 (vendor floor at
  2016-07; nothing intraday before that).
- Realized-vol columns (5/10/20/60-day close-to-close, Yang-Zhang,
  Garman-Klass) derived from my own bars.
- CBOE index level series (VIX family) mirrored.
- Risk-free/financing curves adequate for options pricing on my window.

## My concrete gaps — the priority shopping list

For each, tell me whether a WRDS product genuinely covers it, and how well:

1. **Options data second source / extension (HIGHEST VALUE).** Does my
   access tier include OptionMetrics IvyDB US? If so: exact coverage window
   (their start is ~1996 — pre-dating my 2007 floor by a decade), the
   surface/volatility files vs raw option prices, historical greeks/IV
   methodology, update lag, and whether standardized/interpolated vol
   surfaces (by delta and tenor) are included. Use cases, in order:
   (a) independent cross-validation of my derived IV surface (a second
   source to audit against), (b) extending option-implied features back to
   1996-2007, (c) forward IV/term-structure aggregates I currently lack
   (my "summaries"/"monies-forecast"-shaped gap: ATM-forward vols, term
   structure aggregates, earnings-adjusted IV if any).
2. **Pre-2016 intraday equity data.** My minute bars start 2016-07. Does my
   tier include NYSE TAQ (daily TAQ or monthly TAQ)? Coverage start,
   granularity (trades, NBBO quotes), and the practical extraction path
   for building minute bars or intraday realized-vol/volume profiles for
   ~20-100 large-cap names, 2007-2016.
3. **Survivorship-clean daily prices pre-2016 + corporate actions.** CRSP
   daily stock file: coverage, delisting returns, split/dividend
   adjustment factors. Use: extending my daily-bar-derived features
   (realized vol, channels) to 2007-2016 with proper survivorship
   handling, and auditing my current vendor's adjustment factors.
4. **Earnings dates and estimates.** IBES (announcement dates, surprise
   measures) and/or Compustat quarterly: precise historical earnings
   ANNOUNCEMENT timestamps (date + before/after market flag) 2007-present.
   Use: earnings-aware event filters for options strategies (my IV
   features spike around earnings and I currently cannot condition on
   announcement proximity).
5. **Short interest / securities lending.** Markit securities lending
   (borrow fees, utilization) or exchange short interest via
   Compustat/supplemental: coverage and lag. Use: cross-validating the
   borrow-rate columns in my derived surface and hard-to-borrow flags.
6. **Index/ETF constituents and weights over time.** CRSP index files,
   S&P index constituents (via Compustat): point-in-time membership. Use:
   defining honest historical universes (my current universe is
   liquidity-screened per-day, but point-in-time index membership would
   let me build benchmark-relative screens without lookahead).
7. **Anything options-adjacent I have not named**: options volume/open
   interest aggregates by underlier, put-call ratios, exchange-level
   options statistics, VIX futures term structure, SPX/index options
   history distinct from equity options. Flag what exists and its window.

## Constraints that shape what is useful

- My research pipeline ingests data ONLY via bulk operator-run downloads
  into a data lake (no live API calls on the research path). So for each
  dataset, note the bulk access paths: web query forms, the WRDS cloud
  (JupyterHub/wrds-py python package), PostgreSQL direct access, or FTP,
  and any row/size download limits per query.
- **License and permitted-use check (IMPORTANT — do this per dataset):**
  my access is university-affiliated. For each recommended dataset, find
  and quote the WRDS/vendor terms on PERMITTED USE — academic/research vs
  commercial restrictions, redistribution rules, and whether derived-data
  storage outside WRDS is allowed. Put this in its own column; I need it
  to judge what I may actually use for a live trading project vs
  research-only exploration. If the terms page requires login context,
  note where I should look.
- Point-in-time honesty matters more than breadth: for every dataset,
  note whether it is point-in-time/survivorship-clean or subject to
  restatement/backfill.

## Deliverable

A single markdown report:
1. **Summary table** — one row per recommended dataset: WRDS product name,
   vendor, what it contains (one line), coverage window, update
   frequency/lag, which of my gaps (1-7) it addresses, access path for
   bulk export, license/permitted-use class, point-in-time status, and a
   0-3 priority score for my use case.
2. **Per-dataset notes** — a short paragraph each: what exactly I would
   pull (file/table names and key variables if the product page lists
   them), any known quirks WRDS documents (e.g., IvyDB volume fields,
   TAQ symbol mapping), and the citation (URL) for every factual claim.
3. **Gap verdicts** — for each of my 7 gaps: COVERED / PARTIALLY COVERED /
   NOT COVERED by my probable access tier, with the best candidate named.
4. **What I did not check** — anything you could not verify without
   deeper login access, listed explicitly so I can follow up.

Check my actual subscription scope first (the WRDS "Your Subscriptions" or
equivalent page after I log in) rather than assuming — many products
(OptionMetrics, TAQ, Markit) are separately licensed and not every
university subscribes. If a product I would want is NOT in my tier, still
list it in a separate "worth requesting" section with what it would add.

---

## PART 2 — FULL-CATALOG SWEEP (added 2026-08-05, operator directive:
"keep searching for everything that we can use")

Paste-ready follow-up for the same Cowork session (works standalone too —
it recaps context). This goes beyond gap-filling into complete opportunity
discovery.

---

Beyond my specific gaps, I now want a COMPLETE sweep of the WRDS catalog
for anything a US equity-options quant fund could use. Walk the entire
WRDS product catalog systematically — every category, every vendor — and
evaluate each product against the use classes below. Be exhaustive: I
would rather see a long report with honest "skip" verdicts than miss
something valuable.

Context recap if needed: I trade US equity options systematically; I have
ORATS options chains 2007-2026, derived IV surfaces, US bars 2016+,
realized vol, VIX levels. My machine-learning stack has (a) primary
trigger signals, (b) a confirmation/meta-labeling layer that consumes
feature columns, (c) regime models (HMM-style) consuming macro/market
state vectors. Data enters my lake only via bulk operator downloads.

## Use classes — score every product 0-3 against each

- **A. Confirmation features**: columns that could feed a meta-labeling
  layer (anything daily-frequency, point-in-time, broad-coverage).
- **B. Regime inputs**: macro, credit, rates, flows, dispersion,
  sentiment — market-state variables for regime classification.
- **C. Universe construction**: point-in-time membership, listings,
  identifiers, survivorship handling.
- **D. Validation second-sources**: independent data to audit my existing
  vendors (options quotes/IV, bars, borrow rates, adjustment factors).
- **E. Event conditioning**: earnings timestamps, macro release
  calendars, corporate actions, expiration/settlement calendars, M&A,
  index rebalances — anything that timestamps events my strategies
  should condition on or avoid.
- **F. Execution/cost research**: microstructure, spreads, depth,
  options exchange stats — anything that could calibrate my cost and
  slippage models with real measurements.
- **G. History extension**: anything pushing my usable feature history
  before 2016 (intraday) or 2007 (options).

## Categories to walk (do not skip any; add ones I missed)

1. Options & volatility (OptionMetrics variants, CBOE products, vol
   indices, VIX futures).
2. Equity prices & microstructure (CRSP, TAQ family, intraday
   indicators, auction/imbalance data if any).
3. Futures & commodities (CME/ICE — especially VIX futures term
   structure, index futures).
4. Fixed income & rates (TRACE, CRSP treasuries, yield curves, credit
   spreads — regime gold).
5. Macro & economic (point-in-time/vintage macro series, Fed data,
   recession indicators — flag anything VINTAGE/ALFRED-style, since
   point-in-time macro is rare and valuable).
6. News & sentiment (RavenPack or similar news analytics, social
   sentiment products).
7. Events & calendars (Wall Street Horizon or similar corporate event
   calendars, IBES announcement data, index-rebalance histories).
8. Ownership & flows (13F institutional holdings, insider transactions,
   mutual-fund/ETF holdings and flows, short interest).
9. Analyst research (IBES estimates/revisions/recommendations detail).
10. Corporate filings & text (SEC Analytics Suite, 8-K item extraction,
    earnings-call transcripts if licensed).
11. Corporate actions & events (M&A/SDC, spinoffs, bankruptcies,
    delistings).
12. Linking & identifier plumbing (CRSP-Compustat link, OptionMetrics
    linking tables, historical ticker/CUSIP maps — CRITICAL: note
    exactly which linking suites my tier includes, because joining
    options data to fundamentals correctly over 20 years is where
    projects die).
13. Anything else in the catalog I have not named — walk it all.

## Same constraints as before, per product

Bulk-export path; license/permitted-use quote (academic vs commercial —
own column); point-in-time vs restated; coverage window + update lag;
citation URL for every claim.

## Deliverable — extend the earlier report (or produce standalone)

1. **Master inventory table**: every product examined — even skips — with
   the seven use-class scores (A-G), license class, PIT status, priority.
2. **Top 15 by expected value to me**, ranked, each with a one-paragraph
   "what I would actually build with this."
3. **Skip list with reasons** (one line each) — so I know the sweep was
   exhaustive, not selective.
4. **Subscription-tier reality check**: which of the top 15 are IN my
   current access vs "worth requesting from the WRDS rep."
5. **Unchecked list**: anything you could not verify.
