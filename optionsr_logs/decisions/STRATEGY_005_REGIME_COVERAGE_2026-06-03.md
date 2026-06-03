# Strategy 005 — Regime-Coverage Acceptance

**Date:** 2026-06-03
**Sleeve:** strategy_005_vrp_ic_index
**Status:** ACCEPTED (operator decision)
**Relates to:** universe-data audit (2026-06-03); `ROBUST_AND_PROFITABLE_PLAN_2026-05-29.md`

## Context

The universe-data audit flagged a [HIGH] regime limitation: ORATS options data
(used to price the iron condors and compute the VRP signal) begins **December
2021**, so the backtest window cannot include the Feb-2018 "Volmageddon" or the
Mar-2020 COVID vol spike. Massive OHLCV extends back to 2020, but there is no
matching ORATS options data before Dec 2021, so pre-2022 events cannot drive a
condor simulation.

## Evidence — the window DOES contain real short-vol stress

The strategy held condors through three genuine stress events inside the
available window (verified from cached `hist-eod-strikes` entry dates for
SPY/QQQ/IWM):

| Event | Window | Entry-date coverage (SPY / QQQ / IWM) |
|---|---|---|
| 2022 rate-shock bear | Jan–Dec 2022 | 35 / 62 / 75 condor entry dates across the year |
| Yen-carry unwind (VIX intraday ≈ 65) | Jul–Aug 2024 | positions open late-Jul → Aug-1 going *into* the Aug-5 spike; re-entries Aug 20–28 |
| Tariff selloff ("Liberation Day") | Mar–Apr 2025 | entries on **2025-04-02** itself + late-March positions open into the selloff; IWM trading through the Apr 25–30 recovery |

These are real tests of a short-vol book against (a) a year-long bear, (b) a
sharp single-day VIX shock, and (c) a policy-driven gap selloff.

## Decision

The operator **accepts** the Dec-2021 → May-2026 window — which includes the
2022 bear, the Aug-2024 yen-carry shock, and the Apr-2025 tariff selloff — as
**sufficient regime coverage** for Strategy 005 validation. Pre-2022
stress-testing (2018/2020) is **out of scope**: it would require sourcing
pre-2022 ORATS `hist-eod-strikes`/`cores` data, which is not available in the
cache or S3 today.

## Residual risk (acknowledged, not mitigated)

The strategy has not been tested against a 2018/2020-magnitude event. Any
forward-performance expectation should be read as "validated across the
2022–2025 stress regime," not "validated across all historical tail events."
This is recorded as an accepted, evidence-backed limitation rather than a
blocking gap. If a 2018/2020 stress test is later desired, source pre-2022
ORATS strikes and re-run the gate on the extended window.

## Companion fix

The universe-data audit also closed a CI gap in the same pass:
`config/universe_v2.yaml` (which drives the tested pilot universe) is now
hash-pinned in `.github/workflows/universe_lock.yml`, and the runtime guard in
`universe.py` now checks the 23-ticker *identity* (not just the count), so a
same-count ticker swap can no longer silently change the tested universe.
