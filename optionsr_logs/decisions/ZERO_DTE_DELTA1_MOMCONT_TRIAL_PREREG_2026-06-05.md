# PRE-REGISTRATION — OUT-OF-SAMPLE confirmatory delta-1 trial: MomentumContinuation 15m/OPEN/long (2026-06-05)

**THIS FILE IS THE AUDIT ANCHOR. It is committed BEFORE any runner/engine code or
result exists — the git timestamp separation is the pre-registration proof.** Once
committed, the design below is frozen: no cells beyond A/B, no parameter sweeps, no
threshold changes, no widening. **At most ONE pre-result spec correction** is
permitted, documented inline (§9), before the real run. **A FAIL verdict is an
acceptable, reportable outcome — it CLOSES the MomCont-delta-1 family.**

- **Type:** THESIS / confirmatory **out-of-sample (OOS)** trial — the **third**
  campaign of the 0DTE track. Full AFML rigor (manual §5): honest N, DSR at the true
  trial count, pre-registered before any number is seen on the holdout.
- **Builds on study 2** (`ZERO_DTE_CONFLUENCE_STUDY_RESULTS_2026-06-05.md`, FAIL at
  Stage-A 0/320) whose **informational** delta-1 table flagged
  `MomentumContinuation@15m / OPEN / long` as the best post-hoc cell. That cell was
  selected from study-2's full grid on the discovery data — re-testing it there would
  be circular. **This trial tests it only on data disjoint from discovery.**
- **Mutates nothing:** no charter / LOCK / registry / `lock_manifest.txt`. A SURVIVE
  verdict does NOT auto-advance — advancement is a separate operator decision gated
  on the forward paper protocol (N≥30) **after** this OOS confirmation.
- **Origin:** operator 2026-06-04 — "pre-register the delta-1 MomentumContinuation
  15m-OPEN trial," following study 2's informational delta-1 table.

## 1. Selection-honesty framing (BINDING) — the discovery window is QUARANTINED

The candidate cell was chosen **post-hoc** from study 2's 320-cell grid + 27-cell
delta-1 near-miss table, all computed on **2024-06-03 → 2026-06-03**. Re-testing on
that window would mechanically reproduce the discovery numbers under a prereg stamp
(circular). Therefore:

- **The discovery window `2024-06-03 → 2026-06-03` is QUARANTINED** — strictly
  excluded from this trial. The runner **asserts in code that no bar with an ET date
  ≥ 2024-06-03 enters the OOS frames** (the assertion raises if violated; a hermetic
  test feeds a discovery-window row and asserts the raise).
- **The OOS holdout is SPY minute history strictly before 2024-06-03.** Because the
  holdout is disjoint from the data the cell was selected on, post-hoc selection on
  the quarantined window does **not** contaminate it. The binding DSR deflation count
  for THIS trial is its own pre-registered cell count, **N_trial3 = 2** (§7).
- The OOS window spans **multiple regimes** (incl. the 2018 vol spikes, the 2020
  COVID crash, and the **2022 bear**) that the 2024–2026 discovery window does not —
  **that is the point.** An edge that exists only in the discovery regime fails
  honestly here.

## 2. The frozen hypothesis — cells A and B (discovery numbers, reference ONLY)

Two cells, MomentumContinuation on **SPY 15m**, window **OPEN** (09:30–10:15 ET),
**LONG only**, differing only by hold. Discovery figures
(`confluence_stage_a_results.csv` + `confluence_delta1_nearmiss.csv`,
2024-06-03→2026-06-03, **reference only — NOT a target, NOT to be reproduced**):

| Cell | hold | discovery n | discovery Stage-A hit | discovery binom p | discovery delta-1 net Sharpe | discovery mean net/event |
|---|---|---:|---:|---:|---:|---:|
| **A** | **1 bar (15 min)** — the degenerate 5/10/15-nominal collapse | 159 | 0.6164 | 0.00208 | 2.111 | +2.14 bps |
| **B** | **4 bars (60 min)** | 159 | 0.6038 | 0.00546 | 1.606 | +2.32 bps |

