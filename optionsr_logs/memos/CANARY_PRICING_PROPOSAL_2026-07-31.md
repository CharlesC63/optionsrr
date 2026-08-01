# CANARY PRICING PROPOSAL — route-day intent parameters (gap G3, session half)

**Status: PROPOSAL ONLY.** Written 2026-07-31 by a session agent under LOCK-040
§D6.1: every number below is *derived and proposed*; **no number in this memo is
set, staged, or committed**. The operator types the chosen values into
`scripts/broker/stage_canary_intents.py` on route day — that typing is the
confirmation act G3 requires (`optionsr_logs/memos/PAPER_FILL_GAP_MAP_2026-07-31.md:35-36`,
§4 item 1 at `:76`). No network call was made and no staging script was run in
producing this memo; all evidence is repo files and the local data mirror.

---

## 1. Why the current intent numbers are fixtures, not pricing

The staged intents on both shadow days are the same order: SPY 2026-08-21 put
credit vertical, sell 665 / buy 660, 1 lot, limit +0.35 DAY —
`optionsr_logs/runtime/strategies/canary-spy-vertical-01/intents/2026-07-31.jsonl:1`
(`"SPY   260821P00665000" SELL_TO_OPEN / "SPY   260821P00660000" BUY_TO_OPEN,
"limit_price":"0.35"`); the 2026-07-30 file is byte-identical in content
(226 bytes each, `ls` of the intents dir).

They are explicitly downgraded to fixtures in three places:

- `optionsr_logs/runtime/canary/manifest_canary-spy-vertical-01.yaml:2-4` —
  "intent pricing parameters are shadow fixtures and will be operator-confirmed
  before the first --route day."
- `PROGRESS.md:12481` — "shadow fixtures — operator confirms before first
  --route."
- `optionsr_logs/memos/SESSION-24_HANDOFF_2026-07-30.md:53-54` — "The intent
  pricing values are SHADOW FIXTURES — operator confirms before the first
  --route."

Population of the 0.35: the value in the standing routine's hermetic-mode
staging command of 2026-07-30 (`SESSION-24_HANDOFF_2026-07-30.md:47-51` shows
the command; the handoff records the command, not who typed it). It was never
a venue quote and has never been checked against one. Three
additional reasons the fixture must not be carried to route day as-is:

1. **The expiration will be stale.** At 2/10 clean days on 2026-07-31
   (`PROGRESS.md:12740`), the earliest plausible 10/10 route day is
   ~2026-08-12/13 (8 more clean trading days; population: NYSE trading-day
   count, operator may route earlier at discretion per gap map G1). By then the
   2026-08-21 expiry is ~8 calendar DTE — outside the 21–35 DTE pocket the
   economics screen identified (§4 below).
2. **The strikes will be stale.** 665 is 11.5% OTM against the freshest local
   SPY close (751.71 on 2026-07-09; §5). Spot at route day is unknowable from
   the lake.
3. **The net limit was never quote-derived.** A credit typed blind can stage an
   unfillable or degenerate order; the mission metric is a FILL, not a
   placement (gap map G8, `PAPER_FILL_GAP_MAP_2026-07-31.md:51-52`).

## 2. What the staging script supports (mechanism facts)

`scripts/broker/stage_canary_intents.py` has exactly two modes
(docstring `:8-18`, mutual-exclusion check `:237-244`):

- **Hermetic mode** — `--strikes NEAR,FAR --limit-price P`
  (`stage_canary_intents.py:75-84`, `:247-254`): every OrderSpec number is
  typed by the operator. No adapter, no network.
