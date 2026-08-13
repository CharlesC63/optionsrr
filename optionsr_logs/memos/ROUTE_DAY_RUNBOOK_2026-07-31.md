# ROUTE-DAY RUNBOOK — canary-spy-vertical-01 first `--route` (drafted 2026-07-31)

> **2026-08-09 (H1 review note):** run every route-day command from the
> MAIN checkout. The kill/halt flags now resolve against the RUNNING
> code's repo root (`repo:` form), so a `--route` invoked from a
> worktree would obey that worktree's KILL file, not the one this
> runbook's emergency-stop step writes.

**Audience:** the operator, on the morning of the day they decide to route the
first paper order. **Doctrine anchor:** LOCK-052 D5 priority 3 — the fill is an
operational test of the plumbing, not a scientific claim.

**Authority note (LOCK-040 §D6.1):** this memo was drafted by a session agent.
Every number in it that could become an OrderSpec field, a size, a risk limit,
or a wait parameter is a PROPOSAL or a citation of a value the operator already
committed; the operator types every value on route day. Every command below is
operator-run — `scripts/broker/**` is operator authority (the gap map §4,
`optionsr_logs/memos/PAPER_FILL_GAP_MAP_2026-07-31.md:85`), and no agent ran
any network-touching command while drafting this. Every file:line cited below
was re-read and verified against the working tree on 2026-07-31.

---

## 1. PRECONDITIONS CHECKLIST (morning of route day)

Work top to bottom. Every box is checkable without touching the network except
the credential-validity box, which is itself an operator network act.

### 1.1 Clock state — satisfied per YOUR judgment (nothing in code decides this)

- The "10 CLEAN shadow trading days" bar is plan-tier prose, not LOCK:
  "10 CLEAN shadow trading days (irreducible ≈2 calendar weeks,
  restart-on-unclean)" — `optionsr_logs/memos/COMPLETION_PLAN_2026-07-30_v2_audited.md:21-22`;
  restated in `optionsr_logs/memos/SESSION-24_HANDOFF_2026-07-30.md:44-45`.
- No code counts days, stores the streak, or blocks `--route` before 10/10:
  `--route` is a bare argparse flag (`scripts/broker/run_paper_cycle.py:362-366`)
  and the `"clean"` summary is stdout-only (`run_paper_cycle.py:679-688`).
  The recorded state as of drafting is 2/10 clean: one shadow line each in
  `optionsr_logs/runtime/shadow/2026-07-30.jsonl` (`cycle-20260730T072724`)
  and `optionsr_logs/runtime/shadow/2026-07-31.jsonl` (`cycle-20260731T044831`),
  both verified this session (1 record line each).
- [ ] You judge the shadow evidence sufficient (10/10, or an earlier route at
  your explicit discretion — the bar binds nothing).

### 1.2 KILL / HALT absent

- The L3 flag files are `optionsr_logs/runtime/KILL` and
  `optionsr_logs/runtime/HALT` (`config/runtime/risk_limits.yaml:25-26`). File
  PRESENT means L3 rejects every order; un-stat-able path fails closed; only
  the operator may create or clear them (`risk_limits.yaml:16-18`).
