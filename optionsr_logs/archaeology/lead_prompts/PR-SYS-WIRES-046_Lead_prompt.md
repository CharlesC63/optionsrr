# PR-SYS-WIRES-046 — Weekly-Wires-L1L2 system sleeve (H2)

**Branch:** `pr/sys-wires-046` off `main` (must include #151 IND-GAPS-040, SYS-CORE-042,
#155 SIM-DV-FIX, and #156 GATE-GRID-045 — verify all four). Open as PR vs `main`. Do not
self-merge. **Template:** PR-SYS-SQUEEZE-043 (#154) — copy its conventions exactly
(score-frame module shape, truncation suite with planted-look-ahead, etch + manifest pin,
registry/backlog wiring, supervised-smoke reporting). Quants scope. Lake-only.
**Source system:** JC Weekly Wires deck (March 2022, on file; import-audit Part 2 row).

## Hard rules
Same as SYS-SQUEEZE-043, plus the two lessons from #155/#156:
- **Grid from day one:** `trigger_threshold_grid: [50, 55, 60, 65, 70]` (never a bare
  threshold), and verify the prereg records the grid correctly (the #156 fix).
- **Reachability test (mandatory):** a constructive fixture encoding a textbook deck
  setup (above weekly 21 EMA, first touch of an untested weekly L2 within 0.3 ATR) MUST
  score ≥ 75 (> max grid cell). A score that cannot reach its own grid is the
  threshold-70 bug reborn — the test makes it impossible.
- Components must not structurally anti-correlate (the squeeze failure mode): the three
  components below are simultaneously satisfiable by construction (trend + level test +
  first-touch happen on the same day in the deck's own examples).

## The system (pre-registered — implement, don't optimize)

### Score components (daily, per ticker, long-side / put-credit only in v1)
1. **trend_qual (weight 0.30):** close above the WEEKLY 21 EMA → 1.0, else 0. Weekly EMA
   computed causally (completed-prior-weeks + running week, the QuantPivots/TM cadence
   conventions; reuse primitives, never re-derive).
2. **level_proximity (weight 0.45):** distance of the session LOW to the NEAREST support
   level among {weekly L1, weekly L2, monthly L1, monthly L2} (QuantPivots, the new
   MONTH period from #151): `max(0, 1 − dist/ATR14)`. Below-the-level days (low under
   support by > 0.25·ATR) score 0 (a broken level is not a test).
3. **first_test (weight 0.25):** 1.0 if this is the FIRST touch of that level within its
   period (no prior session low within 0.5·ATR of it this week/month); 0.5 for the second
   touch; 0 beyond (the deck: "initial tests" — strong trends hold L1; flushes reach L2).

`system_score = 100·Σ(wᵢ·cᵢ)`.

### Spec.yaml
`system_id: weekly_wires` · `book: H2` · `dataset: system:weekly_wires` ·
`trigger_column: system_score` · `trigger_threshold_grid: [50,55,60,65,70]` · universe:
22-ETF chain universe · `expected_events_per_year: 30–120` · structures: primary
`put_credit_vertical` (deck: sell the put spread at the level test; short Δ30 / long Δ15,
DTE 7–14 band — pass via the configurable-sim params), alternate `long_call` ·
exit_policy: documented from the deck (GTC buyback at 80% max profit; out by Wednesday of
expiry week; never hold to expiration) with the honest note that v1 uses the sim's
built-in semantics and the management rules are trader-agent scope (LOCK-034 D6).

### Mechanism statement (refine, don't replace)
Completed-period statistical levels (L1/L2) are focal points: dip-buyers, systematic
rebalancers, and market-maker inventory mean-reversion supply bounce demand at first
tests, while short-dated put premium is bid by hedgers paying up for protection exactly
there. Selling the put spread at the first test monetizes that fear premium with defined
risk. Losing side: protection buyers under drawdown pressure and late capitulating
sellers — both transacting for constraint, not expectancy. Persists because level-test
fear recurs every period and bearing the residual gap risk requires capital and stomach.
Falsifiable: across ≥30 first-test events, post-cost mean P&L ≤ 0, or indistinguishable
from random-day same-structure entries, falsifies it.

## Deliverables, tests, smoke, acceptance
Identical structure to SYS-SQUEEZE-043 (#154) plus: the reachability test; per-cell smoke
table verbatim (the #156 reporting format); UNDERPOWERED/FAIL acceptable, surprising
ADVANCE → Board scrutiny; PROGRESS.md section. Out of scope: RAF (next PR), call-side
mirror, threshold changes outside the grid, meta-labeler, mining, dashboard.

**End of PR-SYS-WIRES-046 handoff.**
