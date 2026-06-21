# LOCK-029 — Broker stack closure (tastytrade-only; httpx unification path)

**Status:** ACTIVE (operator self-ratified per Master Plan v2 §14.3; D7.1–D7.7 pre-verified at DRAFT; no enforcement code required — invariants enforced by LOCK-028 adapter + `@stable_contract` discipline + import-ban test)
**Date drafted:** 2026-06-20
**Operator:** Charles Lyding
**Builds on:** LOCK-028 (Broker = tastytrade; sandbox-enforced; NO live-order path)
**Supersedes:** the aspirational "tastytrade + Alpaca paper" multi-broker framing previously implied by archived doctrine (`optionsr_logs/archive/guilds/devs.md`) and the residual `BrokerAdapter` Protocol comment surface.
**Superseded by:** —
**Folds:** —

---

## Context

LOCK-028 (2026-06-08) installed tastytrade as the execution broker, retired
IBKR / `ib_async`, defined the `BrokerAdapter` Protocol on `src/optionsr/contracts.py`,
and built the tastytrade adapter with a hard cert-sandbox boundary (no live-order
path). One year of operational use later, the broker stack reality is:

1. **One adapter exists.** `src/optionsr/agents/broker/tastytrade_adapter.py`.
2. **No Alpaca code anywhere in the repo.** The "tastytrade + Alpaca paper"
   framing in archived doctrine was aspirational and was never built.
3. **The `BrokerAdapter` Protocol** (`@stable_contract version=1.0.0 lock=LOCK-028`)
   has not been stress-tested against a second adapter — only against tastytrade
   plus the in-memory fake gateway used in unit tests.
4. **LOCK-028 §D2 deferred** the `httpx` stack conflict: tastytrade 12.x requires
   `httpx>=0.28.1`, but the data stack (ORATS, Unusual Whales, Massive, `vcrpy`)
   is pinned `httpx>=0.27,<0.28`. The tastytrade SDK is lazy-imported and installed
   only in the execution / verification environment; the data stack pin is
   untouched. The deferral has no scheduled resolution.
5. **There is no live-order path.** Cert sandbox is the only execution tier.
   `place_order` / `cancel_order` hard-assert `env == "cert"`.

LOCK-029 is a **closure LOCK**, not a build LOCK. It does not introduce a second
broker, does not modify the Protocol, and does not change the cert-sandbox
boundary. It ratifies the present steady state as **the** broker stack until a
future LOCK explicitly extends it, and it commits to a scheduling order for the
`httpx` unification that future broker / live work will require.

---

## Sub-decisions

### D1 — Broker stack is tastytrade-only until a future LOCK extends it

The OptionsRR execution broker stack is, at LOCK-029 ratification:

| Slot | Broker | Status | Tier |
|---|---|---|---|
| Execution | tastytrade (tastyware SDK, OAuth-first, async) | ACTIVE per LOCK-028 | cert sandbox only |
| Paper | — | not built | — |
| Live | — | NOT permitted by code (cert-only assertion) | — |

No second broker adapter is built and none is required by current scope. The
aspirational "tastytrade + Alpaca paper" framing previously implied by archived
doctrine is **withdrawn**. If a paper or live tier is later needed, it is the
subject of a future LOCK (provisionally LOCK-NN, not pre-allocated).

### D2 — `BrokerAdapter` Protocol is the canonical multi-broker contract

`src/optionsr/contracts.py` `BrokerAdapter` (`@stable_contract version=1.0.0 lock=LOCK-028`)
is **the** broker contract. Any future adapter (Alpaca paper, Alpaca live, IBKR
return, another tastytrade tier, anything) MUST implement this Protocol.

Implication: the Protocol's design choices made under LOCK-028 — async surface,
sequence-of-`Quote` streaming, `OrderSpec` LIMIT-only-DAY-only single-leg, hard
cert-assert in `place_order` / `cancel_order` — are now **load-bearing** for any
extension. Any second adapter that cannot satisfy them is rejected at the
contract gate; modification of the Protocol surface itself requires a new LOCK
(per the `@stable_contract` discipline).

### D3 — `httpx` stack unification is a prerequisite for any second adapter or any paper tier

LOCK-028 §D2 noted the `httpx` conflict and deferred it. LOCK-029 fixes the
ordering:

> **Before any second broker adapter, any paper tier, or any live tier may be
> built, the data stack MUST be unified to `httpx>=0.28`.**

The data stack consumers requiring the bump assessment:

- ORATS client (`src/optionsr/data/orats/`)
- Unusual Whales client (`src/optionsr/data/unusual_whales/`)
- Massive client (`src/optionsr/data/massive/`)
- `vcrpy` test cassettes

The unification itself is a separate LOCK (provisionally **LOCK-NN-httpx**, not
pre-allocated under any number). LOCK-029 does not specify the implementation;
it specifies the **ordering invariant**: no broker-stack expansion may overtake
the httpx bump.

This invariant becomes a check Claude Code must respect when planning broker
PRs: a PR that introduces a second broker adapter while the data stack is still
pinned `httpx<0.28` violates LOCK-029 §D3 and must be rejected.

### D4 — Cert-sandbox boundary is permanent until a paper/live LOCK explicitly opens it

The hard `env == "cert"` assertion in
`src/optionsr/agents/broker/tastytrade_adapter.py` `place_order` / `cancel_order`
is **invariant**. No flag, argument, environment variable, configuration value,
or runtime override may bypass it. The assertion can be removed only by a new
LOCK that explicitly opens a paper or live tier and supplies:

