# PR-L4-AlpacaPaper-001 — Lead PR prompt (Claude Code session)

**Branch:** `pr-l4-alpaca-paper-001`
**Authority:** LOCK-029 amendment-1 §A1, §A3, §A4, §A11 (step 1); LOCK-028 (BrokerAdapter Protocol); LOCK-040 D2 row 1 (deterministic forever)
**Scope class:** sibling broker adapter, no constitutional changes
**Sub-LOCK:** none required this PR (umbrella + LOCK-040 D2 row 1 already cover deterministic adapter code; A10 sub-LOCK trigger is "single-writer / cert-equivalent boundary" — that is its own follow-up if/when paper-only enforcement needs codifying)

---

## Mission

Land the **Alpaca paper-trading broker adapter** as a sibling to the existing tastytrade cert adapter (`src/optionsr/agents/broker/tastytrade_adapter.py`). Same `BrokerAdapter` Protocol, same `OrderSpec` / `OrderResult` / `Quote` / `AccountEvent` contracts, same activity-log discipline, same redacting credential dataclass. Paper-only enforcement mirrors the cert-only assertion: hard-assert `env == "paper"` inside `place_order` / `cancel_order`, raise `LiveTradingNotEnabled` on anything else. No flag, no kwarg, no env var bypasses it.

This adapter is the **only L4 path that compiles standalone** (no upstream dependency on L1/L2/L3). It is the entry point for the entire runtime ladder build sequence (A11).

---

## Hard constraints (read first; do not skip)

1. **No `Co-Authored-By: Claude` and no `🤖 Generated with Claude Code` lines** anywhere in commits, PR body, or files. `.claude/hooks/ship-rule-check.sh` will block.
2. **Do not write the 8-letter word that starts with "promo"** anywhere in code or commit messages. Use "advancement gate" or "LOCK-N gate".
3. **httpx version pin (LOCK-029 D3 ordering invariant):** the project still has the `httpx<0.28` data-stack pin. Like the tastytrade adapter, the Alpaca SDK (if used) must be **lazy-imported** so the dependency resolver doesn't see it. **Strong preference:** do not pull `alpaca-py` at all — write the REST + WS calls directly against Alpaca paper endpoints using the already-pinned `httpx` and `websockets`. Mirror the tastytrade adapter's `_BrokerGateway` Protocol seam so the SDK/transport surface is injectable.
4. **Paper-only boundary:** `env: Literal["paper"]` (extend `BrokerEnv` in `config.py` from `Literal["cert", "prod"]` to `Literal["cert", "paper", "prod"]`). `place_order` and `cancel_order` MUST raise `LiveTradingNotEnabled` if `env != "paper"`. Cross-validate `credentials.env == self._env` at construction (mirrors tastytrade's BrokerError on mismatch).
5. **Credentials:** new env-var set — `ALPACA_PAPER_API_KEY`, `ALPACA_PAPER_API_SECRET`. Same dotfile fallback as tastytrade. Same redacting `__repr__` / `__str__`. No tokens in logs, traces, or `OrderResult.message`.
6. **Endpoints (paper, hardcoded):**
   - REST base: `https://paper-api.alpaca.markets/v2`
   - Market data REST: `https://data.alpaca.markets/v2` (equities, IEX feed; SIP requires a paid subscription — pick the feed via a `data_feed: Literal["iex", "sip"] = "iex"` ctor kwarg)
   - WS quotes: `wss://stream.data.alpaca.markets/v2/iex` (equities) and `wss://stream.data.alpaca.markets/v1beta1/indicative` (options indicative)
   - WS trade updates: `wss://paper-api.alpaca.markets/stream` (account-event stream)
   - **No live endpoint constants in this module.** Not as fallbacks, not as comments, not in docstrings.
7. **Asset classes (A4):** equities + multi-leg options + cash-settled European index options (SPX/NDX/RUT) day-1 wired into the schema. Alpaca's paper options API supports up to 4-leg orders — verify against current Alpaca docs and align `OrderSpec.legs` translation accordingly. SPX/NDX/RUT are out-of-scope for *Alpaca* execution (they don't trade there); the adapter must accept the contracts but reject SPX/NDX/RUT orders with a clean `BrokerError("Cash-settled index options route to tastytrade; Alpaca paper rejects.")` rather than silently failing.
8. **Activity logging:** every `place_order` / `cancel_order` writes through `optionsr.lib.activity_log.log_activity` exactly like the tastytrade adapter (`_ACTOR = "alpaca_adapter"`, `_DOMAIN = "broker"`). Include `correlation_id` from the `cid_factory`.
9. **No live-order path anywhere.** After this PR there must still be zero `prod` execution surface beyond what LOCK-028/029 already locked down.
10. **`optionsr_logs/decisions/**` is operator-only.** Do not touch any LOCK file or `lock_manifest.txt` in this PR.

