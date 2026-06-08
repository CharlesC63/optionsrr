# PR-VolSell-VRP-Sensitivity — Lead-Strategy handoff

**Branch:** `feat/strategy-005-vrp-sensitivity-sweep`
**Depends on:** PR #83 (ORATS panel loader + --live verdict) merged on `main`
**Campaign:** Strategy 005 build follow-up (Vol-Sell PR-3.5 of N — diagnostic, inserted before the iron-condor sim)
**Output:** Threshold sensitivity sweep + multi-year `--live` window — hash-pinned decision record answering "is the 1.10 vrp_adj threshold too tight, or is the regime just dry?"

---

## Objective

PR #83's `--live` verdict was `INSUFFICIENT_TRIGGERS`: 0 of 746 panel rows met the `vrp_adj >= 1.10` entry condition over Dec 2024 → Nov 2025 on SPY/QQQ/IWM. Two competing hypotheses explain that result:

- **H1 (regime):** 2025 was a low-VRP regime. The 1.10 threshold is correct; the strategy is just dormant when IV isn't rich. Card stays as-is.
- **H2 (calibration):** The 1.10 threshold is empirically too tight for liquid index ETFs. The strategy never fires anywhere, anytime, and needs recalibration.

This PR resolves H1 vs H2 with **data, not opinion**:

1. Run the existing `--live` loader over an **extended window** (Dec 2021 → today) to capture 2022 vol spike + 2023 calm + 2024 recovery + 2025 dry spell — four distinct regimes in one panel.
2. Sweep `vrp_adj` thresholds across `[1.05, 1.07, 1.10, 1.12, 1.15]` and count triggers at each level, per-ticker and per-year.
3. Write a hash-pinned decision record `STRATEGY_005_VRP_SENSITIVITY_<DATE>.md` documenting the matrix and the inferred verdict (H1 vs H2 vs "needs broader universe").
4. **No card edits, no charter edits, no threshold changes in this PR.** The output informs the next decision; it doesn't make the decision.

---

## Deliverables

### 1. Sensitivity sweep script

`scripts/strategy_005/sensitivity_sweep.py`

```python
"""
Threshold sensitivity diagnostic for Strategy 005 vrp_adj entry rule.

Pulls the live ORATS panel for the training universe (SPY/QQQ/IWM) over a
user-specified window (default Dec 2021 → today), then counts the number of
panel rows that would fire `vrp_adj >= T` for T in [1.05, 1.07, 1.10, 1.12,
1.15], sliced by (ticker, year).

Outputs:
  - stdout summary table
  - JSON dump at optionsr_logs/diagnostics/strategy_005_vrp_sensitivity_<DATE>.json
  - Markdown decision record at optionsr_logs/decisions/STRATEGY_005_VRP_SENSITIVITY_<DATE>.md
"""

import argparse
from datetime import date, datetime
from pathlib import Path

from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (
    build_live_feature_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.universe import (
    TRAINING_UNIVERSE_3,
)

THRESHOLDS = (1.05, 1.07, 1.10, 1.12, 1.15)
DEFAULT_START = date(2021, 12, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=lambda s: date.fromisoformat(s),
                    default=DEFAULT_START)
    ap.add_argument("--end", type=lambda s: date.fromisoformat(s),
                    default=date.today())
    ap.add_argument("--tickers", nargs="+", default=list(TRAINING_UNIVERSE_3))
    args = ap.parse_args()

    panel = build_live_feature_panel(
        tickers=args.tickers,
        start=args.start,
        end=args.end,
    )

    # Build the sensitivity matrix:
    #   rows = (ticker, year), columns = thresholds, values = trigger counts
    matrix = compute_sensitivity_matrix(panel, THRESHOLDS)
    summary = summarize_verdict(matrix)  # → H1 / H2 / "broaden universe"

    write_json_dump(matrix, summary, args)
    write_decision_record(matrix, summary, args)
    print_summary_table(matrix, summary)
```

Key helper functions (all in the same script — no new package modules):

```python
def compute_sensitivity_matrix(panel, thresholds):
    """
    Returns a pd.DataFrame with MultiIndex (ticker, year) × thresholds.
    Cell value = count of panel rows where vrp_adj >= threshold.
    Also computes:
      - regime label per (ticker, year): mean vrp_adj, vrp_adj 75th-percentile
      - days-in-window per (ticker, year) (for normalization)
    """


def summarize_verdict(matrix):
    """
    Returns a dict with keys:
      hypothesis: Literal["H1_regime", "H2_calibration", "H3_universe"]
      reasoning: str (one paragraph)
      total_triggers_by_threshold: dict[float, int]
      strongest_year: tuple[int, int]   # (year, trigger count at 1.10)
      strongest_ticker: tuple[str, int]

    Heuristics for hypothesis selection:
      - H1_regime: At threshold 1.10, max year-trigger count >= 10
        (proves the threshold CAN fire in some regime) AND
        2025 trigger count == 0 (proves 2025 was the dry year).
      - H2_calibration: At threshold 1.10, max year-trigger count < 5
        across ALL years AND ALL tickers, but at threshold 1.05
        max year-trigger count >= 20. Threshold needs loosening.
      - H3_universe: At threshold 1.10 max year-trigger count < 5
        AND at threshold 1.05 max year-trigger count < 10. Index ETFs
        are too liquid for this strategy; need to expand to sector ETFs.
    """
```

