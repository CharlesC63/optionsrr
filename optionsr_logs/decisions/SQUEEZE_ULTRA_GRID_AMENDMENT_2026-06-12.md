# Squeeze-Ultra etch amendment — pre-registered trigger-threshold grid (2026-06-12)

**Record type:** strategy-charter v2 etch amendment, per the LOCK-034 D5
amendment-by-decision-record procedure (LOCK-023 machinery extended to
`feature_registry/strategy_charter_v2/`).
**System:** `squeeze_ultra` (H3 position book).
**Files amended (byte-identical twins, same commit as this record):**
- `feature_registry/strategy_charter_v2/H3/squeeze_ultra.yaml` (etched copy;
  sha256 re-pinned in `optionsr_logs/decisions/lock_manifest.txt` in the same
  commit — prior line replaced, never duplicated)
- `src/optionsr/sleeves/H3/squeeze_ultra/spec.yaml` (working copy)
- `src/optionsr/agents/research/edge_backlog.py` EDGE-13 seed entry (the
  runner-input mirror of the etched contract)

**Field amended:** `trigger_threshold: 70` → `trigger_threshold_grid:
[50, 55, 60, 65, 70]`. No other spec field changes. The v2 spec schema carries
no `version:` field; this amendment is identified by this record plus the
manifest re-pin.

**Authorization:** the operator's PR-GATE-GRID-045 dispatch
(`optionsr_logs/handoffs/PR-GATE-GRID-045_Lead_prompt.md`), which elected the
already-chartered remedy. Operator merge of the PR ratifies (LOCK-034 §6.3
machinery-PR convention).

## Why (the finding, disclosed verbatim-honest)

The SIM-DV-FIX supervised smoke (campaign `CAMP-fe4072a48b4842b5`, 4-ETF pilot
SPY/QQQ/IWM/DIA, discovery 2023-01-01..2024-06-30, OOS 2024-07-01..2025-06-30)
produced **zero triggers in both windows**: per-ticker maximum `system_score`
over the full span was **SPY 65.83, QQQ 65.83, IWM 69.42, DIA 65.11** — the
pilot-wide maximum 69.42 never crosses `> 70`. The pre-registered threshold 70
is unreachable **by construction**: a fresh bullish release (`squeeze_context`
= 1.0, weight 0.40) plus full trend alignment (weight 0.30) sums to exactly
70, which does not cross `>`; crossing requires additional entry-zone credit
that the realized score path never supplied. Gate verdict:
UNDERPOWERED-by-construction (n_events = 0; no FAIL, no cemetery row).

## The peek, disclosed

**The score distribution was OBSERVED before this amendment.** The
CAMP-fe4072a48b4842b5 smoke (and its engineering diagnostic, which priced the
top-3 score days per ticker) revealed the realized `system_score` range before
this grid was declared. Choosing any new threshold after seeing that
distribution is a form of data peeking, and this record does not pretend
otherwise. Mitigations, all structural:

1. **The grid spans the score's construction range, not the observed optimum:**
   50 = half-credit on all three components … 70 = the original etched
   threshold. It is not centered on the observed maxima (65.83/69.42), and no
   cell was added or removed based on which values "would have fired best".
2. **The original threshold 70 stays in the family** — the original
   pre-registration is still tested, not replaced.
3. **Honest multiplicity accounting:** the campaign runner counts every cell —
   `n_study = 5` — so DSR and minBTL deflate across the whole family in both
   gate helpers (`stage_b_gate(n_study=5)`, `delta1_oos_verdict(n_trials=5)`),
   per LOCK-031 D2.
4. **Family-wise selection control:** cell selection is Benjamini-Hochberg at
   `q = BH_FDR_Q` (`lib/afml/gates.py`, LOCK-027 §1(c)) across the grid's
   DISCOVERY legs only, and the pre-declared selection rule is the
   BH-surviving cell with the LARGEST threshold (most conservative) — no
   metric shopping. No BH survivor → nothing advances.