---

## File deliverables

```
src/optionsr/agents/broker/
├── alpaca_adapter.py          ← NEW: the adapter
├── config.py                  ← EDIT: widen BrokerEnv; add AlpacaCredentials + resolver
├── errors.py                  ← (no changes expected)
├── __init__.py                ← EDIT: export AlpacaAdapter, AlpacaCredentials
└── symbology.py               ← EDIT only if Alpaca's option symbol format diverges from OCC-21
                                  (it doesn't for equities/options; verify and document)

tests/agents/broker/
├── test_alpaca_adapter.py     ← NEW: hermetic tests w/ injected fake gateway
├── test_alpaca_config.py      ← NEW: credential resolution + redaction + .env fallback
└── conftest.py                ← EDIT if a shared fixture moves

docs/                          ← no doc edits; amendment-1 already authoritative
optionsr_logs/decisions/       ← DO NOT TOUCH
PROGRESS.md                    ← append a section per the Stop hook
```

---

## Acceptance tests (must all pass)

### Contract / Protocol conformance
- `isinstance(AlpacaAdapter("paper", credentials=fake_creds), BrokerAdapter)` is True (Protocol runtime_checkable conformance)
- All 8 `BrokerAdapter` methods present with matching signatures:
  `get_accounts`, `get_balances`, `get_positions`, `get_option_chain`, `place_order`, `cancel_order`, `stream_quotes`, `stream_account`

### Paper-only enforcement (load-bearing)
- `AlpacaAdapter("cert", ...)` → `ValueError` at construction
- `AlpacaAdapter("prod", ...)` → `ValueError` at construction
- `AlpacaAdapter("paper", credentials=AlpacaCredentials(env="cert", ...))` → `BrokerError` (env mismatch)
- `place_order(...)` on an adapter built with `env="paper"` but somehow mutated to `_env="prod"` → `LiveTradingNotEnabled` (test via `object.__setattr__` shim — the assertion must be at call-site, not just ctor-time)
- Same for `cancel_order`

### Credential hygiene
- `repr(AlpacaCredentials(...))` and `str(...)` both return strings containing `<redacted>` and zero token bytes
- Tracebacks raised inside `_gw()` do not contain `api_key` or `api_secret` substrings (test by injecting a gateway that raises and asserting on the traceback string)
- `.env` parsing handles quoted values, `#` comments, blank lines, unterminated quotes (port the tastytrade tests verbatim where applicable)

### Order translation
- Single-leg equity buy: `OrderSpec(legs=[OrderLeg(occ_symbol="AAPL", action="BUY_TO_OPEN", quantity=1)], limit_price=Decimal("-150.00"))` → Alpaca REST payload with `symbol="AAPL"`, `side="buy"`, `qty=1`, `type="limit"`, `limit_price="150.00"`, `time_in_force="day"`, `order_class="simple"`
- Two-leg vertical (call debit spread): `legs=[BUY_TO_OPEN call_K1, SELL_TO_OPEN call_K2]`, `limit_price=Decimal("-1.50")` → Alpaca multi-leg payload with `order_class="mleg"`, both legs translated, `limit_price="1.50"` (Alpaca uses positive net debit, your `OrderSpec` uses negative-debit convention — document the sign flip explicitly)
- SPX/NDX/RUT OCC symbol → `BrokerError("Cash-settled index options route to tastytrade; Alpaca paper rejects.")` without making a network call
- 4-leg iron condor → multi-leg payload with `order_class="mleg"` and 4 legs

