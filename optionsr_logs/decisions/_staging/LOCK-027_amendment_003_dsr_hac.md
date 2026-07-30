# LOCK-027 amendment 003: gate power, **the DSR leg on the SAME HAC basis**

> **Status:** STAGED FOR RATIFICATION — ratification completes on the
> operator-directed squash-merge, which moves this file out of `_staging/`
> into `optionsr_logs/decisions/` and appends its sha256 to
> `optionsr_logs/decisions/lock_manifest.txt` **in the same commit**
> (LOCK-049 D1.5). Nothing in `_staging/` is in force. The decisions root and
> the manifest are operator-only for every quant (LOCK-040 §D4) and for every
> Lead identity (LOCK-040 amendment 003 §A1/§A2); the implementing branch
> touches neither.
>
> **Amends:** LOCK-027 (validation-stack recalibration) as already amended by
> **amendment 001** (RATIFIED 2026-07-30, PR #313). Specifically it
> SUPERSEDES am-001 **D1.4's "no change to `dsr.py`"** clause and DISCHARGES
> the **REQUIRED FOLLOW-UP** named in am-001 **§3a** ("the DSR-HAC repair …
> until it is ratified, no campaign adjudication may treat the DSR leg as
> calibrated"). It does NOT amend LOCK-027 §7: no pre-registered constant
> moves and **no new constant exists to move** (§4 below is the discharge).
> **Interacts with, does not amend:** LOCK-035 am-002 (the `sigma_SR` units
> contract and `SIGMA_SR_BASIS_NOTE` disclosure — D1.8 below keeps both
> coherent), LOCK-018/LOCK-025 (the promotion gate's realized-series DSR is
> OUT of scope, D1.8(c)), LOCK-052 D4.2/D4.5 (this record changes a
> STATISTIC, no config parameter; the four-metric conjunction itself remains
> UNDER REVIEW and nothing here resolves it).
>
> **Clause numbering.** am-001's operative clauses are D1.1–D1.5 (D1 = SIZE).
> This record CONTINUES that sequence as **D1.6–D1.10**: it is the second
> half of the same SIZE repair, applied to the second economics leg. The
> parent redraft's D2 (MULTIPLICITY) and D3 (SPAN) remain deliberately
> untouched and unratified.
>
> **Number provenance.** `lock_manifest.txt` pins `LOCK-027_amendment_001`;
> no `LOCK-027_amendment_002` exists anywhere in the repo — four-probe
> negative run 2026-07-30: (1) `ls optionsr_logs/decisions/LOCK-027_amendment_002*`
> empty, (2) `find . -name "LOCK-027_amendment_002*"` empty, (3) the parent
> dirs `decisions/` and `_staging/` exist and were listed in full, (4)
> `grep -RHn "LOCK-027_amendment_002\|LOCK-027 am-002"` over `src/ tests/
> scripts/ docs/ optionsr_logs/` empty. This record is numbered **003** by
> the operator's commissioning directive; **002 is left reserved to the
> operator.**
>
> **Drafted:** 2026-07-30. **Implementation:** branch `feat/gate-dsr-hac`,
> cut from local `main` at **305a382**. Every number below was measured by
> the author against the REAL gate (`gates.delta1_oos_verdict` /
> `gates.stage_b_gate`) on that branch, with the BEFORE column measured
> against `main` **305a382** itself (the base tree re-extracted via
> `git archive` for the BEFORE runs, and the BEFORE panel re-run and verified
> cell-identical before any code was edited).
>
> **Research loop status at drafting:** HARD-PAUSED
> (`optionsr_logs/research/KILL` present, untouched). Nothing here resumes it.

---

## §1 — The defect, measured

am-001 D1.4 handed `dsr.deflated_sharpe` the calendar-day-aggregated series
and said "no change to `dsr.py`". The daily series of a multi-day-hold
campaign is daily but **not independent** — consecutive rows share open
holds — and `deflated_sharpe` still computed `observed_sr = mean/std(ddof=1)`
with a `(T − 1)` variance denominator, both of which assume iid rows. am-001
§3a measured the consequence and named this record as the REQUIRED follow-up
before any adjudication treats the DSR leg as calibrated.

**Measured, driving the REAL `gates.delta1_oos_verdict` on PURE NOISE** —
true annualized Sharpe exactly 0 by construction — 251 business days
(the 365-calendar-day OOS window), 400 draws, seed 20260728, `n_trials = 1`,
`binom_p` held passing at 1e-6, panel generator documented in §7. The column
is the **DSR-leg pass rate**, `P(dsr > SHIP_DSR_MIN = 0.95)` on noise. A
correctly calibrated leg passes ≈ 0.05: at `n_trials = 1` the DSR is the
plain PSR `Φ(z)` with null `z ~ N(0,1)`, so
`P(Φ(z) > 0.95) = P(z > 1.6449) = 0.05` exactly.

| case | DSR-leg pass BEFORE | calibrated target |
|---|---:|---:|
| iid, 1 event/day, 1-day hold | 0.0725 | 0.05 |
| 20/day, ρ=0.0, 1-day | 0.0475 | 0.05 |
| 20/day, ρ=0.6, 1-day | 0.0850 | 0.05 |
| **20/day, ρ=0.6, 3–7-day holds** | **0.2275** | 0.05 |
| **20/day, ρ=0.7, 3–7-day holds** | **0.2275** | 0.05 |
| 20/day, ρ=0.6, 5-day | 0.2675 | 0.05 |
| 20/day, ρ=0.6, 10-day | 0.3300 | 0.05 |
| 20/day, ρ=0.6, 21-day | 0.4000 | 0.05 |
| **SPARSE 1/day, 3–7-day holds** | **0.2475** | 0.05 |
| **SPARSE 1/day, 5-day** | **0.2650** | 0.05 |

Two facts to read off:

1. **The sparse rows are the fund's own 44/48 archived-campaign geometry**
   (am-001 §3a: ~1 event/session, multi-day holds). On them the DSR leg —
   the leg am-001 left un-HAC'd — passes pure noise **24.75–26.5 %**, which
   reproduces §3a's "~23–27 %". D1.1's calendar aggregation is a cardinality
   no-op there; the defect is PERSISTENCE across days, not same-day
   concurrency, and only the variance term can price it.
2. **The BEFORE column is bandwidth-independent.** The pre-003 DSR never
   reads `h_max`; measured at declared `H = 7` the 3–7d rows repeat
   0.2275 / 0.2275 / 0.2475 exactly. There was no pre-registration a campaign
   could declare to fix this leg.

---

## D1.6 — Both economics legs read ONE statistic on ONE basis

**D1.6(a)** `gates.stage_b_gate` and `gates.delta1_oos_verdict` SHALL forward
the D1.2/D1.3 Bartlett bandwidth `L = 2 · H_max` into
`dsr.deflated_sharpe(hac_lag=L)`. On that basis the DSR's observed Sharpe is

```
observed_sr = mean(daily) / sqrt(LRV_L)
```

with `LRV_L` the Newey-West (1987) Bartlett long-run variance of the daily
series at bandwidth `L` — **the SAME estimator the am-001 Sharpe leg
annualizes by**, so identically

```
observed_sr == net_sharpe / sqrt(trade_dates_per_year)
```

The identity is exact, not approximate, and is test-pinned to 1e-12
(`tests/afml/test_gates.py::TestAmendment003DsrHac::test_dsr_observed_sr_is_the_sharpe_legs_statistic_in_per_date_units`).
The DSR now deflates the very statistic the Sharpe leg thresholds, in
per-trade-date units.

**D1.6(b) — one estimator, one home.** The Bartlett long-run variance is
EXTRACTED from the body of `gates.newey_west_tstat` into
`optionsr.lib.afml.hac.bartlett_long_run_variance` — byte-identical numerics
(population `gamma0`, weights `1 − ℓ/(L+1)`, bandwidth clipped to `n − 1`,
non-positive-sum fallback to `gamma0`), proven by a verbatim-reference test
(`tests/afml/test_hac.py::TestExtractionMovedNothing`). `gates` and `dsr`
both import it; nothing is reimplemented, and `dsr` cannot import `gates`
(that direction would be circular), which is why the shared primitive lives
below both. No constant lives in `hac.py`.

**D1.6(c) — `T` counts distinct trade dates.** Already true since am-001
D1.4 (the gate hands the DSR the aggregated series), now test-pinned
directly: the gate DSR equals an independent recomputation on the
calendar-day series and does NOT equal the same recomputation on the
per-event series
(`test_dsr_consumes_the_daily_series_with_T_equal_trade_dates`).

## D1.7 — The PSR/DSR variance under HAC, derived

Bailey & López de Prado's PSR standardizes the observed Sharpe by the
Mertens (2002) estimator variance — BLdP (2014) eq. 9, as implemented in
`dsr.py` verbatim:

```
Var[SR_hat] = (1 − γ3·SR + ((γ4 − 1)/4)·SR²) / (T − 1)        (iid rows)
DSR         = Φ( (SR_hat − E[max SR_N]) / sqrt(Var[SR_hat]) )
```

Under serial dependence that expression understates `Var[SR_hat]` because
`Var[mean] = LRV/T`, not `γ0/T`. Two repairs are first-order equivalent under
the null:

* **(i) effective sample size:** keep `SR_hat = mean/std` and replace `T`
  with `T_eff = T · γ0 / LRV` (inflate the variance by `q = LRV/γ0`);
* **(ii) HAC standardization (CHOSEN):** replace the statistic itself with
  `SR_hac = mean / sqrt(LRV)` and keep eq. 9's form, evaluated at `SR_hac`
  with the **daily** series' `γ3`/`γ4` and the trade-date `T`.

They coincide to first order under the null: `z_(i) = mean·sqrt(T−1)/(std·sqrt(q))`
and `z_(ii) = mean·sqrt(T−1)/sqrt(LRV)` differ only by `std²(ddof=1)` vs
`γ0` — a `sqrt(T/(T−1))` factor. **(ii) is ratified**, for two reasons:

1. **Exact null size where it matters.** `SR_hac = t_NW / sqrt(T)`, and
   `t_NW` is asymptotically `N(0,1)` under the true-Sharpe-0 null by
   Newey-West consistency, so `Var[SR_hac] → 1/T` **exactly at SR = 0** with
   no change to the `(T − 1)` denominator — the dependence correction lives
   inside the statistic, not bolted onto the variance. Every `γ3`/`γ4`
   correction term in eq. 9 carries a factor of `SR`, so at the null — the
   case that sizes the gate — the retained Mertens form is asymptotically
   exact. Away from the null it is the same first-order delta-method
   approximation BLdP/Mertens make under iid, now approximating the
   sampling covariance of `(mean, LRV_hat)` by the iid `(mean, σ²_hat)`
   analogue. **That non-null approximation is stated here so it cannot be
   claimed as exact**; §2 measures its size consequences and finds them
   bounded by the same bandwidth-noise band as the Sharpe leg's.
2. **No new estimated quantity on the verdict.** (i) would put a fitted
   `q_hat` on every record; (ii) reuses the Sharpe leg's own statistic and
   estimator unchanged. One statistic, one basis, one home.

**The implied bar, arithmetic shown.** At `n_trials = 1` on a full one-year
daily series (`T ≈ 251`, `trade_dates_per_year ≈ 252`), `DSR > 0.95` ⇔
`SR_hac > 1.6449 · sr_std ≈ 1.6449/sqrt(250)` per trade date ⇔ annualized
HAC Sharpe `> 1.6449 · sqrt(252/250) ≈ 1.65`. The DSR leg is therefore now a
**~Sharpe-1.65 bar at one year** — strictly tighter than
`SHIP_SHARPE_MIN = 1.0` — which is why, in §2, the joint SURVIVE rate at the
365-day window collapses onto the DSR-leg rate. The DSR leg has gone from
the rubber stamp (§1) to the binding false-positive control.

## D1.8 — `trial_sharpes` plumbing, the units contract, and the disclosure

**D1.8(a)** The `trial_sharpes` / `n_study` plumbing of LOCK-035 am-002 D4 is
PRESERVED verbatim: both gate legs still forward the three `None`-defaulted
parameters, `CampaignResult` still carries them as data, nothing populates
them, and `sigma_SR` still falls back to `sr_std` (now in the HAC basis'
units, automatically coherent because `sr_std` is derived from the same
eq.-9 variance).

**D1.8(b) — fail-closed on the unreconciled combination.** The am-002 D1
units contract defines `trial_sharpes` in PER-EVENT `mean/std` units. That
unit **cannot be reconciled against a per-trade-date HAC `observed_sr`**, so
`deflated_sharpe` now RAISES when `hac_lag` and `trial_sharpes` are both
supplied — a future populator that reaches a gate leg without a ratified
daily-HAC pool basis fails CLOSED instead of being priced in the wrong
units (test-pinned:
`test_trial_sharpes_through_the_gate_now_fails_closed`). The am-002 D4
activating amendment must settle the empirical pool's basis (per-trade-date
HAC, leg matching, raw-vs-K_eff) before the combination can exist. This
tightens am-002; it relaxes nothing.

**D1.8(c) — scope of the basis, per am-002 D5.3 call-site classification.**
`hac_lag=None` (the default) is the pre-amendment iid basis, byte-identical —
pinned against the am-002 golden values
(`deflated_sharpe(_series_with_sr(0.12), trial_count=40) == 0.7200315203947963`
to 1e-12). The out-of-scope callers stay on it deliberately:
`promotion/gate.py:200` (LOCK-018 surface, deflates a REALIZED paper/live
series — ruled out of R9(a) scope by am-002 D2, and out of this record's
scope for the same reason; repairing it is a LOCK-018/LOCK-025 amendment),
`pipeline/ship_metrics.py:267` and `replication.py:706` (report-only
diagnostics). Every DSR-emitting surface keeps rendering
`SIGMA_SR_BASIS_NOTE`, whose text now NAMES the daily-HAC basis while
keeping the am-002 D2 disclosure intact: `sigma_SR` remains
estimation-noise, the hurdle remains a LOWER bound, the published DSR
remains an UPPER bound. The memo snapshot re-pin is the only report-surface
diff (§5).

## D1.9 — UNDERPOWERED routing: verified unchanged

The D1.4(a)/(b)/(c) routing is untouched: `< 30` distinct trade dates (or
`< 30` events, or `n < minBTL`) still routes UNDERPOWERED — reported, no
FAIL, no cemetery — and the DSR is still NaN'd rather than computed there.
Verified coherent under the new basis by re-running the existing routing
tests plus a dedicated am-003 pin
(`test_under_30_trade_dates_still_underpowered_never_fail`); the `--cliff`
probe of the power harness is **byte-identical** BEFORE/AFTER (a calendar
refusal reads no return series). PARK/re-proposal semantics (D1.4(c)) are
unmodified.

## D1.10 — No constant moves, and none introduced

No literal in `gates.py`'s pre-registered block changes value: `SHIP_AUC_MIN`
0.55, `SHIP_PATH_IC_MIN` 0.04, `SHIP_DSR_MIN` 0.95, `SHIP_SHARPE_MIN` 1.0,
`STAGE_A_MIN_EVENTS` 30, `STAGE_A_MIN_EFFECT_BPS` 1.0, `STAGE_A_MIN_TSTAT`
2.0, `BH_FDR_Q` 0.10, `BINOM_ALPHA` 0.05, `TRADING_DAYS_YEAR` 252.0 — all
ten still asserted in `tests/afml/test_gates.py::TestD1MovesNoShipConstant`.
`DEFAULT_H_MAX_TRADING_DAYS = 21` is unchanged and its minimax table stands.
**This amendment introduces NO new numeric value anywhere**: the DSR's
bandwidth is the D1.2/D1.3 `L` the campaign already pre-registers, the `T ≥
30` refusal reuses `STAGE_A_MIN_EVENTS`, and the calibration target (0.05 on
noise) is a consequence of `SHIP_DSR_MIN = 0.95`, not a parameter. LOCK-027
§7 and LOCK-052 D4.2 are satisfied vacuously — there is no empirical
constant to home in config because none exists. Per LOCK-040 §D6.1 the
numeric CHOICES in this record (none beyond the formula itself) are
proposals; the operator ratifies the formula at merge.

---

## §2 — BEFORE / AFTER, both legs, at the fund's own geometries

Same generator, same seed 20260728, same 400 draws, same 251 business days,
`n_trials = 1`, `binom_p` passing. BEFORE = `main` 305a382; AFTER =
`feat/gate-dsr-hac`. "AFTER (default)" is `H_max = 21` (`L = 42`) — what a
campaign that declares nothing runs at; "AFTER (declared)" pre-registers the
row's true horizon (`H = 1 / 7 / 5 / 10 / 21` respectively). The BEFORE
DSR-leg column is bandwidth-independent (§1 fact 2).

### DSR-leg pass rate on pure noise (`P(dsr > 0.95)`; calibrated = 0.05)

| case | BEFORE | AFTER (default H=21) | AFTER (declared) |
|---|---:|---:|---:|
| iid, 1/day, 1-day | 0.0725 | 0.102 | 0.075 |
| 20/day, ρ=0.0, 1-day | 0.0475 | 0.080 | 0.048 |
| 20/day, ρ=0.6, 1-day | 0.0850 | 0.113 | 0.077 |
| **20/day, ρ=0.6, 3–7d** | **0.2275** | **0.075** | **0.062** |
| **20/day, ρ=0.7, 3–7d** | **0.2275** | **0.077** | **0.065** |
| 20/day, ρ=0.6, 5-day | 0.2675 | 0.122 | 0.110 |
| 20/day, ρ=0.6, 10-day | 0.3300 | 0.125 | 0.117 |
| 20/day, ρ=0.6, 21-day | 0.4000 | 0.145 | 0.145 |
| **SPARSE 1/day, 3–7d** | **0.2475** | **0.107** | **0.102** |
| SPARSE 1/day, 5-day | 0.2650 | 0.125 | 0.105 |

### Joint delta-1 SURVIVE rate on pure noise (the number the operator watches)

| case | BEFORE | AFTER (default H=21) | AFTER (declared) |
|---|---:|---:|---:|
| iid, 1/day, 1-day | 0.0725 | 0.102 | 0.075 |
| 20/day, ρ=0.0, 1-day | 0.0475 | 0.080 | 0.048 |
| 20/day, ρ=0.6, 1-day | 0.0850 | 0.113 | 0.077 |
| **20/day, ρ=0.6, 3–7d** | **0.1950** | **0.075** | **0.062** |
| **20/day, ρ=0.7, 3–7d** | **0.1975** | **0.077** | **0.065** |
| 20/day, ρ=0.6, 5-day | 0.2150 | 0.122 | 0.110 |
| 20/day, ρ=0.6, 10-day | 0.2350 | 0.125 | 0.117 |
| 20/day, ρ=0.6, 21-day | 0.2475 | 0.145 | 0.145 |
| **SPARSE 1/day, 3–7d** | **0.2100** | **0.107** | **0.102** |
| SPARSE 1/day, 5-day | 0.2250 | 0.125 | 0.105 |

**The Sharpe-leg column is byte-unchanged in every cell** (measured:
0.2325/0.2200/0.2250/0.2050/0.2075/0.2325/0.2375/0.2475/0.2125/0.2400 both
sides at the default bandwidth) — this amendment touches only the DSR leg,
and the joint AFTER rate equals the DSR-leg AFTER rate in every 365-day row
because the DSR leg's implied ~1.65 bar (D1.7) dominates the Sharpe leg's
1.0 bar.

### The 1095-day (3-year, 753-business-day) rows

| case | leg | BEFORE | AFTER (default) | AFTER (declared H=7) |
|---|---|---:|---:|---:|
| 20/day, ρ=0.6, 3–7d | DSR-leg | 0.2700 | 0.068 | 0.070 |
| 20/day, ρ=0.6, 3–7d | SURVIVE | 0.0650 | 0.065 | 0.060 |
| SPARSE 1/day, 3–7d | DSR-leg | 0.2175 | 0.062 | 0.072 |
| SPARSE 1/day, 3–7d | SURVIVE | 0.0575 | 0.058 | 0.072 |

Read honestly: at three years the **Sharpe leg already binds** (0.058–0.065)
and the joint rate barely moves — the un-HAC'd DSR's false-passes were
mostly a subset of the Sharpe leg's. What the repair buys at long windows is
the LEG itself: 0.22–0.27 → 0.06–0.07, i.e. the published DSR stops
rubber-stamping and its multiplicity deflation gets teeth (§5, the n_study=7
finding). The sparse declared-H=7 SURVIVE cell reads 0.072 vs 0.058 at the
default — at 753 trade dates the wider `L = 42` happens to sit closer to
calibrated than `L = 14` on this geometry; both are within the §6-N4
bandwidth-noise band.

### The mis-declaration probe (bonus row, measured both sides)

21-day true holds gated at a DECLARED `H = 1` (`L = 2`): BEFORE SURVIVE
0.398, AFTER 0.310. An under-declared horizon is anti-conservative on BOTH
legs and the gate cannot detect it — pre-registration honesty is
load-bearing, named in §6.

---

## §3 — Verdict against am-001's own predictions

am-001 §3 predicted, quantitatively: *"Whoever ratifies D1 should expect
0.18–0.22, not 0.075"* — the residual SURVIVE with the Sharpe leg HAC'd and
the DSR leg not — and named the un-HAC'd DSR as reason 1 it could not reach
the parent redraft's 0.075. **Both halves verify:**

* The BEFORE column of §2 measures 0.195–0.2475 at multi-day holds:
  am-001's 0.18–0.22 band, confirmed at its own geometry (0.195 at
  20/day ρ0.6 3–7d).
