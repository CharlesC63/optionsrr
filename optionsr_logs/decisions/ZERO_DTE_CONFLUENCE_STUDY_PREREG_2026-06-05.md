# PRE-REGISTRATION — SPY-signal confluence 0DTE study (2026-06-05)

**THIS FILE IS THE AUDIT ANCHOR. It is committed BEFORE any engine code or
result exists — the git timestamp separation is the pre-registration proof.**
Once committed, the design below is frozen: no grid widening, no composite/trigger
search, no post-hoc threshold changes, no `K` sweep. **At most ONE pre-result spec
correction** is permitted, documented inline (§15), before any Stage-B run. **A FAIL
verdict is an acceptable, reportable outcome.**

- **Type:** THESIS / predictive work — the **second** campaign of the 0DTE track.
  Full AFML rigor (manual §5): honest N, bounded grid, purged CPCV, DSR at the true
  trial count, path-level inference.
- **Builds on study 1** (`ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md` /
  `..._RESULTS_2026-06-04.md`, FAIL: 2 Stage-A passers, 0 Stage-B advancers,
  N_study=844) and the #109 SPY 1m store.
- **Mutates nothing:** no charter/LOCK/registry/`lock_manifest.txt`. Survivors do
  NOT auto-advance — advancement is a separate operator decision gated on the
  forward paper protocol. SURVIVORS (if any) feed the discretionary playbook
  (`docs/zero_dte/DISCRETIONARY_PLAYBOOK.md`) as a quantified confluence gate.
- **Origin:** operator 2026-06-05 — "momentum continuation does not work on spx.
  can we try spy. when I trade discretionary, I combine the indicators to make a
  decision. can we try again using 3min, 5min, 15min timeframe."

## 0. What this study answers (two pre-registered questions)

1. **MomentumContinuation verdict.** Study 1 found it **untestable on I:SPX**: its
   trigger is volume-gated (`volume > SMA(volume, 50)`) and the I:SPX *index* series
   has volume identically 0, so it fired **0 times**. On **SPY** (a traded
   instrument, real non-zero volume from the same series as price) the gate can be
   satisfied — the indicator fires. This study gives MomentumContinuation a **real
   Tier-H verdict** on SPY across 3m/5m/15m.
2. **Confluence verdict.** "When I trade discretionary, I combine the indicators."
   Study 1 tested each of the 21 indicators **alone**. This study tests two
   pre-registered **rule-based composites** (confluence votes) over the SAME 21
   canonical signed edges — the operator's actual decision process — and gives the
   confluence hypothesis a real verdict.

## 1. Why votes, not free combinations (binding)

`2^21` indicator subsets is an unfalsifiable search. The combination hypothesis is
expressed as TWO frozen composites over the SAME 21 canonical signed edges from
study 1's trigger table (§4), recomputed on SPY; **parameters canonical, zero
tuning, K frozen, never swept**.

- **C1 — single-TF confluence.** At each bar compute
  `net_vote = Σ_i sign(edge_i)` over the 21 indicators, where `sign(edge_i) ∈
  {−1, 0, +1}` and an indicator with an **undefined edge** (NaN, e.g. warm-up) or a
  **zero edge** votes **0** (abstains). `net_vote ∈ [−21, +21]`.
  - **LONG event:** `net_vote` **crosses up** to `≥ +K` (`net_vote_t ≥ +K` AND
    `net_vote_{t−1} < +K`).
  - **SHORT event (mirror):** `net_vote` crosses down to `≤ −K`.
  - **K = 5, FIXED** (declared here, never swept).
  - The **crossing** definition (operator-confirmed 2026-06-05) makes each event a
    discrete fresh confluence build-up rather than every plateau bar. Overlapping
    holds across events are allowed (as in study 1 — no de-overlapping).