- A named tier (e.g. `"paper"`, `"live"`)
- The credentials surface for that tier
- The activity-log / audit trail required for that tier
- The risk controls that gate the tier (sizing caps, daily-loss kill, etc.)
- The operator-authorization clause for that tier

LOCK-029 explicitly does NOT supply any of those. It locks the cert-only state
in place until a paper/live LOCK ratifies otherwise.

### D5 — `scripts/broker/**` is operator-only

The operator-run verification scripts under `scripts/broker/**` are operator
authority (LOCK-040 authority class: `operator`). They are not in any quant's
`write_scope`. They produce execution traces in the durable activity log and
are the only sanctioned interactive entry point into the cert sandbox.

This is a label-only clarification — `scripts/broker/**` was already de-facto
operator territory; LOCK-029 records it formally.

### D6 — Banned imports stay banned

LOCK-028 banned `ib_insync`. `ib_async` was retired. LOCK-029 reaffirms:

| Module | Status | Test that enforces |
|---|---|---|
| `ib_insync` | BANNED (permanent) | `tests/data/test_market_state_producer.py::banned-imports` |
| `ib_async` | RETIRED (not a dependency; do not reinstate without a new LOCK) | (no test; do not add as dep) |
| `thetadata` / `theta_data` | BANNED (LOCK-028 era data-source decision) | same test |
| `polygon` | BANNED (LOCK-028 era data-source decision) | same test |

The existing import-ban test at `tests/data/test_market_state_producer.py` is the
enforcement surface. Adding any banned module reinstates a closed LOCK debate
without a LOCK, which is forbidden.

### D7 — Acceptance criteria

| # | Criterion |
|---|---|
| D7.1 | `find src/optionsr/agents/broker -maxdepth 1 -type f -name "*.py"` returns exactly: `__init__.py`, `config.py`, `errors.py`, `symbology.py`, `tastytrade_adapter.py`. No other adapter files. |
| D7.2 | `grep -rni "alpaca" src/ tests/ scripts/` returns no matches (no Alpaca code anywhere). |
| D7.3 | `grep -niE "^[[:space:]]*\"?ib_async|^[[:space:]]*\"?ib_insync" pyproject.toml` returns no matches (no IBKR SDK as a declared dependency line). Comment mentions of retired modules are allowed. |
| D7.4 | `src/optionsr/contracts.py` contains a `BrokerAdapter` Protocol decorated `@stable_contract(version="1.0.0", lock="LOCK-028")`. |
| D7.5 | `src/optionsr/agents/broker/tastytrade_adapter.py` contains the substring `env == "cert"` at least twice (place_order + cancel_order). |
| D7.6 | `tests/data/test_market_state_producer.py` contains a banned-imports check that includes `"ib_insync"`. |
| D7.7 | `optionsr_logs/decisions/lock_manifest.txt` has a `LOCK-029_broker_stack_closure.md` line with this file's SHA-256. |

### D8 — Deferred / out of scope

- Building an Alpaca paper adapter
- Building any live-order path
- Implementing the `httpx>=0.28` stack unification (named as a future LOCK; not
  this one)
- Extending the `BrokerAdapter` Protocol (multi-leg orders, GTC, MARKET, etc.)
- A reconciliation / fills-feed surface beyond the existing `stream_account`
  iterator

Each of the above is a candidate future LOCK; none is required by LOCK-029.

### D9 — Rollback plan

LOCK-029 is a closure / labels LOCK. It introduces no code. Rollback is a
single `git revert` of the ratify commit. No data is destroyed; no contract
surface is altered; the runtime stack is bit-identical with or without LOCK-029.
The only consequence of a revert is that the ordering invariant in D3 and the
permanence of the cert-only state in D4 become un-recorded — i.e. the project
loses the governance anchor but no executable behavior changes.

### D10 — Sequencing

LOCK-029 enforcement is **a single ratify commit** on `main`:

1. Append `LOCK-029_broker_stack_closure.md` line to `lock_manifest.txt`
2. Flip this file's status DRAFT → ACTIVE
3. Single commit, operator-self-ratify per Master Plan v2 §14.3, required-checks bypass

There is **no enforcement code** to ship under LOCK-029 — every invariant it
records is already enforced by LOCK-028's tastytrade adapter, the import-ban
test, and the `@stable_contract` discipline. LOCK-029 only ratifies the state.

### D11 — What LOCK-029 does NOT mean

To pre-empt misreading:

- LOCK-029 does **NOT** forbid future Alpaca / multi-broker work. It defers it
  behind the D3 ordering invariant.
- LOCK-029 does **NOT** commit to a date for the `httpx` bump. It commits only
  to its place in the sequence (before any broker extension).
- LOCK-029 does **NOT** alter LOCK-028. LOCK-028 stays ACTIVE; LOCK-029 builds
  on it.
- LOCK-029 does **NOT** retire the `BrokerAdapter` Protocol. The Protocol
  remains the canonical contract; LOCK-029 makes that explicit for future
  extensions.

---

## Notes

LOCK-029 is the **third closure LOCK** in the LOCK-040 → LOCK-041 → LOCK-042 →
LOCK-029 sequence — each one ratifies a present steady state and forces future
work to compose against it rather than reopening it. The trilogy LOCK-040 / 041
/ 042 closed the quant authority surface; LOCK-029 closes the broker
authority surface symmetrically.

The broker stack is now a single, well-understood adapter with a cert-only
boundary, a Protocol contract that future adapters MUST satisfy, and an
ordering rule that prevents premature extension. Future work — paper trading,
live trading, second broker, Protocol extension — is unblocked but properly
sequenced.