- **Chain mode** — `--otm-pct F --width W --spot S`
  (`stage_canary_intents.py:85-94`, `:255-270`): the script constructs
  `AlpacaAdapter.from_env()` and reads the option chain (`:258-260` — a
  broker-path venue call, operator-run; requires the staged `.env` credentials,
  gap map G4). The near strike is the *listed* strike closest to
  `spot × (1 − otm_pct)` for puts, the far strike the listed strike closest to
  one `width` further out (`:206-213`), and the net limit is the difference of
  the two legs' quote midpoints rounded half-up to cents (`:218`). It fails
  loud rather than stage garbage: <2 listed strikes → `BrokerError`
  (`:201-205`); missing quote on either leg → `BrokerError` (`:216-217`); net
  mid ≤ 0 → "degenerate net mid … refusing to stage" (`:219-223`).

The script's own D6.1 statement: "Every number that reaches an ``OrderSpec``
field is operator-supplied on the command line or mechanically derived from
venue quotes — never model-chosen (LOCK-040 §D6.1)"
(`stage_canary_intents.py:20-22`). Chain mode is therefore the D6.1-native
path: the operator types three inputs (F, W, S) and the strikes/limit are
mechanically quote-derived at staging time.

Bonus property: chain-mode staging exercises the same adapter chain surface
that route mode's arrival snapshot depends on (`run_paper_cycle.py:171-192` —
"A leg with no chain entry or no quote fails loud (``BrokerError``)"). A
successful chain-mode staging during market hours is a de-facto preflight of
gap G7 for the exact legs about to be routed — a check that has never once
been observed satisfied (both shadow runs staged at 03:27 / 00:48 ET, gap map
`:49`, `:97`).

## 3. The binding envelope (operator-committed constraints, quoted)

These are the operator's numbers (commits `8f18c12`/`165e28d` per gap map §1);
this memo treats them as fixed constraints and sets none of them.

| Constraint | Value | Citation |
|---|---|---|
| Canary package cap (L1 + post-sizing re-check) | 1 | `config/runtime/strategy_allowlist.yaml:30`; `run_paper_cycle.py:601-608` |
| Underlyings / structures / entry expiry | `[SPY]` / `[vertical]` / VOID after 2026-09-15 | `strategy_allowlist.yaml:31-33` |
| `max_position_quantity` (per symbol) | 4 | `config/runtime/risk_limits.yaml:36` |
| `max_open_orders_per_strategy` | 3 | `risk_limits.yaml:41` |
| `max_package_quantity` (L3) | 2 | `risk_limits.yaml:45` |
| `max_order_notional` (\|limit\|×packages×100) | $800 | `risk_limits.yaml:52-55` |
| `max_working_orders_account` | 8 | `risk_limits.yaml:57-58` |
| `per_trade_max_loss` | enabled | `risk_limits.yaml:65-71` |
| `paper_max_loss_pct_of_equity` | 0.05 | `risk_limits.yaml:100-101` |

Two derived implications the operator should have in view on route day:

- **The route-day max-loss cap is ~10× tighter than what shadow validated.**
  In shadow, L3's equity comes from the ledger with the fixture as fallback
  (`run_paper_cycle.py:104-106`), and with zero balance rows in `state.db`
  (gap map §1, `:20`) the fixture equity `"100000.00"`
  (`config/runtime/account_state_fixture.yaml:12`) applied → cap
  0.05 × $100,000 = $5,000. In route mode the venue's real equity is read
  before sizing (`run_paper_cycle.py:462-463`) — the account on record is
  $10,000 (`SESSION-24_HANDOFF_2026-07-30.md:37`) → cap ≈ **$500**, computed
  at route time as `cap = pct × equity` from the live read
  (`src/optionsr/agents/broker/risk.py:495-508`). The shadow clock's
  `per_trade_max_loss: pass` rows prove the check runs, not that route-day
  headroom exists. Caveat: this derivation assumes the venue's balance
  envelope parses; if it does not, the cycle notes it and sizing/L3 fall back
  to the $100k fixture for that cycle → cap $5,000
  (`run_paper_cycle.py:710-715`) — immaterial at the proposed geometry (max
  loss < $500 regardless), but the operator should know which equity figure
  was in force.
