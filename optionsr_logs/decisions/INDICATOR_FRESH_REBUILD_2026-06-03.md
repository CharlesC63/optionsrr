# Indicator fresh rebuild — clean-room layer from the ThinkScript originals (2026-06-03)

**Date:** 2026-06-03
**Type:** INSTRUMENT REBUILD — operator-directed reset of the indicator layer.
**Advances nothing, mutates no charter/registry, writes no LOCK, N unchanged.**
No thesis/backtest/strategy work; this PR builds instruments only.
**Origin:** operator directives 2026-06-03 — "start fresh with the 9 indicators"
→ original ThinkScript sources uploaded → "forget about b3" → "start completely
fresh with these indicators". Supersedes `PR-Indicator-Verification`.

## Why this is a reset, not a patch (operator-authorized roster change)

The OptionsR-carried indicator ports were never verified against their
originals, and the catalog was written FROM the ports (circular). The operator
uploaded the verbatim ThinkScript sources
(`docs/indicators/originals/ORIGINALS_thinkscript.md`, READ-ONLY) and directed a
**clean-room rebuild** rather than a verify/patch. This record exists so the
roster change is explicit and authorized — not silent.

## What was built

A new canonical indicator layer **`optionsr.indicators.tos`**, written directly
from the originals (DAILY branches), on audited primitives:

- **`tos/_primitives.py`** — the highest-risk TOS built-ins, once: `StochasticFull`
  (EXPONENTIAL slowing/averaging), `TTM_Squeeze().Histogram` (John Carter
  Inertia), `TEMA`, Wilder `ATR`/`DMI`/`ADX`, `ATRTrailingStop` (factor 3.1),
  Fisher recursion, `GetValue` offset, `crosses`. 19 hand-computed unit tests.
- **13 clean-room indicators** (each conforms to the repo `Indicator` ABC;
  every meaningful internal state exposed as a named numeric sub-part —
  **224 sub-parts total**, up from the legacy 73):

| Class | Original | Sub-parts |
|---|---|---:|
| `SqueezeUltra` | Squeeze Ultra | 21 |
| `ReadyAimFire` | Ready Aim Fire | 18 |
| `QuantPivots` | Quant Pivots | 16 |
| `MomentumContinuation` | Momentum Continuation | 15 |
| `MomentumReversal` | Momentum Reversal | 14 |
| `TenXBars` | 10x Bar | 12 |
| `HolbLohb` | HOLB LOHB V2 | 15 |
| `SamCloud` | Sam Cloud | 6 |
| `TrueMomentum` | True Momentum | 31 |
| `SwingLevels` | Swing Levels (causal variant) | 9 |
| `TrueMomentumScore` | True Momentum Score | 37 |
| `HiLoElite` | HiLo Elite | 16 |
| `EmaFibStack` | StackedEMAs (canonical spec) | 14 |

## Verification (instrument-level only — no "does it predict?")

- **No-look-ahead suite (BLOCKING, permanent):**
  `tests/indicators/tos/test_truncation_invariance.py` runs truncation invariance
  over **every** sub-part of **every** indicator — value at bar `t` on `data[0..t]`
  equals the value at `t` on the full series. **All 13 pass.** The probe includes
  a planted-look-ahead self-test (centered window, full-sample z-score, forward
  shift) that it correctly flags, so the green run is not vacuous.
- **Golden vectors (synthetic):** per-indicator hand-computed unit tests
  exercising each sub-part — **270 tests** in `tests/indicators/tos/`, all green.
- **Real-data smoke:** all 13 run on **split-adjusted** SPY (1,351 bars via
  `optionsr.data.adjusted.load_adjusted_ohlcv`, per the hard constraint) with
  sane outputs.
- **TOS screen-value cross-checks (Task 4b) — PARTIALLY BLOCKED, flagged for
  operator.** The golden tickers NVDA/INTC/TSLA/PLTR are **not** in the 23-ETF
  Massive cache, and ORATS does not expose clean daily OHLC for them
  (`hist/dailies` 404). Per the handoff's permitted fallback, the layer is
  verified by synthetic hand-computed vectors + the causality proof; the external
  TOS cross-check **awaits operator-provided daily bars for the four tickers, or
  a TOS screenshot of a 23-ETF ticker** to cross-check on cached adjusted data.

## Two documented deviations (both required for causality)

1. **Swing Levels — causal by design.** The original's forward references
   (`[-lookForward]`) are a 100-bar look-ahead; the build confirms a swing only
   after `lookForward` bars elapse and surfaces its level at the confirmation
   bar. Documented in `tos/swing_levels.py` + the catalog.
2. **True Momentum / Score — leak-free HTF.** `close(period=WEEK)` uses only the
   running partial / prior-completed week. Tested via truncation invariance.

## Decisions recorded

- **`B3Ensemble` excluded** (operator: "forget about b3"). Not rebuilt, mapped,
  or consumed by anything new; the legacy module stays only for the dead
  Strategy-005 consumer.
- **`EmaFibStack` is a canonical SPEC** awaiting operator confirmation — its
  "StackedEMAs" TOS source was not uploaded. Rebuild from source if provided.
- **Legacy disposition:** the old ports (`optionsr.indicators.<name>`) are marked
  deprecated in their package docstring and **left in place, frozen** so the
  dead-campaign consumers (`sleeves/A/*`, `strategy_005`) keep computing
  byte-identically. Nothing new imports legacy or B3; import-linter **6/6** kept;
  full pytest green. The ORATS-based `disp`/`s_skew`/`ts_vrp` are not ThinkScript
  ports and remain canonical.
- **No LOCK / charter / registry / `lock_manifest.txt` mutation.** The new layer
  has no downstream consumers yet, so no recorded result changes; the next thesis
  PR chooses which sub-parts to consume, freshly pre-registered under the ship
  rule.

## Cross-references

- Handoff: `optionsr_logs/handoffs/PR-Indicator-Fresh-Rebuild_Lead_prompt.md`
- Ground truth: `docs/indicators/originals/ORIGINALS_thinkscript.md`
- Catalog (rewritten from originals): `docs/indicators/catalog.md`
- Data foundation: PR #104 (split adjustment + guards)
