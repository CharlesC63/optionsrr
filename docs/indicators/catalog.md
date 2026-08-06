# Indicator Catalog — clean-room layer `optionsr.indicators.tos` (15 indicators, 246 sub-parts)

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

## The 15 clean-room indicators

| # | Class (`optionsr.indicators.tos`) | Original (line range in originals file) | Sub-parts | Primary `values` |
|---|---|---|---:|---|
| 1 | `SqueezeUltra` | Squeeze Ultra (27–110) | 21 | `histogram` (TTM Inertia momentum) |
| 2 | `ReadyAimFire` | Ready Aim Fire (112–186) | 18 | `fire` ∈ {−3, 0, +3} |
| 3 | `QuantPivots` | Quant Pivots (188–338) | 16 | `signal` (above-H2 / below-L2) |
| 4 | `MomentumContinuation` | Momentum Continuation (340–376) | 17 | `signal` ∈ {−1, 0, +1} |
| 5 | `MomentumReversal` | Momentum Reversal (378–408) | 14 | `signal` ∈ {−1, 0, +1} |
| 6 | `TenXBars` | 10x Bar (410–442) | 12 | `signal` (green/yellow/red) |
| 7 | `HolbLohb` | HOLB LOHB V2 (444–471) | 15 | `signal` ∈ {−1, 0, +1} |
| 8 | `SamCloud` | Sam Cloud (473–483) | 6 | `signal` (EMA20 vs SMA50 cloud) |
| 9 | `TrueMomentum` | True Momentum (485–791) | 31 | `tm` (momentum line) |
| 10 | `SwingLevels` | Swing Levels (793–814) | 9 | `swing_high` (causal — see below) |
| 11 | `TrueMomentumScore` | True Momentum Score (816–1418) | 38 | `score` |
| 12 | `HiLoElite` | HiLo Elite (1419–2142) | 16 | `slow_d` band state |
| 13 | `EmaFibStack` | StackedEMAs (NOT uploaded — canonical spec) | 14 | `state` ∈ {−1, 0, +1} |
| 14 | `MovAvgExponential` | TOS **built-in** (no script block — `ExpAverage` semantics via `_primitives.ema`; Monster-MOMO deck constant `length=8`, operator-confirmed 2026-07-31) | 6 | `ema` (EMA of close) |
| 15 | `FibPocket` | Monster-MOMO deck component (no script block — the 50–61.8% GBTS retracement pocket, deck slides 83–85; ratios deck-pinned, anchor = `SwingLevels` twin with the parameterization **OPERATOR-PENDING**) | 13 | `signal` ∈ {−1, 0, +1} (pocket membership) |