* With BOTH legs on the HAC basis the same cell measures **0.075 (default) /
  0.062 (declared)** — the parent redraft's 0.075 claim, which am-001 struck
  as unreachable *for D1 alone*, is reached almost exactly once its named
  reason is repaired. The number was not wrong; it was attributed to the
  wrong amendment.
* The remaining ~0.06–0.075 is the calibrated floor plus bandwidth noise:
  a correctly sized DSR leg at 0.95 passes 5 % of noise BY DESIGN
  (D1.7 arithmetic), and 400-draw Monte Carlo resolves ±1.1 % (one sd).
  At declared bandwidths the 3–7d cells sit at 0.062–0.065 against the
  0.05 target.
* **Where the repair does NOT move the joint number:** the 1-day-hold rows
  (no persistence to price — the DSR-leg drift there is bandwidth noise,
  0.0725 → 0.102 at the default, 0.075 declared) and the 3-year rows
  (the Sharpe leg binds; §2). Neither is a defect of the repair; both are
  named so they cannot be discovered later as surprises.

---

## §4 — Acceptance criteria

**AC — NO CONSTANT MOVES.** All ten pre-registered literals unchanged and
test-asserted; no new numeric value introduced anywhere in the change
(D1.10). `config/ship_rule.yaml` untouched; no `lock_manifest.txt` pin needs
re-etch. → **PASS.**