### 2. Decision record template

The script writes `optionsr_logs/decisions/STRATEGY_005_VRP_SENSITIVITY_<DATE>.md`:

```markdown
# STRATEGY 005 — vrp_adj Threshold Sensitivity (<DATE>)

**Status:** Diagnostic complete · Decision pending
**Source PR:** #<this PR number>
**Panel window:** <start> → <end>
**Training universe:** SPY, QQQ, IWM
**Triggers counted on:** live ORATS panel via `build_live_feature_panel()`

## Sensitivity matrix (trigger counts)

|              | 1.05 | 1.07 | 1.10 | 1.12 | 1.15 |
|--------------|------|------|------|------|------|
| **SPY 2022** | ...  | ...  | ...  | ...  | ...  |
| **SPY 2023** | ...  | ...  | ...  | ...  | ...  |
| **SPY 2024** | ...  | ...  | ...  | ...  | ...  |
| **SPY 2025** | ...  | ...  | ...  | ...  | ...  |
| **QQQ 2022** | ...  | ...  | ...  | ...  | ...  |
| ...          | ...  | ...  | ...  | ...  | ...  |
| **TOTAL**    | ...  | ...  | ...  | ...  | ...  |

## Per-year regime context

|        | mean vrp_adj | p75 vrp_adj | trigger@1.10 |
|--------|--------------|-------------|--------------|
| 2022   | ...          | ...         | ...          |
| 2023   | ...          | ...         | ...          |
| 2024   | ...          | ...         | ...          |
| 2025   | ...          | ...         | ...          |

## Verdict

**Hypothesis:** <H1_regime | H2_calibration | H3_universe>

<one-paragraph reasoning>

## Implications (no action taken in this PR)

- If H1_regime: card threshold stays at 1.10; expect dormant periods in low-VRP regimes; consider documenting expected duty cycle (% of days strategy is "armed")
- If H2_calibration: candidate looser threshold = <value from matrix>; follow-up PR amends the card via LOCK-023 amendment
- If H3_universe: candidate expanded training universe = SPY/QQQ/IWM + sector ETFs (XLE, XLF, XLK); follow-up PR amends the charter universe field

**This PR makes no code or charter changes.** It produces evidence; the operator decides the next move.

## Appendix: raw JSON

See `optionsr_logs/diagnostics/strategy_005_vrp_sensitivity_<DATE>.json` for the full matrix + per-row trigger detail.
```

### 3. Tests

`tests/strategies/test_strategy_005_sensitivity_sweep.py` (6 tests):
- `compute_sensitivity_matrix` returns expected shape for a synthetic 3-ticker × 4-year panel
- threshold counts are monotonically non-increasing across the threshold axis (sanity)
- `summarize_verdict` returns `H1_regime` on a fixture where 2022 has 50 triggers @ 1.10 and 2025 has 0
- `summarize_verdict` returns `H2_calibration` on a fixture where all years have 0 triggers @ 1.10 but 30+ triggers @ 1.05
- `summarize_verdict` returns `H3_universe` on a fixture where all thresholds produce <5 triggers
- script exits 0 (smoke test) on a tiny synthetic panel monkeypatched in for `build_live_feature_panel`

`tests/strategies/test_strategy_005_sensitivity_record.py` (2 tests):
- decision-record markdown renders correctly given a fixed matrix + verdict
- JSON dump round-trips (write → read → equal)

### 4. Run the sweep + write the record + hash-pin

```bash
.venv/bin/python scripts/strategy_005/sensitivity_sweep.py \
    --start 2021-12-01
```

This will:
- Pull ~3,000 panel rows (3 tickers × ~1,000 trading days) from ORATS, using the existing parquet cache. First run hits the API; subsequent runs are instant.
- Write `optionsr_logs/diagnostics/strategy_005_vrp_sensitivity_<DATE>.json`
- Write `optionsr_logs/decisions/STRATEGY_005_VRP_SENSITIVITY_<DATE>.md`
- Print the summary table to stdout
- Exit 0 regardless of which hypothesis won

**Hash-pin the decision record** in `optionsr_logs/decisions/lock_manifest.txt`. Diagnostic JSON dumps do NOT need pinning (operational, not canonical).

### 5. PROGRESS.md update

Append entry: `## <DATE> · Lead-Strategy · PR-VolSell-VRP-Sensitivity — threshold sensitivity + multi-year window — OPEN`.