### Status mapping
- Alpaca order statuses translate to contract `OrderResult.status` values exactly:
  - `new`, `accepted`, `pending_new`, `accepted_for_bidding` → `received`
  - `partially_filled`, `done_for_day`, `replaced` → `live`
  - `filled` → `filled`
  - `canceled`, `expired`, `pending_cancel` → `cancelled`
  - `rejected`, `suspended` → `rejected`
  - Any unknown status → `BrokerError` (do not silently default)

### Streaming
- `stream_quotes` yields `Quote` instances with `symbol`, `bid`, `ask`, `bid_size`, `ask_size`, `as_of` populated from the WS `q` (quote) messages. Use `IEX` feed for paper.
- `stream_account` yields `AccountEvent` instances; event types map:
  - `account_updates` → `event_type="balance"`
  - `trade_updates` `event.event in {"new","fill","partial_fill","canceled","rejected"}` → `event_type` in `{"order","fill","fill","order","order"}` (use `_type_from_event` helper, tested)
- Both streams support graceful cancellation (`asyncio.CancelledError` propagates, no orphaned tasks)

### Hermetic test posture
- Zero live network calls in the test suite. All HTTP / WS routed through an injected `_BrokerGateway` fake (mirror tastytrade's `_FakeGateway` shape).
- `pytest tests/agents/broker/test_alpaca_*.py -q` is green in CI without `ALPACA_PAPER_API_KEY` set.

### Hook compliance
- `.claude/hooks/ship-rule-check.sh` passes (no banned phrases, no banned word)
- `.claude/hooks/progress-required.sh` passes (PROGRESS.md has a new dated section for this PR)
- `ruff check src/ tests/`, `mypy src/optionsr/agents/broker/`, `pytest -q tests/agents/broker/` all green

---

## Implementation notes

### Mirror the tastytrade seam
Tastytrade adapter pattern (study before writing):
```
class _BrokerGateway(Protocol):
    async def get_account_numbers(self) -> list[str]: ...
    async def get_balances(self, account: str) -> dict[str, Any]: ...
    async def get_positions(self, account: str) -> list[dict[str, Any]]: ...
    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]: ...
    async def submit_order(self, account: str, order: OrderSpec, *, dry_run: bool) -> OrderResult: ...
    async def cancel_order(self, account: str, order_id: str) -> None: ...
    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]: ...
    def stream_account(self, account: str) -> AsyncIterator[AccountEvent]: ...
```
Write `_AlpacaHttpxGateway(_BrokerGateway)` as the production implementation using `httpx.AsyncClient` (REST) + `websockets` (streams). Inject a fake gateway in tests.

### Credentials
```
@dataclass(frozen=True)
class AlpacaCredentials:
    env: Literal["paper"]                 # only paper — extend later behind a LOCK
    api_key: str
    api_secret: str
    def __repr__(self) -> str:
        return f"AlpacaCredentials(env={self.env!r}, api_key=<redacted>, api_secret=<redacted>)"
    __str__ = __repr__
```
Resolution helper `resolve_alpaca_credentials(env="paper", environ=None, dotfile=None)` parallel to `resolve_credentials`.

### Limit-price sign convention
- OptionsRR `OrderSpec.limit_price`: **negative = debit, positive = credit** (tastytrade convention)
- Alpaca: **always positive**, side encoded in `side` / `order_class`
- Document the flip in the adapter's submit_order docstring with a worked example

### Symbol translation
- Equities: pass through (OCC root)
- Options: OCC-21 → Alpaca uses the same OCC-21 format → pass through, but verify against current Alpaca options API docs (changed in 2024). If divergence found, route through `symbology.py` with a new `occ21_to_alpaca` function and a round-trip test.
- SPX/NDX/RUT: detect by OCC root in `{SPX, SPXW, NDX, NDXP, RUT, RUTW}` → reject with `BrokerError` before any network call

### What NOT to build in this PR
- No retry/backoff policy (separate concern, follow-up PR or sub-LOCK)
- No order-state reconciliation (that's L5)
- No risk checks (that's L3)
- No sizing (L2) or intent (L1) — those produce the `OrderSpec` that this adapter consumes
- No exit-queue handling (L6)
- No options-chain caching (`get_option_chain` is a thin pass-through; caching is its own concern)
- No live-account constants. Anywhere. Not even commented out.

---

## Commit shape

Single squash-merge commit on `pr-l4-alpaca-paper-001` after CI green:

```
L4: Alpaca paper broker adapter

Sibling to tastytrade cert adapter (LOCK-028). Implements BrokerAdapter
Protocol against Alpaca paper endpoints via httpx + websockets. Paper-only
hard assertion in place_order/cancel_order (LiveTradingNotEnabled raised
otherwise). Equities + multi-leg options (≤4 legs); SPX/NDX/RUT rejected
with route hint (cash-settled index options remain on tastytrade).

Authority: LOCK-029 amendment-1 §A1, §A3, §A4, §A11 step 1.

- src/optionsr/agents/broker/alpaca_adapter.py (new)
- src/optionsr/agents/broker/config.py (AlpacaCredentials + resolver)
- src/optionsr/agents/broker/__init__.py (exports)
- tests/agents/broker/test_alpaca_adapter.py (new, hermetic)
- tests/agents/broker/test_alpaca_config.py (new)
- PROGRESS.md (session summary)
```

---

## PROGRESS.md section template

```
## 2026-06-21 · L4 · Alpaca paper broker adapter (PR-L4-AlpacaPaper-001)

Sibling to tastytrade cert adapter. Same BrokerAdapter Protocol, same
contracts, same activity-log discipline. Paper-only enforcement mirrors
LOCK-028 cert-only: place_order/cancel_order hard-assert env == "paper",
raise LiveTradingNotEnabled otherwise; cross-validated against
AlpacaCredentials.env at construction.

Transport: httpx (REST, pinned <0.28) + websockets (account + IEX quote
streams). No alpaca-py dependency — direct calls behind a
_BrokerGateway Protocol seam mirroring tastytrade's _SdkGateway.

Asset classes (LOCK-029 amendment-1 A4): equities + multi-leg options
≤4 legs wired day 1. SPX/NDX/RUT rejected with a route-to-tastytrade
BrokerError before any network call (cash-settled index options don't
trade on Alpaca).

Tests: hermetic with injected fake gateway; zero live network in CI.
Status-mapping table exhaustive; sign-flip on limit_price (OptionsRR
negative=debit ↔ Alpaca always-positive) documented and tested.

Out of scope: retry/backoff, reconciliation (L5), risk (L3), intent
(L1), sizing (L2), exit queue (L6). Authority: LOCK-029 amendment-1
§A1/A3/A4/A11 step 1. No new LOCK opened — A10 deemed not warranted
(deterministic adapter, no authority ambiguity).
```

---

## Definition of done

- [ ] Branch `pr-l4-alpaca-paper-001` pushed
- [ ] All acceptance tests above green locally
- [ ] `pytest -q`, `ruff check`, `mypy src/optionsr/agents/broker/` green
- [ ] PROGRESS.md updated
- [ ] PR opened against `main` with this prompt's mission paragraph as the body
- [ ] No banned phrases / no banned word anywhere
- [ ] Operator squash-merges; required-checks bypass per Master Plan v2 §14.3

After merge → next dispatch is **L3 Risk** (`agents/broker/risk.py` currently empty stub).