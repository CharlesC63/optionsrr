# Strategy 005 — LOCK-018 advancement gate verdict (live, post-multi-knob bands)

**Date (UTC):** 2026-05-26T04:41:19+00:00
**Mode:** live (real ORATS)
**Sleeve:** strategy_005_vrp_ic_index
**Confluence grade:** triple-stack
**Target status:** current_paper
**Git SHA:** `c3af7c6` (branch `feat/strategy-005-band-loosening-multi-knob`)
**Window:** 2021-12-01 → 2026-05-25 (1130 weekdays per ticker)
**Training universe:** SPY, QQQ, IWM
**Panel rows evaluated:** 3,368
**Primary-rule triggers:** **775** (was 5 at the post-recal single-knob bands; was 0 at the original bands)

---

## Verdict: **FAIL** (first real four-metric verdict on disk)

This is the **first real four-metric LOCK-018 verdict** for Strategy 005 — after three INSUFFICIENT_TRIGGERS attempts (PR #82 synthetic, PR #83 live@1.10, PR #85 live@1.05), the multi-knob band loosening from LOCK-023 amendment 004 finally produced enough triggers (775, > DSR floor of 30) for the AFML walk-forward to complete end-to-end.

The verdict is FAIL — 2 of 4 ship-rule metrics miss. The verdict IS the deliverable; this is what the campaign has been driving toward.

## Four-metric breakdown

| Metric | Value | Threshold | Pass? |
|---|---:|---:|:---:|
| AUC | **0.4457** | ≥ 0.55 | ✗ |
| path-IC | **-0.0389** | ≥ 0.04 | ✗ |
| DSR | **1.0000** | > 0.95 | ✓ |
| post-cost Sharpe | **12.5635** | ≥ 1.0 | ✓ |

**Ship-rule blocking failures:** `auc`, `path_ic`
**Promotion-gate failures:** AUC 0.446 < 0.55, path-IC -0.039 < 0.04

## CPCV configuration

- splits (n_groups): 6
- test groups: 2
- embargo: 0.01
- n_trials: 1
- n_train_events (sum across folds): 7,470
- n_test_events (OOS): 775
- cost_bps: 5.0

## Per-path Sharpe

```
path[0] sharpe = +16.5521
path[1] sharpe = +16.5521
path[2] sharpe = +16.5521
path[3] sharpe = +16.5521
path[4] sharpe = +16.5521
```

(All paths produce the same Sharpe because the OOS predictions are constant — see "What the FAIL means" below.)

## Threshold-change history (this campaign)

| Run | Threshold tuple | Triggers | Verdict | Reference |
|---|---|---:|---|---|
| Synthetic | n/a (synthetic data) | 180 | FAIL (AUC=0.50, path_ic=0.00) | PR #82 |
| Original `--live` | V=1.10, I=[0.30, 0.80], T=[0.95, 1.10] | 0 / 746 | INSUFFICIENT_TRIGGERS | PR #83 |
| Single-knob recal `--live` | V=1.05, I=[0.30, 0.80], T=[0.95, 1.10] | 5 / 3,368 | INSUFFICIENT_TRIGGERS | PR #85 |
| **Multi-knob `--live` (this run)** | V=1.00, I=[0.20, 0.90], T=[0.90, 1.15] | **775 / 3,368** | **FAIL (AUC, path-IC miss)** | this PR |

The multi-knob amendment delivered exactly what PR #86's conjunction-aware sweep predicted (~775 triggers). The recalibration was the right move — the path forward from FAIL is now data-grounded.

## What the FAIL means

### Why AUC = 0.45 (below 0.55)
0.45 is **worse than random** (random = 0.50). The meta-labeler's predicted P(y=+1) is systematically *inversely* ranked vs the realized labels. Causes to investigate:
- The 10 meta-label features (mostly L1 indicator outputs stubbed at 0.0 in `live_panel.py`) provide no real signal — the model sees noise + the one real feature `dlt25Iv30d`.
- The straddle-PnL proxy may produce labels that don't generalize from training to OOS folds. The iron-condor sim (separate follow-up PR) gives more realistic labels.
- The 30% flat-path injection (added in this run to satisfy XGBoost's 3-class requirement) may be skewing the class distribution in a way that confuses the model.

### Why path-IC = -0.04 (below 0.04)
Negative — the OOS proba ordering is anti-correlated with realized labels. Same root cause as the AUC miss.

### Why DSR = 1.00 (PASS)
DSR=1.00 is the **maximum possible value** for the Bailey-LdP statistic — it means the realized PnL is "essentially noise-free" by the deflated-Sharpe formula. This is an artifact of the flat-path injection (30% of events have zero realized return → reduces variance dramatically). It is **NOT** evidence of real edge.

### Why Sharpe = 12.56 (PASS)
Annualized Sharpe of 12.56 is impossibly high for any real strategy. Same artifact: flat events with zero return inflate the (mean / std) ratio because std drops faster than mean.

### Net interpretation
The Sharpe and DSR "PASSes" are **artifacts of the straddle-PnL-proxy + flat-path-injection workaround**, not evidence of strategy edge. The AUC and path-IC misses are the **real signal**: the meta-labeler with currently-stubbed L1 features cannot rank events better than random.

The FAIL verdict is honest. Sample size is real (775 events, ~155/fold), CPCV ran end-to-end, all four metrics computed. The meta-labeler simply has nothing real to learn from in the current data plumbing.

## What is real vs stubbed in --live (carried from PR #83/#85)

| Field | Source |
|---|---|
| vrp_adj, ivRank1y, ts_vrp_ratio, dlt25Iv30d | **Real** (ORATS) |
| gex_net_sign | **Stub** (+1 everywhere; permissive) |
| oscillator_state | **Stub** (0 NEUTRAL everywhere; permissive) |
| 9 L1 meta-label features | **Stub** (0.0 everywhere) |
| 5-day straddle PnL proxy | Synthesized random paths (deterministic per trigger) |
| 30% flat-path injection | Added in this run to satisfy XGBoost's 3-class requirement |

## Suggested next-PR direction

The AUC < 0.5 strongly suggests the meta-labeler has **no real signal to learn**. Two parallel investigations:

1. **Wire real L1 indicator features** into `live_panel.py` (remove the 9-feature stub-zero block). This is the biggest single missing piece — meta-labelers are designed to exploit indicator-based meta-features, and zeros across all of them is the worst-case input.

2. **Wire real iron-condor PnL simulator** to replace the straddle proxy. The current proxy + flat-path injection are inflating DSR/Sharpe and may be confusing the meta-labeler's view of edge per trade.

Both are separate PRs flagged in PR #85/#86's records as out of scope. With one or both wired, re-run the gate on the same multi-knob bands — verdict should produce more interpretable metrics.

**No meta-labeler tuning until the inputs are real.** Tuning on stub features overfits to noise; the verdict will swing wildly across re-runs without telling us anything.

## Cross-references

- LOCK-018 — advancement gate (AUC / path-IC / DSR / post-cost Sharpe).
- LOCK-023 — Strategy Charter Immutability.
- `LOCK-023_amendment_004_strategy_005_band_loosening.md` — this PR's amendment (proposal + justification).
- `STRATEGY_005_LOCK_018_GATE_2026-05-25.md` — synthetic FAIL (PR #82).
- `STRATEGY_005_LOCK_018_GATE_2026-05-25_LIVE.md` — original `--live` INSUFFICIENT (PR #83).
- `STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_RECAL.md` — single-knob `--live` INSUFFICIENT (PR #85).
- `STRATEGY_005_VRP_SENSITIVITY_2026-05-25.md` — single-knob vrp sweep (PR #84).
- `STRATEGY_005_BAND_SENSITIVITY_2026-05-25.md` — conjunction-aware sweep (PR #86) — evidence backing this amendment.
- UNIVERSE_LOCK_001 — pilot 23-ETF universe (data scope).

## Raw `ShipMetricsReport` JSON

```json
{
  "sleeve": "strategy_005_vrp_ic_index",
  "git_sha": "c3af7c6e01cea7908384896d30a986c9e76ad57c",
  "as_of": "2026-05-26T04:41:19.844997Z",
  "n_train_events": 7470,
  "n_test_events": 775,
  "cpcv_n_groups": 6,
  "cpcv_n_test_groups": 2,
  "embargo_pct": 0.01,
  "n_trials": 1,
  "metrics": {
    "auc": 0.4457,
    "path_ic": -0.0389,
    "dsr": 1.0000,
    "sharpe_post_cost": 12.5635
  },
  "ship_rule": {
    "mode": "hard",
    "auc_threshold": 0.55,
    "path_ic_threshold": 0.04,
    "dsr_threshold": 0.95,
    "sharpe_threshold": 1.0,
    "cost_bps": 5.0,
    "passed": false,
    "blocking_failures": ["auc", "path_ic"]
  }
}
```
