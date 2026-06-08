# LOCK-028 — Broker = tastytrade (sandbox-enforced; NO live-order path)

**Date:** 2026-06-08
**Lock ID:** LOCK-028
**Status:** ACTIVE
**Scope:** Broker execution surface — `src/optionsr/contracts.py` (`BrokerAdapter`
contract), `src/optionsr/agents/broker/**` (tastytrade adapter), `src/optionsr/lib/activity_log.py`
(durable execution trail), `scripts/broker/**` (operator-run verification), the root
`CLAUDE.md` broker hard-rule line, and `pyproject.toml` (IBKR/ib_async retirement).
**Tagline (commit):** LOCK-023 charter amendment per decision record
**Authority:** operator-authorized 2026-06-08 — "in the original plan we were supposed to
trade on interactive brokers but I want to trade on tastytrade" + autonomous-foundation
directive ("log everything so we can keep track").
**Filename note:** this record is intentionally named `LOCK-028.md` (bare number, no
descriptive suffix) so the `contract-compat.yml` LOCK-pairing extraction
(`sed -E 's|.*/LOCK-([0-9]+)\.md|\1|'`) resolves the number `028`; a suffixed name would
not match and would fail the contract gate (this PR modifies `contracts.py`).

---

## Decision

### D1 — Broker change to tastytrade; IBKR/`ib_async` retired

The execution broker for OptionsRR is **tastytrade** (tastyware). The previously-planned
Interactive Brokers integration and the `ib_async` SDK are **RETIRED**. The dead
`ib-async` dependency is removed from `pyproject.toml`. `ib_insync` remains permanently
banned (unchanged from the original charter).

### D2 — SDK pin

The broker SDK is **`tastytrade` (tastyware), pinned `tastytrade>=12.4,<13`** — the
current major line, which is OAuth-first (refresh-token grant, SDK-handled auto-refresh)
and fully `async`.

**The SDK is NOT a resolved `pyproject.toml` dependency in this PR.** `tastytrade` 12.x
requires `httpx>=0.28.1`, which conflicts with the pinned data-stack `httpx>=0.27,<0.28`
(consumed by the ORATS / Unusual Whales / Massive clients and `vcrpy`). Forcing an
`httpx` bump across the entire data stack inside a broker-foundation PR is out of scope
and a real regression risk. Therefore: the pin is recorded **here** (the governance
instrument); the adapter **lazy-imports** `tastytrade` and fails loud with install
guidance if it is absent; and `tastytrade` is installed in the **execution / verification
environment only**. **The `httpx`-stack unification is deferred to a future LOCK** (it is a
platform-wide data-layer decision, not a broker decision).

### D3 — ORATS remains the options-analytics source (FINAL)