- **C2 — multi-timeframe alignment** (the operator's actual process). Entry on the
  **fast TF** (3m or 5m) when its `net_vote` crosses up to `≥ +K` **AND** the **15m**
  `net_vote` **agrees in sign** (`> 0`) at that bar; mirror for shorts
  (fast crosses to `≤ −K` AND 15m `net_vote < 0`). `K = 5` on the entry TF; the 15m
  agreement is **sign only** (not a `±K` gate).
  - **Causal 15m alignment (no lookahead):** the 15m `net_vote` of a 15m bar
    labelled `S` (covering `[S, S+15min)`) is **only available from its close time
    `S+15min` onward**. Each entry bar at start-label `t` uses the 15m vote of the
    **most recent 15m bar whose close time `≤ t`** (`merge_asof` backward on the 15m
    bar's *close time* vs the entry bar's start label). The just-completed 15m bar
    at an aligned boundary (e.g. a 09:45 entry uses the `[09:30,09:45)` bar that
    closed at 09:45) is included; a mid-bar 3m entry (e.g. 09:42) uses the
    `[09:15,09:30)` bar.

Both composites are **RULE-BASED (no fitting, nothing trained)** — see §12 on
LOCK-017.

## 2. Data tiers (do not blur)

- **Tier-H (historical — claims allowed).** Signals AND forward returns BOTH on
  **SPY** (single traded instrument, no basis games). SPY minute bars from the #109
  Massive store via `load_intraday("SPY", res, source="auto")`
  (`data/cache/intraday_massive/SPY/...`): **194,706 RTH 1m bars, dups=0,
  2024-06-03 → 2026-06-03**. 5m is the native Massive store; **3m and 15m are
  resampled from the SPY 1m store** per the pinned rule (§3.1).
- **Tier-H options (Stage-B).** The traded instrument is **SPXW PM-settled 0DTE**.
  Stage-B prices SPXW structures at the **I:SPX** spot (`load_intraday("I:SPX",
  res, source="auto")`, 194,239 RTH 1m bars) **at the same timestamp** as the SPY
  signal, using the **frozen prior-EOD ORATS smile** + the existing spread-crossing
  cost model. **Options = ORATS only** (operator final ruling); `ORATS_BASE_URL`
  untouched.
- **Tier-F (forward — NO historical claims).** Unchanged from study 1 §13
  (flow / GEX / charm / dark-pool). NOT evaluated here; no Tier-F number is reported.

## 3. Underlying, bars, frequency, resample rule

### 3.1 Resample rule (PINNED — bar-START labels, RTH-only, ET-anchored)

Native Massive minute bars are **bar-START labelled** (`t` = window start) and RTH
is **`09:30 ≤ t < 16:00` America/New_York** applied to the bar's start label (the
last native 5m bar of a session is `15:55`, the last 1m bar `15:59`; no `16:00`
bar). The 5m store is fetched **natively** from Massive (not resampled). To produce
3m and 15m bars that match this convention exactly, the SPY (and, for Stage-B spot,
I:SPX) **1m RTH frame** is resampled **per trading session** with:

- `rule = "3min"` / `"15min"`, `label = "left"`, `closed = "left"`,
  `origin = "start"` (anchored to each session's first RTH bar at **09:30 ET**, in
  ET wall-clock — DST-immune because each session is resampled independently);
- aggregation: `open = first`, `high = max`, `low = min`, `close = last`,
  `volume = sum`, `vwap = volume-weighted mean of 1m vwap` (guarded for zero
  volume), `n_trades = sum`;
- empty bins (no underlying 1m bars) dropped; the resampled bar-start label is
  RTH-filtered again (`09:30 ≤ label < 16:00`);
- labels stored back as a UTC tz-aware `timestamp` column (native schema).

Resulting RTH bars per session (390 RTH minutes / frame): **3m → 130 bars** (first
`09:30`, last `15:57`); **5m → 78 bars** (native, last `15:55`); **15m → 26 bars**
(first `09:30`, last `15:45`). The resampler is unit-tested against hand-built
1m→3m/15m bars, and the run harness cross-checks **resampled-1m→5m ≈ native-5m** on
OHLCV+volume.

### 3.2 Causality

