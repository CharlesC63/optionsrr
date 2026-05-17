# Indicator Catalog — The 9 Starting Indicators (73 sub-parts)

> Source: `OptionsRR_CLAUDE_MANUAL.md` §3. Charles's 9 hand-engineered indicators are the **starting indicator universe** for OptionsRR. They are not the locked feature set. Their previous SHAP-survival status from M-A3 is informational only — every sleeve re-runs feature importance from scratch.
>
> The 9 below are the floor, not the ceiling. New indicators enter via the Indicator-Discovery Swarm (`docs/indicators/discovery_inbox.md`).

## 3.1 The catalog

| # | Indicator | Sub-parts | Native trigger | What it measures |
|---|---|---|---|---|
| 1 | `squeeze_ultra` | 8 | `signal == ±1` | Bollinger / Keltner compression with 8/13/21 EMA-stack confirmation |
| 2 | `ready_aim_fire` | 12 | `state == ±3` (FIRE) | Triple-stochastic + Fisher transform + TEMA + ADX state machine |
| 3 | `hi_lo_pro` | 6 | `band == ±2` | Dual-timeframe stochastic for overbought / oversold extremes |
| 4 | `ema_fib_stack` | 7 | `bull_aligned`/`bear_aligned == 1` | Fibonacci-spaced EMA ribbon (8, 13, 21, 34, 55, 89) for trend regime |
| 5 | `momentum_continuation` | 6 | `signal == ±1` | MACD + Bollinger %B + volume surge confirmation |
| 6 | `b3_ensemble` | 10 | (continuous, no discrete trigger) | Multi-horizon trend / persistence / drawdown / vol-Z ensemble |
| 7 | `quant_pivots` | 12 | `above_h2`/`below_l2 == 1` | Statistical pivot bands from rolling up/down moves with σ extensions |
| 8 | `ten_x_bars` | 7 | `signal == ±1` | Color-coded ADX-volume bar regime (green / yellow / red) |
| 9 | `reversal_signals` | 5 | `signal == ±1` | LOHB / HOLB swing-failure pattern at 21-bar extremes |

**Total: 73 sub-part columns.** Full per-column catalog will be seeded from the OptionsR catalog file `OptionsR_9_Indicators_Catalog.md` carried forward.

## 3.2 Indicator implementation rules

- All 9 indicators are re-implemented in pure pandas / numpy under `src/optionsr/indicators/` — **no ThinkScript, no external library dependencies for the indicator math itself.**
- Each indicator has its own file: `squeeze_ultra.py`, `ready_aim_fire.py`, etc.
- Each indicator has a test file in `tests/indicators/` with 19 standard tests: output shape, dtype, no-leakage (no future bars used), unified-builder consistency, deterministic given same seed, vectorised vs row-by-row equivalence, NaN handling on burn-in.
- All 73 sub-part columns are computed bar-by-bar across the 40-ticker universe at both **daily** and **195-min** timeframes (and at the sleeve's native timeframe when different).
- 8 of 9 indicators carry a discrete native-trigger column. `b3_ensemble` is continuous-only.

## 3.3 SHAP / importance rules — RESTART

- M-A3's SHAP-survivor list (17 of 28 features) is **informational only** in OptionsRR. Do not import it into the lock chain.
- Every sleeve runs MDI, MDA, and SFI from scratch on its own training window per Ch 8 AFML.
- A sub-part is **production for a sleeve** only after that sleeve's PR ships under the four-metric rule AND records its importance ranking in `feature_registry/cards/<sub_part>.yaml` under `production_strategies`.
- The pruning floor is per-sleeve, not global. A sub-part may be production for Sleeve A and not for Sleeve B1, and that's fine — the registry tracks it cleanly.

## 3.4 Native triggers as side models — RESTART

In OptionsR's M-A4 work, three rule-based side models were tested:

- `squeeze_ultra__signal == ±1` (momentum side)
- `ready_aim_fire__state == ±3` (trend side)
- `hi_lo_pro__band == ±2` (reversion side)

**All three failed the ship rule in M-A4.** In OptionsRR you re-run those three side models with the new 6-signal-sleeve feature layer (S-IV, S-FLOW, S-GEX, S-NETP, S-DP, S-SM) added to the meta-labeler. **Do not assume they will fail again.** The whole point of OptionsRR is to give them a richer signal layer and let the ship rule decide.

The M-A4 failure mode is stored in `data/cemetery.parquet` so you can compare delta cleanly: same labels, same CPCV split, +6 signal sleeves on the meta-labeler.