- Verified absent at drafting time (both `ls` calls returned "No such file or
  directory", 2026-07-31).
- Do NOT confuse these with `optionsr_logs/research/KILL` — that file exists,
  hard-pauses the RESEARCH loop only, and must not be touched (`CLAUDE.md`
  research-loop section). It does not gate routing.
- [ ] `ls optionsr_logs/runtime/KILL optionsr_logs/runtime/HALT` → both absent.

### 1.3 Credentials staged AND validated

- Mechanism: `ALPACA_PAPER_API_KEY` / `ALPACA_PAPER_API_SECRET`
  (`src/optionsr/agents/broker/config.py:56-59`), resolved per field as
  process env → explicit dotfile → `$CWD/.env` → repo-root `.env`
  (`config.py:190-203`). Any missing field fails loud with `BrokerAuthError`
  (`config.py:214-219`; `BrokerAuthError` is a `BrokerError` subclass,
  `src/optionsr/agents/broker/errors.py:24`). Never commit values
  (`config.py:1-14`).
- Staged-vs-valid distinction: keys present in the repo-root `.env` were
  confirmed by the gap map, but validity against Alpaca paper account
  PA3APD001RR1 has never been network-verified
  (`PAPER_FILL_GAP_MAP_2026-07-31.md:38-40`;
  `SESSION-24_HANDOFF_2026-07-30.md:37-39`).
- CAUTION: `scripts/broker/verify_sandbox.py` is a TASTYTRADE CERT probe
  ("api.cert.tastyworks.com", `scripts/broker/verify_sandbox.py:5`) — it does
  NOT validate Alpaca credentials. No Alpaca preflight script exists in
  `scripts/broker/` (directory listing verified 2026-07-31: only
  `run_paper_cycle.py`, `stage_canary_intents.py`, `verify_quotes.py`,
  `verify_sandbox.py`).
- Proposed operator-run validity check (auth headers per the adapter,
  `alpaca_adapter.py:492-495`; paper REST base `alpaca_adapter.py:56`):

      curl -s -H "APCA-API-KEY-ID: $ALPACA_PAPER_API_KEY" \
           -H "APCA-API-SECRET-KEY: $ALPACA_PAPER_API_SECRET" \
           https://paper-api.alpaca.markets/v2/account

  HTTP 200 with an account envelope = valid; 401/403 = fix credentials before
  routing. (Alternatively accept that the route run itself is first contact —
  but a dead key then wastes the route morning.)
- [ ] Keys resolve; [ ] validity confirmed against the paper venue.

### 1.4 Intent pricing operator-confirmed and staged FOR ROUTE DAY (D6.1 act)

- The standing 665/660 @ 0.35 parameters are SHADOW FIXTURES, explicitly not
  route-confirmed: "intent pricing parameters are shadow fixtures and will be
  operator-confirmed before the first --route day"
  (`optionsr_logs/runtime/canary/manifest_canary-spy-vertical-01.yaml:2-4`).
- "Every number that reaches an ``OrderSpec`` field is operator-supplied on
  the command line or mechanically derived from venue quotes — never
  model-chosen (LOCK-040 §D6.1)"
  (`scripts/broker/stage_canary_intents.py:20-22`). Two staging modes:
  explicit `--strikes NEAR,FAR --limit-price P` (hermetic) or
  `--otm-pct/--width/--spot` chain mode with mid-derived pricing
  (`stage_canary_intents.py:8-18`).
- The cycle loads intents from
  `optionsr_logs/runtime/strategies/<strategy_id>/intents/<day>.jsonl` where
  `<day>` is the cycle's `as_of` date
  (`src/optionsr/agents/broker/intent_strategy_loader.py:44-47,59-61`), and
  `as_of` defaults to now-UTC (`run_paper_cycle.py:397-399`). So the staged
  file's date must be the ROUTE DAY'S UTC DATE — stale prior-day intent files
  are silently invisible to the cycle (a no-intent strategy just contributes
  nothing, `intent_strategy_loader.py:47-48`).
- LAUNCHD OVERWRITE HAZARD (if `com.optionsrr.paper-shadow-cycle` is
  installed): the scheduled job re-stages the FIXTURE intents at 15:45 ET
  every weekday, and staging OVERWRITES the day's intent file by default
  (`stage_canary_intents.py:95-99,286`). If you stage confirmed route-day
  numbers before 15:45 and route after, the cycle would silently load the
  stale fixture instead — it clears L1's structural checks
  (`intent.py:515-550`). Disable the job for route day
  (`launchctl bootout gui/$(id -u)/com.optionsrr.paper-shadow-cycle`) and
  re-read the intent file contents IMMEDIATELY before invoking `--route`:
  `cat optionsr_logs/runtime/strategies/canary-spy-vertical-01/intents/$(date -u +%Y-%m-%d).jsonl`
- [ ] You typed today's strikes/expiration/limit into
  `stage_canary_intents.py` yourself, and the intents file for today's UTC
  date exists.
- [ ] If the launchd shadow job is installed: job booted out for the day, AND
  the intent file re-read immediately before `--route` shows YOUR numbers.

### 1.5 Canary allowlist entry unexpired

- `config/runtime/strategy_allowlist.yaml:27-33`: sole canary entry
  `canary-spy-vertical-01`, `max_package_quantity: 1`, `[SPY]`, `[vertical]`,
  `expires: "2026-09-15"` (line 33). L1 enforces expiry at intent time:
  an entry past its date is VOID and the intent is rejected
  (`src/optionsr/agents/broker/intent.py:521-524`; unexpired filter at
  `intent.py:217`). The `canary` tier is routable by this driver:
  `_ROUTABLE_TIERS = frozenset({"paper", "canary", "exit"})`
  (`run_paper_cycle.py:89`).
- Miss the 2026-09-15 window and the whole `promote.py --canary` +
  operator squash-merge ceremony repeats
  (`PAPER_FILL_GAP_MAP_2026-07-31.md:45-46`).
- [ ] Today ≤ 2026-09-15.

### 1.6 state.db baseline (informational — self-healing)

- Canonical location: `src/optionsr/agents/broker/state.db`
  (`src/optionsr/agents/broker/reconciliation.py:63-69`). The cycle
  auto-initialises/migrates it unconditionally before any order routes
  (`run_paper_cycle.py:420-428`). Verified at drafting: schema v2, 0 rows in
  orders/fills/arrival_quotes/balances/accounts (read-only sqlite query,
  2026-07-31) — so ANY row after the run is new evidence.
- [ ] Note the pre-run row counts (expected all 0).

---

## 2. THE INVOCATION

### 2.1 Run it DURING MARKET HOURS

The arrival-quote snapshot fails loud, before `place_order`, if any leg lacks
a chain entry or a quote: `BrokerError("no chain entry for leg …")` /
`BrokerError("no arrival quote for leg …")` (`run_paper_cycle.py:186-192`;
by design — "an order must not be placed without its arrival benchmark",
`run_paper_cycle.py:170-174`). The chain read is the v1beta1 options data
surface (`alpaca_adapter.py:58`). Both shadow runs to date executed off-hours
(07:27 UTC ≈ 03:27 ET and 04:48 UTC ≈ 00:48 ET, per the jsonl `as_of` fields
verified above), so the quoted-at-cycle-time dependency for far-OTM SPY
strikes has never once been observed satisfied
(`PAPER_FILL_GAP_MAP_2026-07-31.md:48-49,97`). Route during liquid RTH
(9:30–16:00 ET) — mid-morning is the conservative choice.

### 2.2 Set `--fill-wait` ABOVE ZERO — the mission target is a FILL

- Default is `0.0`, which SKIPS the fill drain entirely
  (`run_paper_cycle.py:387-392`; the drain only runs when
  `mode == "route" and placed and args.fill_wait > 0`,
  `run_paper_cycle.py:653-654`). With the default, the order can fill at the
  venue while `state.db` records zero fill rows — a placement, not the
  evidence the mission defines as success.
- Drain semantics: per-event timeout = `--fill-wait` seconds, hard overall
  deadline = 10 × `--fill-wait` (`run_paper_cycle.py:308-320`).
- The value is the operator's to choose (D6.1 framing: this memo proposes,
  you type it). For orientation only: N=30 gives a 5-minute ceiling; a
  marketable far-OTM credit vertical may still not fill inside any drain —
  see §5 triage for the fill-less-placement path.