All indicator signals are causal (truncation-invariant, #105/#107 suites): the
signal at bar `t` uses only bars `≤ t`; forward returns use `t → t+H`. `net_vote`
inherits causality (a per-bar sum of causal edges). The C2 15m alignment is
strictly causal (§1).

## 4. Trigger table (the 21 canonical signed edges — FROZEN, recomputed on SPY)

The composites and the M family use the **identical** 21 canonical signed edges,
long/short triggers, and parameters as study 1's pre-registration §5 (`tos` 13 +
`tsp` 8), via `optionsr.sims.zero_dte_study.triggers.build_all_triggers(df)`. **No
trigger search, no parameter change.** Parameters = canonical defaults + the single
documented intraday preset `SqueezeUltraParams.intraday()` (the only preset that
exists); all 20 others use canonical no-arg defaults. The only change vs study 1 is
the **input series** (SPY OHLCV at 3m/5m/15m instead of I:SPX 5m) — which is the
entire point: SPY carries real volume, so the **volume-gated MomentumContinuation
(row 4, `signal ∈ {−1,0,+1}`) now fires.** The edge of each indicator is its study-1
signed ranking variable; `sign(edge)` is its confluence vote.

## 5. Composites and the M family (the three Stage-A families)

- **C1_confluence** — one synthetic indicator per frame: `edge = net_vote`,
  `long_fire = (net_vote crosses up to ≥ +5)`, `short_fire = (crosses down to
  ≤ −5)`. Evaluated on **3m, 5m, 15m**.
- **C2_mtf** — one synthetic indicator per **entry** frame (3m, 5m): `edge =
  entry-frame net_vote` (the continuous ranking variable), fires = C1 fast-TF
  crossing **gated by 15m sign agreement** (§1). Evaluated on **3m, 5m**.
  - **Note (event-conditional, by construction):** C2's path-IC equals C1's on the
    same entry frame (shared `edge`); the MTF gate's effect is purely in the
    **event-conditional hit-rate and event count** — which are the binding Stage-A
    gates for C2, mirroring study 1's treatment of event-conditional (†) rows.
- **M (MomentumContinuation singles on SPY)** — the single canonical
  MomentumContinuation trigger (study-1 row 4, canonical defaults, no intraday
  preset), evaluated on **3m, 5m, 15m**. This is the indicator's real Tier-H verdict.

## 6. Time-of-day windows (ET, pre-registered — 4 windows, unchanged from study 1)

| Window | ET range (minute-of-day `[lo, hi)`) |
|---|---|
| OPEN | 09:30–10:15 |
| MIDDAY | 10:15–14:00 |
| CHARM | 14:00–15:30 |
| POWER | 15:30–16:00 |

A trigger event is assigned to the window containing its bar's ET start-label. The
window bounds are wall-clock and frame-independent.

## 7. Hold grid (pre-registered — 5 nominal holds, frame-mapped to bars)

Holds are **wall-clock minutes** `{5, 10, 15, 30, 60}`, mapped to an integer bar
count per frame by `hold_bars = max(1, round(hold_min / frame_min))` (FROZEN table
below). The hold is the time-stop; forward return for a long event at bar `t`,
`hold_bars` `H`: `r = (close[t+H] − close[t]) / close[t]`; short flips the sign.
Events whose `t+H` exceeds the session close are truncated at the last in-session
bar (no overnight carry; 0DTE).

| nominal hold (min) | 3m → bars (realized min) | 5m → bars (realized min) | 15m → bars (realized min) |
|---:|---:|---:|---:|
| 5  | 2 (6)  | 1 (5)  | 1 (15) |
| 10 | 3 (9)  | 2 (10) | 1 (15) |
| 15 | 5 (15) | 3 (15) | 1 (15) |
| 30 | 10 (30)| 6 (30) | 2 (30) |
| 60 | 20 (60)| 12 (60)| 4 (60) |

**Degeneracy flag (pre-registered, operator-confirmed 2026-06-05):** on the **15m**
frame the three shortest nominal holds (5/10/15) all resolve to **1 bar (15 min)** —
three **mechanically identical** cells. They are reported **in full** (so the grid
and DSR deflation count stay honest at 320) and **explicitly flagged degenerate** in
the results. The 30/60-min holds are exact on every frame.

## 8. Stage-A grid (every cell counted)

