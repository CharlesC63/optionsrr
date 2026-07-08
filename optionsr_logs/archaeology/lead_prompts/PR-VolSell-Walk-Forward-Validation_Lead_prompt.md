# PR-VolSell-Walk-Forward-Validation — Lead prompt

**Branch:** `feat/strategy-005-walk-forward-validation`
**Parent:** `main` (HEAD after PR #94 management-knob-sweep merge)
**Scope:** Walk-forward out-of-sample validation of the in-sample best variant from PRs #93 + #94: **(wing_delta=0.08, target_dte=21, management_style=close_at_30pct)**. This is **diagnostic 3.8** and **must pass before LOCK-024 can land**. After 37+ in-sample grid evaluations across PRs #93 and #94 on a single 4.5-year window, in-sample Sharpe of 1.92 is plausibly inflated by parameter overfitting. This PR replaces the in-sample number with a series of OOS numbers we can defend.

Standing rule, effective this PR: **any base-strategy parameter selection touches walk-forward validation before LOCK governance.** No further structural sweeps and no charter amendments without an OOS pass.

If walk-forward passes (OOS Sharpe ≥ 1.0 across all folds with no fold catastrophically below in-sample), LOCK-024 proceeds. If it fails, we back off the grid: either the locked tuple has to widen toward less-tuned values, the universe has to expand, or the band thresholds need re-examination.

---

## Hard constraints

- **NO `Co-Authored-By: Claude`** in commits/PR body
- **NO `🤖 Generated with Claude Code`** in commits/PR body
- **Never write the 8-letter word starting with "promo"** anywhere (`.claude/hooks/ship-rule-check.sh` blocks it). Use "advancement gate" or "LOCK-024 amendment"
- ORATS for options; never Polygon/ThetaData
- Do not modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`
- Charter immutability: this PR MUST NOT touch `feature_registry/strategy_charter/`. Diagnostic only.
- No band changes. V=1.00, I=[0.20, 0.90], T=[0.90, 1.15] — locked.
- No L1 indicator code changes. No primary-rule changes. No new data source.
- Stubs `gex_net_sign` and `oscillator_state` remain zero (out of scope).
- Pilot universe stays at 23 ETFs. Training universe stays SPY/QQQ/IWM.
- No LOCK-018 gate run in this PR — structural diagnostic only.
- Use the sys.path shim pattern for any new standalone script.
- AWS access: `AWS_PROFILE=optionsrr` for S3 reads.
- Do not "fix" pre-existing formatter drift on main.

---

## Walk-forward specification

**Variant under test (frozen for this PR):**
- `wing_delta = 0.08`
- `target_dte = 21`, `dte_band = (18, 28)`
- `management_style = "close_at_30pct"`
- `short_delta = 0.30`, `cost_bps = 5.0`

**Window:** 2021-12-01 → 2026-05-26 (full panel, same as PR #87+ verdicts).

**Fold design — expanding-window walk-forward, 4 folds:**

| Fold | Train end (inclusive) | OOS start | OOS end | OOS trading days |
|---|---|---|---|---|
| 1 | 2023-05-31 | 2023-06-01 | 2024-05-31 | ~252 |
| 2 | 2024-05-31 | 2024-06-01 | 2025-05-31 | ~252 |
| 3 | 2025-05-31 | 2025-06-01 | 2026-05-26 | ~248 |
| Pooled OOS | — | 2023-06-01 | 2026-05-26 | ~752 |

The variant is **frozen** — there is no per-fold retraining of structural parameters. This is a pure replay of the locked tuple on disjoint OOS windows. Train-window data is used only for trigger eligibility (the primary VRP+IV+Term rule fires on triggers within OOS dates; no model is fit).

A 4th "shuffle-control" fold: randomly assign each triggered event to one of 3 buckets (stratified by ticker), report per-bucket Sharpe. If the time-ordered folds show degradation but the random-shuffle folds don't, that's a regime-shift fingerprint (not pure overfitting). Useful diagnostic context.

**Per-fold metrics to compute (on OOS events only):**
- n_events (triggers within OOS window)
- n_skips
- win_rate
- mean_pnl, total_pnl, std_pnl
- max_drawdown
- base_sharpe, sortino, profit_factor
- avg_days_held, pct_mtm_target_hit

**In-sample reference row:** include PR #94 close_at_30pct row as the top of the table so the reader can compare in-sample vs OOS at a glance.

---

## What to build

### 1. Validation harness

File: `src/optionsr/strategies/strategy_005_vrp_ic_index/walk_forward.py`

```python
def walk_forward_validate(
    triggers: pd.DataFrame,
    *,
    orats_chain_loader,
    underlying_loader,
    wing_delta: float = 0.08,
    target_dte: int = 21,
    dte_band: tuple[int, int] = (18, 28),
    management_style: str = "close_at_30pct",
    fold_boundaries: list[tuple[str, str]] | None = None,  # ISO date strings
    cost_bps: float = 5.0,
    shuffle_seed: int = 20260526,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (per_fold_summary, shuffle_control_summary).
       per_fold_summary: one row per fold + a 'pooled_oos' row + an 'in_sample_ref' row
       shuffle_control_summary: one row per random bucket (k=3) + a 'mean' row
    """
```

Reuse `simulate_iron_condor_pnl` and the MTM-exit logic from PRs #92/#93/#94. Do not duplicate.

### 2. Per-event output

Save OOS per-event PnL for each fold:
- `optionsr_logs/audits/strategy_005_walk_forward_events_2026-05-26.parquet`

Schema: PR #94 per-event columns plus `fold_id` (one of `f1`, `f2`, `f3`, `shuffle_b1`, `shuffle_b2`, `shuffle_b3`).

### 3. Summary parquets

- `optionsr_logs/audits/strategy_005_walk_forward_summary_2026-05-26.parquet` (folds + pooled + in-sample reference)
- `optionsr_logs/audits/strategy_005_walk_forward_shuffle_2026-05-26.parquet` (3 random buckets)

### 4. Decision record

File: `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_VALIDATION_2026-05-26.md`

Required sections:
- Header (date, sleeve, branch, SHA, variant under test)
- Verdict line at top: **Outcome A / B / C / D** classification
- In-sample reference: PR #94 close_at_30pct Sharpe = 1.9165
- Per-fold table (4 rows: f1, f2, f3, pooled OOS) — full metric set
- Shuffle-control table (3 rows + mean)
- Sharpe degradation summary: in-sample vs pooled OOS vs worst fold; ratio columns
- 1-paragraph interpretation tied to the outcome
- LOCK-024 readiness statement

### 5. Outcome classification

- **Outcome A — Holds OOS:** pooled OOS Sharpe ≥ 1.2 AND every per-fold Sharpe ≥ 1.0 AND OOS win rate ≥ 0.75 AND pooled OOS / in-sample Sharpe ratio ≥ 0.65. **LOCK-024 is cleared to proceed** with full confidence. Degradation is consistent with normal in-sample / OOS gap.
- **Outcome B — Soft pass:** pooled OOS Sharpe ∈ [1.0, 1.2) AND at most 1 fold below Sharpe 1.0 (but no fold below 0.5) AND OOS / in-sample ratio ≥ 0.5. **LOCK-024 may proceed** but the amendment text must explicitly flag the in-sample-vs-OOS gap and de-rate forward expectations to the OOS pooled Sharpe rather than the in-sample 1.92.
- **Outcome C — Marginal:** pooled OOS Sharpe ∈ [0.5, 1.0) OR any single fold below 0.5 (but not all). **LOCK-024 is blocked.** Possible responses: widen the locked variant toward a less-tuned region (e.g. 16Δ wings, hold_to_expiry — closer to off-the-shelf retail conventions), drop one of the bands' tightenings, or expand the training universe.
- **Outcome D — Catastrophic:** pooled OOS Sharpe < 0.5 OR ≥ 2 folds below 0.5. **LOCK-024 is blocked indefinitely.** The in-sample 1.92 was overfitting. The next PR is a thesis review, not another structural sweep.

Shuffle-control interpretation note in the decision record:
- If time-ordered folds degrade AND shuffle-control folds also degrade → grid-search overfitting confirmed
- If time-ordered folds degrade but shuffle-control folds hold → regime shift (the strategy worked in the early window but is breaking in the recent window). Different problem, different fix.
- If shuffle-control varies wildly across the 3 buckets → small-sample noise dominates; OOS conclusions are weakly supported regardless of letter outcome

### 6. Memo

File: `optionsr_logs/memos/PR-VolSell-Walk-Forward-Validation_summary.md`

1-page summary:
- Outcome letter
- Per-fold + pooled-OOS table inline
- In-sample-to-OOS Sharpe degradation ratio
- Shuffle-control fingerprint
- One paragraph: should LOCK-024 proceed and at what forward-expectation Sharpe

### 7. Lock manifest

Append:
```
PR-VolSell-Walk-Forward-Validation | LOCK-018 gate | oos-validation | <commit-sha>
```

### 8. Standing-rule update

Add a one-line addition to `optionsr_logs/policies/CAMPAIGN_STANDING_RULES.md` (or the equivalent file where standing rules live — `grep -r "standing rules" optionsr_logs/` if path differs):

> **Walk-forward gate (post-PR-#94):** any base-strategy parameter selection touches walk-forward validation before LOCK governance. No charter amendment may lock structural parameters without an Outcome A or Outcome B walk-forward pass on record.

If no policies file exists, create `optionsr_logs/policies/CAMPAIGN_STANDING_RULES.md` with that rule as the single content.

---

## Verification

- Unit tests: `tests/strategies/strategy_005/test_walk_forward.py`
  - Fold boundaries partition the OOS dates into non-overlapping ranges that cover 2023-06-01 → 2026-05-26 exactly
  - In-sample reference row matches PR #94 close_at_30pct row within numerical noise (rerun on the full window without fold partitioning)
  - Pooled OOS event count equals the sum of per-fold OOS event counts (no double counting)
  - Shuffle-control assignment is reproducible with a fixed seed (running twice yields identical bucket membership)
  - Stratified shuffle preserves ticker proportions across buckets within ±5%

- Smoke: 1-fold dry run on SPY only — must complete in < 2 min.

- Full run: 3 time-ordered folds + 3 shuffle buckets × 23 ETFs. Expect ~5–10 min total since ORATS chains are warm.

---

## Commit / PR hygiene

- Commit 1: walk-forward harness + unit tests + standing-rule update
- Commit 2: audit parquets + decision record + memo + lock_manifest
- PR title: `feat(strategy-005): walk-forward validation — diagnostic 3.8`
- PR body: paste verdict block + per-fold table + shuffle-control table + outcome letter + LOCK-024 readiness statement. No emoji. No Claude attribution.
- Branch: `feat/strategy-005-walk-forward-validation`.

---

## Done criteria

1. Branch pushed, PR opened against `main`
2. Per-event parquet (all folds + shuffle buckets) committed under `optionsr_logs/audits/`
3. Summary parquets committed under `optionsr_logs/audits/`
4. Decision record committed under `optionsr_logs/decisions/`
5. Summary memo committed under `optionsr_logs/memos/`
6. `lock_manifest.txt` appended
7. Standing-rule update committed
8. All 5 unit tests pass
9. In-sample reference row replays PR #94 close_at_30pct within noise
10. Decision record carries explicit Outcome A / B / C / D classification at top
11. Decision record names whether LOCK-024 is cleared, soft-cleared, blocked, or blocked-indefinitely
12. Memo states the forward-expectation Sharpe (pooled OOS, not in-sample)

Report back with: PR URL, the per-fold + pooled-OOS table, the shuffle-control table, the Outcome letter, the LOCK-024 readiness statement, and the recommended forward-expectation Sharpe.
