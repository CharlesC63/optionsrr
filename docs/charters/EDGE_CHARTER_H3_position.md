# Edge Charter — Book H3 (position, 2–8 weeks) — v1.0, 2026-07-10

Read with `EDGE_CHARTER_SHARED.md` (constitutional; binds this book). This
file adds ONLY what is H3-specific. Roster context (LOCK-034 D1, fixed):
Squeeze-Ultra, True-Momentum, VRP-Condors, Trend-Continuation + Macro-Overlay
— all RESEARCH. **VRP-Condors carries the EDGE-01 cemetery moratorium until
2027-05-27**: any H3 premium-selling memo MUST run `cemetery.search` and
explicitly acknowledge EDGE-01 with a material difference, or it will be
rejected at submission.

## Book identity

- **Holding period:** 2–8 weeks.
- **Decision cadence:** EOD; entries are infrequent and deliberate.
- **Mechanism families that fit:** volatility risk premium at the monthly
  horizon, squeeze/compression breakouts, position-trade trend continuation,
  macro-conditioned exposure.

## Structures + expiry guidance

- **Iron condors are the signature H3 structure**: 25–45 DTE (closest-to-30
  default), 16Δ wings / 30Δ shorts, entry credit at crossed spread, settle at
  expiry on the RAW underlying close. The engine skips events with no
  eligible expiry, crossed wings, non-positive credit, or missing quotes —
  skips are honest sample loss, report them.
- Directional: debit verticals / long options 25–60 DTE.
- Per-strike liquidity gate at ALL FOUR condor legs is non-negotiable: a
  single-name condor result that fills at fantasy prices is an artifact, not
  an edge.

## Powered-sample guidance

Monthly-horizon events are scarce: a 2022→current discovery window across
the liquid_priced universe (hundreds to thousands of names) is the power
source — single-ticker H3 memos are near-certainly UNDERPOWERED. Target
≥ 60 events per grid cell; expect UNDERPOWERED parking when narrower.

## H3 anti-patterns (auto-reject territory)

- Re-proposing EDGE-01 (short IV-forecast reversion premium) without a
  material mechanism difference — moratorium until 2027-05-27.
- Condor memos with no per-leg liquidity evidence.
- "Position trades" that are secretly buy-and-hold beta (the memo's
  is/oos coherence + per-ticker attribution must show edge, not market).
- Early-assignment-blind short premium on hard-to-borrow or dividend-heavy
  single names without documenting the settlement-model bias (SHARED data
  reality).