### 2.3 The commands (operator-typed, from the repo root)

Handoff-canonical shape (`SESSION-24_HANDOFF_2026-07-30.md:46-52`), with the
route flag and a fill wait added, and stdout captured (see §2.4):

    # 1) Stage TODAY'S intent with YOUR confirmed numbers (hermetic shape,
    #    placeholders shown). NOTE: the pricing proposal's PRIMARY
    #    recommendation is chain mode (--otm-pct/--width/--spot, mid-derived
    #    pricing — see CANARY_PRICING_PROPOSAL_2026-07-31.md §6 and §1.4
    #    above) rather than typing blind absolute numbers:
    PYTHONPATH=src .venv/bin/python scripts/broker/stage_canary_intents.py \
      --strategy-id canary-spy-vertical-01 --underlying SPY \
      --expiration <YYYY-MM-DD> --right P --direction credit \
      --strikes "<NEAR>,<FAR>" --limit-price <P>

    # 2) Route, awaiting fills, capturing the full stdout record:
    PYTHONPATH=src .venv/bin/python scripts/broker/run_paper_cycle.py \
      --route --fill-wait <N> \
      | tee optionsr_logs/runtime/route_capture_$(date -u +%Y-%m-%d).txt

Notes:
- `--route` and `--shadow` are mutually exclusive (exit 2,
  `run_paper_cycle.py:406-408`).
