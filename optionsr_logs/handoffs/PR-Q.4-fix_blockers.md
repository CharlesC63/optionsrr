# PR-Q.4-fix Blockers — Stop Condition (3)

**Date:** 2026-05-24  
**Branch:** feat/marketstate-historical-provider  
**Agent:** Lead-Platform  
**Spec:** optionsr_logs/handoffs/PR-Q.4-fix_Lead-Platform_prompt.md §4 stop condition (3)

---

## Status after both fixes

Both Bug A and Bug B have been fixed and committed (uncommitted — see below for
status). The acceptance test `test_f4_historical_vs_live` still fails:

```
historical f4 = 0.00369783
live f4       = 0.00622710
diff          = 2.53e-03   >=  1e-04 (tol)    ← 25× over the bar
```

Stop condition (3) applies: **diff is still >= 1e-4 after both fixes**. Halting
per spec §4.

---

## What each fix accomplished

### Bug A (endpoint routing) — FIXED

`S_IV/client.py` now dispatches to `/datav2/hist/summaries` when `trade_date`
is provided. Before the fix, all 6 dates returned the same snapshot value
(-0.03970). After the fix, each date returns a distinct historical value,
confirming correct routing.

Live series after Bug A fix:
```
2024-07-08: -0.024222
2024-07-09: -0.025779
2024-07-10: -0.010151
2024-07-11: -0.024146
2024-07-12: -0.019936
2024-07-15: -0.017995
```

### Bug B (sign flip) — FIXED (sign is now correct; residual is methodology gap)

The original `_compute_volspread_for_day` in `historical_provider.py` computed
`put_iv - call_iv` using a put row (delta~-0.25) and a call row (delta~+0.25).
This returned a POSITIVE value for SPY (OTM puts more expensive than OTM calls),
opposite sign from `dlt25Iv30d - dlt75Iv30d` from ORATS summaries.

Root cause (confirmed by probe): ORATS uses absolute call-delta convention for
`dlt25/dlt75` naming:
- `dlt25Iv30d` = IV at 25-delta CALL (OTM call, delta~+0.25)
- `dlt75Iv30d` = IV at 75-delta CALL (ITM call = OTM put equivalent, delta~+0.75
  call = delta~-0.25 put in put notation)

After fix: historical strikes formula uses `call_delta_25_iv - put_delta_25_iv`,
matching the ORATS summaries sign convention. Historical series is now negative
(matching the live series direction).

Historical series after Bug B fix:
```
2024-07-08: -0.024387  (live: -0.024222, diff: 1.65e-4)
2024-07-09: -0.024806  (live: -0.025779, diff: 9.73e-4)
2024-07-10: -0.024134  (live: -0.010151, diff: 1.40e-2)  ← outlier
2024-07-11: -0.023444  (live: -0.024146, diff: 7.02e-4)
2024-07-12: -0.019947  (live: -0.019936, diff: 1.10e-5)
2024-07-15: -0.020689  (live: -0.017995, diff: 2.69e-3)
```

---

## Root cause of residual (why diff is still 2.53e-3)

### Primary: ORATS summaries uses constant-maturity weighted interpolation

ORATS pre-computes `dlt25Iv30d`/`dlt75Iv30d` in the summaries endpoint via a
30-day constant-maturity interpolation across multiple expiries (weighted by
days-to-expiry). The strikes-based `_compute_volspread_for_day` picks the
NEAREST single expiry to `trade_date + 30 days` — no interpolation.

This is a systematic methodology gap, not a bug. On most dates the error is
small (1e-4 to 1e-3 range), but on some dates (e.g. 2024-07-10, where the
live value is -0.01015 vs historical -0.02413) the nearest-expiry selection
produces a large deviation — likely because on that date the nearest expiry
is a weekly with low open interest or an unusual strikes distribution.

### Secondary: summaries parquet lacks skew columns

Running the parquet inspection:
```
Columns: ['trade_date', 'ticker', 'iv_30d_smv', 'iv_60d_smv', 'iv_90d_smv']
```

`_parse_summaries` in `src/optionsr/ingest/orats/pullers.py` extracted only ATM
IV term structure, not the skew fields (`dlt25Iv30d`, `dlt75Iv30d`). If the
summaries parquet had these columns, `compute_volspread_history` could read
exact ORATS values directly (diff would be 0 by construction). Instead it is
forced to approximate via strikes, introducing the methodology gap.

---

## Required resolution (separate PR)

**PR-Q.4b (proposed):** Add `dlt25Iv30d` and `dlt75Iv30d` to `_parse_summaries`
in `src/optionsr/ingest/orats/pullers.py`, then re-run the summaries backfill
for the date range covered by acceptance tests (at minimum: SPY 2024-07).
Update `compute_volspread_history` to read directly from the summaries parquet
(exact ORATS values) rather than approximating from strikes.

This is a new backfill run (same class as PR-Q.2.7 schema extensions), not a
client bug fix. It is NOT fixable within the scope of PR-Q.4-fix without
re-running backfill.

**Estimated impact:** After adding the columns and re-running summaries backfill,
the historical series will be bit-identical to the live hist/summaries series
(diff = 0 by construction), clearing the 1e-4 bar with margin.

---

## Current state of the branch

Both fixes are implemented (not yet committed to avoid polluting the branch with
a partial state). Files modified:

- `src/optionsr/signals/S_IV/client.py` — Bug A fix (_HIST_PREFIX routing)
- `src/optionsr/data/marketstate/historical_provider.py` — Bug B fix (formula sign)
- `tests/signals/S_IV/test_client_historical_path.py` — new, 6 tests, all passing

Full suite (excluding pre-existing 24 ship_metrics failures): **1324 passed,
11 skipped** — no regressions.

The fixes are correct and should be preserved on the branch. The acceptance test
tolerance cannot be met until the summaries parquet is extended.

---

## Recommendation for Charles

Option A (clean path): Extend `_parse_summaries` to include `dlt25Iv30d` and
`dlt75Iv30d`, re-run summaries backfill for SPY 2024-07, then re-run acceptance
test. This is a half-hour backfill job + one-line parser change.

Option B (relax for now, tighten later): Accept the Bug A + Bug B fixes as
bringing the diff from 3.70e-03 (pre-fix, wrong endpoint) to 2.53e-03
(post-fix, correct endpoint + correct sign + methodology residual). Merge PR #67
with the fixes, and track the backfill extension as PR-Q.4b. The acceptance
test would need a temporary tolerance widening to 5e-3 (with a TODO comment),
OR the test would need to be marked xfail with the methodology note. Per spec
§4 stop condition (3), the tolerance must NOT be relaxed — so Option B requires
Charles's explicit override.

**Lead-Platform recommendation:** Option A. The parser change is 2 lines; the
backfill for one ticker (SPY) one month (2024-07) runs in under 5 minutes.
