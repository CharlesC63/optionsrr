# Strategy Charter v2 — etching registry (LOCK-034 D5)

This directory holds the **v2 system charters**, one per LOCK-034 D1 system:

```
feature_registry/strategy_charter_v2/
  H0/<system_id>.yaml      H1/<system_id>.yaml
  H2/<system_id>.yaml      H3/<system_id>.yaml
```

The v1 charters (`feature_registry/strategy_charter/`, LOCK-023) are CLOSED as
historical — hash-pinned, immutable, untouched. This directory is the v2 home,
under the **same immutability discipline** (LOCK-034 D5).

## Etching procedure (happens in each system PR, not here)

1. The system PR (SYS-043+) writes `sleeves/<book>/<system_id>/spec.yaml` and
   validates it through `optionsr.sleeves._spec.load_system_spec` (schema:
   `system_id`, `book`, `expected_events_per_year` band, `universe`, `dataset:
   system:<system_id>`, `trigger_column: system_score`, `trigger_op` +
   `trigger_threshold`, `structures` menu (primary first, primary must have a
   wired engine), `exit_policy`, `mechanism_required: true`).
2. The same document is **etched** here as
   `strategy_charter_v2/<book>/<system_id>.yaml`.
3. Its SHA-256 is **pinned** in `optionsr_logs/decisions/lock_manifest.txt`
   (path written relative to the manifest's directory, the existing
   `../../feature_registry/<...>` convention), in the same PR.
4. Amendment is by decision record only: a new LOCK citing LOCK-034, plus a
   manifest re-pin — never an in-place edit. The LOCK-023 drift-gate machinery
   (`tests/test_strategy_charter_drift.py`) extends to this directory with the
   first etching PR.

Nothing is etched by PR-SYS-CORE-042 itself: this skeleton exists so each
system PR after it is pure Quants work (a score function + a spec + a prereg).

## Threshold policy (v1 — pre-registered single threshold)

Each system spec declares **ONE** pre-registered `trigger_threshold`, derived
from the operator's deck, fixed before the campaign runs. The gridded,
BH-FDR-controlled threshold sweep that LOCK-034 D2 ultimately envisions raises
`n_study` per grid cell (every cell counts toward the multiplicity the gate
charges for) and therefore requires campaign-runner support — it is a
**separate future PR** against the runner.

Until that PR lands, do **not** hand-roll a sweep by re-running campaigns at
varied thresholds: re-runs at tuned thresholds without the matching `n_study`
accounting are exactly the unrecorded multiplicity the deterministic gate
exists to prevent. One spec, one threshold, one campaign.
