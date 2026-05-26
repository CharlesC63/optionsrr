# PR-VolSell-Feature-Lag-Audit — diff memo (diagnostic 1 of 4)

**Date:** 2026-05-26
**Branch:** `feat/strategy-005-feature-lag-audit`
**Hypothesis under test:** sub-0.50 AUC with negative path-IC on PR #89's wired
L1 features is look-ahead bias — indicators computed on `trade_date+0` are being
aligned with labels that already incorporate the T-0 move. A one-day per-ticker
shift of OHLCV before indicator computation should either restore AUC ≥ 0.55
(bug confirmed) or leave it ≈ 0.45 (rules lag out).

---

## Verdict: **Outcome C — Lag is ruled out**

LAG1 AUC = **0.4421** (below 0.50 and **lower** than LAG0's 0.4500).
LAG1 path-IC = **-0.0375** (more negative than LAG0's -0.0359).

Lagging the OHLCV by one trading day did not improve discrimination — it
**moved AUC the wrong way by Δ=-0.0079**. This rules look-ahead-bias inversion
out as the dominant explanation. Both modes are FAIL on AUC + path-IC; both
are pass-on-artifact on DSR + Sharpe (flat-path injection). Triggered count
is identical (775) because bands were unchanged and the primary rule does
not consume the L1 features.

**The fact that lag made things slightly worse**, rather than identical, also
tells us that the T-0 features carry marginal signal — the meta-labeler picks
up something tiny at T-0 that disappears at T-1. This is the opposite of a
look-ahead-bias signature (where lagging would have restored the lost signal,
not removed an even smaller residual).

**Action:** advance to **diagnostic 2 — primary-rule subset audit**. Measure
the L1 features' rank correlation with realized labels on (a) the 775 triggered
rows vs (b) the 2,593 non-triggered rows. If signal exists in (b) but not (a),
the primary-rule and the L1 features are picking disjoint regimes — a
meta-architecture problem requiring a feature-stack switch (likely to the
L2/regime-aware Bucket D/E features).

---

## Diff table

| Metric | LAG0 (replay) | LAG1 (shifted) | Δ | Threshold | Pass? |
|---|---:|---:|---:|---:|---|
| AUC | 0.4500 | **0.4421** | **-0.0079** | ≥0.55 | ✗ both |
| path-IC | -0.0359 | **-0.0375** | **-0.0016** | ≥0.04 | ✗ both |
| DSR | 1.0000 | 1.0000 | 0.0000 | >0.95 | artifact (both) |
| Sharpe (post-cost) | 12.5751 | 12.5751 | 0.0000 | ≥1.0 | artifact (both) |
| Triggered count | 775 | 775 | 0 | n/a | sanity ✓ |

## Reproducibility

LAG0 reproduces PR #89's `_LIVE_L1WIRED` verdict exactly:
- PR #89 verdict: AUC 0.4500, path-IC -0.0359, DSR 1.0000, Sharpe 12.5751, 775 triggers.
- This PR's LAG0: AUC 0.4500, path-IC -0.0359, DSR 1.0000, Sharpe 12.5751, 775 triggers. ✓

This confirms the diagnostic harness is sound and the LAG1 result is a clean
single-variable test.

## Mechanics

- Single-knob change: `lag_features` kwarg on `build_l1_features_panel`,
  default `False`. When `True`, OHLCV is shifted per-ticker via
  `bars.sort_index().shift(1).dropna(subset=["close"])` before
  `_compute_for_ticker` runs each indicator. First row per ticker is dropped.
- Plumbed through `build_live_feature_panel` and exposed on
  `scripts/strategy_005/run_lock_018_gate.py` as `--lag-features`.
- `--record-tag {LAG0,LAG1}` controls filename suffix so back-to-back runs
  don't overwrite each other.
- Unit tests (`tests/strategies/strategy_005/test_live_panel_lag.py`):
  - `test_lag_false_is_passthrough` — flag off → frame untouched.
  - `test_lag_true_drops_first_row_and_shifts_close` — flag on → row K's
    close equals unlagged row K-1's close.
  - `test_lag_true_changes_output_vs_lag_false` — distinct outputs.
  - `test_compute_for_ticker_smoke` — per-ticker helper accepts the
    lagged frame shape.

## What this PR did NOT change

- Bands locked at V=1.00, I=[0.20, 0.90], T=[0.90, 1.15] (PR #87 amendment 004).
- Pilot universe = 23 ETFs; training = SPY/QQQ/IWM.
- `gex_net_sign` (+1) and `oscillator_state` (0) remain stubbed.
- Straddle-PnL proxy + 30% flat-path injection unchanged (iron-condor sim is
  a separate PR; closes the DSR/Sharpe artifact).
- No charter or card YAML touched. No new LOCK contract.
- ORATS exclusively for options data. No new equity-data source.

## Next-PR ordering (per L1WIRED verdict)

1. ~~Feature-lag audit~~ — **THIS PR — ruled out (Outcome C)**.
2. **Primary-rule subset audit** ← next.
3. Iron-condor PnL sim (in parallel; resolves DSR/Sharpe artifact).
4. L2/regime-aware feature stack if (2) negative.

## Cross-references

- `optionsr_logs/verdicts/STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_LAG0.md`
- `optionsr_logs/verdicts/STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_LAG1.md`
- `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_L1WIRED.md` (PR #89 baseline)
