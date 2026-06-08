# PR-VolSell-Band-Sensitivity — Lead-Strategy handoff

**Branch:** `feat/strategy-005-band-sensitivity-sweep`
**Depends on:** PR #85 (LOCK-023 amendment 003 + post-recal verdict) merged on `main` at `6ce8d74`
**Campaign:** Strategy 005 build follow-up (Vol-Sell PR-3.7 of N — joint-band diagnostic)
**Output:** Conjunction-aware multi-band sensitivity sweep + hash-pinned decision record identifying the next binding constraint after the vrp_adj recalibration

---

## Objective

PR #85's post-recalibration `--live` verdict was `INSUFFICIENT_TRIGGERS` (5 / 3,368). The recalibration was correct (0 → 5 triggers is the right directional move), but exposed a new bottleneck: 118 of 123 vrp_adj-passing rows are killed by the AND with the other two real bands:

- `ivRank1y in [0.30, 0.80]`
- `ts_vrp_ratio in [0.95, 1.10]`

**PR #84's sensitivity sweep was incomplete by design** — it varied only `vrp_adj` while holding the other bands fixed at their card values. That gave the illusion of a clean recalibration target. This PR fixes that methodological gap with a **conjunction-aware joint sweep**: vary all 3 real bands simultaneously, count triggers under the FULL AND (not in isolation), identify which band is the next binding constraint, and propose evidence-backed candidate values for the next amendment.

**Critical:** This PR is read-only with respect to all strategy specs. No card edits, no charter edits, no threshold changes. The output drives the next decision; it doesn't make the decision.

---

## Deliverables

### 1. Joint-band sensitivity sweep script

`scripts/strategy_005/band_sensitivity_sweep.py`

```python
"""
Conjunction-aware sensitivity diagnostic for Strategy 005's three real entry
bands (vrp_adj, ivRank1y, ts_vrp_ratio).

Methodology
-----------
Three bands operate as an AND-gate:
    vrp_adj         >= V          (current: 1.05, post-PR #85)
    ivRank1y        in [I_lo, I_hi]   (current: [0.30, 0.80])
    ts_vrp_ratio    in [T_lo, T_hi]   (current: [0.95, 1.10])

For each band, define a marginal sweep grid:
    V_grid       = [1.00, 1.02, 1.05, 1.07, 1.10]
    I_lo_grid    = [0.20, 0.25, 0.30, 0.35]
    I_hi_grid    = [0.70, 0.75, 0.80, 0.85, 0.90]
    T_lo_grid    = [0.90, 0.93, 0.95, 0.97]
    T_hi_grid    = [1.05, 1.08, 1.10, 1.12, 1.15]

Approach
--------
A. **One-band-at-a-time (OBAT) marginal sweep:** Vary one band's grid; hold
   the other two at current card values. Count triggers under the FULL AND.
   This isolates each band's contribution while controlling for the
   conjunction. Output a per-band marginal table.

B. **Pairwise sweeps:** Vary two bands at a time (vrp × ivRank, vrp × ts_vrp,
   ivRank × ts_vrp), holding the third fixed at card values. Output 3
   heatmaps showing trigger counts under the full AND.

C. **Filter contribution attribution:** For each panel row, record which
   bands it fails (one or more of {vrp_adj, ivRank1y, ts_vrp_ratio}). Build
   a counts table:
       - rows passing all 3 (= live triggers)
       - rows passing 2 of 3 (which band failed?)
       - rows passing 1 of 3
       - rows failing all 3
   Per-band "kill counts" identify the binding constraint(s).

D. **Combined recommendation:** From the OBAT + pairwise tables, identify
   the loosened-but-still-defensible candidate values for each band that
   together push trigger count above the DSR-floor (≥30 across the panel,
   roughly 6+ per fold for k=5 CPCV).

Outputs
-------
- stdout summary tables
- JSON dump at optionsr_logs/diagnostics/strategy_005_band_sensitivity_<DATE>.json
- Markdown decision record at optionsr_logs/decisions/STRATEGY_005_BAND_SENSITIVITY_<DATE>.md
"""

import argparse
from datetime import date
from pathlib import Path

from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (
    build_live_feature_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.universe import (
    TRAINING_UNIVERSE_3,
)

# Sweep grids — keep them tight to limit computational scope
V_GRID = (1.00, 1.02, 1.05, 1.07, 1.10)
I_LO_GRID = (0.20, 0.25, 0.30, 0.35)
I_HI_GRID = (0.70, 0.75, 0.80, 0.85, 0.90)
T_LO_GRID = (0.90, 0.93, 0.95, 0.97)
T_HI_GRID = (1.05, 1.08, 1.10, 1.12, 1.15)

# Current card/charter band values (post-PR #85)
CARD_V = 1.05
CARD_I_LO, CARD_I_HI = 0.30, 0.80
CARD_T_LO, CARD_T_HI = 0.95, 1.10

DEFAULT_START = date(2021, 12, 1)
DSR_FLOOR = 30  # minimum triggers across 4.5y panel for credible CPCV
```