**AC — SIZE of the DSR leg.** At the fund's own multi-day-hold geometries
the DSR-leg pass rate on true-Sharpe-0 noise moves from 0.2275–0.40 to
0.062–0.145, against a 0.05 calibrated target; at the dense 3–7d headline,
0.2275 → 0.075/0.062. → **PASS, with the residual-vs-target gap published
(§2, §6 N4).**

**AC — INERT WHERE THERE IS NO DEPENDENCE, at the declared bandwidth.**
ρ = 0.0 1-day declared-H cell: 0.0475 → 0.048 (identical); iid declared
0.0725 → 0.075 (one draw). The default-bandwidth drift on short-hold rows
(+0.03) is the same L-vs-T estimation noise am-001 measured on the Sharpe
leg, is removed by declaring `h_max`, and is published rather than silent.
→ **PASS.**

**AC — MEASURED COST PUBLISHED.** §2, §5, and the Type-II tables below. →
**PASS.**

**AC — ONE STATISTIC, ONE BASIS.** The DSR's `observed_sr` equals
`net_sharpe / sqrt(trade_dates_per_year)` exactly (pinned 1e-12); the LRV
estimator has one home consumed by both legs. → **PASS.**

---

## §5 — Type-II cost, and the tests re-measured

### Power harness (`python -m optionsr.lib.afml.power`, seed 20260727, 200 draws)

