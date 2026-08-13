# EXIT-TIER WALKTHROUGH — closing canary-spy-vertical-01 (prepped 2026-08-13, SESSION-28)

**For the operator.** The add.18 §4 ruling: the live canary CLOSES via the
exit tier THIS WEEK — the round trip is the second operational milestone and
puts the fund flat, which is the migration Phase 3 cutover gate
(flat-and-reconciled + operator word; laptop bootout FIRST). This memo is the
walkthrough; every number in it that becomes an order field is an
`<OPERATOR-SETS>` blank (LOCK-040 §D6.1).

**Position open:** SPY 2026-09-11 put credit vertical — SHORT 722P / LONG
717P, 1 lot, entered at net credit 0.15 (filled 2026-08-13 12:51:56 ET,
penny-reconciled). Closing = the mirror package: buy back the 722P, sell the
717P, for a net DEBIT.

## 1. How the exit tier works (verified against source this session)

- Exits are OrderSpec JSON files in
  `src/optionsr/agents/broker/exit_queue/` (the `--exit-queue` default,
  `run_paper_cycle.py:90`), one order per file. On the next cycle they are
  parsed, routed FIRST in the ladder (`run_paper_cycle.py:675`), and drained
  atomically to `exit_queue/processed/`.
- Exit orders carry strategy label `__exit__` (`run_paper_cycle.py:110`),
  skip L2 sizing (pre-sized: the file's quantities ARE the size), still pass
  the L3 risk review, and route under tier `exit` (`_ROUTABLE_TIERS`,
  `run_paper_cycle.py:99`).
- A malformed exit file gets an `.error.txt` sibling and does NOT route; a
  parsed-but-unmovable file stays put and re-parses next cycle (broker-layer
  idempotency dedupes).

## 2. The exit spec to stage

**SIGN CONVENTION (load-bearing — `alpaca_adapter.py:162-168`):**
`OrderSpec.limit_price` follows the tastytrade convention: **negative =
debit (you pay), positive = credit (you receive)**. The entry was `"0.15"`
(credit). The exit is a debit → the limit_price is **NEGATIVE**. The adapter
sends `abs()` to Alpaca with the leg sides encoding direction, so the sign
lives in OUR records (risk/max-loss/TCA) — get it right.

Stage as e.g. `src/optionsr/agents/broker/exit_queue/close_canary_spy_722_717.json`:

```json
{
  "legs": [
    {"occ_symbol": "SPY   260911P00722000", "action": "BUY_TO_CLOSE",  "quantity": 1},
    {"occ_symbol": "SPY   260911P00717000", "action": "SELL_TO_CLOSE", "quantity": 1}
  ],
  "order_type": "LIMIT",
  "time_in_force": "DAY",
  "limit_price": "<OPERATOR-SETS: negative net debit, e.g. \"-0.NN\">"
}
```

(OCC symbols verbatim from the filled entry intent —
`optionsr_logs/runtime/strategies/canary-spy-vertical-01/intents/2026-08-13.jsonl`;
note the exact 3-space padding in `SPY   `.)

Price the debit off live quotes at route time (operator act — the Alpaca
dashboard's quote for the 722/717 spread, or the route-morning
options-snapshots curl; NOTE `verify_quotes.py` is the tastytrade PROD
DXLink smoke, not an Alpaca chain tool). The spread's net mid is the
reference; you choose the limit. A marketable exit debit fills the sim
instantly, as the entry did.

## 3. Route-day discipline (the SESSION-27 lessons, verbatim)

1. Run from the MAIN checkout, not a worktree.
2. **NEVER through the `!`-prefix shell — it has a 2-minute timeout** and
   killed the entry route mid-fill-drain. Run detached or with a terminal
   timeout comfortably exceeding `--fill-wait` semantics (the drain's hard
   deadline is 10x `--fill-wait`, `run_paper_cycle.py:343`).
3. `python -u` so the tee'd capture actually flushes.
4. Same invocation shape as route day, e.g.:

```
cd /Users/charleslyding/Documents/Projects/optionsrr
.venv/bin/python -u scripts/broker/run_paper_cycle.py --route --fill-wait 60 \
  2>&1 | tee optionsr_logs/runtime/exit_capture_$(date +%F).txt
```

(Shape only — use YOUR route-day invocation per
`memos/ROUTE_DAY_RUNBOOK_2026-07-31.md`; the exit file is picked up
automatically — exits route before any staged intent, and nothing needs
staging this time. The shadow launchd job stays booted out per add.18, so
nothing else touches the queue.)

5. If the process dies after ack (the entry-day incident): **no blind
   retry** — check the venue dashboard first, then `--reconcile` banks any
   fills that landed. The exit file will already be in `processed/` (drained
   at parse), so a re-run does not double-route; reconcile is the backstop.

## 4. Post-fill verification (the §4.3 pattern, exit edition)

1. Order row `filled` for the exit order id; **2 per-leg fill rows**; 2
   pre-submit arrival-quote rows; activity-log submit/ack same order id.
2. Penny-reconcile: parent net debit == leg buy − leg sell; cash delta ==
   −(debit × 100) − venue fees (mleg leg prices are NET-ALLOCATIONS — judge
   the NET, not the legs, per the TCA first-contact fact).
3. Venue position: FLAT (both legs zero).
4. TCA: `scripts/broker/tca_report.py` — the exit fill lands in the standing
   report; slippage sign for a debit close is arrival_net_mid − realized
   (the dual-review-fixed convention).
5. Round trip P&L of record: entry credit − exit debit − fees, on 1 spread.

## 5. After the round trip

Flat-and-reconciled is then TRUE → the cutover gate is satisfied. On your
word: migration Phase 3 per `MIGRATION_RUNBOOK_2026-08-07.md` — laptop
launchd bootout FIRST, claude-mem worker quiesced, `state.db` rides the
drive quiesced (it is gitignored — the drive copy is the fund's only fill
ledger), drive ejected carrying everything.
