# LOCK-010 · `MarketState` extended to v1.1.0 — additive non-breaking (LOCK-006 feature fields)
Date: 2026-05-20
Status: ACTIVE

## Decision

`MarketState` (LOCK-003) is extended from v1.0.0 to v1.1.0 by adding six
optional fields required by the LOCK-006 regime classifier.  All new fields
carry safe defaults (`None` for floats, `False` for booleans) so every existing
call site that constructs `MarketState(...)` without the new fields continues to
work unchanged.  This is a semver **minor** bump — additive, non-breaking.

### New fields

| Field | Type | Default | Purpose |
|---|---|---|---|
| `spy_logret_lag1` | `Optional[float]` | `None` | Lag-1 SPY log return (close-to-close). `None` when not yet available. |
| `vix_slope` | `Optional[float]` | `None` | VIX term-structure slope (VIX3M − VIX, vol points). `None` when feed is degraded. |
| `gex_total` | `Optional[float]` | `None` | OI-weighted total gamma exposure ($/1% move, ORATS-derived). `None` when ORATS feed is degraded. |
| `gex_cp_ratio` | `Optional[float]` | `None` | Call GEX / total absolute GEX, in [0, 1]. `None` when `gex_total` is `None`. |
| `vix_slope_available` | `bool` | `False` | `True` iff `vix_slope` is populated and trustworthy. |
| `gex_available` | `bool` | `False` | `True` iff `gex_total` AND `gex_cp_ratio` are populated and trustworthy (produced atomically by the ORATS feed). |

`spy_logret_lag1` does not get an availability flag: `Optional[float]` + `None`
is unambiguous for a pure-math field with no upstream feed-health distinction.

### Regime-node wiring

`src/optionsr/agents/regime.py:_market_state_to_feature_vector()` is updated to
consume the new fields directly.  When a field is `None` the function falls back
to `0.0` (strategy-(b) zero-impute from spec.yaml), preserving the prior
behaviour for degraded-feed bars.  The multi-paragraph "MarketState v1.0.0 does
not carry all 7 LOCK-006 features" apology block is removed.

### What this PR does NOT do

Populating the new fields in live `MarketState` snapshots (i.e., the producer
side — reading ORATS feeds and constructing `MarketState` instances) is a
separate Devs/Runtime concern (PR-P.2.3.b, owner Lead-Runtime).  Until that
producer PR lands, the new fields will be `None` in production and zero-imputed
by the regime node; the contract is now in place and the producer work has a
clean target.

## Rationale

The existing `regime_v0_1_0` deployment was effectively running as a 2-feature
degenerate in paper trading because 5 of the 7 LOCK-006 features were hardcoded
to `0.0` in `regime.py`.  This extension makes 6 of the 7 features wirable
end-to-end once the producer is updated.  (The 7th — `x2_spy_atm30iv` —
already worked via `vix_last`.)

## Evidence

- LOCK-003 (Platform contract ownership — `@stable_contract`).
- LOCK-006 (Regime feature schema: `x1_spy_logret_lag1` … `x7_iv_available`).
- LOCK-001 (Platform allow-list: only `contracts.py` and `lib/` are in scope).
- Handoff: `optionsr_logs/handoffs/PR-P2_3_Lead-Platform_marketstate_prompt.md`.

## Conditions (revoke if X happens)

Revoke only if `MarketState` is superseded by a v2.0.0 breaking change (which
would require a new LOCK).  The optional-field pattern and the additive-only
constraint on minor bumps must survive any successor.

## Signatures

- Auditor: Charles Lyding
- Tester:  Charles Lyding
- Risk:    Charles Lyding
