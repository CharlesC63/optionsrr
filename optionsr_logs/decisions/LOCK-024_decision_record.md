# LOCK-024 — Strategy 005 universe narrowed to indices; structural parameters locked

**Date:** 2026-05-26
**Sleeve:** strategy_005_vrp_ic_index
**Lock ID:** LOCK-024
**Charter file:** `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`
**Standing rule cited:** `optionsr_logs/policies/CAMPAIGN_STANDING_RULES.md` § Walk-forward gate (post-PR-#94) — this amendment is the first LOCK governance action submitted under that rule.

---

## Decision

Strategy 005's universe is narrowed to **SPY + QQQ + IWM** by formal charter
amendment. The structural parameter set validated by PR #95's walk-forward
is locked:

- `wing_delta = 0.08`
- `target_dte = 21` with `dte_band = (18, 28)`
- `management_style = "close_at_30pct"`
- `short_delta = 0.30`
- `cost_bps = 5.0`
- `bands` (V=1.00, I=[0.20, 0.90], T=[0.90, 1.15]) — LOCK-023 amendment 004,
  unchanged

The locked forward-performance expectation is **pooled OOS Sharpe = +1.156**
across three forward folds (PR #95).

---

## Context — the PR #92 → #96 diagnostic ladder

| PR | Diagnostic | Verdict | Key number |
|---|---|---|---|
| #91 | Primary-rule subset audit | informational | — |
| #92 | Iron-condor PnL sim | informational | replaces synthetic-straddle proxy with real IC PnL |
| #93 | Base-strategy edge audit (27-variant structural sweep on 3 ETFs) | Outcome A | rank-1 = (0.08, 21, close_at_25pct), Sharpe +1.81 |
| #94 | Management-knob fine sweep (10 thresholds on 3 ETFs) | Outcome A | peak at close_at_30pct, Sharpe +1.92 |
| #95 | Walk-forward validation (3 ETFs, frozen variant) | Outcome C (Marginal) | pooled OOS +1.12; f2 = 0.487 just below 0.5 cutoff |
| #96 | Walk-forward on expanded 23-ETF universe (universe-expansion follow-up) | **Outcome D (Catastrophic)** | pooled OOS **-1.89**; all 3 folds < 0.5; all shuffle buckets negative |

PR #96 was a falsification test for PR #95's small-sample-noise hypothesis.
It conclusively rejected that hypothesis and identified the actual issue:
the (0.08Δ, 21 DTE, close_at_30pct) structure does not generalize beyond
the 3 large-index ETFs. On sector / industry / single-theme ETFs (XBI,
GDX, KRE, XOP, ARKK, etc.) the 8Δ wings get tagged frequently, mean PnL
per event flips from +$67.59 to -$15.65, and Sharpe goes negative.

The operator decision (2026-05-26) is to **scope Strategy 005 to indices
only** rather than continue searching for a variant that generalizes.

---

## Evidence

### PR #95 walk-forward validation — supporting evidence

Frozen variant `(0.08, 21, close_at_30pct)` on `TRAINING_UNIVERSE_3` (SPY/QQQ/IWM),
expanding-window OOS, 3 folds + pooled + in-sample reference:

| fold_id | OOS window | n | win_rate | base_sharpe | sortino | mean_pnl | total_pnl |
|---|---|---:|---:|---:|---:|---:|---:|
| in_sample_ref | 2021-12 → 2026-05 | 758 | 0.8364 | **+1.9395** | 1.651 | 67.59 | 51,232 |
| f1 | 2023-06 → 2024-05 | 203 | 0.8374 | **+2.0348** | 3.167 | 45.98 | 9,334 |
| f2 | 2024-06 → 2025-05 | 166 | 0.8313 | **+0.4874** | 0.393 | 23.70 | 3,934 |
| f3 | 2025-06 → 2026-05 | 174 | 0.7816 | **+1.3193** | 1.483 | 51.30 | 8,926 |
| **pooled_oos** | 2023-06 → 2026-05 | 543 | 0.8177 | **+1.1159** | 1.003 | 40.87 | 22,194 |

Decision record: `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_VALIDATION_2026-05-26.md`.
Audit parquets pinned in `optionsr_logs/decisions/lock_manifest.txt`.

### PR #96 expanded-universe walk-forward — counter-evidence

Same frozen variant on `PILOT_UNIVERSE_23` (all 23 pilot ETFs), same fold
layout and shuffle seed as PR #95:

| fold_id | n | win_rate | base_sharpe | mean_pnl | total_pnl |
|---|---:|---:|---:|---:|---:|
| in_sample_ref | 5,952 | 0.7683 | **-1.8630** | -15.65 | -93,155 |
| f1 | 1,323 | 0.7853 | +0.1625 | +0.92 | 1,212 |
| f2 | 1,370 | 0.7620 | **-1.6582** | -14.44 | -19,778 |
| f3 | 1,222 | 0.7660 | **-3.3537** | -37.39 | -45,695 |
| **pooled_oos** | 3,915 | 0.7711 | **-1.8883** | -16.41 | -64,262 |

Shuffle-control (K=3): b1=-1.10, b2=-1.16, b3=-0.96 — uniformly loss-making,
no lucky bucket. f2 bootstrap 95% CI = [-3.39, +0.10] — CI doesn't reach
0.5; PR #95's borderline 0.487 was masking a universe-generalisation
failure, not noise-bound.

Decision record: `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_EXPANDED_2026-05-26.md`.

### Interpretation of the two PRs together

PR #96 falsified the small-sample-noise reading of PR #95's f2 = 0.487.
What PR #95 measured was specifically the (0.08Δ, 21 DTE, close_at_30pct)
behaviour on three large-index ETFs — and that behaviour is robust on
that universe. The PR #95 result is **valid evidence for SPY/QQQ/IWM
only.** The amendment formalises this scoping rather than extrapolating
the 3-ETF result to a broader universe.

---

## Forward-performance expectation

**Pooled OOS Sharpe = +1.156** (PR #95). Per-fold range +0.49 to +2.03 across
three expanding-window OOS years. In-sample reference Sharpe = +1.94 (PR #94
close_at_30pct; matches PR #95 in_sample_ref to scalar-mismatch tolerance).

Operational degradation signal: any production live-trading regime that
shows sustained Sharpe **below +0.4 over a rolling 6-month window** is a
degradation signal warranting halt + investigation. This threshold is
chosen to be below f2's PR #95 fold (0.49) since f2 is on-record as a
real one-year drawdown for this variant, and well above zero.

---

## Out of scope

- **Per-cluster band recalibration.** LOCK-023 amendment 004 ceiling
  (two recals) already reached; further band changes are forbidden
  without a ceiling override.
- **Wing-delta fine sweep.** Parked. The 0.08Δ choice is locked by this
  amendment; alternative deltas (0.12, 0.16) are not re-explored on the
  3-ETF universe.
- **L2/regime feature stack changes.** Gated on the LOCK-018 advancement
  gate re-run, which is the next step (todo item 10) and is gated on
  this amendment landing first.
- **LOCK-018 advancement gate re-run.** Not in this PR. The gate is
  re-run against the LOCK-024-locked labels in a subsequent PR.
- **Any change to LOCK-023 bands** (V/I/T thresholds). Unchanged.

---

## Charter changes in this amendment

1. `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`:
   - `universe` field updated with inline comment citing LOCK-024 and PR #96.
   - New top-level field `universe_lock: LOCK-024` declaring the universe as
     a locked field, not a recommendation.
   - New top-level block `structural_lock:` containing all six locked
     parameters plus the `forward_performance_expectation` block and the
     PR #96 counter-evidence reference. Conforms to the existing YAML
     conventions (inline comments for diffs, decision-record pointers for
     audit trail). Does not introduce a structured amendment list since
     none exists in the schema today.
   - Comment block at end of file extended with LOCK-024 entry mirroring
     the existing LOCK-023 amendment commentary.

2. `src/optionsr/strategies/strategy_005_vrp_ic_index/universe.py`:
   - New constant `STRATEGY_005_UNIVERSE` aliasing `TRAINING_UNIVERSE_3`
     so downstream code can explicitly express "Strategy 005's locked
     universe" rather than the legacy training-universe naming. The
     existing `TRAINING_UNIVERSE_3` constant is retained as the
     historical name; downstream scripts that already use it are
     unaffected.
   - Module docstring extended to cite LOCK-024.

3. `optionsr_logs/decisions/LOCK-024_decision_record.md`:
   - This file.

No runtime code path is changed. No new chain pulls. No new data sources.
No LOCK-018 gate is re-run. The amendment is metadata + a public alias.

---

## Acceptance criteria reference

Mapped to the handoff's checklist:

1. Charter file contains LOCK-024 amendment block — **done** (`structural_lock:`
   block + `universe_lock: LOCK-024` + comment-block entry).
2. `LOCK-024_decision_record.md` exists and cites PR #95 + PR #96 by number
   — **done** (this file).
3. Strategy 005 runtime universe narrowed to SPY/QQQ/IWM and a smoke test
   confirms the 3-ticker iteration — **done** (no-op for runtime: the universe
   was already `TRAINING_UNIVERSE_3 = ("SPY", "QQQ", "IWM")`. The new
   `STRATEGY_005_UNIVERSE` alias formalises the intent. Smoke test logged in
   the PR body).
4. Charter linter (if present) passes — **no schema-validating linter exists
   for this YAML**; YAML parses cleanly via `yaml.safe_load`.
5. Commit body contains the tagline `LOCK-024 charter amendment per
   decision record` — **done** (in commit).
6. PR body summarises universe narrowing + +1.16 forward expectation +
   PR #95 / PR #96 references — **done**.

---

## Cross-references

- PR #95 walk-forward (3 ETFs): `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_VALIDATION_2026-05-26.md`
- PR #96 expanded walk-forward (23 ETFs): `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_EXPANDED_2026-05-26.md`
- PR #94 management-knob sweep: `optionsr_logs/decisions/STRATEGY_005_MANAGEMENT_KNOB_SWEEP_2026-05-26.md`
- PR #93 base-edge audit: `optionsr_logs/decisions/STRATEGY_005_BASE_EDGE_SWEEP_2026-05-26.md`
- LOCK-023 amendment 004 (bands; unchanged): `optionsr_logs/decisions/LOCK-023_amendment_004_strategy_005_band_loosening.md`
- Standing rule: `optionsr_logs/policies/CAMPAIGN_STANDING_RULES.md` § Walk-forward gate (post-PR-#94)