- Route mode constructs the adapter from env and hard-asserts the paper venue
  (`run_paper_cycle.py:465-468`; `_assert_paper` raises
  `LiveTradingNotEnabled` on anything else, `alpaca_adapter.py:357-370`; the
  only REST base in the module is `https://paper-api.alpaca.markets/v2`,
  `alpaca_adapter.py:52-56`).
- The 1-lot bound is inscribed, not chosen today: sizing defaults to
  `fixed_contracts` / `contracts=1` (`run_paper_cycle.py:29-30,381-386`) and
  a post-sizing canary re-check rejects anything wider
  (`run_paper_cycle.py:601-612`).

### 2.4 Capture stdout — route mode writes NO jsonl

The per-order decision records and the summary go to stdout only in route
mode; `_write_shadow_line` runs solely when `mode == "shadow"`
(`run_paper_cycle.py:674-677`). Without `tee` (or equivalent) the L1–L4
record of the fund's first routed order exists nowhere but the scrollback.
The durable machine records are `state.db` and the broker activity log
(§4.2) — but the cycle-level verdict lines are stdout-only.

---

## 3. READING THE OUTCOME

Each order prints one JSON record with `l1`/`l2`/`l3` (and `l4` in route
mode), then a final `{"summary": …}` line. Exit code 0 only on a fully clean
cycle (`run_paper_cycle.py:689`).

| Field | Value | Meaning | Clean? |
|---|---|---|---|
| `l1` | `"pass"` | intent admitted within am-002 D2 canary bounds (`run_paper_cycle.py:539`) | yes |
| `l1.verdict` | `"rejected"` | canary bound violation at intent time (expired entry, wrong underlying/structure, >1-lot…) (`run_paper_cycle.py:447-459`; `intent.py:521-524`) | no |
| `l2.verdict` | `"sized"` | sized under `fixed_contracts`; `quantities` lists per-leg qty (`run_paper_cycle.py:560-567`) | yes |
| `l2.verdict` | `"error"` | `SizingError` (`run_paper_cycle.py:556-559`) | no |
| `l3.verdict` | `"approved"` | every enabled risk check passed; `checks` maps each check to pass/skipped-disabled (`run_paper_cycle.py:586`) | yes |
| `l3.verdict` | `"rejected"` / `"error"` | `RiskRejected` (with `check`, `observed`, `limit`) / `RiskError` (`run_paper_cycle.py:570-585`) | no |
| `l4.verdict` | `"placed"` + `routed: true` | placement acknowledged with a non-rejected, non-cancelled status (`run_paper_cycle.py:644-651`) | yes |
| `l4.verdict` | `"rejected"`, `status` ∈ {rejected, cancelled} | 2xx body carrying a broker rejection — `_UNCLEAN_PLACEMENT_STATUSES = {"rejected", "cancelled"}` (`run_paper_cycle.py:94-97,633-643`) | no |
| `l4.verdict` | `"error"` | any exception during snapshot/place/record — includes the missing-quote `BrokerError` (§2.1), `httpx.HTTPStatusError` on non-2xx, and the unmapped-status `BrokerError` below (`run_paper_cycle.py:626-632`) | no |
| `l4.verdict` | `"not-routed"` | tier not in `_ROUTABLE_TIERS` (`run_paper_cycle.py:592-598`) — should not occur for the canary | no |

Placement-status vocabulary: the adapter maps Alpaca statuses exhaustively —
new/accepted/pending_new/accepted_for_bidding → `received`;
partially_filled/done_for_day/replaced → `live`; filled → `filled`;
canceled/expired/pending_cancel → `cancelled`; rejected/suspended →
`rejected` (`alpaca_adapter.py:83-99`). Any status outside that table raises
`BrokerError("unmapped Alpaca order status: …")` rather than silently
defaulting (`alpaca_adapter.py:206-212`) — surfacing as `l4.verdict:
"error"`. That fail-loud is deliberate: the live status vocabulary has never
been observed from this codebase (`PAPER_FILL_GAP_MAP_2026-07-31.md:54-55`).

Summary line: `orders`, `canary_rejections`, `placed`, `fill_rows`, `clean`
(`run_paper_cycle.py:679-688`). A fill-drain failure alone also flips
`clean: false` (`run_paper_cycle.py:667-669`). Note `placed ≥ 1` with
`fill_rows: 0` is a PLACEMENT, not yet the mission's fill — see §4.3/§5.

---

## 4. POST-RUN VERIFICATION

