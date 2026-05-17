# LOCK-003 · `@stable_contract` requires explicit LOCK reference for any signature change
Date: 2026-05-16
Status: ACTIVE

## Decision

Every function that crosses a group boundary — Quants → Runtime, Runtime → Quants, Runtime → Board, Board → Runtime — is decorated with `@stable_contract` from `src/optionsr/lib/stable.py` and defined in `src/optionsr/contracts.py`. Example:

```python
@stable_contract(version="1.0.0", lock="LOCK-003")
def agent_step(state: TradingState) -> AgentOutput:
    ...
```

**Rules.**

1. `src/optionsr/contracts.py` is the **only** file under `mypy --strict`. The rest of the codebase is mypy-lenient by design.
2. Any change to an existing `@stable_contract`-decorated function signature requires:
   - A new LOCK file added in the same PR (CI-checked).
   - A version bump on the decorator's `version=` argument (CI-checked).
   - The new LOCK's number cited in the decorator's `lock=` argument (CI-checked).
3. Adding a new `@stable_contract` function does not require a new LOCK on its own — it requires citing the LOCK that authorised the new interface (commonly LOCK-001 for the initial roster).
4. Removing a `@stable_contract` function requires a successor LOCK marking the prior contract `SUPERSEDED-BY-LOCK-MMM`.

CI workflow `contract-compat.yml` enforces every rule above on every PR.

## Evidence

- `OptionsRR_CLAUDE_MANUAL.md` §7.3, §8.
- OptionsR audit: silent breaking-change to an agent signature (added kwarg with no default) caused a four-hour runtime outage. The mypy-strict-on-contracts pattern catches this at PR time.

## Conditions (revoke if X happens)

Revoke only if the project moves off Python or off mypy. The principle — frozen cross-group interfaces with explicit version + LOCK — must be reinstated under any successor type system.

## Signatures

- Auditor: Charles Lyding
- Tester:  Charles Lyding
- Risk:    Charles Lyding
