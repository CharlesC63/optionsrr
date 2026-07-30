# LOCK-027 amendment 002: the confirmatory window, **D3 (SPAN) only**

> **Status: STAGED FOR RATIFICATION** — ratification completes on the
> operator-directed squash-merge of this branch's PR, at which the INTEGRATOR
> moves this file out of `_staging/` into `optionsr_logs/decisions/` and
> appends its sha256 to `optionsr_logs/decisions/lock_manifest.txt` **in the
> same commit** (LOCK-049 D1.5). Nothing in `_staging/` is in force. This file
> sits in `_staging/` because the decisions root is operator-only for every
> quant and every Lead identity (LOCK-040 §D4, am-003 §A1/§A2) — the same
> staging discipline PR #313 used for amendment 001.
>
> **Amends:** LOCK-027 (validation-stack recalibration) §2/§3 as amended by
> amendment 001 (the D1 daily-HAC statistic, RATIFIED at PR #313 squash
> `a3e2966`, manifest pin `lock_manifest.txt:155`). It does NOT amend §7 — it
> DISCHARGES §7 for the window constant by re-siting it into versioned config
> (LOCK-052 D4.2), and it moves **no** constant in `gates.py`.
> **Interacts with, does not amend:** LOCK-051 §D3 (the `N_max` budget rule —
> re-measured here, rule unchanged), LOCK-035/LOCK-036 (multiplicity
> aggregation — a coherence PROPOSAL only, §D3.4, nothing flipped), LOCK-052
> D4.5 (the 1-year confirmatory window is UNDER REVIEW — this record is the
> evidence-bearing resolution instrument for that one register entry, and
> §6 states what it does NOT settle).
>
> **Scope note — this is D3 ONLY, and it is a TWO-STATE record.** The parent
> redraft carried D1 (SIZE), D2 (MULTIPLICITY) and D3 (SPAN). Amendment 001
> shipped D1 alone and made its §8 clause 1 sequencing binding: *"D2/D3
> without D1 is not ratifiable."* D1 is now ratified, so D3 can be priced —
> and §2 below prices it at the D1 statistic, which is the only honest basis.
> D2 (the aggregation mode) is still NOT here (§D3.4 proposes, never enacts).
> The code on this branch ships with **365 as the value in force**
> (`config/research_windows.yaml`), byte-identical window layouts, and **1095
> as the PROPOSED value**: the operator flipping `oos_span_days: 365 → 1095`
> in the ratifying merge is the ratification act for the VALUE (LOCK-040
> §D6.1 — an LLM derives and proposes; the operator sets the number). Every
> measurement table below carries BOTH states. Ratifying the record while
> declining the flip is a coherent outcome: D3.1/D3.2 (the re-siting) are
> value-neutral and stand on their own.
>
> **Number provenance.** `lock_manifest.txt` carries exactly one
> `LOCK-027_amendment_*` entry (001, line 155). This is therefore
> **amendment 002**. It discharges amendment 001 §8 clause 6 ("Any change to
> `DEFAULT_OOS_SPAN_DAYS` re-measures §5") — §5 below IS that re-measurement —
> and closes amendment 001 §6 N2, which named the window floor and said "No
> gate change reaches it. Operator decision on `windows.DEFAULT_OOS_SPAN_DAYS`."
>
> **Drafted:** 2026-07-30. **Implementation:** branch `feat/gate-window-3y`,
> cut from local `main` at **305a382**. Every number below was measured by the
> author against the REAL gate (`gates.delta1_oos_verdict`) and the REAL
> window derivation (`windows.derive_windows` over the live
> `config/data_coverage.yaml`) on that branch. The §7 panel generator was
> REBUILT from amendment 001 §7's spec (same seed 20260728, same 400 draws,
> same 251 business days for the one-year state) and **verified before the
> proposed-state column was read: every cell of its value-in-force column
> reproduces amendment 001 §2's AFTER columns identically to three decimals**
> (null sd 1.267/1.372/1.188/1.092; Sharpe-leg 0.233/0.225/0.205/0.182;
> SURVIVE 0.072/0.085/0.195/0.182).
>
> **Research loop status at drafting:** HARD-PAUSED
> (`optionsr_logs/research/KILL`). Nothing here resumes it, and nothing here
> touches the KILL file.