### 4.1 state.db (canonical path `src/optionsr/agents/broker/state.db`, `reconciliation.py:63-69`)

Tables written by the route path (`reconciliation_schema.py:155-217`:
accounts:155, balances:164, positions:175, orders:186, fills:201,
arrival_quotes:217; writers `reconciliation.py:255,307,357,394`):

    sqlite3 src/optionsr/agents/broker/state.db "
      SELECT COUNT(*) FROM accounts;        -- expect 1 (upserted pre-route, run_paper_cycle.py:700)
      SELECT COUNT(*) FROM balances;        -- expect 1 (0 if envelope unparseable — note-only, run_paper_cycle.py:710-715)
      SELECT broker_order_id, strategy_id, status FROM orders;   -- expect 1 row, strategy canary-spy-vertical-01
      SELECT COUNT(*) FROM arrival_quotes;  -- expect 2 (one per leg, tier=canary, venue=alpaca_paper_sim)
      SELECT COUNT(*) FROM fills;           -- expect 2 (one per leg) IF the drain caught the fill
    "

The order of operations guarantees consistency: arrival snapshot BEFORE
submit, arrival rows persisted AFTER the order row (FK)
(`run_paper_cycle.py:218-229`). Canary TCA rows carry
`venue=alpaca_paper_sim, tier=canary` (`run_paper_cycle.py:223`).

### 4.2 The durable text records

- Stdout capture from §2.4 (the L1–L4 verdicts + summary). Route mode writes
  no shadow/route jsonl (`run_paper_cycle.py:674-677`).
- Broker activity log: `optionsr_logs/activity/broker/<YYYY-MM-DD>.jsonl`
  (`src/optionsr/lib/activity_log.py:8,63`; domain "broker",
  `alpaca_adapter.py:50`) — expect `broker.order_submit` and
  `broker.order_ack` events with the order_id and status
  (`alpaca_adapter.py:418-426,432-438`), plus chain/balance/stream-open
  events.

### 4.3 What constitutes the "one honest paper fill"

All of, together:
1. An `orders` row for `canary-spy-vertical-01` whose status reaches
   `filled` (or `live` via partial fill, `alpaca_adapter.py:90`);
2. Per-leg `fills` rows (2 for the vertical) tied to that order
   (`run_paper_cycle.py:263-283`);
3. The `arrival_quotes` rows benchmarking it (am-002 D4 — TCA evidence is
   "the canary's whole point", `run_paper_cycle.py:171-173`);
4. The stdout summary + activity-log `broker.order_ack` corroborating the
   same broker_order_id.

Known evidence edge: if the venue's `trade_updates` fill event carries no
per-leg `legs` detail, the legless fallback refuses to guess for a multi-leg
order and writes ZERO fill rows (`run_paper_cycle.py:284-296`) — the order is
genuinely filled but the ledger shows `fill_rows: 0`. That is a recording
gap, not a failed fill; resolve per §5 before claiming or denying success.
Positions corroboration: `GET /v2/positions` (same auth headers as §1.3)
showing the two option legs is venue-side confirmation independent of the WS
stream.

---

## 5. FAILURE TRIAGE

