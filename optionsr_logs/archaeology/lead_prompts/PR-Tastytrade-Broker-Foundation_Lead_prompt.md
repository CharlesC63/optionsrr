# PR-Tastytrade-Broker-Foundation — LOCK-028 broker amendment + BrokerAdapter contract + tastytrade adapter (sandbox-enforced; NO live-order path)

**Branch:** `feat/tastytrade-broker-foundation`
**Run order:** after campaign #4 (`PR-NearMiss-OOS-Readjudication`) completes; before
campaign #5. Platform/Runtime work — NO thesis, NO predictive claims.
**Roadmap:** `docs/architecture/AUTONOMOUS_FOUNDATION_ROADMAP.md` (Phase 1). Commit it
with this PR if untracked (READ-ONLY content).

## Security preconditions (verify with the operator before coding)

1. The operator's first tastytrade OAuth app (created ~2026-06-08 00:29) was exposed
   in a chat screenshot and is COMPROMISED. The operator must have deleted it and
   created a fresh one. **Never ask for, echo, or commit credential values.**
2. Credentials arrive ONLY via environment: `TT_ENV` (`cert`|`prod`), `TT_CLIENT_ID`,
   `TT_CLIENT_SECRET`, `TT_REFRESH_TOKEN` (prod set) and `TT_CERT_CLIENT_ID`,
   `TT_CERT_CLIENT_SECRET`, `TT_CERT_REFRESH_TOKEN` (sandbox set — separate app
   registered at developer.tastytrade.com). Commit `.env.example` with placeholders;
   assert `.env` is git-ignored.

## Task 0 — LOCK-028 decision record (commit FIRST)

`optionsr_logs/decisions/LOCK-028_broker_tastytrade.md`, tagline verbatim:
**"LOCK-023 charter amendment per decision record"** — operator-authorized 2026-06-08
("in the original plan we were supposed to trade on interactive brokers but I want to
trade on tastytrade"). Record: broker = tastytrade; IBKR/`ib_async` retired; SDK =
`tastytrade` (tastyware) PINNED to the current major (≥12, OAuth auto-refresh);
ORATS remains the options-analytics source (FINAL — execution ≠ research data);
sandbox = `api.cert.tastyworks.com` (separate creds, resets every 24h, fills are
fake — order-plumbing tests only, never a paper-protocol record); live-order path
PROHIBITED until a future LOCK-029 live-risk charter. Amend the root `CLAUDE.md`
hard-rule line "`ib_async`. Never `ib_insync`." to: "Broker = tastytrade via the
pinned `tastytrade` SDK (LOCK-028). `ib_async`/IBKR retired; never `ib_insync`." —
**minimal one-line diff, nothing else in that file**, manifest re-pin if hashed.

## Task 1 — `BrokerAdapter` stable contract (Platform lane)

In `src/optionsr/contracts.py` (mypy --strict surface): `@stable_contract` Protocol
`BrokerAdapter` — `get_accounts()`, `get_balances(account)`, `get_positions(account)`,
`get_option_chain(symbol, expiration)`, `place_order(account, OrderSpec) -> OrderResult`,
`cancel_order(account, order_id)`, `stream_quotes(symbols) -> AsyncIterator[Quote]`,
`stream_account(account) -> AsyncIterator[AccountEvent]`. Frozen dataclasses
`OrderSpec` (single-leg + multi-leg vertical support: legs of (occ_symbol, action,
qty), order type LIMIT only for now, TIF DAY, price), `OrderResult`, `Quote`,
`AccountEvent`. Keep the surface minimal — extension needs a contract PR.

## Task 2 — tastytrade adapter (Runtime lane)

`src/optionsr/agents/broker/tastytrade_adapter.py` implementing the contract via the
pinned SDK (OAuth session from env per `TT_ENV`; auto-refresh is SDK-handled).
- **Sandbox enforcement (the load-bearing safety):** the adapter constructor takes
  `env`; `place_order`/`cancel_order` HARD-ASSERT `env == "cert"` and raise
  `LiveTradingNotEnabled` (a named exception citing LOCK-028) otherwise. There is NO
  flag, env var, or argument that bypasses this — enabling live is a future code
  change under LOCK-029, not a config change.
- Token material must never appear in logs/exceptions (`repr` redaction on config).
- SPX option symbology: OCC symbol construction for SPX/SPXW 0DTE strikes + a
  resolver from (underlying, expiry, strike, right) → streamer symbol (DXLink) and
  OCC (orders). Unit-test the symbology against hand-built fixtures (SPXW weekly
  vs SPX monthly roots).

## Task 3 — verification scripts (network, operator-run, NOT in CI)

`scripts/broker/verify_sandbox.py`: cert env — accounts, balances, fetch an SPX (or
SPY if cert lacks SPX) chain, place a 1-lot deep-OTM LIMIT vertical far from the
market, confirm working, cancel, confirm canceled, stream 30s of account events.
Prints a checklist; exits nonzero on any failure. `scripts/broker/verify_quotes.py`:
prod env READ-ONLY — DXLink stream 60s of SPX/SPY/XSP quotes, print staleness stats
(this is also the Phase-3 paper-fill quote source smoke test). Document both in the
PR description as operator-run steps.

## Task 4 — tests (hermetic, CI)

Mock-SDK unit tests: contract conformance, sandbox enforcement (prod `place_order`
raises `LiveTradingNotEnabled` — the most important test in this PR), symbology
golden fixtures, redaction (token never in `repr`/`str`/log records), `.env`
git-ignore assertion, OrderSpec validation (LIMIT-only, DAY-only, leg sanity).
No network in CI; the Task-3 scripts are marked operator-run.

## Task 5 — docs + logs + PR

`docs/architecture/broker.md` (adapter usage, env matrix, sandbox quirks: daily
reset, fake fills, possible symbol gaps); PROGRESS/MASTER_LOG; PR vs `main`,
9/9 CI green.

## Hard constraints

No live-order path (the assertion + named exception are non-negotiable); no thesis
content; ORATS + `ORATS_BASE_URL` untouched; `config/costs.yaml` untouched (LOCK-005
— tastytrade commissions are documented in LOCK-028 for a FUTURE cost LOCK, not
applied); no credential values anywhere in the repo or logs; no Claude trailers;
"advancement gate" terminology; deterministic CI; root CLAUDE.md change limited to
the single LOCK-028 line.

## Done means

LOCK-028 committed first; contract + adapter + sandbox enforcement landed; symbology
and redaction tested; verify scripts ready for operator; CLAUDE.md one-line
amendment under the tagline; 9/9 CI green; PR open vs `main`; awaiting operator
merge + operator-run sandbox verification.

---
*Origin: operator 2026-06-08 — broker change to tastytrade + autonomous-foundation
directive. Phase 1 of `AUTONOMOUS_FOUNDATION_ROADMAP.md`.*