**Total: 246 numeric sub-parts** (every meaningful internal state is exposed as
a named numeric metadata series — the new feature surface; count corrected
224→225 by the 2026-06-09 import audit, `TrueMomentumScore` 37→38; 225→226 by
the 2026-07-30 `both_fired` addition to `MomentumContinuation` 15→16; 226→232
by the 2026-07-31 `MovAvgExponential` addition; 232→233 by the 2026-08-02
`grey` addition to `MomentumContinuation` 16→17; 233→246 by the 2026-08-02
`FibPocket` addition — both from the monster_momo encoding). Run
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
- **Quant Pivots:** weekly pivots from daily bars, `averagingPeriod=30`, `H2L2_SD=1.0`; rolling stats use **only completed prior weeks** (leak-free). `analysis_period` is chartered `WEEK | MONTH | QUARTER` (PR-IND-GAPS-040 — Weekly Wires trades monthly/quarterly L1/L2 levels too): `WEEK` is the canonical default, **regression-pinned byte-identical at generation** (bit-for-bit vs `main` @ d23f6e3; the CI comparison allows 1e-12 for cross-platform 1-ULP float-kernel variance); MONTH/QUARTER apply the same completed-prior-periods leak-free statistics to calendar-month/quarter grouping (truncation-invariance enforced for all three).
- **Momentum Continuation:** `signalWindow=5`, BB(20,2), MACD(12,26,9), `VA=SMA(volume,50)`.
- **10x Bar:** `DMIlength=14`, `ADXThreshold=20`, `volumeAvg=20`, `volumePct=50`.
- **HOLB LOHB V2:** `lookback=21`; one-shot close-above-HOLB / close-below-LOHB arrows (§7:452/:459); NO signalWindow (operator arrows upload 2026-08-04 matched §7 byte-for-byte).
- **Momentum Reversal:** `signalWindow=5` — BB(20,2) touch-recency gate on the same HOLB/LOHB one-shots (§5:381; 21-bar extremes hardcoded, no lookback input).
- **Sam Cloud:** EMA(20) fast vs SMA(50) slow.
- **True Momentum / Score:** HTF=`WEEK`, `L1=L2=21` — see HTF rule below; Score composes TM + HiLo thrust + MA grid + ATR-trail + MACD(55,75,55).
- **Swing Levels:** `(lookForward=100, lookBack=100)` — see causal deviation below.
- **HiLo Elite:** daily block `P1=99 / P2=3 / P3=3 EXPONENTIAL`; `slow_d` = StochasticFull FullD + the daily OB/OS table.
- **Fib Pocket:** ratios `0.50 / 0.618` (Monster-MOMO deck slides 83–85, the only deck-pinned numbers); default anchor = `SwingLevels(100, 100)` causal latched levels (the twin's canonical operative params — the anchor parameterization is **OPERATOR-PENDING**; anchor injectable via `compute_pocket`).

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

- **`EmaFibStack` is a CANONICAL SPEC — ribbon presets per the recorded operator
  decision 2026-06-09** (`optionsr_logs/RESTRUCTURE_PLAN_2026-06-09.md`, "Operator
  decisions recorded" item 3; LOCK-034 D9; shipped by PR-IND-GAPS-040). Its TOS
  original ("StackedEMAs") was not uploaded; the implemented spec is the unambiguous
  fib-EMA stack (alignment/slope/onset states over the ribbon). The ribbon is
  parameterized with named presets: `EmaFibStackParams.fib_full()`
  (8/13/21/34/55/89 — the DEFAULT, regression-pinned **byte-identical at generation** — bit-for-bit vs `main` @ d23f6e3, 1e-12 CI tolerance for cross-platform float kernels — to the
  pre-preset implementation) and `EmaFibStackParams.zone_8_13_21()` (the Squeeze
  Ultra entry-zone ribbon, EMA 8/13/21). `RAF_8_21_34_55_89` (the RAF Pro deck's
  stack — no 13) is recorded as a defined-but-INACTIVE candidate constant, awaiting
  operator confirmation that it matters. If the operator supplies the StackedEMAs
  source, rebuild from it.
- **`B3Ensemble` is excluded** from this layer by operator directive; the legacy
  module remains only for the dead Strategy-005 consumer.
- **No thesis/backtest/strategy work** is implied by this catalog — it documents
  instruments only. Feature production for any sleeve is decided later, freshly
  pre-registered, under the four-metric ship rule.

---

# TrendSpider layer `optionsr.indicators.tsp` (operator-authorized addition, 2026-06-04)

> **PR-TrendSpider-Indicators.** The instrument substrate for the discretionary
> **SPX 0DTE** track, built clean-room **FROM** the staged ground truth
> `docs/indicators/originals/ORIGINALS_trendspider.md` (operator upload
> 2026-06-04, READ-ONLY) on the shared causal primitives in
> `optionsr.indicators.tsp._common` (reusing `tos._primitives` for ATR/EMA/SMA).
> An **operator-authorized roster ADDITION** alongside the `tos` layer (decision
> record `optionsr_logs/decisions/TRENDSPIDER_INDICATORS_2026-06-04.md`) — touches
> no LOCK / charter / registry / `lock_manifest.txt`. Instruments only.

## Replicability classification (binding, from the staging doc)

| Class | Policy | Members |
|---|---|---|
| **A** | full source → rebuild exact | Flowbot (`FlowPanel`), MAEC (`Maec`), Turtle (`Turtle`) |
| **B** | public algo + params + goldens → rebuild from spec | KDE S/R, Gann Swing, Harmonic Patterns, MobyTick Dark-Pool (UW-native), Chande Adaptive Donchian, BlueMoon MA-lines (flagged), Daily Pivots (flagged) |
| **C** | proprietary black box → **EXCLUDED, no code** | ExtremeEdge Pro, AdaptiveTrend, PullbackPro, ZoneCast-Base (TrendPulse); GRM, SGE-A2C, TOF (DAFE) |

## OHLCV bar indicators (`ALL_TSP_INDICATORS` — 8, **112 sub-parts**)

Each conforms to the repo `Indicator` ABC; every meaningful internal state is a
named numeric metadata series. All are **provably look-ahead-free** — enforced by
`tests/indicators/tsp/test_truncation_invariance.py` (truncation invariance over
every sub-part + a planted-look-ahead self-test).

| Class | Class group | Original (§ in originals file) | Sub-parts | Primary `values` |
|---|---|---|---:|---|
| `Maec` | A | Verbatim script 2 — MAEC | 20 | `efficiency_ratio` |
| `Turtle` | A | Verbatim script 3 — Turtle (Long-Only) | 15 | `turtle_long_state` |
| `KdeSupportResistance` | B | §4 KDE S/R | 27 | `dist_to_nearest_resistance` |
| `GannSwing` | B | §5 Gann Swing (2-Bar/Continuation) | 7 | `swing_line` |
| `HarmonicPatterns` | B | §6 Harmonic Patterns (XABCD + 3-Drives) | 12 | `pattern_code` |
| `ChandeAdaptiveDonchian` | B | §8 Chande Adaptive Donchian | 8 | `mid_channel` |
| `MaLines` | B | §9 + §15 BlueMoon/ZoneCast MA-lines | 13 | `stack_state` |
| `DailyPivots` | B | §10 Daily Pivot Breakout | 10 | `pivot_p` |

Run `PYTHONPATH=src .venv/bin/python -c "from optionsr.indicators.tsp import ALL_TSP_INDICATORS"`.

## Data-display components (NOT in `ALL_TSP_INDICATORS`)

`FlowPanel` (Flowbot aggregation engine; ~14 sub-parts: sentiment / pc_vol /
pc_premium / call+put totals / top-expiry + top-strike tables) and
`DarkPoolLevels` (MobyTick rebuilt natively from UW prints; level price/size/date/
rank) consume a **normalised flow / dark-pool-print frame + an `as_of` cutoff**,
not an OHLCV bar frame. Their causality gate is **as-of invariance** (output at
`as_of = T` uses only rows timestamped `<= T`), tested in their own modules — a
documented design split, not a silent omission. UW adapters
(`flow_panel_from_uw`, `dark_pool_levels_from_uw`) prefer the 0DTE capture store
and **fail loud** on a missing token/data (the TOF `[SYN]` lesson). Dark-pool
cross-vendor validation vs the staged MobyTick SPY top-30:
`docs/indicators/dark_pool_cross_vendor_2026-06-04.md` (real UW pull).

## Causality conventions

1. **Pivot-keyed indicators** (KDE S/R, Gann, Harmonic) publish pivot-derived
   state only from the **confirmation bar** `k + pivot_right` forward — the same
   deferral the `tos` Swing Levels uses (`tsp._common.causal_pivots` +
   `latch_from_confirmation`). KDE recomputes its level set event-driven (when a
   new pivot confirms) and latches it forward; Harmonic confirms a pattern at
   `D_bar + pivot_right` (Latest-Only).
2. **MAEC absorption S/R levels** — the original keeps "the 5 most recent zones"
   by sorting the whole series (a forward dependency); rebuilt causally as a
   single forward pass publishing each zone from its detection bar forward.
3. **Daily Pivots** use the **prior completed RTH session** (`prior_session_hlc`)
   — daily and intraday share one causal implementation.

## Golden-vector handling (honest; local lake = SPY only)

Index/individual-name intraday data ($SPX 5m, NVDA/TSLA 15m) is NOT in the lake,
so those goldens are **documented references with tolerance** (in the module
docstrings) and the executable tests are **constructive** (synthetic fixtures with
known answers). Nothing substitutes synthetic data for real.

- **KDE S/R** ($SPX 5m documented): R 7595.03/96.3%, S 7567.22/100%, R 7530.87/
  78.5%, S 7501.75/84.9% — executable test asserts level **proximity + ordering +
  count within tolerance** (not exact floats), per the handoff.
- **Harmonic** ($SPX BEAR 3-Drives documented + **reproduced constructively**):
  Entry 7597.27 · SL 7599.64 · AD/XA 1.754 · R:R 4.42 · T1 7586.80 · T2 7580.33 ·
  T4 7569.86. T3 7575.94 implies a 0.778 retracement vs canonical 0.786 → **flagged
  approximate**. XABCD AD/XA uses the conventional `|A−D|/|X−A|`; Three-Drives uses
  `|D−X|/|A−X|` (the staged golden's metric) — kept separate by design.
- **Gann** 7553.650, **Turtle** NVDA channels 217.550/214.510/232.280/214.510/
  217.725, **Chande** 223.640/214.580, **MA-lines** TSLA 423.736/427.009 + NVDA
  218.330/218.712 — documented; constructive tests assert the channel/EMA/SMA math
  exactly (vs `tos._primitives`).

## Flagged canonical interpretations (NOT vendor-verified)

- **MA Lines** triggers (LONG = `ema10>ema21>ema200 & close>ema10`; EXIT =
  `close<ema50`) and the ATR-buffer stop line — lines exact, triggers canonical.
- **Daily Pivots** — floor-trader pivots; store params unconfirmed.
- **Chande Adaptive Donchian** — volatility-rank → channel-length mapping is a
  documented interpretation of Chande's published idea.
- **Turtle** — fills at the breakout/current bar (the original's next-bar-open
  fill is a look-ahead); reference port.

## Group C — EXCLUDED black boxes (no code, no features, no backtest)

No published formula → not testable, not portable, not admissible. **No
pseudo-rebuilds.** ExtremeEdge Pro, AdaptiveTrend (unfalsifiable: dozens of label
families fire continuously), PullbackPro, ZoneCast-Base; GRM (own panel WR 24.0% /
NetPnL −1.09%), SGE-A2C (own IS WR 52.4% "trained, not predictive" → OOS 33.3%),
TOF (strike walls marked `[SYN]` = synthetic). Concepts get transparent
plainly-named equivalents later from real UW/ORATS data — never claimed as clones.

## Intraday branches for the 14 `tos` indicators

The `tos` layer is parameterised for 5-min/15-min use **with no formula changes**:
`SqueezeUltraParams.intraday()` gives the original's intraday `Length = 13`
(additive; the DAILY default stays 21); where the original specifies only daily
params, **those daily params apply per-bar on intraday data**. The aggregation-
gated HiLo Elite OB/OS tables and True-Momentum/Score HTF+L1/L2 tables remain
canonical DAILY/WEEK (per the fresh-rebuild design); their per-aggregation tables
are recorded in `ORIGINALS_thinkscript.md` and left un-activated to preserve "no
formula changes". `tests/indicators/tos/test_intraday_branches.py` proves all 14
run + stay truncation-invariant on 5-min/15-min `DatetimeIndex` frames and that
`iso_week_id` / True-Momentum weekly cadence / Quant-Pivots completed-week stats
behave correctly on intraday timestamps.

---

# Plainly-named indicator `optionsr.indicators.price_channels` (operator-authorized addition, 2026-06-10)

> **PR-IND-GAPS-040 item 2.** The layupSAT channel toolkit — **canonical spec from the
> operator deck, plainly-named equivalent, NOT a TOS port** (no script was uploaded with
> the deck; never claimed as a clone — the TrendSpider Group-B discipline). Decision
> record `optionsr_logs/decisions/PRICE_CHANNELS_INDICATOR_2026-06-10.md` (LOCK-034 D9;
> closes import-audit Gap 4; LOCK-008 intake budget 1/5 for 2026-W24). It is **NOT**
> added to `ALL_INDICATORS` (13/225) or `ALL_TSP_INDICATORS` (8/112) — those rosters
> are RULE and unchanged; this module lives separately at the indicators root.

| Class | Original | Sub-parts | Primary `values` |
|---|---|---:|---|
| `PriceChannels` | layupSAT deck (spec only, no script) | 9 | `pct_21` (channel-%) |

Per window `N ∈ windows` (default `(21, 252)`, parameterized, in **bars** — trading
days on the canonical DAILY branch):

- `upper_N` — rolling `N`-bar max of `high`; `lower_N` — rolling `N`-bar min of `low`.
- `mid_N` — `(upper_N + lower_N) / 2` (the layup mean-reversion target).
- `pct_N` — **channel-%**: `100·(close − lower_N)/(upper_N − lower_N)` ∈ [0, 100]
  (current bar inside its own trailing window; a flat zero-width channel publishes 50.0).

**9 sub-parts on defaults** (8 metadata + `values` aliasing `pct_21`). Warm-up (< `N`
bars) is NaN. Causality is BLOCKING: every sub-part passes the same
truncation-invariance probe as the `tos`/`tsp` suites
(`tests/indicators/test_price_channels.py`, 25 tests incl. hand-computed goldens).
Feature-registry cards: `feature_registry/cards/price_channels__*.yaml` (8, seeded
`trial_count: 0`). Feeds the **Layups (H1)** system; channel-% is also a chartered
scanner column (LOCK-034 D7).

Run `PYTHONPATH=src .venv/bin/python -c "from optionsr.indicators.price_channels import PriceChannels"`.

---

# Simpler Trading layer `optionsr.indicators.st` (operator-authorized addition #2, 2026-06-04)

> **PR-Rotation-Instruments** (Lead prompt
> `optionsr_logs/handoffs/PR-Rotation-Instruments_Lead_prompt.md`; operator
> 2026-06-04: "these indicators may help as well" — batch declared FINAL). Built
> clean-room **FROM** the staged ground truth
> `docs/indicators/originals/ORIGINALS_simplertrading.md` (operator uploads,
> READ-ONLY), mirroring the `tsp` package pattern on the shared causal
> primitives (`tos._primitives`, `tsp._common`). Every sub-part is causal —
> enforced forever by `tests/indicators/st/test_truncation_invariance.py`
> (BLOCKING, planted-look-ahead self-test, intraday minute-bar frame).
>
> **Binding scope guard (Lead prompt, verbatim):** Study 2
> (`ZERO_DTE_CONFLUENCE_STUDY_RESULTS_2026-06-05.md`) FAILED the MTF-vote
> hypothesis family 0/320. These components are **NOT entry signals** and
> **MUST NOT** be added to any study grid, sweep, or trigger table without a
> fresh operator-approved pre-registration. Their sanctioned uses are exactly
> two: (a) **candidate meta-label FEATURES** for the upcoming LOCK-017 two-tier
> study (entry stream fixed elsewhere; features declared in that study's own
> prereg), and (b) **display instruments** (dashboard/TOS context).

## OHLCV bar indicators (`ALL_ST_INDICATORS` — 1 landed, **5 sub-parts**)

| Class | Class group | Original (§ in originals file) | Sub-parts | Primary `values` |
|---|---|---|---:|---|
| `RvolByTime` | A (verbatim script) | §7 UNNAMED — Cumulative Session Volume vs Same-Time Average (378–404 + clean-room note 406–411) | 5 | `pct_of_ave` |

**`RvolByTime` sub-parts** (4 metadata + `values` aliasing `pct_of_ave`):
`cum_vol` (per-session cumulative volume anchored 09:30 ET), `avg_cum_vol_prior`
(mean CV at the same minute-of-day over **PRIOR sessions only** — today strictly
excluded, first session NaN never fabricated), `pct_of_ave` (= 100·CV/avg − 100,
the "Intraday Vol%" label, unrounded — the script's `Round(,3)` is display-only),
`above_ref` (STRICT `pct_of_ave > referencePercentage`; NaN where pct is NaN).
Premarket bars (before the anchor) are NaN on every sub-part. Volume MUST come
from a traded instrument (**SPY**) — a zero-volume series raises (the I:SPX /
study-1 MomentumContinuation lesson). Intraday-native: requires a
`DatetimeIndex` (tz-aware converted to ET; tz-naive treated as ET wall clock),
1–15-minute bars per the script's chart-period warning (duplicate same-minute
bars within a session raise).

**Defaults (every constant traced — LOCK-040 D6.1):**
`reference_time_et=930` and `reference_percentage=100` are the script's `input`
defaults (§7); `window_sessions=None` = **expanding** mean over all prior
sessions (the §7 clean-room note + Lead prompt pin). The layup deck's
`$Intraday VolAvg(15,100)` 15-session rolling variant (slides s62/84/93 via
`optionsr_logs/memos/TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md`) is available as
`window_sessions=15`; **RULED 2026-08-06: the layup arming trigger uses the deck-faithful `window_sessions=15` (module default stays expanding per the Lead-prompt pin).**

The remaining six Lead-prompt components (`SqueezeRotation`, `TrendRotation`,
`TrendSpark`, `ProfitZones`, `LayupChannels`, `HtfKeltner`) are **QUEUED, not
built** — `ALL_ST_INDICATORS` grows as each lands.

Run `PYTHONPATH=src .venv/bin/python -c "from optionsr.indicators.st import ALL_ST_INDICATORS"`.