| Family | Cells |
|---|---|
| **C1** confluence: 3 TFs × {long,short} × 4 windows × 5 holds | 120 |
| **C2** MTF-aligned: 2 entry TFs (3m,5m) × 2 × 4 × 5 | 80 |
| **M** MomentumContinuation singles on SPY: 3 TFs × 2 × 4 × 5 | 120 |
| **Total Stage-A** | **320** |

Each cell carries its `frame` and `family` tag. The Stage-A machinery
(`run_stage_a`, forward returns with same-session truncation, windows, CPCV
fold-stability) is reused unchanged except for per-frame `holds`.

## 9. Stage-A pass rule (underlying screen — pre-registered, identical to study 1)

For each cell `(family, frame, indicator, direction, window, hold)`:
- compute `n_events`, directional `hit_rate` (mean `r > 0` over events), `mean_ret`,
  and **path-IC** = `Spearman(edge, forward_return)` over the **in-window bars**
  (rule-based ⇒ the full in-window series is OOS; `PurgedCPCV(6,2,0.01)` is run for
  fold-stability reporting only, not refitting — manual §5.5/§5.9).
- **PASS iff ALL of:** `path-IC ≥ 0.04` **AND** `n_events ≥ 30` **AND** one-sided
  binomial `hit_rate > 0.50` at `p < 0.05`.
- **Every Stage-A cell is reported** (pass or fail) and **counts toward N_study2.**

## 10. Stage-B (passers only) — SPY-timed signal, SPXW execution

Each Stage-A passer is mapped to **both** pre-registered SPX 0DTE structures exactly
as study 1 (§6/§7 of the study-1 prereg), with the signal **timed on SPY** and the
option **executed on SPXW**:

- **Entry/exit determination on the SPY frame:** the passer's fire events
  (in-window), exits = time-stop at the hold tier **or** level-invalidation (breach
  of the entry SPY bar's opposite extreme: long `low[j] < low[i]`, short `high[j] >
  high[i]`), whichever first — clamped to the session close.
- **Option spot = I:SPX**, label-aligned: I:SPX is resampled to the **same frame**
  (same resampler), giving bars 1:1 aligned by label to the SPY frame; `entry_spot`
  / `exit_spot` = the aligned **I:SPX** frame close at the entry / exit bar (I:SPX
  reindexed onto the SPY frame index, forward-filled; events with no I:SPX spot
  skipped and reported).
- **Structures (FIXED, no strike search):** debit vertical (buy first OTM, sell
  second OTM, 5-pt width) and credit vertical (sell nearest-25Δ from the frozen
  prior-EOD smile, buy 10 pts wider), snapped to the SPX 5-pt grid — `build_debit_
  vertical` / `build_credit_vertical` unchanged.
- **Pricer + cost:** frozen prior-EOD ORATS smile (`load_prior_eod_smile`, bounded
  to the distinct passer-event expiries, cached to `data/cache/orats_0dte_smiles/`)
  + the spread-crossing cost model (`calibrate_cost_model` from the captured chain) +
  1-tick floor. All PnL **NET**. The pricer's documented error bands (≈ 5.98 abs /
  7.57 ATM SPX pts) are reported as an honesty caveat; PnL CIs use the return
  dispersion (`1.96·σ/√n`).
- **Four-metric advancement gate (per passer × structure), on NET option PnL:**
  `AUC ≥ 0.55` AND `path-IC ≥ 0.04` AND `DSR > 0.95`
  (`deflated_sharpe(net_pnl, trial_count = N_study2, "pearson")` — **deflated at the
  FULL final N_study2**) AND `net Sharpe > 1.0`. A cell ADVANCES only if ALL four
  hold. Every cell reported with CIs.

### 10.1 Delta-1 informational table (NOT a gate)

Additionally, for each Stage-A passer, report the **delta-1 expression**: the
per-event **SPY underlying** return (signed close-to-close over the hold) **net of a
1-tick round-trip cost** (`$0.01` per side × 2 = `$0.02`, as a fraction
`0.02 / entry_SPY_close`). Report `n`, mean net return, net Sharpe (×√252), and
hit-rate. **Informational only** — it quantifies the playbook's "delta-1 preserves
the edge" guidance with real numbers either way, and is never part of any gate.

## 11. N_study2 (the honest trial count)

- **Stage-A:** 320 cells (§8).
- **Stage-B:** 2 structures × P passers (P unknown until Stage-A runs).
- **N_study2 (final) = 320 + 2·P** — the **binding DSR deflation count**, computed
  in code and recorded in the results. Every Stage-B DSR is
  `deflated_sharpe(net_pnl, trial_count = N_study2, "pearson")` (the LOCK-025-D1
  σ_SR-corrected lib DSR, `src/optionsr/lib/afml/dsr.py`).
- The global `optionsr_logs/trial_manifest.json` is incremented **once** at study
  close to register the campaign, via `scripts/log_trial.py` (sole legal writer, not
  modified; granularity +1 per completed backtest campaign). The manifest commit
  carries the `X-Trial-Logged-By: log_trial.py` trailer. N_study2 = 320+2·P is the
  binding deflation count documented here and in the results.

## 12. LOCK-017 ≤5-feature primary-model cap — NOT implicated

LOCK-017's ≤5-feature cap governs a **trained** strategy's PRIMARY MODEL feature
slots (declared in `config/feature_slots.yml`, enforced by
`validate_strategy_spec()`), and explicitly excludes confluence scores from
primary-model slots. C1/C2 are **purely rule-based** — `net_vote` is a fixed sum of
signs of canonical edges with a frozen `K`, **nothing is trained, no meta-labeler,
no feature slots declared**. The cap is therefore **not implicated**. (This study
trains no model at all.)

## 13. Cemetery check — NOT a re-litigation

`data/cemetery.parquet` holds **4 `_0DTE` rows**, ALL of which are study 1's
**single-indicator `KdeSupportResistance` long** Stage-B FAILs (OPEN window, 5- and
60-min holds, debit/credit verticals, retired at net Sharpe<1 / DSR~0, N_study=844).
This study tests **two rule-based COMPOSITES** over 21 edges plus a **previously
untested indicator (MomentumContinuation) on a different series (SPY)** at **3m/5m/
15m** — a different feature set and a different underlying. It does **not** re-run
any of the 4 dead single-KDE hypotheses and is **not** blocked by the cemetery.

## 14. Kill criteria (pre-registered)

- If **0 Stage-A passers** → study FAILS at Stage-A; no Stage-B; report and stop.
  (MomentumContinuation still gets its verdict from its Stage-A M cells, and the
  confluence hypothesis from its C1/C2 Stage-A cells — a Stage-A FAIL is a real
  verdict.)
- If Stage-A passers exist but **0 clear the four-metric gate at N_study2** → study
  FAILS at Stage-B (the expected outcome under honest multiple testing). Reported,
  cemetery updated.
- Any cell that fails Stage-B is appended to `data/cemetery.parquet` with its config
  (`sleeve_id = "_0DTE"`, frame-qualified `signal_id`).

## 15. Spec-correction budget

At most ONE pre-result spec correction, documented inline here with a timestamp,
before any Stage-B run. Beyond that, the design is immutable for this study.

- **2026-06-05 (pre-result, NON-design — found during resampler unit-testing,
  before any Stage-A/Stage-B verdict):** §3.1's stated 15m bars-per-session was
  corrected from 25 → **26** (390 RTH min / 15 = 26; the original "25" was an
  off-by-one count). This is an **arithmetic-typo correction of a derived figure**,
  not a design change — the frozen resample rule (`label="left"`, `closed="left"`,
  `origin="start"`, per-session, the agg map) is unchanged, and 26 is what that rule
  mechanically produces. It therefore **does NOT consume** the one design
  spec-correction budget. No design spec correction has been used.

## 16. Hard constraints

Options = ORATS only; `ORATS_BASE_URL` untouched; `ib_async` only; **no Claude
trailers** on commits; "advancement gate" terminology (never "ship rule" in code
paths that imply auto-promotion); deterministic seeds; **hermetic tests** (no
network — Stage-B/pricer tests mock the smile loader); 9/9 CI green; the **daily
trend-direction family stays closed** (this is intraday 0DTE). Survivors feed the
playbook only; nothing auto-advances.