- **Width ≤ 5 is forced for a credit vertical.** Credit-vertical max loss is
  `(width − credit) × 100` (`src/optionsr/agents/broker/max_loss.py:115-121`).
  At venue equity $10,000: a 5-wide with any positive credit gives
  max loss < $500 ✓ (at the fixture-like 0.35 credit, $465 — illustration
  only); a 6-wide needs credit ≥ $1.00 (implausible far-OTM) and a 10-wide
  (~$965 at 0.35) is rejected outright. If equity has drifted below $10,000
  the 5-wide still needs `credit ≥ 5 − 0.0005×equity` per share (e.g. equity
  $9,800 → credit ≥ $0.10); the check fails closed, so a marginal breach is a
  rejection, not a silent route.
- The option's *own* expiration is NOT bounded by the allowlist — L1's
  `_canary_violation` checks the ENTRY's expiry against the cycle date, plus
  structure/underlying/package, and nothing else
  (`src/optionsr/agents/broker/intent.py:515-548`). A September option routed
  in August is legal; only the routing act must precede 2026-09-15.

## 4. What the economics screen measured (evidence for structure/width/DTE)

Source: `optionsr_logs/memos/ECON_SCREEN_DIGEST_2026-07-31.md` and
`optionsr_logs/reports/ECON_SCREEN_2026-07-31/SUMMARY.md`.
**Population for every screen number:** 709,199 priced events — 12,252
mirror-enumerated chain-bearing tickers × 80 unconditional monthly entries ×
7 structures at frozen sim defaults, discovery window 2016-07-05 → 2023-02-15
(window dates at `ECON_SCREEN_DIGEST_2026-07-31.md:7`), 1-contract, entry-only
friction (rest of the population statement at `:9-16`).
Unconditional entries → gross means negative by construction; the deliverable
is the friction-vs-|gross| magnitude structure, and it proves nothing about
edges (`:66-67`). It is NOT a SPY forecast and NOT current-market data.

- **Tight-quintile friction share:** put_credit_vertical Q1 (tightest
  empirical-width quintile) friction share **.082**, degrading monotonically
  to .761 at Q5 (`ECON_SCREEN_DIGEST_2026-07-31.md:38-42`). Sharpest pocket:
  tightest quintile × realized DTE 21–35 — put credit vertical **.071**
  (n=6,286) (`:48-51`).
