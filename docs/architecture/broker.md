# Broker integration — tastytrade (LOCK-028)

OptionsRR executes through **tastytrade** (tastyware SDK). IBKR / `ib_async` is
retired (LOCK-028). This document covers adapter usage, the environment matrix,
the hard sandbox boundary, and the cert sandbox's quirks.

> **There is no live-order path.** `place_order` / `cancel_order` hard-assert
> `env == "cert"` and raise `LiveTradingNotEnabled` otherwise. Enabling live order
> entry is a future code change under a future **LOCK-029 live-risk charter** — not
> a config change, env var, or flag. There is no bypass.

## Components

| Module | Role |
|---|---|
| `optionsr.contracts.BrokerAdapter` | `@stable_contract` Protocol (mypy --strict surface). |
| `optionsr.contracts.{OrderLeg,OrderSpec,OrderResult,Quote,AccountEvent}` | Frozen payloads. LIMIT-only, DAY-only. |
| `optionsr.agents.broker.TastytradeAdapter` | Adapter over the pinned SDK; cert enforcement + logging. |
| `optionsr.agents.broker.symbology` | OCC + DXLink symbol construction (SPX/SPXW/SPY/XSP). |
| `optionsr.agents.broker.config` | Credential resolution (env -> git-ignored `.env`), redacting repr. |
| `optionsr.lib.activity_log` | Durable append-only JSONL trail (OBSERVABILITY_POLICY). |
| `scripts/broker/verify_sandbox.py` | Operator-run cert order-plumbing checklist. |
| `scripts/broker/verify_quotes.py` | Operator-run prod read-only quote smoke test. |

## SDK pin and the httpx caveat

The SDK is pinned **`tastytrade>=12.4,<13`** in LOCK-028 but is **not** a resolved
`pyproject.toml` dependency: tastytrade 12.x requires `httpx>=0.28.1`, which
conflicts with the pinned data-stack `httpx>=0.27,<0.28` (ORATS/UW/Massive +
vcrpy). The adapter therefore **lazy-imports** `tastytrade`; install it in the
execution/verify environment:

```bash
pip install 'tastytrade>=12.4,<13'      # in the venv that runs the verify scripts
```

The httpx-stack unification (which would let tastytrade enter the resolved deps)
is deferred to a future LOCK.

## Environment matrix

Credentials arrive ONLY via the environment, falling back to a git-ignored
project-root `.env` (`.env.example` is the committed template). Never commit or
log a credential value.

| env | base URL | order entry | credential vars |
|---|---|---|---|
| `cert` | `api.cert.tastyworks.com` | **allowed** (fake fills) | `TT_CERT_CLIENT_ID`, `TT_CERT_CLIENT_SECRET`, `TT_CERT_REFRESH_TOKEN` |
| `prod` | `api.tastyworks.com` | **blocked** (`LiveTradingNotEnabled`) | `TT_ENV`, `TT_CLIENT_ID`, `TT_CLIENT_SECRET`, `TT_REFRESH_TOKEN` |

Read and stream operations (`get_accounts`, `get_balances`, `get_positions`,
`get_option_chain`, `stream_quotes`, `stream_account`) are allowed in **both**
environments. Only `place_order` / `cancel_order` are cert-gated.

## Usage

```python
from optionsr.agents.broker import TastytradeAdapter

# cert (sandbox) -- order entry allowed
adapter = TastytradeAdapter.from_env("cert")
accounts = await adapter.get_accounts()
result = await adapter.place_order(accounts[0], spec)   # OK in cert
await adapter.cancel_order(accounts[0], result.order_id)

# prod -- read-only; order entry raises
prod = TastytradeAdapter.from_env("prod")
async for q in prod.stream_quotes(["SPY"]):             # OK (read-only)
    ...
await prod.place_order(...)                              # raises LiveTradingNotEnabled
```

For hermetic tests, inject a fake gateway: `TastytradeAdapter("cert", gateway=fake)`.

## Symbology

```python
from datetime import date
from optionsr.agents.broker import symbology as sym

sym.occ_symbol("SPXW", date(2025, 6, 20), "P", 5000)     # 'SPXW  250620P05000000'
sym.dxlink_symbol("SPXW", date(2025, 6, 20), "P", 5000)  # '.SPXW250620P5000'
sym.resolve_symbols("SPX", date(2025, 6, 18), "C", 6000) # -> (occ, dxlink) with root SPXW
```

- **OCC** (orders): root left-justified/space-padded to 6, `YYMMDD`, `C/P`,
  strike `price*1000` zero-padded to 8. Always 21 chars.
- **DXLink** (quotes): leading `.`, root, `YYMMDD`, `C/P`, minimal-decimal strike.
- **SPX vs SPXW:** the 3rd-Friday AM-settled monthly is `SPX`; weeklies / EOM /
  daily-0DTE (PM-settled) are `SPXW`. A 3rd-Friday date can carry both — pass an
  explicit `root` for the PM/weekly leg on that date.

## Cert sandbox quirks

- **Daily reset:** the cert environment resets every 24h; accounts/orders do not
  persist across the reset.
- **Fake fills:** cert fills are synthetic. Cert is for order-plumbing/contract
  conformance only and is **never** a paper-protocol record (LOCK-028).
- **Symbol gaps:** the cert sandbox may not list SPX/SPXW; `verify_sandbox.py`
  defaults to `SPY` and accepts `--symbol`.
- **Separate app:** cert requires a separately-registered OAuth app at
  developer.tastytrade.com with its own `TT_CERT_*` credentials.

## Observability

Every adapter interaction is logged to `optionsr_logs/activity/broker/<YYYY-MM-DD>.jsonl`
(append-only, fsync, secret-redacted) with `ts`, `event`, `env`, `actor`,
`correlation_id`, plus domain fields. One `correlation_id` threads an order's
lifecycle (`broker.order_submit` -> `broker.order_ack`). The verify scripts log
their runs too, so every cert order placed/cancelled is on the durable trail. A
blocked prod order logs `broker.live_blocked` and never logs a submit.

## Commissions

tastytrade commissions are recorded in LOCK-028 for a **future cost LOCK**; they
are **not** applied. `config/costs.yaml` (LOCK-005) is untouched.