BEFORE on `main` 305a382, AFTER on the branch, same command. `N = 1` rows
(the `--cliff` probe and all minBTL-bound rows are byte-identical):

```
 span_y  N |   MDS@power        pow@ref(1.5)       FPR@0
            BEFORE  AFTER     BEFORE  AFTER    BEFORE  AFTER
 0.9993  1 |  2.53   2.28      0.420  0.510     0.045  0.060
 2.0000  1 |  1.84   1.78      0.650  0.690     0.040  0.065
 3.0000  1 |  1.56   1.47      0.790  0.810     0.020  0.030
 4.0000  1 |  1.38   1.38      0.885  0.885     0.025  0.025
```

On the harness's iid null the repair is a mild net Type-II IMPROVEMENT
(power up at every economics-bound cell, e.g. 2y N=2 pow@ref 0.465 → 0.545)
at the price of 0–3 draws of FPR: the pre-003 DSR at the default bandwidth
was needlessly conservative against genuine iid edges, and the four-year
acceptance row is unchanged. **On persistent series the Type-II price is
real and intended:** a true edge whose daily P&L autocorrelates now needs
≈ 1.65 annualized HAC Sharpe over one year to clear the DSR leg at N = 1
(D1.7 arithmetic) — the one-year window's information floor, previously
invisible behind the saturated DSR, now binds through it (§6 N2).