The script computes:

1. **OBAT marginal tables** — 5 tables (one per band-knob: V, I_lo, I_hi, T_lo, T_hi), each row = a grid value, columns = trigger counts + delta vs card baseline.
2. **3 pairwise heatmaps** — (V × I_lo), (V × T_lo), (I_lo × T_lo). Use the lower bounds for the bands that have them; upper bounds are typically symmetric and can be inferred. Each heatmap cell = trigger count under the full AND.
3. **Filter contribution table** — per (ticker, year): how many rows pass 3/3, 2/3, 1/3, 0/3 bands, and for the partial-pass groups, which specific band failed.
4. **Candidate band tuple** — selects the most defensible combined value per band such that total triggers ≥ 30 AND the loosened band is still economically interpretable.

### 2. Verdict heuristics

```python
def classify_band_verdict(obat_tables, pairwise_heatmaps, filter_contributions):
    """
    Returns one of:
    - 'B1_vrp_dominant': vrp_adj is still the primary kill, even at 1.05.
      Candidate: relax vrp_adj further (e.g., 1.02) AND keep other bands.
    - 'B2_ivRank_dominant': ivRank1y band is the binding constraint.
      Candidate: widen ivRank1y band (e.g., [0.20, 0.85]).
    - 'B3_ts_vrp_dominant': ts_vrp_ratio is the binding constraint.
      Candidate: widen ts_vrp_ratio band (e.g., [0.90, 1.15]).
    - 'B4_joint_binding': No single band dominates; ALL 3 are simultaneously
      restrictive. Candidate: small loosening across all 3 bands together.
    - 'B5_no_safe_calibration': Even maximum-loosening doesn't produce
      ≥30 triggers. The strategy genuinely doesn't fire on liquid index ETFs
      in any defensible band combination — need universe expansion or
      structural redesign.
    """
```

### 3. Decision record template

`optionsr_logs/decisions/STRATEGY_005_BAND_SENSITIVITY_<DATE>.md`:

```markdown
# STRATEGY 005 — Joint-Band Sensitivity (<DATE>)

**Status:** Diagnostic complete · Decision pending
**Source PR:** #<this PR number>
**Depends on:** PR #85 (`6ce8d74`) — LOCK-023 amendment 003 (vrp_adj 1.10 → 1.05)
**Panel window:** 2021-12-01 → <today>
**Training universe:** SPY, QQQ, IWM
**Methodology:** PR #84 was single-knob (vrp_adj only); this PR is conjunction-aware (all 3 real bands).

## Filter contribution attribution

|              | Pass 3/3 | Pass 2/3 (fail vrp_adj) | Pass 2/3 (fail ivRank1y) | Pass 2/3 (fail ts_vrp_ratio) | Pass ≤ 1/3 |
|--------------|---------:|------------------------:|-------------------------:|-----------------------------:|-----------:|
| All tickers  | ...      | ...                     | ...                      | ...                          | ...        |

**Reads:** which band is killing the most otherwise-passing rows?

## OBAT marginal sweep — vrp_adj

(holding ivRank1y in [0.30, 0.80] and ts_vrp_ratio in [0.95, 1.10])

| V     | Triggers | Δ vs card |
|-------|---------:|----------:|
| 1.00  | ...      | ...       |
| 1.02  | ...      | ...       |
| 1.05  | 5        | 0 (card)  |
| 1.07  | ...      | ...       |
| 1.10  | ...      | ...       |

## OBAT marginal sweep — ivRank1y_lo

(holding vrp_adj >= 1.05 and ivRank1y_hi=0.80 and ts_vrp_ratio in [0.95, 1.10])

| I_lo  | Triggers | Δ vs card |
|-------|---------:|----------:|
| 0.20  | ...      | ...       |
| 0.25  | ...      | ...       |
| 0.30  | 5        | 0 (card)  |
| 0.35  | ...      | ...       |

## OBAT marginal sweep — ivRank1y_hi

(holding ivRank1y_lo=0.30 and other bands at card)

| I_hi  | Triggers | Δ vs card |
|-------|---------:|----------:|
| 0.70  | ...      | ...       |
| 0.75  | ...      | ...       |
| 0.80  | 5        | 0 (card)  |
| 0.85  | ...      | ...       |
| 0.90  | ...      | ...       |

## OBAT marginal sweep — ts_vrp_ratio_lo / _hi

(same format)

## Pairwise heatmaps

### vrp_adj × ivRank1y_lo

(ts_vrp_ratio held at card [0.95, 1.10])

|           | I_lo=0.20 | I_lo=0.25 | I_lo=0.30 | I_lo=0.35 |
|-----------|----------:|----------:|----------:|----------:|
| V=1.00    | ...       | ...       | ...       | ...       |
| V=1.02    | ...       | ...       | ...       | ...       |
| V=1.05    | ...       | ...       | 5 (card)  | ...       |
| V=1.07    | ...       | ...       | ...       | ...       |
| V=1.10    | ...       | ...       | ...       | ...       |

### vrp_adj × ts_vrp_ratio_lo

(ivRank1y held at card [0.30, 0.80])

(same format)

### ivRank1y_lo × ts_vrp_ratio_lo

(vrp_adj held at card 1.05)

(same format)

## Verdict

**Classification:** <B1_vrp_dominant | B2_ivRank_dominant | B3_ts_vrp_dominant | B4_joint_binding | B5_no_safe_calibration>

<one paragraph reasoning citing specific cells from the tables above>

## Candidate band tuple (proposal for follow-up amendment)

| Band               | Card value          | Candidate     | Trigger count |
|--------------------|---------------------|---------------|---------------|
| vrp_adj            | 1.05                | <X>           | -             |
| ivRank1y_lo        | 0.30                | <X>           | -             |
| ivRank1y_hi        | 0.80                | <X>           | -             |
| ts_vrp_ratio_lo    | 0.95                | <X>           | -             |
| ts_vrp_ratio_hi    | 1.10                | <X>           | -             |
| **JOINT TOTAL**    | —                   | —             | <Y>           |

Selection criteria:
- **Joint trigger count >= 30** (CPCV k=5 sample-size floor; ~6 positives/fold)
- **Each band's loosening is defensible** vs strategy memo's economic intent
- **No single band carries the full loosening** (avoid degenerate amendments)

## Implications (no action taken in this PR)

- **If B1_vrp_dominant:** Recalibrate vrp_adj further (within the empirical evidence base).
- **If B2/B3_band_dominant:** LOCK-023 amendment 004 for the binding band only.
- **If B4_joint_binding:** LOCK-023 amendment 004 with small loosening across all 3 bands (multi-knob).
- **If B5_no_safe_calibration:** This strategy doesn't work on liquid index ETFs at any defensible band combination. Next move: expand training universe (e.g., add sector ETFs) OR pivot to a different strategy.

**This PR makes no code, charter, or card changes.** It produces evidence; the operator decides the next move.

## Appendix: raw JSON

See `optionsr_logs/diagnostics/strategy_005_band_sensitivity_<DATE>.json` for the full sweep matrices + per-row attribution.
```

### 4. Tests

`tests/strategies/test_strategy_005_band_sensitivity.py` (8 tests):
- `compute_obat_marginal` returns expected shape for a synthetic 3-ticker panel
- pairwise heatmap function returns a (len(grid_a), len(grid_b)) matrix
- filter-contribution counts sum to total panel rows (sanity)
- `classify_band_verdict` returns `B1_vrp_dominant` on a fixture where vrp_adj failures dominate
- ... `B2_ivRank_dominant` on a fixture where ivRank failures dominate
- ... `B3_ts_vrp_dominant` on a fixture where ts_vrp failures dominate
- ... `B4_joint_binding` on a fixture where no single band dominates and joint loosening reaches 30+ triggers
- ... `B5_no_safe_calibration` on a fixture where max-loosening still produces <30 triggers

`tests/strategies/test_strategy_005_band_sensitivity_record.py` (2 tests):
- decision-record markdown renders correctly given fixed inputs
- JSON dump round-trips

### 5. Run the sweep + write the record + hash-pin

