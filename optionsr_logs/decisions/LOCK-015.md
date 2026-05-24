# LOCK-015 · MarketState v1.2.0 — additive provider_mode + as_of_source fields
Date: 2026-05-24
Status: ACTIVE

## Decision

`MarketState` in `src/optionsr/contracts.py` is bumped from v1.1.0 to **v1.2.0**.
The bump is **additive only** — all existing fields (signatures, types, units) are
unchanged. Two new optional fields are appended with safe defaults:

```python
provider_mode: Literal["live", "historical"] = "live"
as_of_source: dict[str, str] = {}
```

### Field semantics

| Field | Type | Default | Purpose |
|---|---|---|---|
| `provider_mode` | `Literal["live", "historical"]` | `"live"` | Which provider populated this snapshot. `"live"` = ORATS REST path (existing); `"historical"` = `HistoricalMarketStateProvider` (new in PR-Q.4). |
| `as_of_source` | `dict[str, str]` | `{}` | Audit map: `source_name → manifest_uri` for each parquet that contributed. Empty in live mode. |

### Back-compat

v1.1.x JSON snapshots (which lack `provider_mode` and `as_of_source`) still
parse correctly because both new fields have default values. No existing signal
or agent code requires modification.

CI verification: `tests/contracts/test_marketstate_v120_back_compat.py` loads
a v1.1.x JSON snapshot and asserts it parses without error.

### Why additive (not a new contract)

Per LOCK-003 rule 2: a signature change to an existing `@stable_contract`
requires a new LOCK file AND a version bump. This is that bump. A separate
contract is not needed because the semantics of `MarketState` are unchanged —
it is still a read-only market-context snapshot. The new fields extend the
audit surface without altering any existing consumer's behaviour.

### LOCK-003 rule compliance

- New LOCK file: this file (LOCK-015) — ✓
- Version bump: `@stable_contract(version="1.2.0", lock="LOCK-015")` — ✓
- New LOCK cited in decorator: `lock="LOCK-015"` — ✓
- No existing field removed or type-changed — ✓

## Scope

LOCK-015 authorises ONLY the two additive fields above. Any further mutation
of `MarketState` (field removal, type change, rename) requires a successor LOCK.

## Evidence

- `optionsr_logs/handoffs/PR-Q.4_Lead-Platform_prompt.md` §2.2
- `optionsr_logs/handoffs/PR-Q.4_claude_kickoff.md` §"Build order" step 3
- LOCK-003 (original `@stable_contract` rules)
- LOCK-010 (v1.1.0 precedent — same additive pattern)

## Revoke conditions

Revoke only if:
- `MarketState` is superseded by a new contract (author successor LOCK in same PR).
- The two fields are removed (author successor LOCK marking LOCK-015 `SUPERSEDED`).

## Signatures

- Auditor: Charles Lyding
- Tester:  Lead-Platform (PR-Q.4 pytest suite)
- Risk:    Charles Lyding