### Tests re-measured (each failing test was a designed signal)

| Test | What moved | Old → new |
|---|---|---|
| `tests/afml/test_power.py::TestGoldenPowerProfile` live-window rows | First move of these pins since they were cut. | FPR 0.045 → **0.060**; pow@1.0 0.235 → **0.295**; pow@1.5 0.420 → **0.510**; 4-year row unchanged |
| `tests/agents/research/test_gate.py::_strong_edge` + `test_loop_end_to_end.py::_strong_edge` | **The fixture finding, second act.** am-001 measured the monotone-ramp fixture's HAC Sharpe at 1.2347 and kept it, noting all four metrics still cleared. Under a correctly sized DSR, one year of a HAC-Sharpe-1.23 series prices at DSR `0.8404 < 0.95` (probit 0.996 — ≈ the D1.7 arithmetic: per-date SR `1.2347/sqrt(366.8) = 0.0645` against `sr_std ≈ 1/sqrt(239) = 0.0647`) — the window floor, not a bug — so the old "known-good" fixture is NOT promotable evidence and the loop's promotion path would have gone unexercised. The fixture's TRUE mean was raised (offset `edge−0.4` → `edge−0.2`), leaving the dependence structure, edge ordering (AUC/path-IC 1.0), every minBTL input and the concurrency ratio byte-identical. | stage-B HAC Sharpe 1.2347 → **3.7040** (naive 21.9763, ratio **5.9331** unchanged); stage-B DSR 0.8404 → **0.9986** (n_study 1), **0.9833** (n_study 3) |
| `test_loop_end_to_end.py::test_known_good_hypothesis_outcome_by_n_study` | **UNCHANGED table** — promoted at n_study 1–2, UNDERPOWERED at 3+ — on the re-cut fixture. | — |
| `test_loop_end_to_end.py::test_lengthening_the_span_moves_the_boundary` | The stretched-span arm recovers its ORIGINAL adjudicate-and-promote claim at n_study 3–5 (DSR 0.9833/0.9730/0.9630 — the deflation visibly eating margin) and now shows the **multiplicity deflation crossing 0.95 at n_study 7** (0.9443 → gate_fail): under am-003 the family-size hurdle has teeth on the HAC basis, where the saturated pre-003 DSR (~1.0) made it invisible. n_study 11 still refuses on minBTL. | stretched arm `gate_fail` → **promoted (3–5) / gate_fail-on-DSR (7)** |
| `test_loop_end_to_end.py::test_underpowered_cycle_had_all_four_ship_metrics_cleared` | Claim intact: all four clear at n_study 3 and the loop still refuses. | Sharpe pin 1.2347 → **3.7040**; DSR pin added **0.9833** |
| `tests/agents/research/test_campaign_runner_grid.py::test_n_study_equals_grid_size_and_deflates_dsr` | The deflation probe (an anti-persistent oscillator) SATURATED both DSRs to 1.0 under the HAC basis — its long-run variance is genuinely below its marginal variance, so its HAC evidence is stronger. Probe amplitude re-cut 1.5 → 0.6 to sit mid-scale. | b1/b5 DSR 1.0/1.0 → **0.9692/0.7508** |
| `tests/agents/research/memo/` snapshot | `SIGMA_SR_BASIS_NOTE` text (D1.8(c)). | one-line snapshot diff |
| `tests/afml/test_gates.py`, `tests/afml/test_dsr.py`, `tests/afml/test_hac.py` | NEW am-003 pins: the two identities, the daily-series consumption pin, the seed-4 sparse-noise regression (legacy DSR 0.9580 passes / HAC DSR 0.8415 refuses / Sharpe 1.0277 unchanged), declared-`h_max`-reaches-the-DSR, fail-closed combination, extraction byte-identity. | — |

