# TrendSpider indicator layer — clean-room build + Group C exclusions (2026-06-04)

**Date:** 2026-06-04
**Type:** INSTRUMENT BUILD — operator-authorized roster ADDITION (documented, not silent).
**Advances nothing, mutates no charter/registry, writes no LOCK, N unchanged.**
No thesis/backtest/strategy work; no tuning; no "does it predict?" questions —
this PR builds instruments only.
**Origin:** operator pivot 2026-06-03/04 (discretionary SPX 0DTE on TOS) +
TrendSpider upload 2026-06-04 (14 screenshots, 3 verbatim scripts, 11 store
links), staged READ-ONLY at `docs/indicators/originals/ORIGINALS_trendspider.md`.

## Why this is an authorized roster addition, not a silent one

The 12/6/9 sleeve/signal/indicator roster is a hard rule (no silent additions).
This record exists so the new **`optionsr.indicators.tsp`** package — the
TrendSpider indicator substrate for the discretionary SPX 0DTE track — is an
**explicit, operator-authorized** addition alongside the existing
`optionsr.indicators.tos` ThinkScript layer. It changes no LOCK, no charter, no
`models/registry.yaml`, no `lock_manifest.txt`. `B3Ensemble` stays excluded.

## Classification (from the staging doc — binding)

- **Group A (full source → rebuild exact):** Flowbot, MAEC, Turtle (reference).
- **Group B (public algorithm + visible params + screen goldens → rebuild from
  spec):** KDE Support & Resistance, Gann Swing (2-Bar/Continuation), Harmonic
  Patterns, MobyTick Dark Pool Levels (→ rebuilt NATIVELY from UW dark-pool
  prints), Chande Adaptive Donchian, BlueMoon MA-line systems (lines exact;
  trigger logic = canonical, flagged), Daily Pivot Breakout (canonical; params
  unconfirmed — flagged).
- **Group C (proprietary black boxes → EXCLUDED):** ExtremeEdge Pro,
  AdaptiveTrend, PullbackPro, ZoneCast-Base (TrendPulse); GRM, SGE-A2C, TOF
  (DAFE). See the exclusion record below.

## What was built (`optionsr.indicators.tsp`)

Mirrors the `tos` pattern: the repo `Indicator` ABC, frozen params dataclasses,
every meaningful internal state exposed as a named numeric sub-part, built on a
shared causal-primitives module.

- **`tsp/_common.py`** — the highest-risk shared surface, built once and
  hand-tested: `causal_pivots(left, right)` (strict-forward / weak-backward swing
  pivots confirmed only at `k + right` — the Swing-Levels lesson generalised),
  `latch_from_confirmation` (publish a level only from its confirmation bar
  forward), `floor_pivots` (5-point floor-trader pivots), `prior_session_hlc` /
  `session_id` (prior-completed-RTH-session aggregation; daily and intraday share
  one causal implementation). Reuses `tos._primitives` for ATR/EMA/SMA.

**Two component families (a documented design split, not a silent omission):**

1. **OHLCV bar indicators** — `compute(df) -> IndicatorResult` over an OHLCV
   frame; members of `ALL_TSP_INDICATORS`; run through the OHLCV
   truncation-invariance suite:
   MAEC, Turtle, KDE Support & Resistance, Gann Swing, Harmonic Patterns, Chande
   Adaptive Donchian, MA Lines, Daily Pivots.
