# PR-VolSell-Management-Knob-Fine-Sweep — Lead prompt

**Branch:** `feat/strategy-005-management-knob-sweep`
**Parent:** `main` (HEAD after PR #93 base-edge-audit merge)
**Scope:** Fine-grained sweep over the management-exit threshold at fixed wing/DTE, on the 775 primary-rule-triggered days. Holding wing_delta = 0.08 and target_dte = 21 constant (the rank-1 region from PR #93), sweep `close_at_*pct` exit thresholds at 9 grid points to determine whether 25%, 50%, or some intermediate value is the true local maximum.

This is **diagnostic 3.6** — a targeted follow-up to PR #93's coarse 3-point management grid (25 / 50 / hold). PR #93 found `close_at_25pct` at rank-1 and `close_at_50pct` at rank-4 with materially different profiles. This PR answers: **is 25% the actual optimum, or is something in between 25% and 50% (or below 25%) better?** The LOCK-024 amendment is gated on this result.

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

## Sweep specification

Fixed parameters (held constant from PR #93 rank-1 region):
- `wing_delta = 0.08`
- `target_dte = 21`
- `dte_band_low = 18`, `dte_band_high = 28`
- `short_delta = 0.30`
- `cost_bps = 5.0`

Swept parameter — `management_style`:
- `close_at_15pct`
- `close_at_20pct`
- `close_at_25pct` (PR #93 rank-1 — replay sanity)
- `close_at_30pct`
- `close_at_35pct`
- `close_at_40pct`
- `close_at_50pct` (PR #93 rank-4 — replay sanity)
- `close_at_60pct`
- `close_at_75pct`

9 variants × 775 events. Plus a 10th reference row: `hold_to_expiry` at the same (0.08, 21) point so we have the no-management baseline visible in the same table.

---

## What to build

### 1. Sweep harness

Reuse `sweep_base_edge` from PR #93 (`src/optionsr/strategies/strategy_005_vrp_ic_index/base_edge_sweep.py`). Add a new entry-point function:

```python
def sweep_management_knob(
    triggers: pd.DataFrame,
    *,
    orats_chain_loader,
    underlying_loader,
    wing_delta: float = 0.08,
    target_dte: int = 21,
    dte_band: tuple[int, int] = (18, 28),
    exit_thresholds_pct: tuple[int, ...] = (15, 20, 25, 30, 35, 40, 50, 60, 75),
    include_hold_to_expiry_baseline: bool = True,
    cost_bps: float = 5.0,
) -> pd.DataFrame:
    """Returns per-variant summary stats. One row per exit_threshold.
       Same columns as PR #93 sweep_base_edge output, plus exit_threshold_pct.
    """
```

Internally call the same MTM-exit logic PR #93 added. Do not duplicate — import / refactor.

### 2. Per-event output

For each of the 10 variants, persist per-event PnL. Save to:
- `optionsr_logs/audits/strategy_005_management_knob_sweep_events_2026-05-26.parquet`

Schema: `exit_threshold_pct, ticker, trade_date, expiry, exit_date, exit_reason, days_held, pnl_dollars, net_pnl`. The `exit_reason` field must distinguish `mtm_target_hit`, `expiry_settled`, and `skipped`.

### 3. Summary parquet

Save the 10-row summary to:
- `optionsr_logs/audits/strategy_005_management_knob_sweep_summary_2026-05-26.parquet`

Columns: `exit_threshold_pct, n_events, n_skips, win_rate, mean_pnl, median_pnl, std_pnl, total_pnl, max_drawdown, base_sharpe, sortino, profit_factor, avg_days_held, pct_mtm_target_hit`.

The new columns `avg_days_held` and `pct_mtm_target_hit` matter — they tell us whether tighter exits actually fire often enough or whether most trades hit expiry anyway. If `pct_mtm_target_hit` for `close_at_15pct` is near 100% the exit is too loose to differentiate; if `close_at_75pct` is near 0% the threshold is unreachable.

### 4. Decision record

File: `optionsr_logs/decisions/STRATEGY_005_MANAGEMENT_KNOB_SWEEP_2026-05-26.md`

Required sections:
- Header (date, sleeve, branch, SHA, fixed parameters block)
- Verdict line at top: **Local-max threshold = X%** with one of three outcomes
- Full 10-row sorted table (by base_sharpe descending)
- Sanity-check block: PR #93 rank-1 (`close_at_25pct`) and rank-4 (`close_at_50pct`) numbers from this sweep must match PR #93 within numerical noise. Hold-to-expiry must match PR #93's hold-to-expiry baseline at the same (0.08, 21) point.
- Sharpe curve table: x = exit_threshold, y = base_sharpe — easy to scan whether the curve is monotonic, peaked, or noisy
- 1-paragraph interpretation tied to the outcome
- LOCK-024 implication: which exit threshold goes into the amendment

### 5. Outcome classification

- **Outcome A — Peaked at PR #93 rank-1:** base_sharpe is maximized at exit_threshold ∈ {20, 25, 30} with Sharpe ≥ 1.70 (i.e. close to PR #93's 1.81). **LOCK-024 locks `close_at_25pct`.**
- **Outcome B — Peaked higher:** base_sharpe is maximized at exit_threshold ∈ {35, 40, 50} with Sharpe materially above 1.50. **LOCK-024 locks that threshold instead.** This is the "50% is actually better than the grid suggested" outcome the user asked about.
- **Outcome C — Peaked lower:** base_sharpe is maximized at exit_threshold ∈ {15, 20} with Sharpe materially above 1.81. **LOCK-024 locks the lower threshold.** This would mean even tighter management beats 25%.
- **Outcome D — Noisy / no clear peak:** Sharpe values across {15, 20, 25, 30, 35} are all within 0.10 of each other. **LOCK-024 locks `close_at_25pct` as the rank-1 reproducer and we flag the management knob as low-information.**

Tie-breaker rule (if two thresholds are within Sharpe 0.05): prefer the one with **higher Sortino** (downside-aware). If still tied: prefer the higher `avg_days_held` (less re-deployment cost / fewer commissions in practice).

### 6. Memo

File: `optionsr_logs/memos/PR-VolSell-Management-Knob-Sweep_summary.md`

1-page summary: Outcome letter, the 10-row table inline, the peak threshold, the runner-up, and a one-line "LOCK-024 will lock `close_at_X%pct`" statement.

### 7. Lock manifest

Append:
```
PR-VolSell-Management-Knob-Sweep | LOCK-018 gate | structural-sweep | <commit-sha>
```

---

## Verification

- Unit tests: `tests/strategies/strategy_005/test_management_knob_sweep.py`
  - Sweep over a 3-point mini-grid (15, 25, 50) returns 3 rows with correct unique exit_threshold values
  - `close_at_25pct` reproduces PR #93's rank-1 row on the same 775 triggers within numerical noise (sanity)
  - `close_at_50pct` reproduces PR #93's rank-4 row on the same 775 triggers (sanity)
  - `hold_to_expiry` baseline reproduces PR #93's baseline row at (0.08, 21, hold)
  - `pct_mtm_target_hit` for `close_at_75pct` is meaningfully lower than for `close_at_15pct` (sanity: looser thresholds fire more often)

- Smoke: 3-point grid (15, 25, 50) on SPY only — must complete in < 2 min and match PR #93 at the overlap points.

- Full run: 10 variants × 775 events. Expect ~3–5 min total since intermediate chains are warm from PR #93.

---

## Commit / PR hygiene

- Commit 1: sweep harness function + unit tests
- Commit 2: audit parquets + decision record + memo + lock_manifest
- PR title: `feat(strategy-005): management-knob fine sweep — diagnostic 3.6`
- PR body: paste verdict block + 10-row summary table + outcome letter + the LOCK-024 implication line. No emoji. No Claude attribution.
- Branch: `feat/strategy-005-management-knob-sweep`.

---

## Done criteria

1. Branch pushed, PR opened against `main`
2. Per-event parquet (all 10 variants) committed under `optionsr_logs/audits/`
3. 10-row summary parquet committed under `optionsr_logs/audits/`
4. Decision record committed under `optionsr_logs/decisions/`
5. Summary memo committed under `optionsr_logs/memos/`
6. `lock_manifest.txt` appended
7. All 5 unit tests pass
8. PR #93 overlap points (`close_at_25pct`, `close_at_50pct`, `hold_to_expiry`) replay within numerical noise
9. Decision record carries explicit Outcome A / B / C / D classification at top
10. Decision record names the exact threshold LOCK-024 should lock

Report back with: PR URL, the 10-row summary table, the Outcome letter, the peak threshold, the Sharpe value at peak, and the LOCK-024 recommendation.
