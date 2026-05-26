# Strategy 005 — LOCK-018 advancement gate verdict (live, post-L1-features wire)

**Date (UTC):** 2026-05-26T05:39:10+00:00
**Mode:** live (real ORATS + real Massive OHLCV → real 9-of-10 L1 meta features)
**Sleeve:** strategy_005_vrp_ic_index
**Confluence grade:** triple-stack
**Target status:** current_paper
**Git SHA:** `306516e` (branch `feat/strategy-005-l1-indicators-wire`)
**Window:** 2021-12-01 → 2026-05-26 (1130 weekdays per ticker)
**Training universe:** SPY, QQQ, IWM
**Panel rows evaluated:** 3,368
**Primary-rule triggers:** **775** (bands unchanged from PR #87 amendment 004)

---

## Verdict: **FAIL** (second real four-metric verdict on disk; AUC < 0.5)

This is the **second real four-metric LOCK-018 verdict** for Strategy 005 — the first verdict on disk where the 9 L1 meta-labeler features are sourced from the real indicators sleeve (`src/optionsr/indicators/*.py`) rather than the deterministic stub-zero block PR #87 ran on.

The four-metric outcome is essentially unchanged from PR #87's `_LIVE_BANDS` verdict — AUC moved 0.4457 → 0.4500 (+0.0043), path-IC moved -0.0389 → -0.0359 (+0.0030 less negative). Both still miss their LOCK-018 thresholds by wide margins. **Real L1 indicator features did not move the meta-labeler's discrimination meaningfully.**

This matches **Outcome C** of the PR-VolSell-L1-Indicators-Wire handoff's expected-verdict matrix ("AUC still below 0.55 (FAIL on real features)") and triggers the diagnostic ordering documented there.

## Four-metric breakdown

| Metric | Value | Threshold | Pass? |
|---|---:|---:|:---:|
| AUC | **0.4500** | ≥ 0.55 | ✗ |
| path-IC | **-0.0359** | ≥ 0.04 | ✗ |
| DSR | **1.0000** | > 0.95 | ✓ (artifact) |
| post-cost Sharpe | **12.5751** | ≥ 1.0 | ✓ (artifact) |

**Ship-rule blocking failures:** `auc`, `path_ic`
**Promotion-gate failures:** AUC 0.450 < 0.55, path-IC -0.036 < 0.04

## Comparison vs PR #87 baseline (`_LIVE_BANDS`)

| Metric | PR #87 (stub-zero L1) | This PR (real L1) | Δ | Interpretation |
|---|---:|---:|---:|---|
| AUC | 0.4457 | **0.4500** | **+0.0043** | Marginal improvement; still anti-discriminative (<0.50). |
| path-IC | -0.0389 | **-0.0359** | **+0.0030** | Less negative; still anti-correlated with realized labels. |
| DSR | 1.0000 | 1.0000 | 0.0000 | Unchanged — flat-path injection artifact (30% events forced flat). |
| Sharpe (post-cost) | 12.5635 | 12.5751 | +0.0116 | Unchanged-modulo-noise — same flat-path artifact. |
| Triggers | 775 / 3,368 | 775 / 3,368 | 0 | Bands unchanged → identical primary-rule fire count. ✓ |
| n_test_events | 775 | 773 | -2 | Two extra warmup-NaN rows from L1 indicator NaN propagation. |

**Headline:** wiring 9 real L1 indicator features increased AUC by +0.0043 and path-IC by +0.0030. Neither delta is large enough to indicate the meta-labeler found real signal in the indicator stack. The gap to LOCK-018 thresholds remains ~0.10 on AUC and ~0.075 on path-IC.

## What is real vs stubbed in --live (this PR)

| Field | Source | Notes |
|---|---|---|
| vrp_adj, ivRank1y, ts_vrp_ratio, atm_iv_30d, atm_iv_60d, hv_30d, dlt25Iv30d | **Real** (ORATS) | unchanged from PR #87 |
| `ema_fib_stack__bull_aligned` | **Real** (`EmaFibStack`) | NEW: boolean → float per bar |
| `b3_ensemble__ensemble_score` | **Real** (`B3Ensemble`) | NEW: float score per bar |
| `squeeze_on` | **Real** (`SqueezeUltra`) | NEW: (squeeze_type > 0) per bar |
| `hi_lo_pro__stoch_full_14` | **Real** (`HiLoPro.metadata`) | NEW: stochastic %D14 per bar |
| `momentum_continuation__score` | **Real** (`MomentumContinuation`) | NEW: int8 score per bar |
| `quant_pivots__pivot_state` | **Real** (`QuantPivots` derived) | NEW: ordinal close-vs-pivot state |
| `ready_aim_fire__signal` | **Real** (`ReadyAimFire`) | NEW: int8 state per bar |
| `reversal_signals__score` | **Real** (`ReversalSignals`) | NEW: int8 score per bar |
| `ten_x_bars__signal` | **Real** (`TenXBars`) | NEW: int8 signal per bar |
| `gex_net_sign` | **Stub** (+1) | UW-blocked (LOCK-017/018/022 per Charter-3) |
| `oscillator_state` | **Stub** (0 NEUTRAL) | Primary-rule gate; out-of-scope (separate PR) |
| 5-day straddle PnL proxy | Synthesized random paths | Iron-condor sim is separate PR |
| 30% flat-path injection | Forced 30% of events flat | Same as PR #87; XGBoost num_class=3 workaround |

**9 of 10 meta-labeler features are now real** — only `dlt25Iv30d` (already real ORATS) and the 9 L1 indicators rewire to real sources. The primary-rule gates (`gex_net_sign`, `oscillator_state`) remain stubbed per scope.

## CPCV configuration

- splits (n_groups): 6
- test groups: 2
- embargo: 0.01
- n_trials: 1
- n_train_events (sum across folds): 7,450
- n_test_events (OOS): 773
- cost_bps: 5.0

## Per-path Sharpe

```
path[0] sharpe = +16.5126
path[1] sharpe = +16.5126
path[2] sharpe = +16.5126
path[3] sharpe = +16.5126
path[4] sharpe = +16.5126
```

All paths produce identical Sharpe — same OOS-prediction-collapse symptom as PR #87 (the meta-labeler emits a near-constant proba across triggered events, so the realized-PnL series is governed by the flat-path injection rather than per-trade discrimination).

## What the FAIL means (Outcome C — real features did not help)

### Why AUC = 0.4500 (still below 0.55, still below random)
0.4500 is barely improved from PR #87's 0.4457 and is **still worse than random (0.50)**. The meta-labeler's predicted P(y=+1) remains systematically *inversely* ranked vs the realized labels. With 9 of 10 meta features now real, this is no longer a "garbage in" story — it is one of:

1. **Feature lag mismatch.** Indicators compute on `trade_date+0` close, but the meta-labeler may need the `trade_date-1` value (entry decision is made at the open, not the close). Quick audit: re-run with `ohlcv.groupby('ticker').shift(1)` before feeding into `build_l1_features_panel`.
2. **Primary-rule subset.** The 775 triggers are exactly the rows where ORATS bands fire — a narrow regime slice. The L1 indicators may carry signal in the *complement* (the 2,593 non-triggered rows) but be uninformative within the conditioned subset.
3. **L1 sleeve uninformative for Strategy 005's regime.** The L1 indicators were designed for the L1 strategy family (long-premium, capitulation reversal). Strategy 005 is a VRP-IC-Index vol-sell sleeve; L1 indicators may be the wrong meta-feature stack and the L2 / regime-aware features from charter Bucket D/E would be a better fit.

### Why path-IC = -0.0359 (still negative)
Same root cause as the AUC miss. The OOS proba ordering is anti-correlated with realized labels. A negative path-IC paired with sub-random AUC is the signature of a model that has *learned the wrong direction* — either a sign-flip somewhere in the label pipeline or a regime-specific noise artifact.

### Why DSR = 1.0000 and Sharpe = 12.58 (artifacts, not edge)
Identical to PR #87 — the flat-path injection (30% of events forced to constant price across the 5-bar holding window) drives realized-PnL variance to near-zero, inflating both DSR and Sharpe past their LOCK-018 thresholds. **These two metrics are not informative until the iron-condor PnL simulator replaces the straddle proxy.**

## Suggested next-PR direction (per handoff Outcome C ordering)

The handoff for this PR pre-staged the diagnostic ordering for an Outcome C verdict:

1. **Feature-lag audit (highest leverage, smallest diff).** Re-run the gate with `ohlcv.shift(1)` per ticker before `build_l1_features_panel`. If AUC moves materially, the bug was lag misalignment. If unchanged, lag is not the explanation.
2. **Primary-rule subset audit.** Compute the L1 features' rank correlation with realized labels on (a) the triggered subset (n=775) and (b) the non-triggered subset (n=2,593). If signal exists in (b) but not (a), the primary-rule and the L1 features are picking disjoint regimes — this is a meta-architecture problem.
3. **Iron-condor PnL simulator (in parallel).** Resolves the DSR/Sharpe artifact and produces realistic per-event labels. Until this lands, the AUC/path-IC are the only informative metrics.
4. **L2/regime-aware feature stack (if 1+2 are negative).** Switch the meta-feature source from L1 indicators to the L2 (VRP/regime) features from charter Bucket D/E.

**No meta-labeler tuning** until the lag audit + iron-condor sim complete; tuning on a stub-PnL with possibly-misaligned features will overfit to noise. Two LOCK-023 amendments is the maximum permitted ceiling for band tuning per amendment 004's own governance — any further movement on entry bands is forbidden by that ceiling.

## Threshold-change history (full campaign)

| Run | Threshold tuple | Triggers | L1 source | Verdict | Reference |
|---|---|---:|---|---|---|
| Synthetic | n/a (synthetic) | 180 | stub-zero | FAIL (AUC=0.50, IC=0.00) | PR #82 |
| Original `--live` | V=1.10, I=[0.30,0.80], T=[0.95,1.10] | 0 / 746 | stub-zero | INSUFFICIENT_TRIGGERS | PR #83 |
| Single-knob recal `--live` | V=1.05, I=[0.30,0.80], T=[0.95,1.10] | 5 / 3,368 | stub-zero | INSUFFICIENT_TRIGGERS | PR #85 |
| Multi-knob `--live` (PR #87) | V=1.00, I=[0.20,0.90], T=[0.90,1.15] | 775 / 3,368 | stub-zero | FAIL (AUC=0.446, IC=-0.039) | PR #87 |
| **L1-wired `--live` (this run)** | V=1.00, I=[0.20,0.90], T=[0.90,1.15] | **775 / 3,368** | **9-of-10 real** | **FAIL (AUC=0.450, IC=-0.036)** | this PR |

## Cross-references

- LOCK-018 — advancement gate (AUC / path-IC / DSR / post-cost Sharpe).
- LOCK-023 — Strategy Charter Immutability + amendment 004 (bands unchanged in this PR).
- `STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_BANDS.md` — PR #87 baseline (first real four-metric verdict, stub-zero L1).
- PR #88 (massive_loader) — read-side OHLCV loader this PR consumes via `load_massive_panel`.
- UNIVERSE_LOCK_001 — pilot 23-ETF universe (loader scope; training kept at SPY/QQQ/IWM).

## Raw `ShipMetricsReport` JSON

```json
{
  "sleeve": "strategy_005_vrp_ic_index",
  "git_sha": "306516ec38cbacffe47192741d89987d6ba728ea",
  "as_of": "2026-05-26T05:39:10.550093Z",
  "n_train_events": 7450,
  "n_test_events": 773,
  "cpcv_n_groups": 6,
  "cpcv_n_test_groups": 2,
  "embargo_pct": 0.01,
  "n_trials": 1,
  "metrics": {
    "auc": 0.44998001421211575,
    "path_ic": -0.03589707839594147,
    "dsr": 1.0,
    "sharpe_post_cost": 12.575066797749383
  },
  "ship_rule": {
    "mode": "hard",
    "auc_threshold": 0.55,
    "path_ic_threshold": 0.04,
    "dsr_threshold": 0.95,
    "sharpe_threshold": 1.0,
    "cost_bps": 5.0,
    "passed": false,
    "blocking_failures": [
      "auc",
      "path_ic"
    ]
  }
}
```