2. **Data-display components** — `FlowPanel` (Flowbot's aggregation engine) and
   `DarkPoolLevels` (MobyTick rebuilt natively from UW prints). These consume a
   normalised flow / dark-pool-print frame plus an `as_of` cutoff, **not** an
   OHLCV bar frame, so they are intentionally NOT in `ALL_TSP_INDICATORS`. Their
   causality guarantee is **as-of invariance** (output at `as_of = T` uses only
   rows timestamped `<= T`), tested directly, rather than OHLCV truncation. This
   is the honest fit for "it is a data display" (MobyTick) and "aggregation
   engine" (Flowbot) and is recorded here so the truncation-suite scope is
   explicit.

## Causality (the BLOCKING, permanent gate)

Every OHLCV bar indicator is **provably look-ahead-free** —
`tests/indicators/tsp/test_truncation_invariance.py` runs truncation invariance
over every numeric sub-part of every `tsp` bar indicator (value at bar `t` on
`data[0..t]` equals the value at `t` on the full series), with a planted
look-ahead self-test so a green run is not vacuous. The data-display components
carry an analogous as-of-invariance test. The pivot-keyed indicators (KDE S/R,
Gann, Harmonic) publish pivot-derived state only from the confirmation bar
`k + pivot_right` forward — the same causal deferral the `tos` Swing Levels uses.

## Golden vectors and the data-availability reality (honest)

The staged goldens reference $SPX 5m, NVDA 15m, TSLA 15m, and SPY dark-pool
prints. The local data lake holds **only SPY** (daily ETF via
`optionsr.data.adjusted.load_adjusted_ohlcv`; intraday via
`optionsr.data.intraday.load_intraday`). Index/individual-name intraday data is
not available (UW refuses SPX index intraday; NVDA/TSLA absent). Therefore:

- **Constructive goldens (executable):** each indicator's tests build small
  synthetic fixtures whose pivots/levels are known, and assert the indicator
  reproduces the known answer — for KDE S/R, per the handoff, asserting **level
  proximity + ordering + count within a documented tolerance**, not exact floats.
- **Documented goldens (reference):** the exact staged numbers (e.g. KDE R
  7595.03/96.3%; Gann 7553.650; Harmonic BEAR-3-DRIVES entry 7597.27 / SL 7599.64
  / T1–T4; Turtle NVDA channels; Chande 223.640/214.580; MA-line EMA values;
  MobyTick top-30 SPY) are recorded in the module docstrings + catalog with their
  tolerance. They are not asserted against absent feeds — nothing silently
  substitutes synthetic data for real (the TOF `[SYN]` lesson).

The **dark-pool cross-vendor validation** compares our UW-native top-N against
the staged MobyTick SPY top-30 (2026-06-03); the report records match rate and
vendor print-filtering differences honestly (see
`docs/indicators/dark_pool_cross_vendor_2026-06-04.md`).

## Flagged canonical interpretations (clearly NOT vendor-verified)

- **MA Lines** — the EMA/SMA/ATR-buffer *lines* are exact; the LONG/EXIT
  *trigger* logic is proprietary → implemented as a canonical, flagged
  interpretation.
- **Daily Pivots** — canonical floor-trader pivots; the store params are
  unconfirmed (link only) → flagged.
- **Chande Adaptive Donchian** — the adaptive channel/offset mapping follows
  Chande's published volatility-ranking idea; the exact vendor mapping is
  undisclosed → the chosen interpretation is documented and flagged.
- **Gann Swing** — outside-bar handling uses the operator-selected "Continuation"
  mode; documented.

## Group C — EXCLUDED black boxes (no code, no feature registry, no backtest)

These seven have no published formula → not testable, not portable to TOS, and
not admissible as features. **No pseudo-rebuilds from eyeballing paint.** Their
*concepts* (strike walls, flow pressure, exhaustion) get transparent, plainly
named equivalents later in the pre-registered 0DTE signal study, built from REAL
UW/ORATS data — never claimed as clones. In scope here only because their raw
data sources exist now: `dark_pool_levels` (Group B) and `flow_panel` (Group A).

| Indicator | Vendor | Staged evidence for exclusion |
|---|---|---|
| ExtremeEdge Pro v2.2.2 | TrendPulse | Proprietary dashboard (FHM/regime/exhaustion); no disclosed formula. |
| AdaptiveTrend | TrendPulse | Dozens of overlapping signal families fire continuously → as configured, **unfalsifiable** (some label is always right in hindsight). |
| PullbackPro | TrendPulse | Proprietary EWO/tier engine; lower-panel values only, no formula. |
| ZoneCast-Base | TrendPulse | MA bands (SMA 32/64/128/200) are spec-able, but the zone/entry/forecast logic is a black box. |
| GRM — Geometric Resonance Matrix | DAFE | **Its own panel: Win Rate 24.0%, Net PnL −1.09%** — negative on its own backtest. |
| SGE-A2C — Structural Geometry Engine | DAFE | **Its own labels: IS WR 52.4% "trained, not predictive" → OOS WR 33.3%** — collapses out of sample. |
| TOF — Temporal Options Flow | DAFE | Strike walls marked **`[SYN]` = synthesized** (chain data empty at capture) — synthetic data masquerading as flow. |

(NVDA-15-mins-LONG, item 11, is C-lite: a single-ticker-named strategy with tuned
PT/SL percentages = the canonical form of per-ticker curve-fitting; its MA/band
components are rebuildable, the "system" claim is not trusted without our own OOS
test. Not rebuilt here.)

## Intraday parameter branches for the 13 `tos` indicators

Per `ORIGINALS_thinkscript.md`, the `tos` classes are parameterised for
5-min/15-min use **with no formula changes**: indicators with explicit intraday
aggregation blocks get intraday presets (Squeeze Ultra length 13; HiLo Elite
intraday OB/OS table + P1=50; True Momentum / Score intraday L1/L2; Quant Pivots'
ISO-week grouping works directly on intraday timestamps); where the original only
specifies daily params, those daily params apply per-bar on intraday data and the
catalog says so explicitly. A new `tests/indicators/tos/test_intraday_branches.py`
runs the indicators on 5-min/15-min `DatetimeIndex` fixtures and asserts
truncation invariance still holds and that `iso_week_id` / weekly-cadence /
Quant-Pivots week handling behave on intraday timestamps.

## Constraints honoured

import-linter clean (indicators → data is a downward layer; signals/sleeves/
agents never imported); no `ORATS_BASE_URL` change; ORATS-only options vendor;
`ib_async` only; no Claude trailers; "advancement gate" terminology. Touches no
LOCK / charter / `models/registry.yaml` / `lock_manifest.txt`.