```bash
.venv/bin/python scripts/strategy_005/band_sensitivity_sweep.py \
    --start 2021-12-01
```

This will:
- Reuse PR #83's parquet cache (no new API hits expected)
- Write `optionsr_logs/diagnostics/strategy_005_band_sensitivity_<DATE>.json`
- Write `optionsr_logs/decisions/STRATEGY_005_BAND_SENSITIVITY_<DATE>.md`
- Print all tables to stdout
- Exit 0 regardless of classification

**Hash-pin the decision record** in `lock_manifest.txt`. Diagnostic JSON is committed as evidence trail (under 1 MB).

### 6. PROGRESS.md update

Append entry with the verdict classification, the candidate band tuple, joint trigger count, and the recommended next-PR scope.

---

## Path adaptations (none beyond prior PRs)

All paths exist. Cache reused from PR #83. No new ORATS API pulls expected.

---

## Acceptance criteria

1. `scripts/strategy_005/band_sensitivity_sweep.py` shipped.
2. 10 new tests across 2 test files; all green.
3. Full `pytest tests/` green (same 5 pre-existing failures unchanged).
4. Sweep runs end-to-end on cached ORATS data, writes JSON + decision record.
5. Decision record hash-pinned in `lock_manifest.txt`; `shasum -c` verifies all 69 entries.
6. `PROGRESS.md` updated with verdict + candidate band tuple + joint trigger count.
7. PR description includes the verdict classification + candidate band tuple table.
8. **No card edits, no charter edits, no threshold changes, no universe changes.** This PR is read-only.
9. **`ORATS_BASE_URL` untouched.**
10. **No Claude trailers.**
11. Draft PR; STOP for operator approval before merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR #85 (`6ce8d74`) merged.
2. Branch `feat/strategy-005-band-sensitivity-sweep`.
3. Implement `band_sensitivity_sweep.py` — OBAT + pairwise + attribution + classifier + writer. Commit:
   - `strategy-005: joint-band sensitivity sweep script`
4. Write the 10 tests. Commit:
   - `strategy-005: band sensitivity sweep tests`
5. Run `pytest tests/strategies/test_strategy_005_band_*` — confirm green.
6. Run the sweep against cached ORATS data. Inspect verdict + candidate tuple. Trust the data — do not massage values to land on a preferred classification.
7. Hash-pin the decision record. Commit:
   - `strategy-005: band sensitivity decision record + lock_manifest pin`
8. Update `PROGRESS.md`. Commit:
   - `strategy-005: PROGRESS.md — Vol-Sell PR-3.7 (joint-band sensitivity verdict)`
9. Pre-flight: trailer check.
10. Push branch.
11. `gh pr create --draft --title "PR-VolSell-Band-Sensitivity: joint sweep of 3 real entry bands (B1-B5 verdict)"`.
12. Monitor CI. All 9 green required.
13. Report PR URL + verdict classification + candidate band tuple. **STOP for operator approval.**

---

## Hygiene

- `.venv/bin/python` (3.12.12)
- No LOCK contract modifications
- No charter or card YAML edits
- No existing test or `config/ship_rule.yaml` modifications
- Pre-existing ~50-file formatter drift on `main` left alone
- ORATS exclusively; `ORATS_BASE_URL` untouched
- Cache hits expected (no API pulls)
- ORATS skill domain knowledge applies: `ivRank1y` from cores is fractional percentile (decimals 0-1 OR percentage points 0-100 depending on endpoint — confirm what the existing extractors return and stay consistent with the card's `data_signature`)

---

## Notes on methodology

**Why this PR is needed:**
PR #84 was a single-knob sweep that gave a misleadingly clean answer. The lesson: when a strategy uses a conjunction of bands as its entry rule, sensitivity must be conjunction-aware. This PR encodes that lesson into a reusable diagnostic.

**Why no automatic amendment:**
The joint-band sweep could output a candidate tuple that algorithmically satisfies the 30-trigger floor, but the **economic interpretation** of each band loosening must be reviewed by the operator. Auto-amending bands risks parameter overfitting; we want human-in-the-loop on every governance change.

**What this teaches for future strategies:**
Sensitivity sweeps for AND-gated entry rules MUST be conjunction-aware from the start. The pattern in this script can be lifted into a shared utility (`src/optionsr/diagnostics/joint_band_sweep.py`) in a follow-up refactor PR — but not in this one. This PR is strictly a Strategy 005 diagnostic.