| Symptom | Where it surfaces | Meaning | Action |
|---|---|---|---|
| `error: cannot open the paper adapter: Missing Alpaca paper credentials: …` (exit 1) | Adapter construction, before any order work (`run_paper_cycle.py:465-477`; message `config.py:214-219`) | Env vars/.env not resolvable | Fix `ALPACA_PAPER_API_KEY`/`SECRET` per §1.3; nothing was placed; re-run same day |
| `httpx.HTTPStatusError` 401/403 traceback at first REST call (`get_accounts`/balances) | Uncaught — pre-order calls have no except for httpx errors (`run_paper_cycle.py:470,528`; gateway `raise_for_status`, `alpaca_adapter.py:502-…`) | Keys present but INVALID at the venue | Rotate/re-issue keys in the Alpaca dashboard; validate per §1.3 curl; nothing was placed; re-run |
| `l4: error — BrokerError: no chain entry for leg …` / `no arrival quote for leg …` | `run_paper_cycle.py:186-192` via `:626-632` | Off-hours run, or the operator-chosen far-OTM strike is unquoted on the v1beta1 feed | No order was placed (snapshot precedes submit, `:224-225`). Retry during liquid RTH; if it persists mid-session, consider (operator's call) a less-far-OTM strike pair, re-staged per §1.4 |
| `l4: error — BrokerError: unmapped Alpaca order status: '…'` | `alpaca_adapter.py:206-212` via `run_paper_cycle.py:626-632` | Venue returned a status outside `_STATUS_MAP` — first-contact unknown (G9) | CAPTURE the full stdout + the `optionsr_logs/activity/broker/` day file (the submit/error events hold the payload context). CHECK THE VENUE: the order may exist despite the local error — query `GET /v2/orders?status=all` before any re-run (a blind retry can double-place). Report for a status-map patch; do not hand-edit `_STATUS_MAP` on route morning |
| `l4: rejected, status: rejected` (or `cancelled`) | `_UNCLEAN_PLACEMENT_STATUSES`, `run_paper_cycle.py:633-643` | Broker rejected inside a 2xx body (buying power, symbology, mleg field shape — G9 territory) | Capture stdout + activity log; inspect the order via `GET /v2/orders/{id}`; fix the identified cause; this is exactly the class of first-contact evidence the canary exists to produce |
| Placement clean but `fill_rows: 0` after the drain | Summary line; drain semantics `run_paper_cycle.py:308-320,653-669` | Order working but unfilled within 10×N, OR filled with legless event detail (`:284-296`) | (a) Venue check: `GET /v2/orders/{id}` — if `filled`, the fill happened; the gap is local recording. (b) If genuinely unfilled: a DAY limit order rests until close (`alpaca_adapter.py:181,201` — `time_in_force: "day"`); either wait and reconcile later, cancel via the venue, or let it expire. (c) Recording backstop: no automated post-hoc reconciliation pass exists yet (gap map §4.5 proposes one) — preserve the venue's order/fill JSON manually as interim evidence and treat ledger backfill as a follow-up operator decision |
| `LiveTradingNotEnabled` | `alpaca_adapter.py:357-370` | Should be impossible (env is hardcoded paper) | Stop; something is structurally wrong — investigate before any retry |

General rule for any unclean route cycle: the per-order loop continues past
individual failures (`run_paper_cycle.py:626-643`), exit code is 1, and the
shadow-clock precedent ("restart on unclean",
`COMPLETION_PLAN_2026-07-30_v2_audited.md:22`) is plan-tier — what an unclean
ROUTE day does to the clock is the operator's ruling to make, not this memo's.

---

## 6. DEVIATIONS FROM THE GAP MAP NOTED WHILE DRAFTING

- The session tasking for this runbook referenced a "shadow/route jsonl
  record" (the gap map itself does not — its §4 item 4 says "what to check in
  state.db afterward") — verified reality: route mode writes NO jsonl; only
  shadow mode does (`run_paper_cycle.py:674-677`). Hence the `tee` in §2.3.
- `scripts/broker/verify_sandbox.py` must not be used as the Alpaca
  credential check — it targets tastytrade cert (`verify_sandbox.py:5`).
- Test evidence backing this runbook's code readings:
  `PYTHONPATH=src .venv/bin/python -m pytest
  tests/agents/broker/test_alpaca_adapter.py
  tests/scripts/test_run_paper_cycle.py -q` → 69 passed (2026-07-31).

## 7. AMENDMENT (2026-08-13, post-first-fill — SESSION-27 add.16 lessons)

The first --route (2026-08-13, the fill day) surfaced two operational
lessons that now bind every route invocation, entry OR exit:

1. **Shell timeout kills the fill drain.** The `!`-prefix session shell
   has a 2-MINUTE timeout; it killed the --route mid-fill-drain AFTER
   order_ack (order unharmed; §5 no-blind-retry held; --reconcile banked
   the fills). Route with a timeout comfortably exceeding the drain's
   hard deadline of 10x --fill-wait (`run_paper_cycle.py:343`), or run
   detached. NEVER through the 2-minute shell.
2. **Block buffering ate the capture.** The tee'd stdout capture was
   empty (block-buffered, never flushed at kill). Invoke with
   `python -u`.
3. Venue status vocabulary of record: parent order `received` → `filled`;
   Alpaca renders an mleg fill as a "2-Leg Order" parent at the net price
   with "0-Leg" children; per-leg prices are NET-ALLOCATIONS —
   penny-reconcile the NET (SESSION-27 add.17 TCA first-contact fact).
4. Exit-tier edition of this discipline:
   `memos/EXIT_TIER_WALKTHROUGH_2026-08-13.md`.