- **SPY-specific extract** (computed for this memo from
  `optionsr_logs/reports/ECON_SCREEN_2026-07-31/events.parquet`; population:
  the 78 SPY put_credit_vertical priced events within the run above): **all 78
  land in `q1_tightest`**; mean empirical half-spread cost $4.26 per
  1-contract package; mean |gross| $309.63; friction share **0.014** (mean
  cost / mean |gross|, the digest's fs definition, `:17`); the 21–35 realized-
  DTE subset (n=68) also runs fs **0.014**. SPY is likewise in the tightest
  configured cost tier (mega_cap, 1.0c half-spread,
  `config/costs.yaml:37-40`).
- Reading: for the canary this is not edge evidence (the canary is plumbing,
  am-002 D4, manifest `:6-9`) — it is confirmation that a SPY credit vertical
  in the 21–35 DTE band sits in the one pocket where the screen found friction
  economically negligible, so the fill evidence and TCA arrival rows will be
  collected on a structure the roster might actually use.

## 5. Lake staleness → recommend the mechanism, not absolute strikes

- ORATS strikes/SMV coverage ends **2026-06-24**
  (`config/data_coverage.yaml:38`, `:129` — "operator top-up pending").
- The freshest SPY price anywhere in the local mirrors is the Massive daily
  bar of **2026-07-09, close 751.71** (read for this memo from
  `data/cache/massive_bars/massive-stocks/by-ticker/SPY/2026.parquet`, last
  row; population: local Massive daily-bars mirror, ticker SPY).
- Route day is ≥ ~2 weeks after that close. Any absolute strike pair proposed
  today would be priced off a spot that is weeks stale — exactly the failure
  class the fixture already embodies (fixture near strike 665 = 11.5% OTM of
  the 2026-07-09 close; population: one fixture strike vs one stale close).

**Therefore the recommendation is a mechanism plus a moneyness/width/DTE
parameterization, not strikes:** stage in **chain mode** at route time, where
strikes and the net limit are mechanically derived from venue quotes at the
moment of staging (`stage_canary_intents.py:13-18`, `:206-224`), satisfying
D6.1 by construction (`:20-22`).

## 6. THE PROPOSAL (operator types every value; nothing below is set)

**Primary path — chain mode, staged during market hours on route day,
immediately before the `--route` invocation:**

```
PYTHONPATH=src .venv/bin/python scripts/broker/stage_canary_intents.py \
  --strategy-id canary-spy-vertical-01 --underlying SPY \
  --expiration <EXP>  --right P  --direction credit \
  --otm-pct <F>  --width <W>  --spot <S>
PYTHONPATH=src .venv/bin/python scripts/broker/run_paper_cycle.py --route --fill-wait <N>
```

| Parameter | Proposed value | Population / derivation |
|---|---|---|
| `--right P --direction credit` | put credit vertical | Continuity with the shadow fixture's structure (intents jsonl §1); the structure whose Q1×21–35 economics measured fs .071 fund-wide and 0.014 on the SPY subset (§4). Sell-near/buy-far actions and the positive-limit convention are enforced by the script (`stage_canary_intents.py:133-135`). |
| `--expiration <EXP>` | the listed SPY expiration nearest **28 calendar DTE** from route day, kept within **21–35 DTE** | Calendar days, route day → option expiry. Derivation: the screen's sharpest friction pocket is realized-DTE 21–35 (§4, population stated there); the 36–50 bucket runs .086–.100 (`ECON_SCREEN_DIGEST_2026-07-31.md:51`). Unbounded by the allowlist (§3, `intent.py:515-548`). Illustration only: a 2026-08-13 route day puts the window at 2026-09-03 → 2026-09-17. |
| `--otm-pct <F>` | **0.07** (acceptable band 0.05–0.08) | Fraction of the operator-typed route-day spot. Derivation: deep enough to stay "far-OTM" per the canary's purpose (`manifest_canary-spy-vertical-01.yaml:6-9`) — the script ties the OTM fraction to the ~5–10-delta-equivalent region (`stage_canary_intents.py:13-16`) and its own usage example is 0.07 (`:89`); shallow enough that both legs are likely quoted on the indicative feed (G7) and the 5-wide net mid does not round to ≤ 0, which aborts staging (`:219-223`). The fixture's implied 11.5% (population: 665 vs the 2026-07-09 close, §5) is deeper than needed and raises both failure odds. |
| `--width <W>` | **5** (SPY strike points) | Strike-price difference of the two legs. Derivation: the LARGEST width that fits the operator's committed $500-at-$10k max-loss rung for any positive credit (§3 algebra, `max_loss.py:115-121`, `risk.py:495-508`); matches the fixture's 5-point spacing, which the 665/660 listing already evidenced. A near-cap max loss (~$465 at a 0.35-like credit) meaningfully exercises the `per_trade_max_loss` backstop at route equity — itself plumbing evidence. |
| `--spot <S>` | operator reads SPY from the venue at staging time and types it | Route-day venue price; not derivable from any repo data (§5). |
| `--fill-wait <N>` | **300** (seconds; any N > 0) | PER-EVENT timeout of the WS fill drain; the hard overall ceiling is **10 × N** (`run_paper_cycle.py:308-320`) — so 300 bounds the route session at up to ~50 minutes under a chatty stream, not 5 (the runbook §2.2 states the same semantics). Default 0.0 skips fill capture entirely (`run_paper_cycle.py:387-392`); the mission metric is a fill row, so N must be > 0 (gap map G8). 300 is a proposal; the operator may choose any positive value. |

**Numbers the operator must type, and where** — exhaustively: `<EXP>`, `<F>`,
`<W>`, `<S>` on the `stage_canary_intents.py` command line; `<N>` on the
`run_paper_cycle.py --route` command line. The strikes and the net limit are
then quote-derived by the script, not typed and not model-chosen. The account
id defaults from the adapter in route mode (`run_paper_cycle.py:379`,
`:464-470`).

**Fallback path — hermetic mode** (if chain-mode staging fails loud: chain
gap, missing far-OTM quote, or degenerate net mid): the operator reads both
legs' NBBO from the venue UI, computes the net mid by hand, and types
`--strikes NEAR,FAR --limit-price P` (`stage_canary_intents.py:75-84`,
`:247-254`). This memo deliberately supplies no fallback values — they cannot
be known before route day, and typing them is the operator's act.

**Fill-probability note (flagged, not resolved):** chain mode prices the
credit AT the quote mid (`:218`); a mid-priced DAY credit may not fill. The
script has no shade/offset parameter. If the order is unfilled late in the
day, the operator's option is to re-stage hermetically with a limit shaded
below mid (less credit, more marketable — an operator-typed number; note
re-staging overwrites the day's intent file by default,
`stage_canary_intents.py:95-99`, `:282-286`) and re-run `--route`. Whether to
chase the fill is an operator decision; this memo only records that the
mechanism exists.

## 7. Constraint cross-check (proposal vs every enforced limit)

Assuming the proposed parameterization at 1 package, venue equity ~$10,000:

| Check | Proposal value | Limit | Verdict |
|---|---|---|---|
| L1 underlying / structure / entry unexpired | SPY / 2-leg vertical / route ≤ 2026-09-15 | `strategy_allowlist.yaml:31-33`; `intent.py:515-548` | pass |
| L1 + post-sizing package qty | 1 | 1 (`strategy_allowlist.yaml:30`; `run_paper_cycle.py:601-608`) | pass |
| L2 sizing | fixed_contracts 1 | default `{"contracts": 1}` (`run_paper_cycle.py:383-386`) | pass |
| `position_limits` | 1 per symbol | 4 (`risk_limits.yaml:36`) | pass |
| `sleeve_cap` | 1 working order, 1 package | 3 / 2 (`risk_limits.yaml:41,45`) | pass |
| `regulatory_limits` notional | credit×100 ≈ $15–60 (population: plausible far-OTM 5-wide mids; actual value quote-derived at staging) | $800 (`risk_limits.yaml:52-55`) | pass with ~10× headroom |
| `per_trade_max_loss` | (5 − credit)×100 < $500 | 0.05 × venue equity (`risk_limits.yaml:100-101`; `risk.py:495-508`) | pass for any credit > 0 at equity ≥ $10,000; fails closed if equity has dropped and the credit is tiny (§3) |
| `max_working_orders_account` | 1 | 8 (`risk_limits.yaml:57-58`) | pass |
| KILL/HALT | must be absent | `risk_limits.yaml:25-26` | operator keeps absent |

## 8. What this memo does not do

- Sets no number: every OrderSpec-reaching value is either typed by the
  operator (`<EXP> <F> <W> <S>`, or the hermetic fallback pair) or
  quote-derived by the script at staging time (LOCK-040 §D6.1;
  `stage_canary_intents.py:20-22`).
- Ran nothing: no network call, no invocation of `stage_canary_intents.py` or
  `run_paper_cycle.py` (scripts/broker/** is operator authority, LOCK-029 D5
  per gap map `:46`).
- Leaves G3's other half — the confirmation act itself — to the operator, per
  the gap map's decision queue item 2
  (`PAPER_FILL_GAP_MAP_2026-07-31.md:64`).
