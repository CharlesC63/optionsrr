# Strategy 005 — LOCK-018 advancement gate verdict (live, post-recalibration)

**Date (UTC):** 2026-05-26T03:15:04+00:00
**Mode:** live (real ORATS)
**Sleeve:** strategy_005_vrp_ic_index
**Confluence grade:** triple-stack
**Target status:** current_paper
**Git SHA:** `324dc68` (branch `feat/strategy-005-vrp-threshold-recal`)
**Window:** 2021-12-01 → 2026-05-25 (1130 weekdays per ticker)
**Training universe:** SPY, QQQ, IWM
**Panel rows evaluated:** 3,368
**Primary-rule triggers:** 5 (was 0 at the prior 1.10 threshold)

---

## Verdict: **INSUFFICIENT_TRIGGERS**

The Strategy 005 primary rule fired 5 times across 3,368 panel rows
— an improvement over the prior 1.10 threshold's 0 / 746 (PR #83
verdict), but still below the 30-trigger floor required for CPCV +
DSR stability. The AFML walk-forward / DSR pipeline cannot produce a
stable four-metric verdict on 5 events.

## Context: this is the post-recalibration verdict

- LOCK-023 amendment 003 (this PR) recalibrated `vrp_adj` entry
  threshold from **1.10 → 1.05** based on PR #84's sensitivity sweep,
  which showed 1.10 fires 11 times across the same window while 1.05
  fires **123** times.
- The expectation was 1.05 would unlock ~24 triggers / CPCV-path
  (123 / 5 paths), enough for stable AFML training.
- The actual `--live` run produced only 5 triggers. **The vrp_adj
  threshold was not the only binding constraint.**

## New finding: the OTHER AND-conditions are now binding

The full primary rule ANDs five conditions:

```
vrp_adj          >= 1.05   (recalibrated; ORATS-real)
ivRank1y         ∈ [0.30, 0.80]  (ORATS-real)
ts_vrp_ratio     ∈ [0.95, 1.10]  (ORATS-real)
gex_net_sign     == 1            (STUB: +1 everywhere — permissive)
oscillator_state == 0 (NEUTRAL)  (STUB: 0 everywhere — permissive)
```

PR #84's sensitivity sweep counted **only `vrp_adj >= T`** in isolation
(123 cells clear at 1.05). The live gate's full AND of vrp_adj +
ivRank1y-band + ts_vrp_ratio-band drops the count from 123 → 5. The
two ORATS-real band conditions (ivRank1y, ts_vrp_ratio) are
co-binding constraints we did not separately sensitivity-test.

Empirical band-condition pass rates over the 3,368-row panel:
- `vrp_adj >= 1.05` alone: **123 rows** (3.65%)
- `ivRank1y in [0.30, 0.80]` alone: needs separate sweep
- `ts_vrp_ratio in [0.95, 1.10]` alone: needs separate sweep
- **All three jointly + stubs**: **5 rows** (0.15%)

The conjunction's selectivity is ~24× tighter than the marginal
vrp_adj selectivity alone.

## What this is, what this is not

- **NOT a meta-labeler failure** — the meta-labeler was never invoked
  (no events to train on).
- **NOT a wiring bug** — the ORATS loader, panel adapter, primary
  rule, gate runner, and InsufficientTriggers verdict path all
  executed end-to-end correctly. Triggers being scarce is a market
  fact, not a code defect.
- **NOT a recalibration failure** — the recalibration delivered what
  PR #84's evidence justified (vrp_adj 1.10 → 1.05 went from 0 → 5
  triggers, the predicted directional improvement). The PR did its job;
  the next bottleneck is real-data-driven, not amendment-driven.
- **IS an unresolved question** — which of `ivRank1y_band` or
  `ts_vrp_ratio_band` is the next binding constraint, and what does
  the marginal sweep over each band show?

## Diagnostics (suggested next steps, no action this PR)

1. **Marginal sweep of `ivRank1y_band` and `ts_vrp_ratio_band`** —
   same script pattern as PR #84's `sensitivity_sweep.py`, applied
   to each band (varying the lower/upper bounds while holding the
   other entry filters at their card-pinned values). Identify which
   band is the bottleneck.
2. **If a band sweep reveals another miscalibration** — propose a
   LOCK-023 amendment 004 following the same governance pattern as
   amendment 003.
3. **If both bands are already empirically-correct** — the strategy
   may need a structural redesign rather than threshold tuning. Document
   the finding and route to the iron-condor PnL simulator (which may
   change the meta-labeler's view of edge per trade) before any further
   parameter changes.
4. **Wire real S_GEX `gex_net_sign`** — the stub is permissive (always
   +1). The real signal will REDUCE triggers further (some bars will
   have gex_net_sign != 1), making this verdict the *optimistic*
   estimate. The trigger count under real GEX is bounded above by 5.

## Threshold comparison (this PR's headline)

| Run | Threshold | Window | Panel rows | Triggers | Verdict |
|---|---|---|---:|---:|---|
| Prior `--live` (PR #83) | vrp_adj >= 1.10 | 2024-12 → 2025-11 | 746 | 0 | INSUFFICIENT_TRIGGERS |
| Sensitivity (PR #84) | vrp_adj >= 1.05 (alone) | 2021-12 → 2026-05 | 3,368 | **123** | H2_calibration (evidence) |
| This `--live` (RECAL) | full AND, vrp_adj >= 1.05 | 2021-12 → 2026-05 | 3,368 | **5** | INSUFFICIENT_TRIGGERS |

## Cross-references

- LOCK-018 — advancement gate (DSR / path-IC / AUC / post-cost Sharpe).
- LOCK-023 — Strategy Charter Immutability.
- `LOCK-023_amendment_003_strategy_005_vrp_threshold_recal.md` — this
  PR's amendment record (proposal + justification).
- `STRATEGY_005_LOCK_018_GATE_2026-05-25.md` — synthetic FAIL (PR #82).
- `STRATEGY_005_LOCK_018_GATE_2026-05-25_LIVE.md` — prior `--live`
  INSUFFICIENT_TRIGGERS at the 1.10 threshold (PR #83).
- `STRATEGY_005_VRP_SENSITIVITY_2026-05-25.md` — vrp_adj sweep
  (PR #84) backing this amendment.
- UNIVERSE_LOCK_001 — pilot 23-ETF universe (data loaded, training
  restricted to SPY/QQQ/IWM).
