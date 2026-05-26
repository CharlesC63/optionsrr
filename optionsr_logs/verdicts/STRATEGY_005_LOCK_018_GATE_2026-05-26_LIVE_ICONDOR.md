# Strategy 005 — LOCK-018 advancement gate verdict

**Date (UTC):** 2026-05-26T07:16:15+00:00
**Mode:** live
**Sleeve:** strategy_005_vrp_ic_index
**Confluence grade:** triple-stack
**Target status:** current_paper
**Git SHA:** `26b924fa5bd4e489c381c89e511de8ae2e7df9d9`
**Events evaluated:** 744

## Verdict: **FAIL**

## Four-metric breakdown

| Metric | Value | Threshold | Pass? |
|---|---:|---:|:---:|
| AUC | 0.4917 | 0.55 | ✗ |
| path-IC | -0.0064 | 0.04 | ✗ |
| DSR | 0.0063 | > 0.95 | ✗ |
| post-cost Sharpe | -1.7549 | 1.0 | ✗ |

**Ship-rule blocking failures:** auc, path_ic, dsr, sharpe_post_cost
**Promotion-gate failures:** AUC 0.492 < 0.55, path-IC -0.006 < 0.04, DSR 0.006 <= 0.95 (strict-greater required), post-cost Sharpe -1.755 < 1.0

## CPCV configuration

- splits (n_groups): 6
- test groups: 2
- embargo: 0.01
- n_trials: 1
- n_train_events (sum across folds): 7160
- n_test_events (OOS): 744
- cost_bps: 5.0

## Per-path Sharpe

  path[0] sharpe = -0.0898
  path[1] sharpe = -0.7187
  path[2] sharpe = -1.0785
  path[3] sharpe = -1.4388
  path[4] sharpe = +0.0000

## Diagnostics
- AUC 0.4917 below 0.55: meta-labeler under-fit; try more meta features or extend the training window.
- path-IC -0.0064 below 0.04: OOS proba ranking has weak Spearman vs realised label; consider a richer feature stack.
- DSR 0.0063 ≤ 0.95 (strict-greater required): consider a longer history (T < 30 inflates DSR variance).
- Sharpe -1.7549 below 1.0: before re-tuning, try the proper iron-condor PnL simulator — the current 5-day straddle proxy understates condor's positive theta in stable regimes.

## Raw `ShipMetricsReport` JSON

```json
{
  "sleeve": "strategy_005_vrp_ic_index",
  "git_sha": "26b924fa5bd4e489c381c89e511de8ae2e7df9d9",
  "as_of": "2026-05-26T07:16:15.833300Z",
  "n_train_events": 7160,
  "n_test_events": 744,
  "cpcv_n_groups": 6,
  "cpcv_n_test_groups": 2,
  "embargo_pct": 0.01,
  "n_trials": 1,
  "metrics": {
    "auc": 0.4917403746097815,
    "path_ic": -0.006407624469312573,
    "dsr": 0.006341806362501195,
    "sharpe_post_cost": -1.7548909471165726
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