Document the verdict (H1/H2/H3), strongest year/ticker, total triggers across all thresholds.

---

## Path adaptations (none beyond PR #83)

- Diagnostic JSON: `optionsr_logs/diagnostics/` — create dir if absent, add `optionsr_logs/diagnostics/` to `.gitignore` only if JSON files would be large (>1 MB); otherwise commit them as part of the decision-record evidence trail
- Decision record: `optionsr_logs/decisions/` (existing)
- `lock_manifest.txt`: `optionsr_logs/decisions/lock_manifest.txt` (existing 65 → 66 after this PR)
- Cache: reuses `data/cache/orats/` from PR #83 (already gitignored)

---

## Acceptance criteria

1. `scripts/strategy_005/sensitivity_sweep.py` shipped.
2. 8 new tests across 2 test files; all green.
3. Full `pytest tests/` green (same 5 pre-existing failures unchanged).
4. Sweep runs end-to-end on real ORATS, writes both the JSON dump and the decision record.
5. Decision record hash-pinned in `lock_manifest.txt`; `shasum -c` verifies all 66 entries.
6. `PROGRESS.md` updated with the verdict (H1/H2/H3 + one-line reasoning).
7. PR description includes the full sensitivity matrix table + the verdict.
8. **No card edits, no charter edits, no threshold changes, no universe changes.** This PR is read-only with respect to strategy specifications.
9. **`ORATS_BASE_URL` untouched.**
10. **No Claude trailers.**
11. Draft PR; STOP for operator approval before merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR #83 merged.
2. Branch `feat/strategy-005-vrp-sensitivity-sweep`.
3. Implement `sensitivity_sweep.py` (matrix + verdict heuristics + record writer). Commit:
   - `strategy-005: vrp_adj threshold sensitivity sweep script`
4. Write the 8 tests. Commit:
   - `strategy-005: sensitivity sweep tests`
5. Run `pytest tests/strategies/test_strategy_005_sensitivity_*` — confirm green.
6. Run the sweep against real ORATS:
   ```bash
   .venv/bin/python scripts/strategy_005/sensitivity_sweep.py --start 2021-12-01
   ```
   Inspect output. The verdict (H1/H2/H3) is whatever the data says — do NOT massage thresholds to land on a preferred outcome.
7. Hash-pin the decision record. Commit:
   - `strategy-005: vrp_adj sensitivity decision record + lock_manifest pin`
8. Update `PROGRESS.md`. Commit:
   - `strategy-005: PROGRESS.md — Vol-Sell PR-3.5 (vrp_adj sensitivity verdict)`
9. Pre-flight: trailer check.
10. Push branch.
11. `gh pr create --draft --title "PR-VolSell-VRP-Sensitivity: vrp_adj threshold sweep + multi-year window (H1/H2/H3 verdict)"`.
12. Monitor CI. All 9 green required.
13. Report PR URL + sensitivity matrix + verdict. **STOP for operator approval.**

---

## Hygiene

- `.venv/bin/python` (3.12.12)
- No LOCK contract modifications
- No charter or card YAML edits
- No existing test or `config/ship_rule.yaml` modifications
- Pre-existing ~50-file formatter drift left alone
- ORATS exclusively; `ORATS_BASE_URL` untouched
- Cache hits expected after first run (PR #83's parquet cache covers 2024-12 onward; this PR extends backfill to 2021-12)
- ORATS skill domain knowledge applies: `iv30d` from summaries is decimals; `orFcst20d` from cores is pct-points (Strategy 005 extractors already handle the unit difference per the card's `data_signature`)

---

## Notes on what each verdict means for the next PR

**If H1_regime wins:**
- The 1.10 threshold is fine. The strategy is just dormant in low-VRP regimes (which is correct behavior).
- Next PR: PR-B (iron-condor sim) on a richer year (e.g., 2022) where triggers actually fire — gets a real AFML verdict on real data.
- Long-term: the card should document expected duty cycle and add a regime classifier feature so the meta-labeler knows when to expect activity.

**If H2_calibration wins:**
- The 1.10 threshold is too tight on liquid index ETFs.
- Next PR: LOCK-023 amendment 003 — propose a calibrated threshold (e.g., 1.05) based on the sensitivity matrix.
- The card edit is governance-gated (charter is canonical post-PR #81); requires the amendment record + immutable-hook tagline.
- THEN PR-B (iron-condor sim) on the recalibrated threshold.

**If H3_universe wins:**
- Index ETFs are too liquid; VRP rarely exceeds 1.05.
- Next PR: charter amendment to expand training universe to SPY/QQQ/IWM + 3–5 sector ETFs (XLE, XLF, XLK).
- This is a bigger conversation — the LOCK-009-v2 universe lock was deliberate, so expanding it requires explicit decision-record justification.
- THEN PR-B (iron-condor sim) on the broader universe.

**The verdict is the deliverable.** Whatever it says, ship it and we plan PR-B accordingly.