tastytrade is an **execution** venue only. ORATS remains the canonical options-analytics /
research-data source. `ORATS_BASE_URL` and the ORATS client are **untouched** by this LOCK.
Execution data (the broker's live chain / DXLink quotes) is never substituted for ORATS
research data. Execution ≠ research data.

### D4 — Sandbox (cert) is for order-plumbing only; NO live-order path

- The sandbox environment is `api.cert.tastyworks.com` with **separate credentials**
  (a separately-registered cert app). The sandbox **resets every 24h** and its **fills are
  fake** — it is for order-plumbing / contract-conformance tests only and is **never** a
  paper-protocol record.
- **The adapter constructor takes `env` (`cert` | `prod`). `place_order` and `cancel_order`
  HARD-ASSERT `env == "cert"` and raise `LiveTradingNotEnabled` (a named exception citing
  LOCK-028) otherwise.** There is **NO flag, argument, or environment variable that
  bypasses this assertion.** Enabling live order entry is a **future code change under a
  future LOCK-029 live-risk charter** — not a config change. **After this PR there is NO
  live-order path anywhere in the codebase.**

### D5 — Credential hygiene (env-only, never committed, never logged)

- Credentials arrive **ONLY via environment** (process env, with fallback to a git-ignored
  project-root `.env`): prod set `TT_ENV`, `TT_CLIENT_ID`, `TT_CLIENT_SECRET`,
  `TT_REFRESH_TOKEN`; cert/sandbox set `TT_CERT_CLIENT_ID`, `TT_CERT_CLIENT_SECRET`,
  `TT_CERT_REFRESH_TOKEN`. A `.env.example` carries **placeholders only**; `.env` is
  git-ignored (verified).
- Token / secret material **must never appear in logs, exceptions, `repr`, or `str`**. The
  credential config object redacts on `repr`. The durable activity log (D6) redacts before
  every write.
- **Security precondition (operator, 2026-06-08):** the operator's first tastytrade OAuth
  app (created ~2026-06-08 00:29) was exposed in a chat screenshot and is **COMPROMISED**;
  the operator deleted it (confirmed 2026-06-08) and registers fresh prod + cert apps. No
  credential value was ever requested, echoed, or committed.

### D6 — Durable activity logging (the first execution surface)

The broker is the first execution surface and establishes the durable-logging pattern per
`optionsr_logs/policies/OBSERVABILITY_POLICY.md`. `src/optionsr/lib/activity_log.py` is an
append-only JSONL sink (atomic append + fsync; JSON-serializable guard; secret-redaction
guard) writing `optionsr_logs/activity/broker/<YYYY-MM-DD>.jsonl`, built on
`structured_log.emit_event` (no new dependencies). Every record carries `ts` (UTC ISO-ms),
`event`, `env`, `actor`, `correlation_id`, plus domain fields. The adapter logs every
interaction; one `correlation_id` threads an order's full lifecycle.

### D7 — Commissions documented, NOT applied

tastytrade commission schedule is recorded here for a **FUTURE cost LOCK**; it is **NOT**
applied. `config/costs.yaml` (LOCK-005) is **untouched** by this LOCK. The
tastytrade options commission is $1.00 per contract to open, $0.00 to close, capped at
$10.00 per leg; index options (SPX/SPXW/XSP) additionally carry the exchange/regulatory
proprietary-index fees. These figures are reference-only until a cost LOCK applies them.

## Why

The original OptionsRR charter assumed Interactive Brokers via `ib_async`. The operator
elected tastytrade for live execution. tastytrade exposes an OAuth-first, fully-async
Python SDK with a cert sandbox suitable for order-plumbing verification without live
capital. This LOCK changes the **execution venue only**; it makes **no predictive claim**,
introduces **no thesis**, and does **not** alter the four-metric advancement gate, the AFML
methodology, ORATS research data, or `config/costs.yaml`.

## Public API (new + changed)

```python
# src/optionsr/contracts.py — new @stable_contract surface (LOCK-028, version 1.0.0)
@stable_contract(version="1.0.0", lock="LOCK-028")
class BrokerAdapter(Protocol):
    async def get_accounts(self) -> list[str]: ...
    async def get_balances(self, account: str) -> dict[str, Any]: ...
    async def get_positions(self, account: str) -> list[dict[str, Any]]: ...
    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]: ...
    async def place_order(self, account: str, order: OrderSpec) -> OrderResult: ...
    async def cancel_order(self, account: str, order_id: str) -> None: ...
    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]: ...
    def stream_account(self, account: str) -> AsyncIterator[AccountEvent]: ...

# Frozen Pydantic models (ConfigDict(frozen=True)): OrderLeg, OrderSpec, OrderResult,
# Quote, AccountEvent. LIMIT-only, DAY-only for now; multi-leg vertical support.

# src/optionsr/agents/broker/tastytrade_adapter.py
class LiveTradingNotEnabled(RuntimeError): ...   # raised by place_order/cancel_order when env != "cert"
class TastytradeAdapter:  # implements BrokerAdapter via the pinned SDK; env in {"cert","prod"}
```

## Manifest re-pins (governance)

- `CLAUDE.md` and `src/optionsr/contracts.py` are **not** hash-pinned in
  `lock_manifest.txt`, so editing them requires **no** manifest re-pin.
- This record, `LOCK-028.md`, is appended to `optionsr_logs/decisions/lock_manifest.txt`
  (sha256, two-space, sha256sum-style) per `lock_integrity.yml`.

## Cross-references

- Amends the root `CLAUDE.md` hard-rule broker line (one-line diff).
- LOCK-005 — `config/costs.yaml` (untouched; commissions deferred to a future cost LOCK).
- LOCK-023 — strategy charter immutability (this record carries the standing
  charter-amendment tagline).
- `optionsr_logs/policies/OBSERVABILITY_POLICY.md` — the durable-logging policy D6 implements.
- `optionsr_logs/handoffs/PR-Tastytrade-Broker-Foundation_Lead_prompt.md` — the build spec.
- `docs/architecture/AUTONOMOUS_FOUNDATION_ROADMAP.md` — Phase 1.

## Conditions (revoke / amend if)

- A future **LOCK-029 live-risk charter** is required before any live-order path may exist;
  until then the `env == "cert"` hard-assertion stands with no bypass.
- The SDK pin (`tastytrade>=12.4,<13`) is amended only by a new decision record.
- If/when the data-stack `httpx` pin is unified to admit `httpx>=0.28`, a future LOCK may
  promote `tastytrade` into the resolved `pyproject.toml` dependency set.
- A future **cost LOCK** is required before tastytrade commissions enter `config/costs.yaml`.

## Signatures (Group C Governance Board)

Not a promotion PR — no sleeve advances to `current_paper` or `current_live`, and
`models/registry.yaml` is not touched. Per the §6.3 convention for machinery/platform PRs,
Board review is optional and operator merge governs. The load-bearing safety
(`env == "cert"` hard-assertion + `LiveTradingNotEnabled`, with no bypass) is enforced by
hermetic CI tests, not by reviewer attestation.