The discovery hold-30 cell (binom p=0.077, not significant) is **EXCLUDED** — it is
NOT added here under any circumstance.

## 3. Frozen mechanics — ZERO changes, reuse engine commit `2b6cfc6` (merged to `main` via #112 / `51cbf34`)

- **Indicator:** canonical `MomentumContinuation` (volume gate `volume > SMA(volume,
  50)`, canonical daily defaults, no intraday preset) on SPY bars (real volume).
- **Frame:** SPY 1m → 15m via `optionsr.sims.zero_dte_study.confluence.resample_
  ohlcv_1m` (study-2 §3.1 rule, **same code**: per-session, bar-START labels, RTH
  `[09:30,16:00)` ET). Cell A hold = `FRAME_HOLDS["15m"][15] = 1` bar; cell B hold =
  `FRAME_HOLDS["15m"][60] = 4` bars.
- **Window / direction / event:** OPEN, LONG, M-family fire-bar convention from study
  2 (`build_confluence_events` event mechanics — fire ∧ in-window, exit = time-stop
  at the hold **or** level-invalidation = breach of the entry SPY bar's low, whichever
  first, clamped to session close).
- **Delta-1 expression (PURE delta-1 — NO options, NO I:SPX, ORATS untouched):** the
  SPY underlying signed close-to-close return over that exit, **net of a 1-tick
  round-trip** (`net = sign·(spy_exit − spy_entry)/spy_entry − 2·$0.01/spy_entry`),
  exactly `delta1_table`'s convention. Sharpe = `mean/std·√252` on per-event nets (the
  crude per-event annualisation from study 2, kept **IDENTICAL** for comparability and
  stated as such; it is a comparator, not a calendar Sharpe). The `build_confluence_
  events` I:SPX-spot columns are unused and are fed the SPY frames (a pure delta-1
  trial needs no index/option data); this is documented in the runner.
- **Directional hit-rate (criterion 2):** the **Stage-A** pure-time-stop directional
  hit-rate (`run_stage_a` `forward_returns` → mean(`r>0`), one-sided binomial), as in
  study 2 — distinct from the delta-1 net-of-cost hit-rate (which uses the
  level-invalidation exit). Both are reported per cell.

## 4. OOS data window (pinned)

- **Source:** Massive SPY 1m, `load_intraday("SPY","1m",source="auto")`, after
  backfilling the store **backward** (`scripts/zero_dte/backfill_massive_intraday.py`,
  resumable / skip-existing).
