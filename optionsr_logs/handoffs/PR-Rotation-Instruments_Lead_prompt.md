# PR-Rotation-Instruments — clean-room Simpler Trading layer (`st`): 7 components — rotation counters as FEATURES, TrendSpark latch, ProfitZones excursion targets, Layup channels, HTF Keltner, RVOL-by-time

**Branch:** `feat/rotation-instruments`
**Run order:** independent of the thesis campaigns (instruments only) — but one PR at a
time alongside the other queued handoffs. Precondition: #111 merged (it is).
**Instruments only — NO thesis, NO backtest claims, NO predictive statistics anywhere
in this PR. No charter/LOCK/registry/`lock_manifest.txt` mutation.**
Operator-authorized roster ADDITION #2 (operator 2026-06-04: "these indicators may help
as well"), documented — not silent.

## Binding scope guard (read twice)

Study 2 (`ZERO_DTE_CONFLUENCE_STUDY_RESULTS_2026-06-05.md`) FAILED the MTF-vote
hypothesis family 0/320. The two rotation scripts staged here are that same family
(timeframe-agreement counters). Therefore:
- These components are **NOT entry signals** and **MUST NOT** be added to any study
  grid, sweep, or trigger table without a fresh operator-approved pre-registration.
- Their sanctioned uses are exactly two: (a) **candidate meta-label FEATURES** for the
  upcoming LOCK-017 two-tier study (entry stream fixed elsewhere; features declared in
  that study's own prereg), and (b) **display instruments** (dashboard/TOS context).
- Put this guard verbatim in each module docstring + the catalog section.

## Task 0 — stage ground truth
Commit `docs/indicators/originals/ORIGINALS_simplertrading.md` (already staged by the
oversight layer, READ-ONLY, **7 scripts verbatim** across two operator uploads — the
operator has declared this batch FINAL, so the candidate-feature universe is closed)
as-is, first commit on the branch.

## Task 1 — clean-room `optionsr.indicators.st` package (mirror the `tsp` pattern)

Build on `tos._primitives` + `tsp._common`; every OHLCV component causal and in the
package truncation suite (BLOCKING, planted-look-ahead self-test — copy the `tsp`
harness pattern). **MTF convention (the Swing-Levels lesson, mandatory):** ThinkScript
MTF series update intrabar with the FORMING higher-frame bar; the clean-room uses
**completed higher-frame bars only**, resampled from 1m via the study-2
`resample_ohlcv_1m` rule (bar-START labels, RTH, per-session ET anchor) — document the
on-screen divergence in each docstring.

1. **`SqueezeRotation`** (§1): per-frame squeeze histogram
   `linreg_value(close − (donchian20_mid + ema20)/2, 20)` (ThinkScript `Inertia` =
   rolling linear-regression value) on frames {1,2,3,4,5,10}m; per-frame state
   {3,2,1,0} per the original color logic; sub-parts: per-frame `hist_f{F}` +
   `state_f{F}`, plus `sum_p`, `sum_n`, `sum_pf`, `sum_nf` (the 4 counter variants,
   exact original definitions). Default frames frozen to the original six.
2. **`TrendRotation`** (§2): per-frame `ema3 − ema10` oscillator on the same six
   frames; rising/falling vs prior value; sub-parts: per-frame `osc_f{F}` +
   `rising_f{F}`, plus `sum_p`, `sum_n`.
3. **`TrendSpark`** (§3): `band = 0.8 × wilders_atr(8)` around `ema13`; latched
   `dir ∈ {+1,−1}` (cross above ema+band / below ema−band, else hold); sub-parts:
   `dir`, `ema13`, `band`, `buysell_level`, `retrace`.
4. **`ProfitZones`** (§4): per-EMA ∈ {8,21,34,55,89,144}: regime = `close > sma200`;
   bounce-episode state machine exactly per original (`m{N}s` start = low crosses above
   EMA, `m{N}x` exit, episode max stretch `100×(high−ema)/close`, **expanding running
   average of completed-episode max stretches** — causal by construction); sub-parts per
   EMA: `state`, `stretch`, `ave_stretch`, `target` (= `ema + close[1]×ave_stretch/100`).
   Honest label: targets are historical-average excursions, **UNVALIDATED as exits** —
   instrument only until the exit-policy study says otherwise.
5. **`LayupChannels`** (§5): trailing Donchian rails at three horizons, all shifted
   `[1]` per the original (prior-bar, trivially causal): intraday `highest/lowest(21)`
   on the native frame; daily `highest/lowest(21)` and yearly `highest/lowest(252)` on
   COMPLETED daily bars; plus the three **position-in-range percentiles**
   `100·(close − lo)/(hi − lo)` (bounded [0,100]). Sub-parts: 6 rails + 3 percentiles.
6. **`HtfKeltner`** (§6): EMA(close,21) ± 1.5×SMA(TrueRange,21) computed on COMPLETED
   higher-frame bars (default 60m, resampled from 1m), projected to the native frame;
   sub-parts: `mid`, `upper`, `lower`, + derived `band_pos` = (close−mid)/(upper−mid)
   (signed, ±1 at the rails). Same completed-bar MTF convention + docstring divergence
   note.
7. **`RvolByTime`** (§7, the unnamed upload): per-session cumulative volume anchored
   09:30 ET vs the **expanding mean over PRIOR sessions at the same minute-of-day**
   (today strictly excluded from its own average — pin this in a test); sub-parts:
   `cum_vol`, `avg_cum_vol_prior`, `pct_of_ave` (= 100·CV/avg − 100), `above_ref`
   (pct > 100). **Volume from SPY only** — assert/raise on a zero-volume series (the
   I:SPX lesson). The strongest candidate FEATURE of the batch (participation gate);
   same scope guard applies.

## Task 2 — tests
Hermetic, hand-computed fixtures per component (state machines verified against worked
examples); truncation-invariance suite over every sub-part; an MTF completed-bar
semantics test (feeding a partial trailing frame must not change earlier values);
ProfitZones expanding-average golden on a synthetic two-episode fixture; LayupChannels
percentile golden (hand-computed rails + pct on a small frame); RvolByTime
**prior-sessions-only test** (today's own volume must not enter its average; first
session of history → NaN/insufficient, never fabricated) + zero-volume raise test.

## Task 3 — docs + logs + PR
Catalog `st` section (replicability class A — full source; the scope guard; sub-part
counts); decision record `ROTATION_INSTRUMENTS_<date>.md` (roster addition #2,
operator-authorized, scope guard restated); PROGRESS/MASTER_LOG; PR vs `main`,
9/9 CI green.

## Hard constraints
No predictive statistics in this PR (no hit-rates, no ICs — not even "informational");
ORATS untouched; `ib_async` only; no Claude trailers; "advancement gate" terminology;
hermetic tests (no network); deterministic.

## Done means
`st` package (4 components) landed with BLOCKING truncation suite + MTF semantics test;
originals committed READ-ONLY; catalog/decision record/logs updated; scope guard present
in every docstring; PR vs `main` 9/9 green; awaiting operator merge.

---
*Origin: operator 2026-06-04 — "for the 9 indicators I use more than one… these
indicators may help as well" + "these are the final batches of indicators I have":
7 verbatim ThinkScript uploads across two batches (rotation/TrendSpark/ProfitZones, then
LayupChannels/HTF-Keltner/RVOL-by-time). The batch is DECLARED FINAL → the candidate
meta-label feature universe is closed. The combination question itself is answered by
the upcoming pre-registered LOCK-017 meta-labeling study (separate handoff, written
after the delta-1 OOS trial fixes the entry roster) — NOT by this PR.*
