# ZERO_DTE_NEARMISS_OOS — pre-registration (campaign #4 of the 0DTE track)

**Date (UTC):** 2026-06-08
**Branch:** `feat/nearmiss-oos-readjudication`
**Parent SHA:** `9ca646f` (PR #115 — PR-Validation-Recalibration / LOCK-027, merged)
**Run-order gate:** SATISFIED — LOCK-027 (`optionsr_logs/decisions/LOCK-027_validation_recalibration.md`)
is on `main` via #115. One campaign at a time.
**Trial manifest:** N = 3 → **4** (this campaign is +1 per LOCK-027 §6).
**N_trial4 (study-internal pre-registered cell count, DSR deflation count) = 10** (derived below, Task 0).
**Status of this document:** FROZEN on commit. THESIS work. Prereg-first. **FAIL is an
acceptable, reportable outcome.** This `.md` is committed BEFORE any OOS runner code
exists (git-order proof).

---

## 1 — Why, and the selection-honesty framing (BINDING)

The 2026-06-07 validation audit (`optionsr_logs/audits/VALIDATION_FALSE_NEGATIVE_AUDIT_2026-06-07.md`,
Finding 2) found the all-bars path-IC ≥ 0.04 screen vetoed 12 of the 13 cells that
survived FULL-GRID Bonferroni across 0DTE studies 1–2 — potential false negatives.
LOCK-027 §1 **demoted that screen to a reported diagnostic**. This campaign asks
whether the IC-screen-killed cells carry a real, *out-of-sample* directional edge in
their tradeable **delta-1 SPY** expression.

**Quarantine (the #113 precedent).** Those cells were selected on the discovery
window **2024-06-03 → 2026-06-03**, which is therefore **QUARANTINED**: re-testing on
discovery data under new gates would be gate-shopping with a prereg stamp (the #113
lesson). This campaign tests the backlog **ONLY** on disjoint history:
**SPY 1m, 2017-01-03 → 2024-05-31** (ET date `< 2024-06-03`), already in the Massive
store (919,476 RTH 1m bars verified: min 2017-01-03 09:30 ET, max 2026-06-03 15:59 ET;
the OOS slice is the pre-quarantine portion), integrity-verified by #113.

**FAIL is honest.** Per the #113 lesson, a FAIL here may mean "regime-local edge"
(the discovery-window edge did not generalise) — a recordable outcome, not a grievance.
**If all cells FAIL, the audit's false-negative hypothesis is itself refuted for this
backlog, and the systematic track's screens are vindicated.** That is a publishable
answer.

---

## 2 — Task 0: the frozen backlog (mechanical rule, no discretion)

From the SAVED discovery CSVs the backlog is derived with this EXACT rule:

> include cell iff **all** of:
> - one-sided binomial p **vs 0.5, as recorded** (`binom_p` column) `< 0.05 / grid_size`
>   (`grid_size = 840` for `stage_a_results.csv`; `320` for `confluence_stage_a_results.csv`);
> - recorded `path_ic < 0.04` (i.e. killed solely by the demoted IC arm);
> - family **not CLOSED** — exclude `MomentumContinuation` delta-1 (#113, family CLOSED);
> - window **≠ POWER** (structurally handicapped per audit Finding 4).

Bonferroni thresholds: `0.05/840 = 5.952e-05`; `0.05/320 = 1.5625e-04`. The recorded
`binom_p` is confirmed to be the one-sided "greater" binomial vs 0.5 (recomputed from
`round(hit_rate·n)` successes; matches the column for all 10 cells). The two source
CSVs have exactly 840 and 320 rows (= the grids). **N_trial4 = the derived count = 10.**
No additions, no substitutions. The frozen list:

### Single-indicator cells — source `stage_a_results.csv` (discovery: I:SPX 5m, grid 840)

| # | cell (indicator / dir / window / hold) | n | hit | path_ic | binom_p (vs 0.5) |
|---|----------------------------------------|---|-----|---------|------------------|
| 1 | EmaFibStack / long / MIDDAY / h30 | 952 | 0.5830 | 0.0261 | 1.702e-07 |
| 2 | EmaFibStack / long / MIDDAY / h60 | 952 | 0.5914 | 0.0258 | 9.433e-09 |
| 3 | KdeSupportResistance / long / OPEN / h30 | 180 | 0.6722 | −0.0144 | 2.217e-06 |
| 4 | GannSwing / long / MIDDAY / h60 | 1627 | 0.5519 | 0.0197 | 1.533e-05 |
| 5 | ChandeAdaptiveDonchian / long / OPEN / h15 | 1047 | 0.5683 | 0.0306 | 5.541e-06 |
| 6 | ChandeAdaptiveDonchian / long / MIDDAY / h30 | 2820 | 0.5383 | 0.0139 | 2.555e-05 |
| 7 | ChandeAdaptiveDonchian / long / MIDDAY / h60 | 2820 | 0.5408 | 0.0141 | 7.996e-06 |
| 8 | MaLines / long / MIDDAY / h60 | 946 | 0.5835 | 0.0133 | 1.561e-07 |

### Confluence cells — source `confluence_stage_a_results.csv` (discovery: SPY 3m, grid 320)

| # | cell (family@frame / dir / window / hold) | n | hit | path_ic | binom_p (vs 0.5) |
|---|-------------------------------------------|---|-----|---------|------------------|
| 9 | C1_confluence@3m / long / MIDDAY / h60 | 1410 | 0.5681 | 0.0120 | 1.752e-07 |
| 10 | C2_mtf@3m / long / MIDDAY / h60 (= "C2-votes@3m") | 1000 | 0.5760 | 0.0120 | 8.601e-07 |

All 10 cells are **long**. The handoff's named examples (EmaFibStack/MIDDAY/h60,
MaLines/MIDDAY/h60, KdeSupportResistance/OPEN/h30, C2-votes@3m/MIDDAY/h60) are all
present; the RULE — not the example list — governs.

### Reference: discovery stats recomputed under the LOCK-027 drift null (HONEST disclosure)

Per the handoff, each cell's discovery binomial is recomputed against the LOCK-027 §1a
in-window drift null (`P(fwd>0)` over the same `(frame, window, hold)` population) and
the cluster-robust Newey-West `t`. **Several weaken materially** — recorded here so the
OOS test is read against an honest baseline, NOT to re-adjudicate discovery:

| cell | drift_null | binom_p (drift-null) | binom_p (vs 0.5) | mean_net_bps | t_stat (HAC) |
|------|-----------|----------------------|------------------|--------------|--------------|
| EmaFibStack/MIDDAY/h30 | 0.5248 | 1.78e-04 | 1.70e-07 | 1.119 | 2.204 |
| EmaFibStack/MIDDAY/h60 | 0.5343 | 2.21e-04 | 9.43e-09 | 1.871 | 2.111 |
| KdeSupportResistance/OPEN/h30 | 0.5343 | 1.17e-04 | 2.22e-06 | 9.613 | 2.877 |
| GannSwing/MIDDAY/h60 | 0.5343 | **7.99e-02** | 1.53e-05 | 1.413 | 1.799 |
| ChandeAdaptiveDonchian/OPEN/h15 | 0.5356 | 1.82e-02 | 5.54e-06 | 0.650 | 0.992 |
| ChandeAdaptiveDonchian/MIDDAY/h30 | 0.5248 | **7.86e-02** | 2.56e-05 | 1.076 | 1.441 |
| ChandeAdaptiveDonchian/MIDDAY/h60 | 0.5343 | **2.50e-01** | 8.00e-06 | 1.294 | 1.121 |
| MaLines/MIDDAY/h60 | 0.5343 | 1.30e-03 | 1.56e-07 | 1.374 | 1.615 |
| C1_confluence@3m/MIDDAY/h60 | 0.5349 | 6.69e-03 | 1.75e-07 | 0.707 | 0.647 |
| C2_mtf@3m/MIDDAY/h60 | 0.5349 | 4.97e-03 | 8.60e-07 | 0.282 | 0.274 |

(Bold = already fails the one-sided drift-null binomial at α=0.05 on **discovery** data.
This reference is computed on the QUARANTINED discovery data for honesty only; it has
**no** bearing on the OOS verdict. The recomputed `binom_p (vs 0.5)` reproduces the
recorded CSV column exactly — confirming correct cell identification.)

---

## 3 — Cemetery check (CLAUDE.md requirement) + disclosures

`data/cemetery.parquet` was checked before pre-registering. **None of the 10 cells is
in the cemetery.** Adjacent dead hypotheses, disclosed:

- `0dte_KdeSupportResistance_long_OPEN_{5,60}_{debit,credit}_vertical` — four **option-
  structure** Stage-B cells from study #110, retired (net Sharpe < 1 / DSR ≈ 0 at
  N_study=844). My cell #3 is `KdeSupportResistance/long/OPEN/**h30**` as a **delta-1**
  expression — a distinct hold and a distinct (non-option) expression; not the buried cells.
- `0dte_delta1_MomentumContinuation_15m_OPEN_long_cell{A,B}` — the #113 OOS FAILs;
  MomentumContinuation delta-1 is CLOSED and is excluded by the Task-0 rule.

**Expression disclosure (HONEST).** Single-indicator cells (1–8) were discovered on
**I:SPX 5m** (study #1, `run_signal_study.py`). I:SPX is unavailable pre-2024, so the
OOS test reconstructs the *identical, price-based* signal on **SPY 5m** and trades the
**delta-1 SPY** expression. All eight are price-structure indicators (EMA/MA stacks,
Donchian, Gann swings, KDE S/R) with **no volume dependence**, so the SPY reconstruction
is faithful (unlike volume-gated MomentumContinuation, which is the reason #112/#113 moved
to SPY). Confluence cells (9–10) were discovered on **SPY 3m** and reconstruct on SPY 3m
(C2 uses 15m HTF agreement). This is the campaign's stated mandate: the delta-1 SPY
expression is the tradeable target; discovery-engine stats are reference only.

---

## 4 — OOS engine (FROZEN), declared exclusions, and reuse

The OOS engine **reuses the #113 pattern verbatim** (`optionsr.sims.zero_dte_study`):
`resample_ohlcv_1m`, `to_indexed`, `build_frame_triggers`, `build_confluence_events`,
`run_stage_a`, and the canonical verdict primitives in `optionsr.lib.afml.gates`
(LOCK-027 §7 — no module outside `lib/afml/` hand-rolls a verdict; the screen/ship
thresholds 0.95 / 0.04 / 0.55 live only in `gates.py`).

**Frozen reconstruction (no discretion, no sweeps):**
- Load SPY 1m (`load_intraday("SPY","1m",source="auto",rth_only=True)`); keep
  `et_date < 2024-06-03`. **Code asserts** (via `oos_trial.assert_oos_only`,
  `QUARANTINE_START = 2024-06-03`) that no bar ≥ the quarantine start enters any frame.
- Resample per session to the discovery frames: **5m** for cells 1–8, **3m** for cells
  9–10; **15m** is also built (C2's HTF agreement, `HTF="15m"`). `FRAME_HOLDS` maps the
  nominal hold minutes to bars per frame (frozen in `confluence.py`).
- Single-indicator cells use `family="I"` (generic single named indicator); confluence
  cells use `family ∈ {C1, C2}` with `K_CONFLUENCE=5` (frozen). Events are built by
  `build_confluence_events`, with the **SPY frame passed as the I:SPX argument** (pure
  delta-1: I:SPX spot columns are unused; all events are "fresh" so the §1 staleness
  guard is a no-op). POWER last-bar exclusion / half-day tagging are inherited (no POWER
  cells in the backlog).
- Entry = fire bar CLOSE in the window; exit = level-invalidation breach (entry bar's
  opposite extreme) **or** the hold-tier time-stop, whichever first, clamped to the
  session close (0DTE — no overnight).
- **net** (per event, long convention `sgn=+1`): `net = sgn·(exit−entry)/entry −
  2·tick/entry`, `tick = $0.01` ($0.02 round-trip). BOTH columns reported:
  `net_engine` (exit at breach-bar CLOSE) and `net_stopfill` (true stop-level fill =
  `min(low_i, open_j)` long on the breach bar). **All gates evaluate `net_stopfill`**
  (the conservative column, LOCK-027 §4).
- Sharpe is annualized **√(events/yr)** on the cell's own event series (LOCK-027 §3);
  `sharpe_legacy252` kept for comparability.

**Declared exclusions (pre-registered):**
- **No AUC, no path-IC gate.** Triggers are rule-based (constant/low-variance edge at
  fire bars) ⇒ AUC/path-IC are N/A-by-design (LOCK-027 §2); the all-bars path-IC ≥ 0.04
  arm is the demoted false-negative mechanism (LOCK-027 §1). `path_ic` is reported as a
  diagnostic only.
- **No options pricing** (ORATS untouched; `ORATS_BASE_URL` untouched). **No I:SPX**
  (unavailable pre-2024). Delta-1 SPY expression ONLY.
- **No parameter sweeps, no new indicators, no grid widening.** `ib_async` only.

---

## 5 — Pre-registered success criteria (per cell, OOS window ONLY)

All thresholds are the LOCK-027 canonical constants in `optionsr.lib.afml.gates`
(`STAGE_A_MIN_EVENTS=30`, `BINOM_ALPHA=0.05`, `STAGE_A_MIN_TSTAT=2.0`, `BH_FDR_Q=0.10`,
`SHIP_SHARPE_MIN=1.0`, `SHIP_DSR_MIN=0.95`). Per-cell metrics on OOS SPY:

1. **Power floor:** `n_events ≥ 30`. Else **UNDERPOWERED** (reported; **no verdict, no
   cemetery**).
2. **Direction (drift-null binomial):** one-sided binomial `p < 0.05` of the directional
   hit-rate vs the **OOS in-window drift null** `P(fwd>0)` over the same
   `(frame, window, hold)` population (LOCK-027 §1a; computed by `run_stage_a` on the OOS
   frame → `binom_p`). [`crit_binom`]
3. **Economic effect:** `mean(net_stopfill) > 0` **AND** cluster-robust `t ≥ 2`
   (Newey-West HAC, Bartlett kernel, lag = `max_overlapping_holds`; LOCK-027 §1b),
   evaluated on the per-event `net_stopfill` series. [`crit_economic`]
4. **Family-wise discovery control:** Benjamini-Hochberg FDR at `q = 0.10` applied to the
   **drift-null binomial p-values across the N_trial4 = 10 cells** (LOCK-027 §1c); the
   cell's p survives BH. [`crit_bh`]
5. **Live-advancement economics (powered only):** honest `net_sharpe > 1.0` **AND**
   `deflated_sharpe(net_stopfill, trial_count = N_trial4 = 10, "pearson") > 0.95`.
   Evaluable **only if** `n_events ≥ minBTL` where `minBTL =
   false_strategy_min_backtest_length(n_trials=10, target_annual_sharpe=1.0,
   periods_per_year = events/yr)`. [`crit_advance`]

### Verdict taxonomy (frozen decision logic)

Let `stage_a_confirmed := crit_binom ∧ crit_economic ∧ crit_bh`.

- `n_events < 30` ⇒ **UNDERPOWERED** — reported, no verdict, no cemetery.
- `¬ stage_a_confirmed` (n≥30) ⇒ **FAIL** — cemetery row.
- `stage_a_confirmed ∧ n_events < minBTL` ⇒ **STAGE-A-CONFIRMED / UNDERPOWERED-FOR-ADVANCEMENT**
  — a real category: the OOS directional edge is confirmed but the sample cannot support
  the live-grade DSR/Sharpe bar. It **advances to the paper protocol, not to live**; **no
  cemetery row**.
- `stage_a_confirmed ∧ n_events ≥ minBTL ∧ crit_advance` ⇒ **SURVIVE**.
- `stage_a_confirmed ∧ n_events ≥ minBTL ∧ ¬ crit_advance` ⇒ **FAIL** — cemetery row
  (powered and direction-confirmed OOS, but fails the live-advancement economics).

**SURVIVE** ⇒ the cell joins the playbook as a validated OOS delta-1 expression and must
then clear the **N ≥ 50 Wilson paper protocol** (LOCK-027 §5: kill iff the one-sided
Wilson-80% upper bound of hit-rate < 0.55 at N=50 and N=100, one-shot; cum-net < 0 at
N=100) **before any advancement decision**. No live advancement is proposed by this
campaign.

**FAIL** ⇒ a cemetery row for that cell; the IC-screen-false-negative question is
**CLOSED with evidence** for it.

---

## 6 — Accounting, kill rules, and the spec-correction budget

- **Trial manifest:** +1 (N: 3 → 4) via `scripts/log_trial.py --increment`, committed with
  the `X-Trial-Logged-By: log_trial.py` trailer (LOCK-011). One increment per campaign
  (LOCK-027 §6).
- **DSR deflation count:** N_trial4 = **10** (the study-internal pre-registered cell
  count), passed as `trial_count` to every `deflated_sharpe` call (LOCK-027 §6).
- **BH-FDR family:** the **10** cells of this campaign (criterion 4).
- **Cemetery:** one row per FAIL cell (`triggering_detector = "run_nearmiss_oos.py"`,
  schema `cemetery_entry.v1`). UNDERPOWERED and STAGE-A-CONFIRMED-UFA cells are **never**
  cemeteried (LOCK-027 §2).
- **One pre-result spec-correction budget:** at most **one** correction to this
  specification is permitted, and only **before** any OOS result is observed, recorded in
  the amendment log below with a UTC timestamp and rationale. After the first OOS result
  is computed, this spec is immutable.

### Amendment log
(none)

---

## 7 — "Done means"

Prereg committed before runner (git-order proof); backlog derived by the frozen rule at
honest N_trial4 = 10; hermetic OOS runner reusing the #113 pattern with the code-level
quarantine assertion; per-cell verdicts recorded either way; results CSV under
`optionsr_logs/zero_dte_study/`; a results decision record; cemetery rows on FAIL; trial
manifest +1; PROGRESS / MASTER_LOG updated; PR vs `main`, 9/9 CI green; awaiting operator
review.

---

*Origin: operator 2026-06-07 false-negative audit directive; audit Finding 2 (12/13
familywise-significant cells killed solely by the all-bars IC screen, never
Stage-B-adjudicated). Handoff: `optionsr_logs/handoffs/PR-NearMiss-OOS-Readjudication_Lead_prompt.md`.*
