# Indicator Catalog — clean-room layer `optionsr.indicators.tos` (13 indicators, 224 sub-parts)

> **Rebuilt 2026-06-03 (PR-Indicator-Fresh-Rebuild).** This catalog is written
> **FROM the verbatim ThinkScript originals** in
> `docs/indicators/originals/ORIGINALS_thinkscript.md` (operator upload,
> READ-ONLY) — not from the old ports (which were documented circularly from
> themselves). The canonical layer is **`optionsr.indicators.tos`**, built on the
> audited primitives in `optionsr.indicators.tos._primitives` and **provably
> look-ahead-free** (enforced forever by
> `tests/indicators/tos/test_truncation_invariance.py`).
>
> The legacy ports under `optionsr.indicators.<name>` are **superseded and
> frozen** for dead-campaign consumers (Strategy 005/006) only — nothing new
> imports them. `B3Ensemble` is **excluded** by operator directive ("forget
> about b3"). DAILY aggregation branches are canonical throughout.

## The 13 clean-room indicators

| # | Class (`optionsr.indicators.tos`) | Original (line range in originals file) | Sub-parts | Primary `values` |
|---|---|---|---:|---|
| 1 | `SqueezeUltra` | Squeeze Ultra (27–110) | 21 | `histogram` (TTM Inertia momentum) |
| 2 | `ReadyAimFire` | Ready Aim Fire (112–186) | 18 | `fire` ∈ {−3, 0, +3} |
| 3 | `QuantPivots` | Quant Pivots (188–338) | 16 | `signal` (above-H2 / below-L2) |
| 4 | `MomentumContinuation` | Momentum Continuation (340–376) | 15 | `signal` ∈ {−1, 0, +1} |
| 5 | `MomentumReversal` | Momentum Reversal (378–408) | 14 | `signal` ∈ {−1, 0, +1} |
| 6 | `TenXBars` | 10x Bar (410–442) | 12 | `signal` (green/yellow/red) |
| 7 | `HolbLohb` | HOLB LOHB V2 (444–471) | 15 | `signal` ∈ {−1, 0, +1} |
| 8 | `SamCloud` | Sam Cloud (473–483) | 6 | `signal` (EMA20 vs SMA50 cloud) |
| 9 | `TrueMomentum` | True Momentum (485–791) | 31 | `tm` (momentum line) |
| 10 | `SwingLevels` | Swing Levels (793–814) | 9 | `swing_high` (causal — see below) |
| 11 | `TrueMomentumScore` | True Momentum Score (816–1418) | 37 | `score` |
| 12 | `HiLoElite` | HiLo Elite (1419–2142) | 16 | `slow_d` band state |
| 13 | `EmaFibStack` | StackedEMAs (NOT uploaded — canonical spec) | 14 | `state` ∈ {−1, 0, +1} |

**Total: 224 numeric sub-parts** (every meaningful internal state is exposed as
a named numeric metadata series — the new feature surface). Run
`PYTHONPATH=src .venv/bin/python -c "from optionsr.indicators.tos import ALL_INDICATORS"`.

## TOS primitives (`optionsr.indicators.tos._primitives`)

The highest-risk porting surface, built once and reused. Each has a
hand-computed unit test (`tests/indicators/tos/test_primitives.py`):

- `ema` (`ExpAverage`, recursive `adjust=False`), `sma` (`Average`),
  `wilders` (`AverageType.WILDERS`, α=1/n), `tema` (`3·E1 − 3·E2 + E3`).
- `stochastic_full` — FullK/FullD with **EXPONENTIAL** slowing + averaging
  (`FastK → avg(slowing) → FullK → avg(d) → FullD`).
- `true_range`, `atr` (Wilder), `plus_di`/`minus_di`/`adx` (Wilder DMI/ADX).
- `fisher_transform` — RAF's recursion `f = 0.5·(ln((1+x)/(1−x)) + f[−1])`.
- `inertia` — linear-regression endpoint; `ttm_squeeze_histogram` (John Carter:
  `Inertia(close − ((Highest+Lowest)/2 + SMA(close))/2, n)`).
- `atr_trailing_stop` (modified trail, factor 3.1), `get_value` (TOS
  `GetValue(s, n)` = `s.shift(n)`, a backward lag), `crosses_above`/`crosses_below`.

## Canonical DAILY parameters (from the originals + operator chart config)

- **Squeeze Ultra:** `Length=21`, `nBB=2.0`, Keltner mults 1.0/1.5/2.0, EMA stack 8/13/21.
- **Ready Aim Fire:** `ProLength=28`, `OverboughtOversold=1.2`; StochasticFull K=5/8/17 slowing 3/5/5 EXPONENTIAL; `TEMA(close,28)`; `savg = GetValue(TEMA, 14)` (a 14-bar **lag**, causal); `matr = 0.5·ATR(10)`; `ADX(14)`. **FIRE** = MajorBuy (Fisher turn-up) with `f3 ≤ −1.2` **and** `SC > 1` (`+3`); mirror for sell (`−3`).
- **Quant Pivots:** weekly pivots from daily bars, `averagingPeriod=30`, `H2L2_SD=1.0`; rolling stats use **only completed prior weeks** (leak-free).
- **Momentum Continuation:** `signalWindow=5`, BB(20,2), MACD(12,26,9), `VA=SMA(volume,50)`.
- **10x Bar:** `DMIlength=14`, `ADXThreshold=20`, `volumeAvg=20`, `volumePct=50`.
- **HOLB LOHB V2 / Momentum Reversal:** `lookback=21`, `signalWindow=5`.
- **Sam Cloud:** EMA(20) fast vs SMA(50) slow.
- **True Momentum / Score:** HTF=`WEEK`, `L1=L2=21` — see HTF rule below; Score composes TM + HiLo thrust + MA grid + ATR-trail + MACD(55,75,55).
- **Swing Levels:** `(lookForward=100, lookBack=100)` — see causal deviation below.
- **HiLo Elite:** daily block `P1=99 / P2=3 / P3=3 EXPONENTIAL`; `slow_d` = StochasticFull FullD + the daily OB/OS table.

## Two documented deviations from the originals (both for causality)

1. **Swing Levels — causal by design.** The original uses **forward references**
   (`[-lookForward]`), a chart-repaint tool = a 100-bar look-ahead. The fresh
   build is causal: a swing pivot at bar `k` is **confirmed only once
   `lookForward` bars have elapsed** (at bar `k + lookForward`), and its level
   becomes known **at the confirmation bar**, never at `k`. So `swing_high[t]` is
   the most recent swing whose confirmation bar ≤ `t`. This passes
   truncation-invariance; the original would not.
2. **True Momentum / True Momentum Score — leak-free HTF + weekly cadence.**
   `close(period=WEEK)` on daily bars uses **only the running partial week (or
   the prior completed week)** — never the completed current week's close on days
   inside it. Crucially, the `A1`/`A2` and `tm_signal` EMAs step **once per
   completed ISO week** (TOS developing-bar semantics), implemented in the shared
   primitive `P.tm_weekly_cadence`: committed EMA states advance at each week
   close on `Δ = weeklyClose(W) − weeklyClose(W−1)`, and inside the current week
   the published value is the prior committed state stepped once with the running
   partial-week Δ. Stepping these EMAs per *daily* bar over-smooths by ~5× — a
   cadence bug caught by the external NVDA/INTC TOS cross-check and fixed; pinned
   by `tests/indicators/tos/test_true_momentum_golden_uw.py` (NVDA tm_signal
   58.5372 / INTC 72.4748 at 2026-06-02, live-edge feed/timing tolerance) and by
   the truncation suite (still causal). `QuantPivots`' separate weekly mechanism
   (period-open + completed-week stats) is unaffected.

## Status flags

- **`EmaFibStack` is a CANONICAL SPEC awaiting operator confirmation.** Its TOS
  original ("StackedEMAs") was not uploaded; the implemented spec is the
  unambiguous fib-EMA stack (EMA 8/13/21/34/55/89, alignment/slope/onset states).
  If the operator supplies the StackedEMAs source, rebuild from it.
- **`B3Ensemble` is excluded** from this layer by operator directive; the legacy
  module remains only for the dead Strategy-005 consumer.
- **No thesis/backtest/strategy work** is implied by this catalog — it documents
  instruments only. Feature production for any sleeve is decided later, freshly
  pre-registered, under the four-metric ship rule.
