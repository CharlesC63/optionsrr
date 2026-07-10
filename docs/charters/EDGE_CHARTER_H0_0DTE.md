# Edge Charter — Book H0 (0DTE / intraday) — v1.1, 2026-07-10
<!-- Renamed from docs/zero_dte/EDGE_RESEARCH_CHARTER.md (QuantArmyCharter §4).
     Read with EDGE_CHARTER_SHARED.md — the constitutional sections that used
     to live here ("The rule that changes", "What does NOT change") are now
     the SHARED charter; the sections below are the H0-specific residue.
     BOOK STATUS: data-blocked (intraday capture pending) — the Quant Runner
     does not round-robin H0 until its data lands. -->

# (v1.0 body, 2026-06-08 — kept verbatim below for provenance)

**Operator directive (2026-06-08):** "start fresh with edge research rather than an
amalgamation of tos indicators." This charter governs the fresh track.

## The rule that changes

Every campaign prereg MUST open with a **mechanism statement**: (1) the economic
mechanism in one paragraph, (2) **who is on the losing side** of the trade and why
they transact anyway (hedging, mandate, anchoring, liquidity demand), (3) why the
edge should **persist** rather than be arbitraged away, (4) the falsifiable
prediction. No mechanism statement → no campaign. Indicator nostalgia is not a
mechanism. (Supporting evidence: across 1,160 indicator cells in campaigns #110/#112,
the sole survivor — KDE support — is the only trigger that encodes a structural
mechanism: transaction-density levels. The oscillators died.)

## What does NOT change

Prereg-first (committed before engine code), bounded grids with every cell counted,
LOCK-027 gates via `lib/afml/gates.py` only (CI tripwire enforces), drift-null
binomial + BH-FDR + minBTL/UNDERPOWERED semantics, honest √(events/yr) annualization,
`net_stopfill` for delta-1 gates, cemetery check before every prereg
(`data/cemetery.parquet`), trial manifest +1 per campaign, one campaign at a time,
FAIL is a publishable answer, **mandatory OOS confirmation window disjoint from
discovery** for any Stage-A survivor (the #113 lesson, now structural).

## Ranked mechanism backlog (one campaign each, in order)

1. **Structural levels** (campaign #5, handoff written) — first-touch behavior at
   prior-day H/L/C, opening-range bounds, VWAP, whole-dollar levels. Mechanism:
   limit-order and stop clustering at salient reference prices; anchored traders
   provide predictable supply/demand on first interaction. Loser: stop-out flow and
   late breakout chasers. Data: SPY 1m 2017→2026 (powered). Validated cousin: KDE.
2. **Opening gap / overnight dynamics** — gap continuation vs fade conditional on
   gap size percentile, overnight range, prior-day close location in range.
   Mechanism: overnight-positioned holders rebalance at the open; constrained
   institutions execute at/after the open regardless of price. Data: ready (9y).
3. **Dealer gamma conditioning** — DAMPENING/AMPLIFYING regime as a *conditioner*
   (trend-day base rates, hold-time scaling), not an entry. Mechanism: dealer
   hedging flow is mechanical and sign-predictable given positioning. **Data
   preflight required:** does UW serve historical greek exposure by date with
   enough depth? If not, forward capture (started 2026-06-04) must accumulate
   ≥6 months before any study is powered. Loser: nobody (dealers hedge to
   mandate) — which is exactly why it can persist.
4. **Intraday VRP / theta harvesting** — 0DTE premium selling paced by IV-vs-RV
   intraday. Mechanism: structural demand for same-day convexity (hedgers, lottery
   buyers) overprices short-dated optionality. Hardest: needs ORATS intraday data
   + an expression that survives the LOCK-027 cost model (campaign #110's failure
   mode). Run last, with the most caution.

## Disposition of the indicator track

- The 21-family/322-sub-part inventory (`docs/indicators/META_LABEL_FEATURE_CATALOG.md`)
  is **feature-shelf only**: meta-label candidates on frozen entry streams (LOCK-017
  pattern). No sub-part may become an entry trigger without a mechanism statement.
- The near-miss OOS re-adjudication (campaign #4) runs once, closes the
  false-negative question, and ends the indicator track either way. Any survivor
  joins KDE as a frozen entry stream; failures go to the cemetery.
- The discretionary playbook + three-layer bundle stand unchanged — they are the
  trading layer, not the research layer.

## Capacity sanity bound (applies to every family)

Target trade: ≥10 SPX pts within 5–60 min. Any mechanism whose conditional MFE
distribution cannot plausibly reach that (per #114's regime feasibility table:
LOW-vol 26% → HIGH-vol 58% base rates at 10 min) must declare a regime restriction
in the prereg, not discover one post hoc.
