# LOCK-035 — Cumulative generated-family multiplicity must deflate the advancement gate

**Date:** 2026-06-13
**Lock ID:** LOCK-035
**Status:** ACTIVE (mechanism + Option A default; ratified by the three-Opus Board on the
PR-GATE-GLOBAL-MULTIPLICITY PR)
**Amends:** LOCK-027 (`lib/afml/gates.py` single-source four-metric / minBTL / DSR gate) —
methodology only. **No constant in `lib/afml/gates.py` and no four-metric threshold (AUC ≥ 0.55,
path-IC ≥ 0.04, DSR > 0.95, net Sharpe > 1.0) is changed.** This record amends *how `n_study` is
SOURCED* for the GENERATED-edge family, never any gate math.
**Scope:** `src/optionsr/agents/research/{loop.py,campaign_runner.py,edge_backlog.py,types.py,generated_manifest.py}`,
`config/generated_multiplicity.yaml`, `scripts/research/run_loop_cycle.py`. No change to
`lib/afml/**`, `models/registry.yaml`, `agents/swarm/**`, or `infra/**`.
**Tagline (commit):** LOCK-035 — generated-family multiplicity deflates the gate (Option A floor)
**Authority:** PR-GATE-GLOBAL-MULTIPLICITY handoff. The statistical prerequisite for honest
generative discovery (PR-HYP-GEN-049): a generator that self-proposes dozens–hundreds of edges
over time creates a cumulative multiple-testing surface that LOCK-027's per-campaign deflation
does not control. The Lead implements the mechanism and the conservative default; the three-Opus
Board owns the final schedule and ratifies this record on the PR.
**Numbering note:** LOCK-029 remains RESERVED (LOCK-030); LOCK-033 is unused. This record takes
035 per the handoff.

---

## Problem

Today the gate deflates DSR / minBTL for **per-campaign grid size only**: `n_study = 1` on the
single-threshold path (`campaign_runner.py`) and `len(grid)` on the grid path, flowing to
`stage_b_gate(n_study=…)` / `delta1_oos_verdict(n_trials=…)` and thence to `deflated_sharpe` /
`false_strategy_min_backtest_length`. The global `optionsr_logs/trial_manifest.json` is **never
read by any gate function** (its DSR-wiring was deferred to "Phase 8+", never built); BH-FDR is
applied within one campaign's grid only; the per-period promotion cap is a throughput limiter, not
a statistical correction. So each generated edge's DSR is computed **as if it were the only
hypothesis ever tested** — the exact selection-bias hole the DSR exists to close, reopened at the
family level.

## Decision

### D1 — A generated campaign's effective `n_study` is the cumulative-family FLOOR (the mechanism)

A new dormant provenance flag `generated: bool = False` rides on `EdgeSpec` and `CampaignResult`
(additive optional fields on internal Devs-Runtime types, NOT cross-group `@stable_contract`
payloads). The campaign runner stamps `CampaignResult.generated` from the spec and leaves the
LOCAL `n_study` exactly as today (1, or `len(grid)`). The **loop** then sources the effective
count, BEFORE the gate:

- `generated == False` → effective `n_study = local_grid_size` (exactly as today; byte-identical,
  golden-pinned).
- `generated == True` → effective `n_study = max(local_grid_size, generated_family_count)`, passed
  through the existing `stage_b_gate` / `delta1_oos_verdict` signatures. **No change to
  `gates.py`.**

`generated_family_count` is read from a dedicated `optionsr_logs/generated_trial_manifest.json`
(deliberately SEPARATE from the LOCK-011 global manifest, so curated-human trials never inflate the
generated family). **Read-before-gate:** the count is read *before* the gate runs for the current
cycle and **includes the current campaign** (`count_before_on_disk + current_contribution`); the
manifest increment lands *after* the gate, mirroring the global trial manifest's ordering, so the
current cycle is counted exactly once and never double-counted.

### D2 — Option A (the `n_study` floor) is the ratified default; Option B (cross-edge BH-FDR) is recorded, not wired

Two honest mechanisms control the family's multiplicity:

- **Option A — cumulative `n_study` floor (DEFAULT, implemented here).** Feed the generated
  family's cumulative trial count into the *existing* LOCK-027 DSR / minBTL deflation as an
  `n_study` floor. It composes with everything already proven (per-campaign grid `n_study`, BH
  within a grid), needs zero change to `gates.py`, and is monotone: more generated trials ⇒ a
  strictly higher DSR hurdle and a higher minBTL, never lower. Conservative and auditable.