---

## §1 — The defect, measured

Three defects, one surface.

**(a) The 365-day window makes the confirmatory Sharpe leg a t ≈ 1.0 test.**
`windows.DEFAULT_OOS_SPAN_DAYS = 365` (`src/optionsr/agents/research/windows.py:94`
at `main` 305a382) fixes the delta-1 OOS span at 365/365.25 = **0.9993 years**.
The annualized-Sharpe threshold `SHIP_SHARPE_MIN = 1.0` is, in t-units,
`t* = S · sqrt(span_years) = 0.9997`. A one-sided test whose critical value
sits at one standard error passes iid noise `1 − Φ(0.9997)` = **15.9 %** even
when the statistic is PERFECTLY sized — no gate repair can move this, which is
exactly what amendment 001 §3 (Claim 2, reason 2) and §6 N2 measured: after D1
fixed the SIZE of the statistic, 0.205 of pure noise still cleared the Sharpe
leg and 0.195 still fully SURVIVED at the fund's own 20/day ρ=0.6 3–7-day-hold
geometry. **The window is the dominant term of that ~19 % residual** — §2
demonstrates it by moving the window and nothing else.

**(b) The calendar power floor blocks every grid at n_study ≥ 4.** The minBTL
precondition reduces, at the gate's own event calendar, to
`span_years < min_btl_years(N)` (power.py module docstring, "WHY A ROW CAN
HAVE NO ANSWER"). Measured from `power.min_btl_years` /
`power.max_configurations` (LOCK-051 §D3's budget rule, implemented verbatim):
`min_btl_years(4) = 1.1070 > 0.9993`, so `max_configurations(0.9993) = 3` —
a four-configuration grid is UNDERPOWERED **for every possible return
series**, and the real-gate cliff probe (§5) shows 400/400 UNDERPOWERED at
N=4 on a true Sharpe of 10.0.

**(c) The `power.py` coupling was manual, not derived.**
`LIVE_OOS_SPAN_YEARS = 365.0 / _DAYS_PER_YEAR` (`src/optionsr/lib/afml/power.py:810`
at `main` 305a382) was a literal manually mirrored from `windows.py`, because
LOCK-007's one-way layer chain (`optionsr.agents` above `optionsr.lib`)
forbids `lib/afml` importing `agents.research`. The tie was pinned only by
`tests/afml/test_power.py::test_live_oos_span_tracks_the_research_window_constant`,
i.e. a human editing one file and not the other produced a red test instead of
a derived value. Two literals, one number, zero config.

---

## D3 — SPAN: the confirmatory window becomes versioned config; 3 years is the proposed value

**D3.1 — config re-siting (value-neutral, ships in force).** The OOS span
lives ONCE, in **`config/research_windows.yaml`** (`schema_version: 1`, key
`oos_span_days`), and is read **FAIL-LOUD** by `windows.derive_windows` /
`windows.resolve_windows` through
`optionsr.lib.afml.research_windows.load_oos_span_days`. The retired code
literal has NO successor literal: a missing, unreadable, malformed,
wrongly-versioned, non-integer or non-positive config RAISES
(`ResearchWindowsConfigError`, translated to `WindowDerivationError` on the
loop path) — no fallback, for the same reason R10 forbids a stale-window
fallback. Deliberate asymmetry with `generated_manifest.load_aggregation_rule`
(which falls back fail-SAFE): that seam has a conservative failure direction;
this one has none — a silently-shortened window passes noise, a
silently-lengthened one moves every campaign's window without a before/after.
An EXPLICIT `oos_span_days=` argument is still honoured (study drivers that
pre-register their own span), and the all-four env-override path supplies its
own dates and never reads the span config. Shipped config value: **365** —
default-path derivation is test-pinned equal to explicit-365 derivation, so
this clause changes no window layout at ship time.

**D3.2 — the `power.py` coupling becomes derived.** `LIVE_OOS_SPAN_DAYS =
load_oos_span_days()` (new) and `LIVE_OOS_SPAN_YEARS = LIVE_OOS_SPAN_DAYS /
365.25` replace the mirrored literal. The loader lives in `lib/afml` — the
BOTTOM of the LOCK-007 chain — precisely so both consumers can legally import
it; flipping the config now moves the loop's derived OOS window and the power
harness's "live" sweep block together, and the (rewritten) test pins the
three-way tie WITHOUT pinning the value, so the operator's flip cannot turn
ratification into a red build.

**D3.3 — the PROPOSED value: `oos_span_days: 1095` (= 3 × 365).** The
derivation, all arithmetic shown, all rows measured (§2/§5):

| span (days) | span (years) | t* at Sharpe 1.0 = √years | iid one-sided floor 1−Φ(t*) | max_configurations | discovery left (real registry) |
|---:|---:|---:|---:|---:|---:|
| 365 (in force) | 0.9993 | 1.00 | 0.159 | 3 | 3146 d = 8.61 y |
| 730 | 1.9986 | 1.41 | 0.079 | 7 | 2781 d = 7.61 y |
| **1095 (proposed)** | **2.9979** | **1.73** | **0.042** | **13** | **2416 d = 6.61 y** |
| 1460 | 3.9973 | 2.00 | 0.023 | 25 | 2051 d = 5.62 y |

Why 1095 and not 730 or 1460: at 730 the threshold still sits at t = 1.41
(7.9 % iid floor — better, not decisive) and the budget at 7 configurations;
at 1460 the discovery span drops to 5.62 y and the OOS window swallows 40 %
of the post-2016 joint coverage, while the marginal floor gain (4.2 % → 2.3 %)
is a factor the un-repaired DSR leg (§6 N1) cannot use. 1095 is the knee:
threshold at ~1.73 standard errors (a real test), a 13-configuration calendar
budget (§5 cliff), and a discovery span still longer than the OOS+embargo
combined. **This is a proposal. The operator sets the value by editing
`config/research_windows.yaml` in the ratifying merge — or by declining to.**

**D3.4 — generated-family multiplicity: measured, and a coherence PROPOSAL
(nothing flipped).** Measured from `power.max_configurations` directly:
`max_configurations(1.0) = 3`, `max_configurations(3.0) = 13` (identical at
the exact spans 0.9993/2.9979). What 1095 buys the generated family: the
manifest's high-water is 27 configurations / 7 campaigns, all 27 vacated at
gate-read (LOCK-052 D3), so the effective family count restarts at the current
campaign's own contribution under `aggregation: cumulative_configurations` —
and at the 365-day window even a single 4-configuration campaign lands ON the
cliff (`n_study = 4 > 3`), which means **the standing loop's own default grid
size cannot clear its own calendar floor today**. At 1095 the same aggregation
supports 13 cumulative configurations — three to four campaigns of the
observed 3–5-config grid shape — before the floor re-binds. That re-binding is
the coherence question this record PROPOSES for separate resolution and does
not resolve: `cumulative_configurations` is a monotone counter, so ANY finite
window eventually refuses every further generated campaign; whether the right
successor is per-window re-basing, `cumulative_campaigns`, or the LOCK-035
Option B cross-edge FDR is exactly the "multiplicity aggregation mode" entry
on the LOCK-052 D4.5 under-review register. Flipping
`config/generated_multiplicity.yaml` requires its own measured record; this
one changes nothing there.

**D3.5 — the lake-edge cost, inscribed honestly (measured from the live
registry via `windows.derive_windows`, both states).** Coverage intersection
of the binding datasets (`iv_surface`, `strikes`, `bars`): 2016-07-05 →
2026-06-24 = 3641 d = 9.97 y; minus the 65-day R10 tail = **3576 d = 9.79
usable joint years**, partitioned discovery + 66-day embargo + OOS:

| | discovery | embargo | OOS | tail |
|---|---|---:|---|---:|
| 365 (in force) | 2016-07-05 → 2025-02-14 (8.61 y) | 66 d | 2025-04-21 → 2026-04-20 (1.00 y) | 65 d |
| 1095 (proposed) | 2016-07-05 → 2023-02-15 (6.61 y) | 66 d | 2023-04-22 → 2026-04-20 (3.00 y) | 65 d |

* **A 3-year confirmatory span consumes 3.00 of the 9.79 usable joint years**,
  and because `derive_windows` pins `OOS_end` to the coverage edge minus the
  tail, every added OOS day comes out of DISCOVERY day-for-day (test-pinned:
  730 days exactly). Discovery loses its two most RECENT years — the
  2023-02 → 2025-02 regime moves from the mining side to the confirmation
  side. That is the honest price: discovery gets older, confirmation gets a
  regime mix (2023 chop, 2024 melt-up, 2025-26) instead of one year.
* **R10 interactions: none relaxed.** Both inequalities
  (`OOS_start − discovery_end ≥ 65 d`, `coverage_end − OOS_end ≥ 65 d`) hold
  by construction at both values and are re-validated by the same
  `validate_windows` the env-override path faces (`derive_windows` calls it
  before returning; test-pinned at both spans against the real registry). The
  worst-case label horizon (60 DTE + 5) is span-independent.
* **The flip is NOT retroactively clean.** Under the 365 layout the calendar
  2023-04-22 → 2025-02-14 was DISCOVERY: every hypothesis mined before the
  flip has SEEN ~22 months of the proposed OOS window. The 3-year window is an
  honest confirmation window only for hypotheses mined AFTER the flip on the
  shortened discovery span. Archived campaigns and pre-flip backlog entries
  may not be re-adjudicated on the new window as if it were unseen data —
  same operator-declaration condition as amendment 001 §8 clause 2, restated
  in §8 below. Retest-queue re-entries (D1.4(c), LOCK-052 D3.4) re-test on
  the window in force at re-test time, under their SAME edge_id and
  undiminished trial count.
* **What lengthening does NOT buy:** three windows of the SAME single realized
  market path is not three independent confirmations, and a backtest OOS year
  is not a wall-clock year of live evidence. §6 N6.

---

## §2 — BEFORE / AFTER on pure noise, at the fund's own event geometry

The amendment 001 §7 panel generator, rebuilt from its spec exactly (§7
below): seed **20260728**, **400 draws**, `binom_p` held passing at 1e-6,
`n_trials = 1`, TRUE annualized Sharpe exactly 0 by construction. BEFORE =
the value in force (365-day window; 251 business days from 2024-07-01) —
verified cell-for-cell against amendment 001 §2's AFTER columns before the
1095 column was read. AFTER = the proposed value (1095-day window; 753 = 3 ×
251 business days). Default bandwidth `H_max = 21` (`L = 42`) except the
declared-`H=7` rows. The gate saw measured spans 0.958 y / 2.880 y
(first-to-last of the business-day calendar; the config spans are 0.9993 /
2.9979 — both stated so no column is quietly annualized on the wrong basis).

### Null sd of the t implied by the gate's published Sharpe (1.000 == correctly sized)

`t = net_sharpe · sqrt(n_trade_dates / trade_dates_per_year)`

| case | 365 (in force) | 1095 (proposed) |
|---|---:|---:|
| iid, 1/day, 1-day | 1.267 | 1.128 |
| 20/day, ρ=0.6, 1-day | 1.372 | 1.098 |
| **20/day, ρ=0.6, 3–7d (default H=21)** | **1.188** | **1.159** |
| 20/day, ρ=0.6, 3–7d (declared H=7) | 1.092 | 1.154 |

The statistic stays near-correctly sized in every cell — as it must: **the
window changes no statistic.** D1 fixed the ruler; D3 moves the finish line
from one standard error to 1.73 standard errors. (The longer window even
trims D1's residual bandwidth noise at `L = 42`: 1.267 → 1.128 iid, because
n = 753 daily observations estimate the Bartlett LRV better than 251.)

### Fraction of PURE NOISE reporting an annualized Sharpe > `SHIP_SHARPE_MIN` (the Sharpe leg)

| case | 365 (in force) | 1095 (proposed) | iid theoretical floor 1−Φ(t*) |
|---|---:|---:|---:|
| iid, 1/day, 1-day | 0.233 | 0.083 | 0.159 → 0.042 |
| 20/day, ρ=0.6, 1-day | 0.225 | 0.055 | — |
| **20/day, ρ=0.6, 3–7d (default H=21)** | **0.205** | **0.065** | — |
| 20/day, ρ=0.6, 3–7d (declared H=7) | 0.182 | 0.060 | — |

### Full delta-1 SURVIVE rate on pure noise (`n_trials = 1`, `binom_p` passing)

| case | 365 (in force) | 1095 (proposed) | change |
|---|---:|---:|---|
| iid, 1/day, 1-day | 0.072 | 0.077 | **NOT reduced** (see below) |
| 20/day, ρ=0.6, 1-day | 0.085 | 0.040 | 2.1× |
| **20/day, ρ=0.6, 3–7d (default H=21)** | **0.195** | **0.065** | **3.0×** |
| 20/day, ρ=0.6, 3–7d (declared H=7) | 0.182 | 0.060 | 3.0× |

### The DSR leg alone (`dsr > SHIP_DSR_MIN` on the same noise; diagnostic, not a verdict)

| case | 365 (in force) | 1095 (proposed) |
|---|---:|---:|
| iid, 1/day, 1-day | 0.072 | 0.085 |
| 20/day, ρ=0.6, 1-day | 0.085 | 0.048 |
| **20/day, ρ=0.6, 3–7d** | **0.228** | **0.270** |

---

## §3 — What the tables say, stated plainly

1. **The window was the binding constraint at the fund's geometry, and moving
   it does what amendment 001 predicted.** At 20/day ρ=0.6 3–7-day holds the
   full-gate SURVIVE on pure noise moves **0.195 → 0.065** (3.0×) with no
   change to any statistic, any threshold, or any code path in `gates.py`.
   The Sharpe-leg noise-pass lands at 0.065 against a 0.042 iid-Gaussian
   floor at t* = 1.73 — the leg is now within HAC-estimation noise of its
   theoretical size. This is the D4.5 "1-year confirmatory window" register
   entry, priced.
2. **The iid row is NOT reduced (0.072 → 0.077), and no one should claim it
   is.** The iid SURVIVE was never window-bound: it is bound by the DSR leg,
   a fixed-size (≈ 5 %-nominal) test whose noise-pass rate is
   span-invariant by construction — lengthening T narrows the DSR's
   denominator and its threshold together. A window change cannot reduce a
   false-pass rate that a fixed-α leg sets. Measured: 0.072/0.077 SURVIVE ≈
   0.072/0.085 DSR-leg pass at both spans.
3. **The un-HAC'd DSR leg is now the residual defect, and the window makes it
   MORE visible, not less.** On the autocorrelated daily series of 3–7-day
   holds the DSR leg alone passes noise 0.228 (365) / 0.270 (1095) — the
   amendment 001 §3a miscalibration, span-invariant as expected, still
   unrepaired (its required follow-up remains required). The full gate stays
   at 0.065 only because the conjunction is now bounded by the correctly-sized
   Sharpe leg. If a future change relaxed the Sharpe leg without first
   repairing the DSR variance, the 0.27 would become the operative rate. It
   is named here so it cannot be discovered later.
4. **Type-II: the window buys real power at the honest end** (§5): at N=1 the
   minimum detectable Sharpe at 80 % power falls **2.53 → 1.47** and power at
   true Sharpe 1.5 rises **0.420 → 0.830**; the false-positive column stays
   at 0.025–0.045. The 1-year window could not detect a true Sharpe of 1.5
   with coin-flip reliability; the 3-year window can, at four-in-five.

---

## §5 — Type-II, the cliff, and the years-table (all from `python -m optionsr.lib.afml.power`, real gate)

### Power table, seed 20260727, 200 draws, epy ≈ 250, default `H_max = 21`

```
 span_y   N |  MDS@0.80  pow@ref(1.5)  FPR@0
 0.9993   1 |    2.53       0.420      0.045     <- value in force
 0.9993   2 |    3.06       0.220      0.015
 0.9993   3 |    3.38       0.140      0.010
 0.9993  >=4|    none       (UNDERPOWERED for every series)
 2.9979   1 |    1.47       0.830      0.025     <- proposed
 2.9979   3 |    1.91       0.490      0.000
 2.9979   5 |    2.12       0.385      0.000
 2.9979  13 |    2.41       0.215      0.000
 2.9979  >=14| none         (UNDERPOWERED for every series)
```

### Cliff probe (true Sharpe 10.0, 100/100 draws each row, seed 20260727)

```
          365-day window (span 0.9993)      1095-day window (span 2.9979)
   N   minBTL_y   SURVIVE  UNDERPOWERED     SURVIVE  UNDERPOWERED
   1     0.0000       100             0         100             0
   2     0.2701       100             0         100             0
   3     0.7273       100             0         100             0
   4     1.1070         0           100         100             0
   5     1.4223         0           100         100             0
  13     2.9013         0           100         100             0
  14     3.0222         0           100           0           100
```

The cliff moves from between N=3/4 to between N=13/14 — a **13-configuration
calendar budget against 3**. The cliff is a calendar refusal (amendment 001
measured it byte-identical under D1); only the span moves it, which is why it
appears in this record and could not appear in that one.

### minBTL in years (`power.min_btl_years`, the closed form, N = 1…14)

```
 N:        1      2      3      4      5      6      7      8      9     10     11     12     13     14
 years: 0.000  0.270  0.727  1.107  1.422  1.690  1.923  2.129  2.313  2.479  2.632  2.772  2.901  3.022
```

`max_configurations(0.9993) = 3`; `max_configurations(2.9979) = 13`
(= `max_configurations(1.0)` / `max_configurations(3.0)` — the rounded spans
change nothing).

### Tests re-measured (the failing of these was the designed signal)

| Test | What moved |
|---|---|
| `tests/afml/test_power.py::…::test_live_oos_span_tracks_the_research_window_constant` | RENAMED `…is_derived_from_the_windows_config_not_mirrored` and inverted: it no longer pins `365` (a pin would turn the operator's flip into a red build); it pins the three-way tie config == `windows.oos_span_days_in_force()` == `power.LIVE_OOS_SPAN_DAYS`. |
| `tests/afml/test_power.py::TestAcceptanceCriterion::test_that_region_is_not_reached_on_the_live_one_year_window` | RENAMED `…on_a_one_year_window`: the pinned claim is about a fixed 1-year span, not about whichever value the config carries. |
| `tests/agents/research/test_windows.py` (new) | Default-path derivation == explicit-config-value derivation; both 365 and 1095 derive R10-valid layouts from the REAL registry with the exact requested span; the 730-day discovery cost is pinned day-for-day; a broken span config raises `WindowDerivationError` while explicit args and env overrides still work. |
| `tests/afml/test_research_windows_config.py` (new) | Every fail-loud arm of the loader: missing file, malformed YAML, non-mapping, missing/wrong `schema_version`, missing key, string/float/bool/null/list values, non-positive values. The shipped-config test asserts a positive integer and DELIBERATELY not the value. |
| `tests/afml/test_power.py::…::test_cli_default_span_sweep_really_holds_events_per_year` | The sweep's first-block event count was hardcoded `[60, 120, 180, 240]`; now derived as `round(60 · span)` from the sweep itself. Found by the two-state verification below — the only test in either suite that a config flip reddened. |
| Everything else | UNCHANGED — no golden power pin moved, because the shipped config carries the same 365 the retired literal carried. |

**Two-state verification, run before staging:** the full `tests/afml` +
`tests/agents/research` suites are green with the config at **365** (1057
passed, 2 skipped) AND temporarily flipped to **1095** (1057 passed, 2
skipped; config restored to 365 before commit). The operator's ratifying flip
cannot redden the build.

---

## §6 — What D3 does NOT fix

| # | Not fixed | Why not |
|---|---|---|
| N1 | **The DSR's variance denominator** (amendment 001 §3a required follow-up). Noise-pass 0.23–0.27 on autocorrelated daily series, measured span-invariant here (§2). The window merely re-orders which leg binds. | A verdict-changing repair with its own §2-style record; must not be bundled. Until it lands, no adjudication may treat the DSR leg as calibrated (am-001 §3a binds). |
| N2 | **The iid ≈ 5–8 % SURVIVE floor** (0.072 → 0.077). | Set by the DSR leg's fixed size, span-invariant by construction. Claiming the flip reduced it would be false; §3 item 2. |
| N3 | **The LOCK-052 D4.5 gate-question redesign.** This record NARROWS the register (it prices and, if the operator flips, resolves the "1-year confirmatory window" entry) but SETTLES NEITHER the four-metric conjunction-vs-ranking-tournament question NOR the survivability question ("can this position, at this size, hurt me more than I have pre-committed to lose?"). A 3-year window makes the existing question better-powered; it does not make it the right question. | Operator, with evidence, per D4.5. |
| N4 | **The multiplicity aggregation mode.** A monotone `cumulative_configurations` counter re-binds ANY finite window's budget eventually (§D3.4). | Proposed for separate resolution; on the D4.5 register; flipping `config/generated_multiplicity.yaml` needs its own measured record. |
| N5 | **`sigma_SR`** (LOCK-035 am-002): nothing populates `trial_sharpes`; the DSR remains an upper bound. | Unchanged; must never be bundled with a power change. |
| N6 | **Single-path evidence.** Three years of one realized market path ≠ three independent confirmations; a backtest window ≠ wall-clock live evidence. The flip buys statistical resolution against the path we have, nothing more. | Not fixable by any window. Named so the 0.065 is not read as 0.065-per-independent-trial. |
| N7 | **Coverage-edge staleness interaction.** The OOS window ends at `coverage_end − 65 d` = 2026-04-20 under BOTH values; only mirror top-ups (operator-run, LOCK-048 am-001) advance it. A 3-year window does not make the evidence fresher — it makes it longer. | Mirror cadence is an operator/data matter, not a gate matter. |

---

## §7 — The panel generator (rebuilt; stated so §2 is reproducible)

Amendment 001 §7's generator, re-implemented from its published spec with no
deviations: `n_days` consecutive BUSINESS days (`pandas.bdate_range` from
2024-07-01); for business day `k` and each of `m_per_day` names `j`,
`shock[k, j] = sqrt(rho) · f[k] + sqrt(1 − rho) · e[k, j]` with `f`, `e` iid
standard normal (one common daily factor ⇒ within-day cross-sectional
correlation exactly `rho`); an event on every `(day, name)` pair held `h`
business days, `pnl[k, j] = sigma · Σ_{i=k}^{min(k+h−1, n_days−1)} shock[i, j]`;
`h` fixed when `hold` is an int, drawn uniformly per event from the set when a
tuple (the 3–7-day case); `sigma = 0.01` (scale-free); the mean is exactly
zero ⇒ TRUE annualized Sharpe 0. Per draw the RNG (single
`numpy.random.default_rng(20260728)` stream) draws `f`, then `e`, then the
hold matrix. The reported statistic is the D1 gate's own
`t = net_sharpe · sqrt(n_trade_dates / trade_dates_per_year)`.

Deltas from amendment 001's runs, both declared: `n_days = 753` (= 3 × 251)
for the 1095-day state, and the DSR-leg diagnostic column (§2, table 4),
which amendment 001 did not tabulate. **Verification:** the `n_days = 251`
column reproduces amendment 001 §2's AFTER (default and declared-H=7) cells
identically to three decimals at every geometry measured here — the rebuild
is the same generator, not a similar one.

---

## §8 — Conditions (revoke or amend if)

1. **The operator's flip is the value's ratification.** Merging this record
   with `oos_span_days: 365` unchanged ratifies ONLY D3.1/D3.2 (re-siting +
   derived coupling) — a legitimate outcome, byte-identical behaviour.
   Merging with the config flipped to 1095 ratifies the proposed value, and
   §2/§5's AFTER columns become the operative calibration of record.
2. **No pre-flip hypothesis gets the new window as clean OOS.** Anything
   mined, backlogged, or adjudicated against the 365-day layout has seen up
   to ~22 months of the proposed window inside its discovery span (D3.5).
   Re-adjudicating any archived campaign on the 3-year window requires the
   operator to declare, in the authorizing record, whether the
   re-adjudication may write a cemetery row (amendment 001 §8 clause 2,
   carried forward unchanged).
3. **Any further change to `oos_span_days` re-measures §2 and §5** at the new
   value before it is merged — this record is the discharge of amendment 001
   §8 clause 6 and inherits its obligation.
4. **The DSR-HAC follow-up remains REQUIRED** (amendment 001 §3a). If it
   lands, its record must re-publish §2's SURVIVE tables at the
   then-in-force window; the 0.065 here assumes the current DSR leg.
5. **Multiplicity re-binding tripwire.** When the generated family's
   effective cumulative configuration count approaches
   `max_configurations(span-in-force)`, §D3.4's proposal must be resolved by
   the operator BEFORE the counter crosses it — arriving at the cliff and
   then relitigating the aggregation under pressure is how counters get
   quietly reset, and LOCK-036 exists because that must never happen.
6. **LOCK-027 §7 tripwire.** No literal in `gates.py`'s constant block moved
   here (`SHIP_*`, `STAGE_A_*`, `BH_FDR_Q`, `BINOM_ALPHA`,
   `TRADING_DAYS_YEAR`, `DEFAULT_H_MAX_TRADING_DAYS` all untouched;
   `tests/afml/test_gates.py::TestD1MovesNoShipConstant` still pins them). If
   a future revision of this amendment moves one, it ceases to be an
   amendment to LOCK-027 and becomes a replacement of it (LOCK-049 §D1.2(c)).
7. **This record resolves no LOCK-051 §D6 parameter.** IND-10 remains blocked
   by P1–P9; the §5 budget table changes the arithmetic of any future IND-10
   packet's `N_max` disclosure, nothing else.

---

## §9 — Scope and execution

| Change | Path | Owner |
|---|---|---|
| D3.1 config (value in force 365; 1095 proposed) | `config/research_windows.yaml` | **operator sets the value** (LOCK-040 §D6.1); file ships by ordinary PR (LOCK-052 D4.2) |
| D3.1/D3.2 loader | `src/optionsr/lib/afml/research_windows.py` | lead-platform (`src/optionsr/lib/**`) |
| D3.1 fail-loud wiring | `src/optionsr/agents/research/windows.py` | lead-runtime (`src/optionsr/agents/**`) |
| D3.2 derived coupling | `src/optionsr/lib/afml/power.py` | lead-platform |
| Tests | `tests/afml/test_research_windows_config.py` (new), `tests/afml/test_power.py`, `tests/agents/research/test_windows.py` | with their surfaces |
| Ratification | `optionsr_logs/decisions/**`, `lock_manifest.txt` | **operator only** (LOCK-040 §D4, am-003 §A1/§A2) |

**No hash-pinned path is touched.** `lock_manifest.txt` contains zero `.py`
entries and no `config/research_windows.yaml` entry (the file is new);
`config/ship_rule.yaml` and `config/generated_multiplicity.yaml` are not
edited. `gates.py` is not edited at all.

---

## Signatures

| Role | Name | Date | Disposition |
|---|---|---|---|
| Drafted + implemented + measured | Research (methodology track), branch `feat/gate-window-3y` off `main` 305a382 | 2026-07-30 | STAGED — not in force |
| Reviewed | — pending | — | — |
| **Ratified — Operator** | — pending. Ratification completes on the operator-directed squash-merge: the INTEGRATOR moves this file out of `_staging/` into `optionsr_logs/decisions/` and appends its sha256 to `lock_manifest.txt` in the same commit (LOCK-049 §D1.5); the operator's edit (or non-edit) of `config/research_windows.yaml` in that merge sets the value (§8 clause 1). | — | — |

**END RECORD.**
