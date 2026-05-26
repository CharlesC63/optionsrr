# Strategy 005 — LOCK-018 advancement gate verdict

**Date (UTC):** 2026-05-26T06:05:56+00:00
**Mode:** live
**Sleeve:** strategy_005_vrp_ic_index
**Confluence grade:** triple-stack
**Target status:** current_paper
**Git SHA:** `5641c3c3f49533e62ca65a6d4390c7ad36013b2c`
**Events evaluated:** 773

## Verdict: **FAIL**

## Four-metric breakdown

| Metric | Value | Threshold | Pass? |
|---|---:|---:|:---:|
| AUC | 0.4500 | 0.55 | ✗ |
| path-IC | -0.0359 | 0.04 | ✗ |
| DSR | 1.0000 | > 0.95 | ✓ |
| post-cost Sharpe | 12.5751 | 1.0 | ✓ |

**Ship-rule blocking failures:** auc, path_ic
**Promotion-gate failures:** AUC 0.450 < 0.55, path-IC -0.036 < 0.04

## CPCV configuration

- splits (n_groups): 6
- test groups: 2
- embargo: 0.01
- n_trials: 1
- n_train_events (sum across folds): 7450
- n_test_events (OOS): 773
- cost_bps: 5.0

## Per-path Sharpe

  path[0] sharpe = +16.5126
  path[1] sharpe = +16.5126
  path[2] sharpe = +16.5126
  path[3] sharpe = +16.5126
  path[4] sharpe = +16.5126

## Diagnostics
- AUC 0.4500 below 0.55: meta-labeler under-fit; try more meta features or extend the training window.
- path-IC -0.0359 below 0.04: OOS proba ranking has weak Spearman vs realised label; consider a richer feature stack.

## Raw `ShipMetricsReport` JSON

```json
{
  "sleeve": "strategy_005_vrp_ic_index",
  "git_sha": "5641c3c3f49533e62ca65a6d4390c7ad36013b2c",
  "as_of": "2026-05-26T06:05:56.808198Z",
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
