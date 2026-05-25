# Strategy 005 — LOCK-018 advancement gate verdict

**Date (UTC):** 2026-05-25T19:35:54+00:00
**Mode:** synthetic
**Sleeve:** strategy_005_vrp_ic_index
**Confluence grade:** triple-stack
**Target status:** current_paper
**Git SHA:** `c36cfab89a72d2e95e50004e97c4b913d0835a5e`
**Events evaluated:** 180

## Verdict: **FAIL**

## Four-metric breakdown

| Metric | Value | Threshold | Pass? |
|---|---:|---:|:---:|
| AUC | 0.5000 | 0.55 | ✗ |
| path-IC | 0.0000 | 0.04 | ✗ |
| DSR | 0.1324 | > 0.95 | ✗ |
| post-cost Sharpe | -1.1339 | 1.0 | ✗ |

**Ship-rule blocking failures:** auc, path_ic, dsr, sharpe_post_cost
**Promotion-gate failures:** AUC 0.500 < 0.55, path-IC 0.000 < 0.04, DSR 0.132 <= 0.95 (strict-greater required), post-cost Sharpe -1.134 < 1.0, history 112 days < 252

## CPCV configuration

- splits (n_groups): 6
- test groups: 2
- embargo: 0.01
- n_trials: 1
- n_train_events (sum across folds): 1760
- n_test_events (OOS): 180
- cost_bps: 5.0

## Per-path Sharpe

  path[0] sharpe = -0.3653
  path[1] sharpe = -0.3653
  path[2] sharpe = -0.3653
  path[3] sharpe = -0.3653
  path[4] sharpe = -0.3653

## Diagnostics
- AUC 0.5000 below 0.55: meta-labeler under-fit; try more meta features or extend the training window.
- path-IC 0.0000 below 0.04: OOS proba ranking has weak Spearman vs realised label; consider a richer feature stack.
- DSR 0.1324 ≤ 0.95 (strict-greater required): consider a longer history (T < 30 inflates DSR variance).
- Sharpe -1.1339 below 1.0: before re-tuning, try the proper iron-condor PnL simulator — the current 5-day straddle proxy understates condor's positive theta in stable regimes.

## Raw `ShipMetricsReport` JSON

```json
{
  "sleeve": "strategy_005_vrp_ic_index",
  "git_sha": "c36cfab89a72d2e95e50004e97c4b913d0835a5e",
  "as_of": "2026-05-25T19:35:54.956980Z",
  "n_train_events": 1760,
  "n_test_events": 180,
  "cpcv_n_groups": 6,
  "cpcv_n_test_groups": 2,
  "embargo_pct": 0.01,
  "n_trials": 1,
  "metrics": {
    "auc": 0.5,
    "path_ic": 0.0,
    "dsr": 0.132381721199544,
    "sharpe_post_cost": -1.1339480892779532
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
      "path_ic",
      "dsr",
      "sharpe_post_cost"
    ]
  }
}
```