- **Option B — cross-edge Benjamini-Hochberg FDR over the family's `binom_p` values.** Treat the
  generated family as one BH family across edges (not just across a single edge's grid). Controls
  the false-discovery rate of the family directly, but it is a *different* statistical object (an
  FDR mask, not an `n_study` floor), requires a cross-edge p-value ledger and a re-adjudication
  protocol, and does not slot into the existing single-edge gate call. Recorded as the alternative
  the Board may adopt by amendment; **not** wired here.

**Default = Option A**, because it is the minimal, monotone, `gates.py`-untouching deflation that
makes the family's multiplicity bite the metric (DSR) the project already trusts as its
selection-bias hurdle. The worked example on the PR demonstrates the bite: a synthetic edge that
ADVANCEs at `n_study = grid_size` (DSR 0.9926, 200 events ≥ minBTL 52) FAILs at
`n_study = family_count` (DSR 0.9120 ≤ ship DSR floor, still POWERED at 200 ≥ minBTL 190) — a true
FAIL on the DSR leg, not an UNDERPOWERED dodge.

### D3 — The aggregation rule is config DATA, never a code literal (LOCK-027 §7)

The schedule — how `generated_trial_manifest.json` entries map to the family trial count — lives in
`config/generated_multiplicity.yaml`, not as a source literal:

- `cumulative_configurations` (DEFAULT, conservative): the summed configuration count (grid size;
  1 for a single-threshold campaign) across all adjudicated generated campaigns, INCLUDING the
  current. The honest count of hypotheses the generative family has actually priced.
- `cumulative_campaigns`: the campaign count (each adds 1 regardless of grid size). A laxer floor;
  recorded for completeness, not the default.

A missing/malformed config fails safe to `cumulative_configurations`. The LOCK-027 §7 tripwire
(no four-metric literal `0.95 / 0.04 / 0.55` outside `lib/afml/gates.py`) stays green: this PR adds
no such literal.

### D4 — Inert and byte-identical until 049 marks edges generated

With no generated edge in existence (today), every spec is `generated == False`: the loop's
deflation block is skipped entirely, the generated manifest is never created or read, and every
campaign's `n_study` and gate verdict are unchanged. The regression is golden-pinned
(`test_campaign_runner_grid.py` / `test_campaign_runner_system_seam.py` byte-identical pins, the
full hermetic suite). The machinery is installed honest but dormant; it activates only when 049
marks an edge `generated`.

## Invariants

- `lib/afml/gates.py` and `lib/afml/**` are untouched; the four-metric thresholds and the
  minBTL / DSR functions are unchanged. The §7 no-hand-rolled-literals tripwire stays green.
- Non-generated campaigns are byte-identical (n_study + gate verdict golden-pinned).
- The generated family count is read BEFORE the gate and INCLUDES the current campaign; the
  manifest increment is AFTER the gate (ordering pinned by
  `tests/agents/research/test_generated_multiplicity.py::test_family_count_read_before_increment_for_current_cycle`).
- Effective `n_study = max(local_grid_size, generated_family_count)` — the floor never LOWERS a
  campaign's own grid multiplicity.
- The generated manifest is SEPARATE from the LOCK-011 global trial manifest; `log_trial.py`
  remains the sole writer of the global manifest and is unchanged.

## Manifest re-pins (governance)

- This record, `LOCK-035_generated_family_multiplicity.md`, is appended to
  `optionsr_logs/decisions/lock_manifest.txt` (sha256, two-space sha256sum-style) in this same PR,
  as `lock_integrity.yml` requires for every new `LOCK-*.md`.
- No existing LOCK file or hash-pinned source is modified, so no other re-pin is required.

## Cross-references

- LOCK-027 — `lib/afml/gates.py` single-source four-metric / minBTL / DSR gate + §7 tripwire (the
  methodology this record amends, and the boundary it respects).
- LOCK-031 — one event per `(ticker, trade_date)`; LOCK-030 — autonomous research loop (the binding
  gate this deflation feeds correct inputs to).
- LOCK-011 — the global `trial_manifest.json` + `log_trial.py` sole-writer (deliberately NOT the
  generated family's counter).
- `optionsr_logs/handoffs/PR-GATE-GLOBAL-MULTIPLICITY_Lead_prompt.md` — the build spec.
- PR-HYP-GEN-049 — the generative discovery PR this is the statistical prerequisite for (lands
  AFTER this).

## Conditions (revoke / amend if)

- If the Board adopts **Option B** (cross-edge BH-FDR), it arrives via its own config + a LOCK-035
  amendment; the Option-A floor and Option-B FDR may coexist (floor as a backstop) or B may
  supersede A — that is the Board's call, recorded by amendment.
- If a future need requires the generated manifest to be git-durable (an evidence-branch witness
  like the global manifest's `research-evidence` ref), that durability is a follow-up under this
  LOCK; the v1 manifest is an atomic working-tree file (loop-internal state).
- If `cumulative_campaigns` is ever made the default, that is a schedule change recorded by
  amendment (the mechanism is unchanged).

## Rollback plan

Single-commit revert: drop the loop's step-5c/step-7b blocks and the two `LoopConfig` seams, the
`generated` field on `EdgeSpec` / `CampaignResult` and its two runner assignments, the
`run_loop_cycle.py` wiring, `generated_manifest.py`, `config/generated_multiplicity.yaml`,
`tests/agents/research/test_generated_multiplicity.py`, and this file's line from
`lock_manifest.txt`. The change is purely additive and dormant (every guard is
`if campaign.generated and …`), so the revert is mechanical and cannot affect any non-generated
campaign, sleeve, or the gate math.