**Full suite:** `PYTHONPATH=src python -m pytest tests/afml tests/agents/research -q`
→ **1057 passed, 2 skipped** on the branch.

---

## §6 — What this amendment does NOT fix (inscribed so none can be introduced silently)

| # | Not fixed | Why not |
|---|---|---|
| N2′ | **The one-year window's information floor — now the BINDING residual.** With both legs correctly sized, 6–14 % of pure noise still SURVIVEs a 365-day window (§2 AFTER column), and a true persistent edge needs ≈ 1.65 annualized HAC Sharpe to clear the DSR leg there. No gate statistic moves this; it is the window (am-001 §6 N2, operator decision on `windows.DEFAULT_OOS_SPAN_DAYS = 365`). The 1095-day rows show what a longer window buys: SURVIVE 0.058–0.065. |
| N4′ | **Residual bandwidth noise, both legs.** At the default `L = 42` on 251 trade dates the DSR-leg noise rate runs 0.075–0.145 against the 0.05 target, and short-hold campaigns pay +0.03 they can remove by declaring `h_max`. Bounded, published (§2), superseded when `exit_times` are populated everywhere (am-001 §8 clause 3). |
| N5′ | **`sigma_SR` remains an UPPER-bound basis.** Nothing populates `trial_sharpes`; the disclosure stands (D1.8). The activating amendment must ALSO settle the pool's daily-HAC basis now (D1.8(b)) — this record added a fail-closed guard, not the wiring. |
| N9 | **Mis-declared `h_max`.** A campaign that under-declares its true horizon is anti-conservative on both legs (measured: SURVIVE 0.310 at `H=1` on 21-day holds) and the gate cannot detect it from the data — by design, since fitting the bandwidth to the realized series is exactly what D1.3 forbids. The defence is pre-registration review, not a statistic. |
| N10 | **Window power / UNDERPOWERED design.** The DSR sees only the series it is handed; the minBTL/trade-date refusals (unchanged here) decide *whether* it is asked. The parent redraft's D2 (multiplicity) and D3 (span) remain out of scope and unratified. |
| N11 | **LLM contamination.** A generator that has seen (or memorized) the OOS window can propose edges pre-fitted to it; no statistic computed ON that window — HAC'd or not — can detect this. Defences live upstream (window embargo R10, prereg, trigger-key occupancy), not in this leg. |
| N12 | **Payoff-shape gaming (the directive's "GISW" item).** The DSR's `γ3`/`γ4` terms price OBSERVED moments; a short window under-samples engineered tails (high-win-rate structures whose loss mass sits beyond the sample), and a generator-in-the-loop can select for exactly that. This is the standing argument for the **survivability gate** direction — "can this position, at this size, hurt me more than I have pre-committed to lose?", deterministic and *ungameable by payoff shape* (WHAT_OPTIONSRR_IS §4; LOCK-052 D4.5 under-review register). This amendment calibrates the existing leg; it does not, and cannot, close this hole, and nothing here prejudges the D4.5 review. |
| N6/N7/N8 | `pnl_ci_halfwidth` (still per-event, report-only), the Stage-B conjunction's constant-edge auto-PASS, and the promotion-path minBTL unit mismatch. | Unchanged from am-001 §6; flagged; must not be bundled. |

---

## §7 — Reproducibility: the panel generator and the harness

The generator is am-001 §7's, restated with the two details this record
depends on (the per-event hold draw and the RNG discipline):

`n_days` consecutive BUSINESS days (`pandas.bdate_range` from 2024-07-01).
For business day `k` and each of `m_per_day` names `j`:

```
shock[k, j] = sqrt(rho) * f[k] + sqrt(1 - rho) * e[k, j]
pnl[k, j]   = sigma * sum_{i=k}^{min(k+h-1, n_days-1)} shock[i, j]
```

`f`, `e` iid standard normal; `sigma = 0.01` (scale-free); `h` fixed when
`hold` is an int and drawn per event, uniformly over the inclusive range,
when it is a pair (the "3–7 day holds" rows). One
`numpy.random.default_rng(20260728)` per (case, `h_max`) cell; per draw the
order is `f`, then `e`, then (range holds only) the `h` matrix. Event
timestamps are the business dates, `m_per_day` events per date. The mean is
exactly zero by construction: TRUE annualized Sharpe 0, so every SURVIVE,
Sharpe > 1 and DSR > 0.95 is a false positive.

Each draw is handed to the REAL `gates.delta1_oos_verdict(net_stopfill=pnl,
binom_p=1e-6, event_times=times, n_trials=1, h_max=None_or_declared)`.
Columns: DSR-leg = `P(dsr > SHIP_DSR_MIN)`; Sharpe-leg =
`P(net_sharpe > SHIP_SHARPE_MIN)`; SURVIVE = `P(verdict == "SURVIVE")`;
400 draws per cell; 251 (or 753) business days. The BEFORE side was run
against the base tree of `main` 305a382 extracted via `git archive`
(verified to predate the change: `dsr.py` has no `hac_lag` there), and the
BEFORE default-H panel was additionally re-run against the untouched
worktree before any edit and matched cell-for-cell. The power-harness §5
tables are the module's own CLI (`python -m optionsr.lib.afml.power`, and
`--cliff --n-events 250 --span-years 1.0 --n-draws 400 --n-trials 1 2 3 4 5 7`),
both sides.

