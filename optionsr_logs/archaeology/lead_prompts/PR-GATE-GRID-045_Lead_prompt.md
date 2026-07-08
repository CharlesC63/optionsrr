# PR-GATE-GRID-045 — Pre-registered threshold grids with BH-FDR across cells

**Branch:** `pr/gate-grid-045` off `main` (must include #155 / SIM-DV-FIX). Open as PR vs
`main`. Do not self-merge. **Devs-Runtime scope** (campaign runner) — the canonical gate
helpers in `lib/afml/gates.py` are CONSUMED, not modified.
**Why:** the SIM-DV-FIX smoke (CAMP-fe4072a48b4842b5) confirmed Squeeze-Ultra's
pre-registered threshold 70 is unreachable by construction (pilot-wide max 69.42 → zero
triggers, UNDERPOWERED-by-construction). The operator elected the **already-chartered**
remedy: threshold grids with family-wise control. This is NOT new gate doctrine — LOCK-030
D3 explicitly requires "BH-FDR across the campaign's cells", LOCK-031 D2 anticipated
"grid sweeps would raise it [n_study]", and operator decision #2 (RESTRUCTURE_PLAN, 2026-06-09)
pre-recorded "threshold gridded under BH-FDR". This PR implements declared behavior.

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- **Do NOT modify `lib/afml/gates.py`** (LOCK-027 §7): `stage_b_gate`/`delta1_oos_verdict`
  already accept `n_study`/`n_trials`, and `benjamini_hochberg` is already canonical.
  Compose them; never hand-roll a verdict or literal.
- Do NOT touch `contracts.py`, `models/registry.yaml`, any LOCK file, the score code, or
  the cemetery write semantics beyond what §3 specifies.
- Single-threshold campaigns must be BYTE-IDENTICAL to today (regression-pinned): a spec
  with `trigger_threshold` and no grid takes the existing path untouched.
- Per-file ruff; hermetic tests; real-lake smoke is operator-documented, not CI.

## Scope

### 1. Grid support in the campaign runner
- `EdgeSpec` (and the SYS-CORE spec schema) gains optional `trigger_threshold_grid:
  list[float]` — mutually exclusive with a bare `trigger_threshold`. When present:
  - `n_study = len(grid)` (every cell counted — the LOCK-031 D2 convention; this feeds
    `stage_b_gate(n_study=...)` and `delta1_oos_verdict(n_trials=...)` so DSR/minBTL
    deflate honestly).
  - For each threshold cell: build triggers (LOCK-031 dedup per cell), price, produce the
    per-cell series + the OOS leg, and the per-cell drift-null `binom_p`.
- **Cell selection is deterministic and pre-declared:** apply
  `benjamini_hochberg([cell binom_p...], q=BH_FDR_Q)` across the grid family (discovery
  legs); the SELECTED cell is the BH-surviving cell with the LARGEST threshold (most
  conservative pre-declared rule — no metric shopping). No BH survivor → campaign verdict
  routes as UNDERPOWERED/FAIL per the existing gate semantics on the full-grid family
  (report all cells; nothing advances).
- The selected cell's series feed `evaluate_gate` exactly as today (with the deflated
  `n_study`). `CampaignResult.cells` carries ALL grid cells (id `<edge>-thr<value>`),
  each with its per-cell metrics — the Board and the report see the whole family, not
  just the winner.
- Cemetery on overall FAIL: bury the EDGE id once (current behavior — signal-level
  moratorium), with the grid recorded in the retirement reason. Do NOT bury per-cell rows
  (a threshold value is not a signal).

### 2. Squeeze-Ultra etch amendment (operator-authorized by this dispatch)
Amendment decision record
`optionsr_logs/decisions/SQUEEZE_ULTRA_GRID_AMENDMENT_2026-06-12.md` (cites LOCK-034 D5
amendment procedure) + update `feature_registry/strategy_charter_v2/H3/squeeze_ultra.yaml`
(`trigger_threshold: 70` → `trigger_threshold_grid: [50, 55, 60, 65, 70]`) + re-pin its
manifest hash IN THE SAME COMMIT. The record MUST disclose, verbatim-honest:
- the CAMP-fe4072a48b4842b5 finding (zero triggers; max scores 65.83/65.83/69.42/65.11);
- that the score distribution was OBSERVED before this amendment (the peek), and the
  mitigations: the grid spans the construction range (50 = half-credit on all components
  … 70 = the original), includes the original threshold, n_study=5 deflation, BH-FDR
  family control, and the untouched disjoint-OOS confirmatory leg;
- that this amendment itself increments the trial manifest.

### 3. Tests (hermetic)
- Regression: bare-threshold spec → byte-identical CampaignResult vs pre-PR (golden pin).
- Grid mechanics on fixture data: n_study = grid size flows into both gate helpers
  (assert DSR deflation changes vs n_study=1 on the same series); BH selection picks the
  largest surviving threshold; no-survivor routes correctly; cells carry all thresholds;
  LOCK-031 dedup holds per cell; mutation guard (dropping the BH step must fail a test).
- Spec validator: grid XOR scalar threshold; non-empty ascending grid.

### 4. Supervised smoke (operator-run; verbatim in the PR body)
Re-run the Squeeze-Ultra campaign, 4-ETF pilot, with the amended grid spec. Report per
cell: trigger counts, priced n_events (discovery+OOS), binom_p, BH outcome; the selected
cell (if any); and the final gate verdict with all metrics. Honesty rules unchanged:
UNDERPOWERED/FAIL are acceptable outcomes; a surprising ADVANCE gets Board scrutiny.
Trial manifest increments once for the campaign (the runner counts the grid via n_study,
not via 5 manifest increments — state this in the PR body).

## Acceptance criteria
1. All CI green; regression pin proves single-threshold paths unchanged; lock_integrity
   green with the etch re-pin; the amendment record present and disclosing the peek.
2. The smoke's per-cell table in the PR body, verbatim.
3. PR body cites LOCK-030 D3 + LOCK-031 D2 + operator decision #2 as the chartered basis,
   and lists what remains future work (grids over deltas/DTE: NOT in scope).

**Out of scope:** parameter grids beyond the trigger threshold, score-formula changes,
Weekly-Wires/RAF (queued next), gates.py changes, mining, dashboard.

**End of PR-GATE-GRID-045 handoff.**
