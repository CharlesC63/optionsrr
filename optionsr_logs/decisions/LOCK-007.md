# LOCK-007 · Two sleeve layers: 12 strategy sleeves consume 6 signal sleeves; signal sleeves never trade
Date: 2026-05-16
Status: ACTIVE

## Decision

OptionsRR has exactly two sleeve layers:

1. **Strategy sleeves** (12, canonical): A, A-195, A2, B1, B3, MR, QB, I39, I78, 0DTE, D, M. Each produces trades. Each is subject to the four-metric ship rule. Each lives in `src/optionsr/sleeves/<ID>/` with the standard skeleton (`spec.yaml`, `features.py`, `primary_model.py`, `meta_labeler.py`, `pipeline.py`, `bet_sizing.py`, `tests/`).
2. **Signal sleeves** (6, canonical): S-IV, S-FLOW, S-GEX, S-NETP, S-DP, S-SM. Each produces features and primary-model probabilities. None produces trades. Each lives in `src/optionsr/signals/<ID>/` with skeleton (`client.py`, `features.py`, `spec.yaml`, `tests/`).

**Import rules** (CI-enforced via `import_linter.yml`):

- A strategy sleeve **may** import from `src/optionsr/signals/`.
- A strategy sleeve **may NOT** import from another strategy sleeve.
- A signal sleeve **may NOT** import from any strategy sleeve.
- A signal sleeve **may NOT** call any broker or execution endpoint.

The full import contract chain:

```
agents → sleeves → signals → indicators → validation → data → lib
```

Each arrow is one-way only. Reverse imports fail CI.

**Roster freeze.** The 12 strategy sleeves and 6 signal sleeves are frozen by name. No silent additions. No silent retirements. Rename via successor LOCK. Add via successor LOCK + corresponding update to `docs/sleeves/catalog.md` or `docs/signals/catalog.md`.

## Evidence

- `OptionsRR_CLAUDE_MANUAL.md` §1, §2, §8.
- OptionsR audit: strategy sleeves importing from each other produced a tightly coupled graph that made any one sleeve's parameter change a global event. The two-layer pattern with signal sleeves as the only shared substrate cuts the coupling at the right joint.

## Conditions (revoke if X happens)

Revoke only if a third sleeve layer is required (e.g., a hedging-overlay layer that wraps strategy outputs). The two existing layers' rules must survive any such expansion.

## Signatures

- Auditor: Charles Lyding
- Tester:  Charles Lyding
- Risk:    Charles Lyding
