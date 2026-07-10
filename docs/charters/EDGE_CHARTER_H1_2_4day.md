# Edge Charter — Book H1 (2–4 day holds) — v1.0, 2026-07-10

Read with `EDGE_CHARTER_SHARED.md` (constitutional; binds this book). This
file adds ONLY what is H1-specific. Roster context (LOCK-034 D1, fixed):
Layups, RAF-fast, Mean-Reversion (RESEARCH); Monster-MOMO (blocked-on-source).
A quant does NOT modify rosters — it researches edges whose holding period
belongs to this book.

## Book identity

- **Holding period:** entry today, exit within 2–4 trading days.
- **Decision cadence:** EOD signals on daily bars + EOD chains; no intraday
  data dependency (H0 owns intraday).
- **Mechanism families that fit:** short-horizon continuation/momentum
  ignition, post-move mean reversion, gap dynamics resolved over days,
  short-dated premium responses to event-adjacent IV.

## Structures + expiry guidance

- Directional: long_call / long_put / debit verticals — target the NEAREST
  expiry with DTE ≥ the intended hold (typically 3–10 DTE) so the engine's
  hold-to-expiry settlement approximates the book's horizon; declare
  target_dte_low/high in the spec explicitly.
- Premium: credit verticals / iron_condor are permitted but must justify why
  a 2–4 day horizon captures the premium (weeklies: 3–7 DTE) and pass the
  per-strike liquidity gate at every leg.
- Equity delta-1 expressions gate on `net_stopfill` (SHARED invariants).

## Powered-sample guidance

2–4 day events on a liquid_priced universe are plentiful: target ≥ 200 events
per grid cell across the discovery window before submitting; UNDERPOWERED
parking is honest but wasteful when avoidable ex ante.

## H1 anti-patterns (auto-reject territory)

- Signals whose information content decays intraday (belongs to H0).
- Holding-period drift: a "2–4 day" memo whose exits cluster at 15+ days.
- Earnings-adjacent triggers without an explicit earnings-exclusion rule
  (earnings-aware features are banned in v1 per LOCK-045 OD-A).
