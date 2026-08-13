# THE FIRST HONEST PAPER FILL — evidence bundle (2026-08-13)

LOCK-052 D5 rung 3; the charter's success criterion. All numbers below are
the alpaca_paper_sim venue population (simulator fills, never market
calibration).

## The order
- broker_order_id: a5e4a9e1-717d-4208-a508-39cfc7b10fc8
- strategy: canary-spy-vertical-01 (sole canary allowlist entry)
- structure: SPY 2026-09-11 put credit vertical, SELL 722P / BUY 717P,
  1 lot, DAY LIMIT net credit 0.15 (operator-staged via chain mode:
  --otm-pct 0.07 --width 5 --spot 776.67; strikes + limit quote-derived)
- submitted ~16:50Z; venue ack status "received"; FILLED 16:51:56Z

## state.db (§4.3 four-part verification — ALL MET)
1. orders: a5e4a9e1... | canary-spy-vertical-01 | **filled**
2. fills (2, per-leg):
   - SPY 260911P00722000 SELL_TO_OPEN 1 @ **1.38**
   - SPY 260911P00717000 BUY_TO_OPEN  1 @ **1.23**
3. arrival_quotes: 2 rows (one per leg, captured BEFORE submit;
   venue=alpaca_paper_sim, tier=canary) — the TCA benchmark
4. activity log 2026-08-13: broker.risk.approved -> broker.get_option_chain
   -> broker.order_submit -> broker.order_ack (same order id);
   reconcile record: {"fill_rows": 2, "status": "filled", "clean": true}

## Penny reconciliation (venue dashboard vs ledger)
Parent mleg filled at net −0.15 (their credit sign) == child legs
1.38 − 1.23 = 0.15 == the staged limit. Positions: −1 722P / +1 717P.
Cash 10,000.00 + 15.00 credit − 0.05 venue friction = 10,014.95. Max loss
at settlement: 5.00 − 0.15 = $485/lot, inside the operator's $500 rung
(L3 per_trade_max_loss exercised and passed at route).

## First-contact vocabulary observed (G9 — now empirical)
- mleg order family: parent "2-Leg Order" (net limit, avg fill −0.15) +
  per-leg CHILD orders rendered "0-Leg Order" (sell 1.38 / buy 1.23) —
  children carry no legs array.
- Status sequence observed: received -> filled (via reconcile read).
- The route cycle's stdout is BLOCK-BUFFERED through pipes: the tee'd
  capture was empty when the shell's 2-min timeout killed the fill drain.
  The durable records (state.db + activity log + venue) carried
  everything; runbook follow-up: invoke --route with python -u and/or a
  timeout longer than fill-wait semantics, or run the drain detached.

## Incident (disclosed, harmless)
The operator's --route invocation was killed by the shell's 2-minute
timeout DURING the fill drain, after order_ack. No retry was issued
(§5 discipline); the venue was checked first (operator dashboard), then
--reconcile wrote the 2 fill rows. The kill cost only the stdout capture.
