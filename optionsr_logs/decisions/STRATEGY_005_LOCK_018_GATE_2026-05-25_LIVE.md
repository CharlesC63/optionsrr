# Strategy 005 — LOCK-018 advancement gate verdict (live)

**Date (UTC):** 2026-05-25T20:36:30+00:00
**Mode:** live (real ORATS)
**Sleeve:** strategy_005_vrp_ic_index
**Confluence grade:** triple-stack
**Target status:** current_paper
**Git SHA:** `357d1b46464671ed2aa541ec60ff801c488fa916`
**Window:** 2024-12-01 → 2025-11-30
**Panel rows evaluated:** 746
**Primary-rule triggers:** 0

## Verdict: **INSUFFICIENT_TRIGGERS**

The Strategy 005 primary rule fired fewer than 30 times in the specified window, so the AFML walk-forward / DSR pipeline cannot produce a stable four-metric verdict (DSR requires T >= 30 events for stable skew / kurtosis; CPCV requires len(X) >= n_groups).

## What this means

- This is **not a meta-labeler failure**; the meta-labeler was never   invoked. The primary-rule entry filter (vrp_adj >= 1.10, ivRank1y   in [0.30, 0.80], ts_vrp_ratio in [0.95, 1.10], gex_net_sign == 1,   oscillator_state == NEUTRAL) is more selective than the lookback   window provided.
- The synthetic verdict on disk (`STRATEGY_005_LOCK_018_GATE_*.md`   without the `_LIVE` suffix) remains the wiring-correctness proof.
- The ORATS-backed columns (`vrp_adj`, `ts_vrp_ratio`, `ivRank1y`,   `dlt25Iv30d`) are real; `gex_net_sign` and `oscillator_state` are   stubs (see `src/optionsr/strategies/strategy_005_vrp_ic_index/live_panel.py` module docstring) — the stubs are PERMISSIVE here   (always == required value) so the bottleneck is the real ORATS   conditions, not the stubs.

## Diagnostics

- Widen the date window (multi-year lookback) and re-run. Strategy   005's VRP-IC regime is historically thin; a 1-year window may   legitimately contain zero firings on SPY/QQQ/IWM.
- Inspect the panel via `build_live_feature_panel(...)` and   `panel['vrp_adj'].quantile([0.5, 0.9])` to confirm the IV/HV ratio   rarely exceeds 1.10 in the window — this is real-market truth,   not a wiring bug.
- A real PASS verdict (or even a real four-metric FAIL) requires   either (a) a multi-year window that includes vol-rich regimes,   or (b) the real S_GEX + L1 panels (currently stubbed) which may   add discriminative power the primary rule was tuned against.

## Cross-references

- LOCK-018 — advancement gate (DSR / path-IC / AUC / post-cost Sharpe).
- UNIVERSE_LOCK_001 — pilot 23-ETF universe (data loaded, not trained).
- `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_2026-05-25.md` —   prior synthetic verdict (FAIL).