5. **The disjoint-OOS confirmatory leg is untouched by selection:** the OOS
   window plays no part in choosing the cell; the selected cell must still
   independently survive the delta-1 OOS verdict exactly as before (#113).

## Chartered basis (this is declared behavior, not new doctrine)

- **LOCK-030 D3:** the binding gate includes "BH-FDR across the campaign's
  cells".
- **LOCK-031 D2:** "The campaign runner sets `n_study = 1` (a single
  structure; grid sweeps would raise it)" — this PR implements the
  anticipated raise.
- **Operator decision #2** (RESTRUCTURE_PLAN_2026-06-09): "the campaign
  trigger is `system_score > threshold` with the threshold gridded under
  BH-FDR", ratified verbatim by LOCK-034 D2 ("a continuous composite
  `system_score` column whose threshold is a gridded, BH-FDR-controlled
  campaign parameter").

## Trial-manifest accounting

**This amendment itself increments the trial manifest** (one
`scripts/log_trial.py --increment` with this record's id as the cid): editing
a pre-registration after observing data is a trial-consuming act and is
counted as one. The re-run campaign under the amended spec increments the
manifest once more when it runs (+1 per campaign, LOCK-027 §6); the grid's
five cells are counted inside the campaign via `n_study = 5`, NOT via five
manifest increments (the two-level scheme of LOCK-027 §6: manifest N per
campaign, DSR deflated at the study-internal pre-registered cell count).

## What this amendment does NOT do

- No score-formula change (`primary_model.py` weights untouched).
- No structure, universe, window, or exit-policy change.
- No gate-constant or `lib/afml/gates.py` change (LOCK-027 §7).
- No grids over deltas/DTE — future work, separately chartered.

## Addendum (2026-06-12, same PR, pre-merge; operator merge ratifies)

Three further disclosures from the supervised smoke and the Board-style
adversarial review of this PR:

1. **No-survivor gate representative (a second data-conditioned choice).**
   The first grid smoke under this amendment (`CAMP-2d3982a941e54bc5`;
   discovery events 127/59/26/6/0 across the grid, no BH survivor) exposed
   that routing the no-survivor case through the most conservative
   (largest-threshold) cell read a 127-event, decisively-null family as
   UNDERPOWERED ("not enough data"). Commit `53ada33` changed the
   representative to the family's BEST-SAMPLED cell (max discovery
   n_events, larger threshold on ties). This choice was made AFTER
   observing that family — disclosed here as a second peek. Mitigations:
   the key is SAMPLE SIZE, never performance; nothing can advance on the
   no-survivor branch (`binom_p = 1.0` forwards no discovery significance,
   so the delta-1 confirmatory leg can never SURVIVE); the change moved the
   realized disposition strictly toward the harsher outcome (UNDERPOWERED →
   FAIL with burial); BH-survivor selection is unchanged. Both campaign
   runs are trial-manifest-counted (n=9, n=10) and both artifacts are
   committed.
2. **Stale HONEST NOTE corrected (comment-only).** The original etch
   deferred the deck's delta-40/delta-20 ~30 DTE mapping to "a future
   engine PR"; that PR shipped as #155 (PR-SIM-DV-FIX), and this PR's smoke
   prices the overrides (artifact `structure_params`: long_delta 0.4 /
   short_delta 0.2 / target_dte 30, band 25-35). Re-pinning the etch while
   it asserted the pre-#155 behavior would have attested a false claim, so
   the note now states the post-#155 reality. No spec FIELD changed; the
   `lock_manifest.txt` re-pin covers the corrected bytes.
3. **Manifest provenance note (n=9).** The n=9 history entry records
   `git_commit 53ada33` (HEAD at increment time, the `log_trial.py`
   convention), but the `CAMP-2d3982a941e54bc5` artifact was produced by
   the PRE-`53ada33` representative rule (its top-level n_events 0/0 are
   the empty thr-70 gate row). Replaying at the recorded commit yields
   127/93. The trial COUNT is honest — both runs counted once each.
