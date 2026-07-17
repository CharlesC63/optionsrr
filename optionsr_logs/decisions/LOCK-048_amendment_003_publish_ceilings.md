# LOCK-048 amendment 003 — derived-dataset publish ceilings (measured revision of am-002 Condition 2)

**Status:** RATIFIED — operator selection in-session, 2026-07-17 ("Ratify +
resume"; hand-commit executed on the operator's explicit direction: moved from
`_staging/`, status line updated, manifest hash appended in the same commit —
the am-002 precedent).

**Amends:** LOCK-048 amendment 002 (RATIFIED 2026-07-17, `b7e147c`),
Condition 2 ONLY. All other am-002 decisions and conditions unchanged.

---

## Problem (measured, not estimated)

am-002 Condition 2 set a publish ceiling of **100k S3 requests / 10 GB up**
for the derivation jobs and mirrors. That figure under-counted the
MonthPartition lake shape by ~22×: every (ticker, month) partition is its own
PUT, so a full-roster publish is millions of small requests, not thousands.

First production run (underlying_features, 2026-07-17, R4 HALT at
100,001/100,000 requests): **93,519 requests for the first 1,000 of 23,452
tickers (~94/ticker), 266 MB moved (~0.27 MB/ticker)**. Projection:
~2.2M requests / ~6.3 GB for the full roster. iv_surface v2 (12,252 tickers ×
up to 234 months, 2007→2026) projects to the same order (~1.5–3M requests).
The R4 rail worked exactly as designed: HALT, nothing degraded, sidecar-only
resume; this amendment is the chartered "operator re-confirmation" that
Condition 2 itself prescribes for overruns.

## Decision A1 — revised ceilings (Condition 2 of am-002 is superseded by this table)

| Job class | Requests ceiling | Upload ceiling |
|---|---|---|
| `iv_surface` v2 publish (per full-window run) | 4,000,000 | 30 GB |
| `underlying_features` publish (per full-window run) | 4,000,000 | 15 GB |
| Free-source mirrors (A2, per mirror run) | 100,000 (unchanged) | 10 GB (unchanged) |

- Dollar cost at S3 PUT pricing (~$0.005/1k): ≤ $20 per 4M-request run;
  expected actuals ~$11 (underlying_features) and ~$8–15 (iv_surface v2).
- The §7 >50%-overrun re-confirmation rule and R4 HALT-never-degrade are
  UNCHANGED and continue to bind at the new ceilings.
- The drivers' code-pinned refusal constants (`AM002_MAX_*` in
  `iv_surface_v2.py` / `underlying_features.py` and their drivers) are updated
  to this table in the same PR that cites this amendment; tests re-pin the new
  numbers. No other code change is authorized.

## Decision A2 — resume authorization

The two HALTED/pending runs (underlying_features from ticker ~1,001;
iv_surface v2 full window) RESUME under the new ceilings via the existing
sidecar-only resume — no re-derivation, no version bump (the runs continue at
their declared derivation versions; underlying_features v1, iv_surface v2
`--derivation-version 3`).

## Conditions

1. No gate constants, rosters, `liquid_priced` thresholds, roles, or column
   sets change. No arming (GATE 4) or paper/live (LOCK-029) authority granted
   or implied.
2. Any further ceiling raise requires a further amendment.

## Signatures

- Operator: Charles Lyding — RATIFIED by in-session selection, 2026-07-17
- Drafted by: build session 2026-07-17 (Claude, D55 seam), staged only.
