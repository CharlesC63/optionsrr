# PR-VolSell-Walk-Forward-Expanded-Universe — Lead prompt

**Branch:** `feat/strategy-005-walk-forward-expanded`
**Parent:** `main` (HEAD after PR #95 walk-forward-validation merge)
**Scope:** Re-run the PR #95 walk-forward harness on an expanded training universe to reduce per-fold standard error and re-test the (0.08Δ, 21 DTE, close_at_30pct) tuple against the LOCK-024 Outcome-A / B gate. This is **diagnostic 3.9**.

PR #95 returned Outcome C: pooled OOS Sharpe 1.156 (passes 1.0), f1 Sharpe 2.035 (above in-sample), f3 Sharpe 1.319 (passes), but **f2 Sharpe 0.487** trips the "any single fold below 0.5" rule by 0.013. The shuffle-control fingerprint (range 0.73–1.77, mean ~1.16 ≈ pooled OOS) ruled out regime shift and identified small-sample noise as the dominant cause — each fold of ~200 trades has wide standard error.

**Hypothesis:** training only on SPY/QQQ/IWM artificially restricts the trade count per fold. The trigger logic and IC structure are well-defined on all 23 pilot ETFs; restricting training universe to 3 names was an early-campaign choice, not a structural requirement. Expanding training to the full 23-ETF pilot universe roughly triples per-fold sample size (~600 trades/fold), shrinks Sharpe standard error by ~√3 ≈ 1.7×, and should pull f2 above the 0.5 cutoff if the noise hypothesis is correct.

LOCK-024 remains gated on Outcome A (every fold Sharpe ≥ 1.0, pooled OOS ≥ 1.2) or Outcome B (one soft fold, pooled ≥ 1.0).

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
- No LOCK-018 gate run in this PR.
- The locked variant (0.08Δ, 21 DTE, close_at_30pct) is the only variant tested in this PR. No structural sweep.
- Use the sys.path shim pattern for any new standalone script.
- AWS access: `AWS_PROFILE=optionsrr` for S3 reads.
- Do not "fix" pre-existing formatter drift on main.
- **Standing rule (added in PR #95) is in force.** This PR exists to satisfy it.

---

## Universe-expansion specification

PR #95 training universe: **SPY, QQQ, IWM** (3 tickers).
This PR training universe: **all 23 pilot ETFs** = SPY, QQQ, IWM, DIA, XLK, XLF, XLE, XLV, XLI, XLC, XLU, XLY, XLP, XLRE, XLB, SMH, XBI, KRE, ITB, IYR, XOP, GDX, ARKK.

Trigger generation uses the same primary VRP+IV+Term bands (V=1.00, I=[0.20, 0.90], T=[0.90, 1.15]) — already evaluated against all 23 tickers in PR #87+. The change here is **only** which tickers contribute events to per-fold metrics.

Expected per-fold OOS event count: ~600 vs PR #95's ~200. Total pooled OOS event count expected ~1,800.

If the expanded-universe event count is materially below 1.8× the SPY/QQQ/IWM count (e.g. below 1,200 total OOS) — **stop and flag**. That would indicate a chain-coverage gap on the broader universe that we missed earlier.

---

## Fold design — same as PR #95

| Fold | Train end (inclusive) | OOS start | OOS end |
|---|---|---|---|
| 1 | 2023-05-31 | 2023-06-01 | 2024-05-31 |
| 2 | 2024-05-31 | 2024-06-01 | 2025-05-31 |
| 3 | 2025-05-31 | 2025-06-01 | 2026-05-26 |
| Pooled OOS | — | 2023-06-01 | 2026-05-26 |

Shuffle-control: 3 random buckets, stratified by ticker, seed=20260526 (same seed as PR #95 for reproducibility).

**Variant under test (frozen — no structural changes):**
- `wing_delta = 0.08`
- `target_dte = 21`, `dte_band = (18, 28)`
- `management_style = "close_at_30pct"`
- `short_delta = 0.30`, `cost_bps = 5.0`

---

## What to build

### 1. Validation harness

Reuse `walk_forward_validate` from PR #95 (`src/optionsr/strategies/strategy_005_vrp_ic_index/walk_forward.py`). Add a `training_universe` parameter or accept the trigger DataFrame already filtered to the expanded universe. Whichever fits the existing signature cleanly — do not duplicate the harness.

If the trigger generation is upstream of `walk_forward_validate`, just feed it the broader trigger set. If trigger generation is internal, add the `training_universe` parameter and thread it through.

### 2. Per-event output

Save OOS per-event PnL for each fold across all 23 tickers:
- `optionsr_logs/audits/strategy_005_walk_forward_expanded_events_2026-05-26.parquet`

Schema: PR #95 per-event columns plus `ticker` already present, plus `fold_id` (`f1`, `f2`, `f3`, `shuffle_b1`, `shuffle_b2`, `shuffle_b3`).

### 3. Summary parquets

- `optionsr_logs/audits/strategy_005_walk_forward_expanded_summary_2026-05-26.parquet` — folds + pooled + in-sample reference
- `optionsr_logs/audits/strategy_005_walk_forward_expanded_shuffle_2026-05-26.parquet` — 3 random buckets + mean

### 4. Decision record

File: `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_EXPANDED_2026-05-26.md`

Required sections:
- Header (date, sleeve, branch, SHA, variant under test, training universe = 23 ETFs, note that this is the universe-expansion follow-up to PR #95)
- Verdict line at top: **Outcome A / B / C / D**
- In-sample reference: PR #94 close_at_30pct Sharpe = 1.9165 (computed on full 23 ETFs)
- Per-fold table — 4 rows + reference row, full metric set, **side-by-side with PR #95's 3-ticker numbers** so the variance-reduction effect is visible
- Shuffle-control table — 3 rows + mean
- Sharpe degradation summary: in-sample vs pooled OOS vs worst fold
- **Variance reduction analysis:** Sharpe standard error per fold this PR vs PR #95 — bootstrap 95% CI on per-fold Sharpe with 1000 iters, fixed seed 20260526
- 1-paragraph interpretation tied to the outcome
- LOCK-024 readiness statement

### 5. Outcome classification — same thresholds as PR #95

- **Outcome A — Holds OOS:** pooled OOS Sharpe ≥ 1.2 AND every per-fold Sharpe ≥ 1.0 AND OOS win rate ≥ 0.75 AND pooled OOS / in-sample Sharpe ratio ≥ 0.65. **LOCK-024 cleared.**
- **Outcome B — Soft pass:** pooled OOS Sharpe ∈ [1.0, 1.2) AND at most 1 fold below 1.0 (but no fold below 0.5) AND OOS / in-sample ratio ≥ 0.5. **LOCK-024 may proceed** with de-rated forward expectation.
- **Outcome C — Marginal:** pooled OOS Sharpe ∈ [0.5, 1.0) OR any single fold below 0.5. **LOCK-024 still blocked.** Next-PR direction: conservative-variant tweak (back off toward 0.12Δ / close_at_25pct) and re-validate.
- **Outcome D — Catastrophic:** pooled OOS Sharpe < 0.5 OR ≥ 2 folds below 0.5. **LOCK-024 indefinitely blocked.** Thesis review required.

Bootstrap-CI interpretation note in the decision record:
- If f2's 95% CI in this PR straddles 0.5 with the lower bound below — the borderline outcome is genuine sensitivity, not the noise hypothesis. Outcome should be treated as C even if point estimate is above 0.5.
- If f2's 95% CI in this PR is entirely above 0.5 — the PR #95 borderline was confirmed as small-sample noise. Outcome can be treated as A or B per point estimate.

### 6. Memo

File: `optionsr_logs/memos/PR-VolSell-Walk-Forward-Expanded-Universe_summary.md`

1-page summary:
- Outcome letter
- Per-fold table side-by-side with PR #95 (3-ticker vs 23-ticker)
- Bootstrap 95% CI on f2 Sharpe (the PR #95 breach fold)
- Pooled OOS Sharpe + recommended forward-expectation Sharpe
- One paragraph: does the noise hypothesis from PR #95 hold up, or is f2 genuinely a weak fold

### 7. Lock manifest

Append:
```
PR-VolSell-Walk-Forward-Expanded-Universe | LOCK-018 gate | oos-validation | <commit-sha>
```

### 8. Standing-rule reference

No new rule to add. The PR #95 standing rule remains in force; this PR is the second walk-forward validation submitted under it. The decision record must explicitly cite the standing rule and note whether this PR satisfies it for the locked tuple.

---

## Verification

- Unit tests: `tests/strategies/strategy_005/test_walk_forward_expanded.py`
  - Expanded universe trigger count is materially larger than PR #95 (≥ 2× the 3-ticker count on the same window)
  - Per-fold OOS event counts sum to pooled OOS event count exactly (no double-counting across folds)
  - Bootstrap CI is reproducible across 2 runs with the same seed (identical lower/upper bounds)
  - Stratified shuffle assigns approximately equal per-bucket trade counts (within ±5%) AND preserves ticker proportions

- Smoke: 1-fold dry run on the 23-ETF universe — must complete in < 5 min.

- Full run: 3 time-ordered folds + 3 shuffle buckets × 23 ETFs. Expect ~15–25 min total (~3× PR #95 runtime).

---

## Commit / PR hygiene

- Commit 1: harness extension (if any) + unit tests
- Commit 2: audit parquets + decision record + memo + lock_manifest
- PR title: `feat(strategy-005): walk-forward on expanded universe — diagnostic 3.9`
- PR body: paste verdict block + side-by-side per-fold table (PR #95 vs this PR) + shuffle-control table + bootstrap CI on f2 + outcome letter + LOCK-024 readiness statement. No emoji. No Claude attribution.
- Branch: `feat/strategy-005-walk-forward-expanded`.

---

## Done criteria

1. Branch pushed, PR opened against `main`
2. Per-event parquet (all folds + shuffle buckets, 23 ETFs) committed under `optionsr_logs/audits/`
3. Summary parquets committed under `optionsr_logs/audits/`
4. Decision record committed under `optionsr_logs/decisions/`
5. Summary memo committed under `optionsr_logs/memos/`
6. `lock_manifest.txt` appended
7. All 4 unit tests pass
8. Expanded-universe pooled OOS event count ≥ 2× PR #95's pooled OOS event count (sanity)
9. Decision record carries explicit Outcome A / B / C / D classification at top
10. Decision record names whether LOCK-024 is cleared, soft-cleared, blocked, or blocked-indefinitely
11. Memo includes side-by-side PR #95 vs this PR per-fold Sharpe table
12. Bootstrap 95% CI on f2 Sharpe is reported and interpreted

Report back with: PR URL, the side-by-side per-fold table, the f2 bootstrap CI, the Outcome letter, the LOCK-024 readiness statement, and the recommended forward-expectation Sharpe.
