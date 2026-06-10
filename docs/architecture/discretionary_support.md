# Discretionary-Support Branch — Charter (LOCK-034 D7/D8)

> **RULE.** OptionsRR's second chartered product (alongside the autonomous fund pipeline):
> tooling that supports the operator's own discretionary trading. Established by LOCK-034.

## Why this exists

The operator traded these systems discretionarily before OptionsRR existed. The fund
pipeline tests them statistically; this branch keeps them USABLE by a human in real time —
same data, same indicators, same structure policy, human finger on the trigger.

## Components

### 1. Dashboard — SpotGamma / Unusual Whales hybrid

Positioning context for the session: GEX by strike and expiry, call/put walls, zero-gamma
flip, max pain, net premium tide. Seeded from the existing SPX 0DTE gamma dashboard
artifact. UW panels are capture-dependent (live when the subscription resumes); ORATS- and
Massive-derived approximations fill in where possible until then.

### 2. Scanner — the systems, screened live

The LOCK-034 D2 system primaries evaluated across the chain universe + operator watchlist:
squeeze state (incl. `ideal_squeeze`), True Momentum TotalScore, MOMO state, RAF
Ready/Aim/arrow, channel-% (21d/252d), Quant-Pivot proximity (W/M/Q). Every value comes
from the same clean-room, look-ahead-free indicator layer the fund backtests with — the
scanner can never show a number the research stack cannot reproduce.

### 3. Trade card — recommendation, not execution

For any scanner hit: the source system's checklist auto-evaluated line by line, plus a
recommended trade from the D3 structure policy — IV-conditioned structure (debit vs
credit), strike deltas, DTE, entry ladder for the zone, exits (ATR targets or
80%-max-profit buyback, expiry-week rules), and a sizing suggestion.

### 4. Alpha mining (shared with the fund — LOCK-034 D8)

The mining grids that feed the fund's research loop also surface ranked candidates to the
operator's watchlist. Same BH-FDR discipline, same cemetery awareness — a discretionary
idea sourced from mining inherits the statistical hygiene of the fund.

## Hard boundary — RULE

Recommendations only. This branch:

- is **read-only** against the lakes and the indicator layer;
- has **no order entry** and **no broker credentials** (neither tastytrade nor Alpaca);
- has **no write path** into `models/registry.yaml`, the research loop's dispositions, the
  cemetery, or the trial manifest;
- shares code with the fund only through the same legal interfaces every consumer uses.

The operator executes discretionary trades in their own brokerage, by hand. Nothing in
this branch can place, modify, or cancel an order anywhere.
