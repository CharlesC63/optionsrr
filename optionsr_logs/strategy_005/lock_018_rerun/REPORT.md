# Strategy 005 LOCK-018 advancement gate — rerun on LOCK-024 locked variant

**Date:** 2026-05-26
**Charter lock:** LOCK-024 (universe SPY/QQQ/IWM; structural lock per `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`)

## Locked variant

- `universe`: ['SPY', 'QQQ', 'IWM']
- `wing_delta`: 0.08
- `target_dte`: 21
- `dte_band`: [18, 28]
- `management_style`: close_at_30pct
- `short_delta`: 0.3
- `cost_bps`: 5.0
- `bands_reference`: LOCK-023 amendment 004 (V=1.00, I=[0.20, 0.90], T=[0.90, 1.15])
- `universe_lock`: LOCK-024

## Trial count for DSR

`n_trials = 40` — Floor: 27 base-edge sweep variants (PR #93) + 10 management-knob thresholds (PR #94) + 3 wing-delta candidates considered in PR #93 = 40 trials. We pass n_trials=40 to deflated_sharpe_pvalue (the conservative floor per handoff).

## Label sets

- Set A (OOS): n=543, span=2.727yr (PR #95 walk-forward f1+f2+f3 partitions)
- Set B (In-sample): n=758, span=4.394yr (PR #95 walk-forward shuffle buckets b1+b2+b3 = union of all priced events)
- Manifest: `optionsr_logs/strategy_005/lock_018_rerun/labels_manifest.json`

## Side-by-side hurdle table

| Hurdle | Set A (OOS) | Set B (In-sample) | OOS threshold | OOS verdict | IS verdict |
|---|---|---|---|---|---|
| DSR p-value (annualised SR / expected_max SR) | p=0.6719, ann_SR=1.167, E[max]=0.104 | p=0.1183, ann_SR=1.939, E[max]=0.096 | p < 0.05 | **FAIL** | **FAIL** |
| PBO | 0.5000 (252 partitions) | 0.5000 (252 partitions) | < 0.5 | **MARGINAL** | **MARGINAL** |
| Bootstrap Sharpe 95% CI | point=1.167, [-0.053, 2.630] | point=1.939, [0.923, 3.186] | LB > 0 | **MARGINAL** | **PASS** |
| CV consistency (folds > 0 / mean Sharpe) | 4/5, mean=3.511, folds=['1.618', '0.284', '15.693', '0.365', '-0.404'] | 5/5, mean=2.073, folds=['5.393', '2.193', '1.927', '0.067', '0.787'] | >= 4/5 AND mean > 0.5 | **PASS** | **PASS** |

## Per-set verdicts

- Set A (OOS): **FAIL**
- Set B (In-sample): **FAIL**

## Combined verdict: **DOUBLE-RED**

in-sample failed AFML hygiene; surface for Strategy 005 review

## Implication for L2 / regime feature work

ESCALATION REQUIRED. The in-sample label set failed AFML hygiene — the strategy does not pass even on its home data. Recommend Strategy 005 pause + a separate decision record reconsidering LOCK-024. This rerun PR does NOT auto-amend LOCK-024 (out of scope per handoff); the recommendation is surfaced for operator decision.

## Cross-references

- LOCK-024 decision record: `optionsr_logs/decisions/LOCK-024_decision_record.md`
- PR #95 walk-forward (3 ETFs): `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_VALIDATION_2026-05-26.md`
- PR #96 expanded walk-forward (23 ETFs): `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_EXPANDED_2026-05-26.md`
- Per-set JSON: `optionsr_logs/strategy_005/lock_018_rerun/oos/` and `.../in_sample/`
- Labels: `optionsr_logs/strategy_005/lock_018_rerun/labels_oos.parquet` + `labels_in_sample.parquet`