The regression seed pinned in `tests/afml/test_gates.py`
(`_sparse_37_noise(seed=4)`) is draw-compatible with this generator at
`m_per_day = 1` and is fully self-contained in the test.

---

## §8 — Conditions (revoke or amend if)

1. **Archived verdicts.** Every archived gate verdict carries a pre-003 DSR.
   Re-adjudicating an archived campaign under am-003 will move its DSR —
   downward wherever the daily series is persistent — and can turn an
   archived ADVANCE into a FAIL. Per am-001 §8 clause 2 (unchanged and
   re-affirmed): no archived campaign may be re-adjudicated without the
   operator declaring, in the ratifying record, whether the re-adjudication
   may write a cemetery row. Until then §3a's adjudication-reader warning is
   DISCHARGED going forward but still applies to READING archived DSRs.
2. **`trial_sharpes` activation.** The LOCK-035 am-002 D4 activating
   amendment must now also ratify the empirical pool's daily-HAC basis and
   replace the D1.8(b) fail-closed guard with the reconciliation it settles.
3. **`exit_times` supersession.** When `campaign_runner` populates
   `exit_times` for every sim, D1.2's bandwidth — and with it this record's
   `hac_lag` — is superseded by the AFML §4.4 uniqueness estimator, by a new
   amendment that republishes §2 for BOTH legs.
