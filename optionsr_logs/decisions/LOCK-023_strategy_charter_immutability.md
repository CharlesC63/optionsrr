# LOCK-023 — Strategy Charter Immutability

**Date:** 2026-05-25
**Status:** ESTABLISHED
**Author:** Charles Lyding

## What

`feature_registry/strategy_charter/` is the canonical specification of every
OptionsRR strategy. Each YAML in this directory is hash-pinned in
`optionsr_logs/decisions/lock_manifest.txt`. Edits require a decision record
citing LOCK-023.

## Why

Strategy specifications drift over time as code evolves. Without immutability:

- Backtests stop matching production behavior.
- AFML verdicts become unreproducible.
- Cross-strategy comparisons lose validity.

LOCK-023 binds every strategy's economic rationale, entry filters, exit rules,
labeling logic, and expected metrics to a hash. Any modification requires an
explicit amendment record citing LOCK-023 by name.

## Scope

- ALL files under `feature_registry/strategy_charter/` (YAML + summary
  markdown).
- Hash-pin tracking: `optionsr_logs/decisions/lock_manifest.txt` (the
  existing repo-wide manifest; charter entries use relative paths
  `../../feature_registry/strategy_charter/<name>` per the manifest's
  convention).
- Runtime enforcement: `src/optionsr/strategies/validator.py` —
  `verify_charter_hash()` + `CharterDriftError`.
- Pre-commit enforcement: `.claude/hooks/charter-immutable.sh`.
- CI enforcement: `tests/test_strategy_charter_drift.py`.

## Amendment procedure

1. Write a decision record at
   `optionsr_logs/decisions/LOCK-023_amendment_<NNN>_<topic>.md` citing the
   `strategy_id`, the field(s) being amended, and the rationale.
2. Bump the `version:` field in the YAML.
3. Re-pin the file hash in `optionsr_logs/decisions/lock_manifest.txt`
   (replace the prior line; do not append a duplicate).
4. Commit the YAML edit + manifest re-pin + decision record in a single
   commit whose message contains the exact string:

       LOCK-023 charter amendment per decision record

   The `.claude/hooks/charter-immutable.sh` hook blocks commits that touch
   `feature_registry/strategy_charter/` without that tagline; the CI drift
   gate fails if the manifest re-pin is missing.

## Path conventions (carry-forward)

The `optionsr_logs/decisions/lock_manifest.txt` manifest stores paths
relative to its own directory. Existing entries in the manifest follow
this convention (e.g., `../../feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`),
so charter pins use the same form:

    <sha>  ../../feature_registry/strategy_charter/strategy_001_b3_caprev_4stack.yaml

The drift-gate test and the runtime validator both resolve manifest paths
against the manifest's parent directory before comparing.

## Strategies etched under this LOCK (cumulative across PR-Charter-1 / 2 / 3 / 4)

- PR-Charter-1 (this PR): Bucket A
  - `strategy_001_b3_caprev_4stack`
  - `strategy_002_sm_congress_4stack`
  - `strategy_003_opex_pin_4stack`
  - `strategy_004_disp_shortcorr_4stack`
- PR-Charter-2: Bucket B Tier-1 (005–013) — pending
- PR-Charter-3: Bucket B Tier-2 + Bucket C (014–024) — pending
- PR-Charter-4: Bucket D + Bucket E (025–030) — pending

## Relationship to existing LOCKs

LOCK-023 does not supersede or modify LOCK-001 through LOCK-022. Existing
locks govern indicators (LOCK-019 TS-VRP, LOCK-020 S-SKEW, LOCK-022 DISP),
gates (LOCK-016 visual-only linter, LOCK-017 ≤5-feature primary-model cap,
LOCK-018 four-metric advancement gate), and schema bibles (LOCK-ORATS-AUDIT).
LOCK-023 sits one level above and treats the strategy YAML — which composes
those other contracts — as the unit of immutability. A strategy YAML that
references a hash-pinned indicator (e.g., `lock_dependencies: [LOCK-019]`)
inherits that indicator's immutability transitively.

## Initial etch

This PR (PR-Charter-1) is the first amendment. The commit message contains
the LOCK-023 amendment tagline because the very act of adding a charter
file is the first amendment under this lock.
