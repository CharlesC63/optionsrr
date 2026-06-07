# I:SPX 1m Data Repair — Integrity Report (LOCK-027 Task 2)

**Date:** 2026-06-07
**Basis:** `VALIDATION_FALSE_NEGATIVE_AUDIT_2026-06-07.md` Finding 4 — two I:SPX 1m
sessions where the `method="ffill"` reindex silently injected prior-session spot.
**Decision:** `LOCK-027_validation_recalibration.md` §1 / Task 2.
**Action:** force re-ingest the two affected month partitions of the Massive I:SPX
1m store (`data/cache/intraday_massive/I_SPX/1m/yyyy=YYYY/mm=MM.parquet`, gitignored)
and re-measure RTH 1m coverage. Options untouched (ORATS-only); `ORATS_BASE_URL`
untouched.

## Before → after (RTH 1m bar counts, 09:30–16:00 ET)

| Session | SPY 1m RTH | I:SPX before | I:SPX after | Coverage (real bars) | Status |
|---|---:|---:|---:|---|---|
| **2025-09-09** | 390 | 182 | **390** | full session | **REPAIRED** |
| **2024-08-22** | 390 | 121 | 121 | 09:30–11:30 only | **FEED-PERMANENT** |

- **2025-09-09** — the morning was missing on the prior pull (first real bar
  12:58). The 2026-06-07 re-pull returned the full 390-bar RTH session; the
  partition was overwritten. **Fixed.**
- **2024-08-22** — Massive serves only 09:30–11:30 (121 RTH bars); there are **no
  afternoon I:SPX bars upstream**. The re-pull returned the same 121 bars. This is
  a **feed-permanent** gap, documented in `docs/zero_dte/DATA_FOUNDATION.md`.

## Why no verdict is affected

- The old studies' numbers (#110/#112/#113) **stand as recorded** — this PR is
  machinery only and re-runs nothing. The audit already bounded the worst-case
  impact of the stale bars at ≈ Δpath-IC 0.007 over ~24 events — cannot flip any
  verdict — and path-IC is now a demoted diagnostic regardless (LOCK-027 §1).
- For **future** runs the corruption can no longer enter a result silently:
  1. **Staleness guard** — `confluence.build_confluence_events` skips any event
     whose entry or exit label is > 5 min after the last real I:SPX bar in that
     session (count reported as `n_skipped_stale`). The 2024-08-22 afternoon labels
     are stale ⇒ skipped.
  2. **Loader assertion** — `confluence.ispx_session_coverage_warnings` lists any
     session with SPY ≥ 380 1m RTH bars but I:SPX/1m < 300 (would have caught both
     sessions); both fixtures are unit-tested.

## Reproduction

```
PYTHONPATH=src .venv/bin/python scripts/zero_dte/backfill_massive_intraday.py \
    --force --series I:SPX:1m:1:minute --months 24
```

(The 2026-06-07 repair re-pulled only the two affected month partitions —
`yyyy=2024/mm=08` and `yyyy=2025/mm=09` — and overwrote them; the rest of the
store is unchanged.)