4. **`H_max` default supersession.** Any change to
   `DEFAULT_H_MAX_TRADING_DAYS` now re-publishes §2's DSR columns as well as
   am-001 D1.3(a)'s table.
5. **Window supersession.** Any change to `windows.DEFAULT_OOS_SPAN_DAYS`
   re-measures §2 and §5 (the 753-day rows are the preview).
6. **LOCK-027 §7 tripwire.** If any future revision of this amendment moves
   a literal in `gates.py`'s constant block, it ceases to be an amendment to
   LOCK-027 and becomes a replacement of it (LOCK-049 §D1.2(c)).
7. **This record resolves nothing on the LOCK-052 D4.5 register.** The
   four-metric conjunction, the 1-year window, the multiplicity mode and the
   survivability-gate question remain UNDER REVIEW; §6 N12 argues the
   direction, it does not decide it.

---

## §9 — Scope and execution

| Change | Path | Notes |
|---|---|---|
| D1.6 shared estimator | `src/optionsr/lib/afml/hac.py` (NEW), `gates.newey_west_tstat` refactor | extraction byte-identical, test-pinned |
| D1.6/D1.7/D1.8 (the statistic) | `src/optionsr/lib/afml/dsr.py`, both call sites in `src/optionsr/lib/afml/gates.py` | `hac_lag=None` byte-identical default |
| Harness provenance | `src/optionsr/lib/afml/power.py` (docstrings only) | measured §5 numbers inscribed |
| Tests | `tests/afml/{test_hac,test_dsr,test_gates,test_power}.py`, `tests/agents/research/{test_gate,test_loop_end_to_end,test_campaign_runner_grid}.py`, memo snapshot | §5 table |
| Ratification | `optionsr_logs/decisions/**`, `lock_manifest.txt` | **operator only** (LOCK-040 §D4, am-003 §A1/§A2); this branch touches neither |

**No hash-pinned path is touched.** `lock_manifest.txt` contains zero `.py`
entries; `config/ship_rule.yaml` is not edited; `optionsr_logs/research/KILL`
is not touched.

---

## Signatures

| Role | Name | Date | Disposition |
|---|---|---|---|
| Drafted | Research (methodology track) | 2026-07-30 | STAGED — not in force at drafting |
| Implemented + measured | `feat/gate-dsr-hac` off local `main` 305a382 | 2026-07-30 | BEFORE/AFTER measured against the real gate, both sides; suite 1057 passed / 2 skipped |
| Ratified — Operator | — | — | PENDING: completes on the operator-directed squash-merge that moves this file out of `_staging/` and pins it in `lock_manifest.txt` in the same commit (LOCK-049 D1.5) |

**END RECORD.**