- **Window:** `[earliest-served SPY 1m , 2024-06-02]` — **disjoint from discovery**
  (discovery starts 2024-06-03). The **end is exact and design-binding** (the
  quarantine boundary): no bar with ET date ≥ 2024-06-03. The **start is
  data-determined** (the Massive plan floor), pinned by the backfill integrity report
  — NOT a tunable parameter (it is "as far back as the plan serves", not a choice).
  - **Preflight finding (2026-06-05):** the Massive plan serves SPY 1m from **~2017**
    (2016-and-earlier → HTTP 403 `NOT_AUTHORIZED` "plan doesn't include this data
    timeframe"; 2017-01-03 onward served).
  - **Backfill result (PINNED, data-determined — see §9):** the store now holds SPY 1m
    **2017-01-03 → 2026-06-03, 1,909,277 bars, dups=0** (RTH 919,476). **The OOS window
    is therefore `[2017-01-03 , 2024-05-31]`** — earliest served (2017-01-03) through
    the last RTH trading day before the quarantined discovery start (2024-06-03;
    2024-06-01/02 are a weekend). ~7.4 years across the 2018 vol spikes, the 2020 COVID
    crash, and the 2022 bear.
- **Integrity gate (must pass before the run):** the backfilled store reports
  `dups=0` and RTH session counts consistent with the NYSE calendar over the OOS span.

## 5. Pre-registered success criteria (per cell, all on the OOS window)

A cell **SURVIVES** iff ALL of:

1. **`n_events ≥ 30`** (else the cell is **UNDERPOWERED** — reported, **no verdict,
   no re-run, no window change**).
2. **One-sided binomial `p < 0.05`** on the Stage-A directional (long-side) hit-rate.
3. **Delta-1:** `mean_net_ret > 0` **AND** `net_sharpe > 1.0` **AND**
   `deflated_sharpe(net_returns, trial_count = 2, kurtosis_method="pearson") > 0.95`.

### Explicit exclusions (declared per the handoff)
- **No AUC gate** — this is a rule-based trial, nothing is trained.
- **No path-IC gate** — this is a *confirmatory directional* trial, not a screen
  (path-IC was study 2's screen; it is not re-applied here). path-IC may be reported
  informationally but is **never** a gate.

## 6. Kill rules (pre-registered)

- **SURVIVE (a cell passes all three §5 criteria):** the discretionary playbook
  (`docs/zero_dte/DISCRETIONARY_PLAYBOOK.md`) gains a **delta-1 MomentumContinuation
  appendix** with the honest label — *validated OOS as a **delta-1** expression; the
  0DTE-option-structure expression remains UNVALIDATED / failed (study 1 & 2)*. The
  binding **N≥30 forward paper protocol still precedes any advancement decision.**
  Nothing auto-advances.
- **FAIL (a cell fails any §5 criterion, or both cells underpowered/fail):** the cell
  is appended to `data/cemetery.parquet` (`sleeve_id="_0DTE"`, one row per cell), and
  the **MomCont-delta-1 family is CLOSED** — no further re-expressions of this
  hypothesis without **out-of-family** evidence. **A FAIL is a publishable answer.**

## 7. N_trial3 (the honest trial count)

- This trial pre-registers exactly **2 cells (A, B)**. **N_trial3 = 2** is the binding
  DSR deflation count: every cell's delta-1 DSR is `deflated_sharpe(net_returns,
  trial_count = 2, "pearson")` (the LOCK-025-D1 σ_SR-corrected lib DSR,
  `src/optionsr/lib/afml/dsr.py`). There is no Stage-A-style multiplicity here — the
  cells were chosen at study 2; this trial only confirms/refutes them OOS.
- The global `optionsr_logs/trial_manifest.json` is incremented **once** at trial
  close via `scripts/log_trial.py` (sole legal writer, not modified; +1 per completed
  campaign). The manifest commit carries the `X-Trial-Logged-By: log_trial.py`
  trailer. N_trial3=2 is the binding deflation count documented here and in the
  results.

## 8. Cemetery check — different family, not a re-litigation

`data/cemetery.parquet` holds **4 `_0DTE` rows**, ALL study 1's single-indicator
**`KdeSupportResistance` long OPTION-STRUCTURE** Stage-B FAILs (debit/credit
verticals). This trial is **MomentumContinuation**, a **pure delta-1** expression
(no options), on a **disjoint OOS window** — a different indicator, a different
instrument expression, and different data. It is **not** a re-litigation of those 4
rows and is **not** blocked by the cemetery.

## 9. Spec-correction budget

At most ONE pre-result spec correction, documented inline here with a timestamp,
before the real run. Beyond that, the design is immutable for this trial. (The
data-determined OOS window START is pinned from the backfill integrity report and is
a derived figure, **not** a design spec correction.)

- **2026-06-05 (data-determined fill-in, NON-design — NOT a spec correction):** §4's
  OOS window START was pinned to **2017-01-03** from the backfill integrity report
  (1,909,277 SPY 1m bars 2017-01-03→2026-06-03, dups=0). This is the realized
  "earliest-served" data bound (the Massive plan floor), pre-declared in §4/§9 as a
  derived figure — it is **not** a design choice and does **not** consume the one
  design spec-correction budget. No design spec-correction has been used.

## 10. Hard constraints

**Pure delta-1 — NO options pricing anywhere** (`ORATS_BASE_URL` untouched, ORATS
untouched, no smile, no pricer); **no cells beyond A/B; no parameter sweeps;**
`ib_async` only; **no Claude trailers** on commits; "advancement gate" terminology;
deterministic; **hermetic tests** (no network — golden delta-1 numbers, the
quarantine-assertion raise, the underpowered-cell path); 9/9 CI green. The daily
trend-direction family stays closed.
