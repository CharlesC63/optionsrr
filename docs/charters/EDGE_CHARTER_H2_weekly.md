# Edge Charter — Book H2 (weekly holds) — v1.0, 2026-07-10

Read with `EDGE_CHARTER_SHARED.md` (constitutional; binds this book). This
file adds ONLY what is H2-specific. Roster context (LOCK-034 D1, fixed):
Weekly-Wires-L1L2, RAF-full, Dip-Buy — all RESEARCH. A quant does not modify
rosters — it researches edges whose holding period belongs to this book.

## Book identity

- **Holding period:** entry this week, exit within 5–10 trading days.
- **Decision cadence:** EOD; weekly rebalance rhythm is natural.
- **Mechanism families that fit:** weekly flow rhythms (option expiry
  cycles, rebalancing), dip-buying against forced sellers, multi-day trend
  continuation with volatility conditioning, weekly premium capture.

## Structures + expiry guidance

- Premium: credit verticals / iron_condor with 7–17 DTE (the weekly cycle);
  entry credit at crossed spread; per-strike liquidity gate at all legs.
- Directional: debit verticals / long options 7–21 DTE; declare
  target_dte_low/high explicitly in the spec.
- System-score conditioning: the H2 primaries (weekly_wires, raf_full) expose
  `system:` datasets through the lake seam — legal confirmation features,
  never gate substitutes.

## Powered-sample guidance

Weekly events: target ≥ 120 events per grid cell across discovery. Cost
sensitivity matters more here than H1 — the cost grid in the memo's empirics
must show the edge survives 2× the base cost assumption.

## H2 anti-patterns (auto-reject territory)

- IV-rank one-liners with no mechanism (who loses, why it persists).
- Premium selling whose losers concentrate in single gap events (show the
  tail: the memo must include the drawdown + per-event distribution).
- Weekly signals that are secretly monthly (exit-time distribution must
  center in the 5–10 day band).
