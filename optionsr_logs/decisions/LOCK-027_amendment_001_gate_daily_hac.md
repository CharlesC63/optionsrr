# LOCK-027 amendment 001: gate power, **D1 (SIZE) only**

> **Status:** RATIFIED (operator directive 2026-07-30 "I agree with your rec";
> ratification completes on the operator-directed squash-merge of PR #313,
> which moves this file out of `_staging/` and pins it in `lock_manifest.txt`).
>
> This file sits in `optionsr_logs/decisions/_staging/` — NOT in the operative
> `optionsr_logs/decisions/` root — by operator direction (PR #313 Option A,
> item B1, `optionsr_logs/memos/PR313_DECISION_PACKET_2026-07-30.md`). The
> decisions root is operator-only for every quant (LOCK-040 §D4) and for every
> Lead identity (LOCK-040 amendment 003 §A1/§A2). At the operator-directed
> squash-merge of PR #313 the INTEGRATOR moves this file out of `_staging/`
> into `optionsr_logs/decisions/` and appends its sha256 to
> `optionsr_logs/decisions/lock_manifest.txt` **in the same commit**
> (LOCK-049 D1.5). Only that merge completes ratification; nothing in
> `_staging/` is in force.
>
> **Amends:** LOCK-027 (validation-stack recalibration) §2, §3, §4. It does NOT
> amend §7: no pre-registered constant moves (§4 below is the discharge).
> **Interacts with, does not amend:** LOCK-025 (haircut fenced report-only),
> LOCK-031 §D3 (uniqueness deferral), LOCK-035 am-002 (the `sigma_SR` seam),
> LOCK-036 (fail-closed manifest guard), LOCK-049 §D1.2(c) (standing-process
> gate changes), LOCK-051 §D2/§D3.
>
> **Scope note — this is D1 ONLY.** The parent redraft carried D1 (SIZE), D2
> (MULTIPLICITY) and D3 (SPAN). D2 and D3 are deliberately NOT in this record.
> They relax the confirmation leg and must be re-measured at a new OOS window
> before they can be priced; D1 is the only one of the three that is safe on its
> own, and it is the precondition for the other two (§8 clause 1).
> ~~Ratifying D1 alone leaves the gate strictly tighter than today, never
> looser.~~ **STRUCK 2026-07-30 (PR #313 decision packet, blocker 1): the claim
> is FALSE for one class.** D1.4(a) converts a class of gate FAILs into
> UNDERPOWERED — a campaign with ≥ 30 events (and ≥ minBTL) on < 30 distinct
> trade dates was FAIL-and-bury under the pre-D1 gate and routes UNDERPOWERED
> (reported, no burial) under D1. On that one class D1 is looser, DELIBERATELY —
> see D1.4(b), which defines the class, and D1.4(c), which sets its re-proposal
> semantics. Everywhere else D1 tightens the statistic or is inert.
>
> **Number provenance.** LOCK-027 has no ratified amendment today;
> `lock_manifest.txt` carries no `LOCK-027_amendment_*` entry. This is therefore
> **amendment 001**. It supersedes the bundled draft
> `~/optionsrr_tranche2_bundles/DRAFT_LOCK-027_amendment_001_gate_power.md`,
> which is withdrawn.
>
> **Drafted:** 2026-07-28. **Implementation:** branch
> `feat/gate-d1-hac-variance`, cut from `origin/main` at **bcdd5f5**. Every
> number below was measured by the author against the REAL gate on that branch,
> with the BEFORE column measured against `origin/main` itself.
>
> **Re-measured post-rebase (2026-07-30, PR #313 Option A item 5).** The branch
> was rebased onto local `main` at **84664a6** (clean; no conflicts). The full
> §1/§2 BEFORE/AFTER matrix was re-run — §7 generator, same seed 20260728, same
> 400 draws, same 251 business days, BEFORE = `main` **84664a6**, AFTER = the
> rebased branch at the default `H = 21` and at declared `H = 7` — and **every
> cell of every table reproduced identically to three decimals** (headline
> confirmations: null sd 7.468 → 1.188 and SURVIVE 0.415 → 0.195 at 20/day
> ρ = 0.6 3–7-day holds; SURVIVE 0.450 → 0.215 at 5-day holds; 0.347 → 0.085
> at ρ = 0.6 1-day; iid 0.072 → 0.072). The rebase changed no gate behaviour.
>
> **Research loop status at drafting:** HARD-PAUSED. Nothing here resumes it.

---

## §1 — The defect, measured

`gates._annualized_sharpe` returned `mean / std * sqrt(events_per_year)` on the
**per-event** net-P&L series, and `dsr.deflated_sharpe` divided by `(T − 1)` on
that same per-event series. Both treat every concurrent event as an independent
observation. The fund's events are not independent: the live geometry is ~20
cross-sectionally correlated mega-cap legs opened per session and held several
sessions (`GEN-termslope-calm-condor-01` fires 1285 times in one OOS year on a
20-name universe at 3–7 DTE).

**Measured, driving the REAL `gates.delta1_oos_verdict` on PURE NOISE** — true
annualized Sharpe exactly 0 by construction — at 251 business days, 400 draws,
seed 20260728, `binom_p` held passing at 1e-6, panel generator documented in §7:

| case | null sd of t | P(reported Sharpe > 1.0) | SURVIVE rate |
|---|---:|---:|---:|
| iid, 1 event/day, 1-day hold | 1.019 | 0.188 | 0.072 |
| 20/day, ρ=0.0, 1-day | 1.069 | 0.163 | 0.050 |
| 20/day, ρ=0.6, 1-day | 3.843 | 0.415 | 0.347 |
| **20/day, ρ=0.6, 3–7-day holds** | **7.468** | **0.455** | **0.415** |
| **20/day, ρ=0.7, 3–7-day holds** | **8.018** | **0.458** | **0.425** |
| 20/day, ρ=0.6, 5-day | 8.693 | 0.477 | 0.450 |
| 20/day, ρ=0.6, 10-day | 12.404 | 0.485 | 0.463 |
| 20/day, ρ=0.6, 21-day | 18.276 | 0.477 | 0.472 |

1.000 is a correctly sized statistic. At the fund's own shape the gate's
standard error is understated by a factor of **7.5–8.0** and **45.5 %** of pure
noise reports an annualized Sharpe above `SHIP_SHARPE_MIN = 1.0`.

Note the two ρ = 0 rows: at zero within-day correlation the statistic is already
correctly sized (1.019 / 1.069). Genuine breadth across independent legs is free
and stays free. Only *correlated* breadth is spurious, and the gate charged
nothing for it.

**Correction to the parent redraft's own figures.** The redraft's §1 F6 table
reported inflation factors of 2.24–11.14 and false-advance rates of
0.210–0.450. Measured here against the real gate, the inflation factors are
3.84–18.28 — **larger** than the redraft claimed — while the false-advance
rates reproduce (0.347–0.472 against 0.210–0.450). The redraft's numbers came
from a proposal-side reimplementation; these come from `gates.py` itself.

---

## D1 — SIZE: both legs compute the Sharpe and the DSR on a calendar-day-aggregated, HAC-annualized series

**D1.1** `gates.stage_b_gate` and `gates.delta1_oos_verdict` SHALL, before
computing `net_sharpe`, `sharpe_legacy252` and `dsr`, aggregate the net-P&L
series to a **calendar-day series** by SUMMING all events sharing a trade date.
The `event_times` array both legs already receive carries those dates.
Implemented as `gates.calendar_day_aggregate`. Same-day cross-sectional
concurrency is handled **exactly** by the summation — no correlation is
assumed, estimated or fitted, because the day's P&L is simply the day's P&L.

*Degradation is reported, never silent.* When the series cannot be grouped by
date — no `event_times`, a length mismatch against the P&L array, or an
unparseable timestamp — the helper returns the per-event series unchanged and
sets `calendar_aggregated = False`, which is published on the verdict (D1.5).
It never drops a row and never mis-buckets one.

**D1.2** The annualized Sharpe SHALL be
`sqrt(trade_dates_per_year) · mean(daily) / sqrt(LRV)`, where `LRV` is the
Newey–West Bartlett long-run variance of the daily series at bandwidth
`L = 2 · H_max`. Implemented as `gates.hac_annualized_sharpe`, which REUSES
`gates.newey_west_tstat` — that function already computes exactly this LRV and
returns `mean / sqrt(LRV / n)`, so the annualized Sharpe is that t multiplied by
`sqrt(trade_dates_per_year / n)`. Nothing is reimplemented and no constant is
introduced.

**D1.2(a) — the annualization basis, OPERATIVE (promoted from a deviation box
2026-07-30, PR #313 decision packet blocker 4).** `trade_dates_per_year` is the
**measured trade-date rate** `n_trade_dates / span_years`, computed by reusing
`gates.events_per_year` on the distinct trade dates, so it inherits the same
first-to-last / 365.25 rule and the same degenerate-span fallback LOCK-027 §3
already ratified. This is the clause the operator ratifies, and it is exactly
what `gates.hac_annualized_sharpe` computes — **the ratified formula IS the
implemented formula.**

~~The parent redraft stated the basis as a literal `sqrt(252)`.~~ **STRUCK as
the operative basis; superseded by the measured rate above.** The measurement
that forces the supersession: a literal `sqrt(252)` is the annualized Sharpe
only when `daily` is a COMPLETE trading-session series, but
`calendar_day_aggregate` produces one row per **active** trade date (those are
the only dates `event_times` carries), so a literal 252 annualizes a sparse
campaign as though it traded every session, over-stating its Sharpe by
`sqrt(252 · span_years / n_trade_dates)`. MEASURED on an 86-event /
86-trade-date OOS year (86 is one of the OOS event counts in the
campaign-artifact census the parent redraft's F5 cites), span 0.9281y: the
literal-252 reading annualizes by **1.649×** more than the trade-date rate — a
NEW inflation of exactly the kind D1 exists to remove, on the sparse half of
the fund's own campaign mix.

The measured rate is not a weakening: for a session-dense campaign (the
~20-per-session geometry D1 was written for) the measured rate IS ~252 and the
statistic is the parent redraft's formula verbatim; and it can never exceed the
naive statistic's own annualization factor, because distinct trade dates can
never outnumber events. **The operator ratifying this record is ratifying the
measured rate, not the literal 252.**

**D1.3** `H_max` is the campaign's **pre-registered** maximum holding horizon in
trading days — target DTE plus the management-hold buffer. It is per-campaign
declared DATA, **not** a gate constant, and it is never fitted from the realized
returns. It is plumbed `EdgeSpec.h_max` → `Hypothesis.params["h_max"]` →
`CampaignResult.h_max` → `agents.research.gate.evaluate_gate` → both legs, and
`loop._write_prereg` writes a dedicated **"Pre-registered gate parameters"**
block naming `H_max` and `L` BEFORE the campaign runs. A declared value that is
not a positive integer fails CLOSED (`EdgeSpec.__post_init__` and
`gates.resolve_hac_bandwidth` both raise) rather than silently inheriting the
default.

**D1.3(a) — the default, and the measurement that chose it.** A campaign that
declares no `H_max` resolves to `gates.DEFAULT_H_MAX_TRADING_DAYS = 21`. The
naive intuition — "a larger default is more conservative" — is **false, and
measured false**. Once `L` grows relative to the sample the Bartlett long-run
variance becomes a noisy estimate and the statistic's size DEGRADES again.
Measured null standard deviation of `newey_west_tstat` on the calendar-day
series of a pure-noise panel (251 business days, 20 names/day, ρ = 0.6, 600
draws, seed 20260728; 1.000 == correctly sized):

```
 true hold |  H=1   H=3   H=5  H=10  H=21  H=42  H=63
 ----------+------------------------------------------
      1    | 1.081 1.110 1.136 1.195 1.332 1.593 1.856
      3    | 1.302 1.202 1.200 1.238 1.367 1.630 1.897
      5    | 1.576 1.289 1.255 1.273 1.393 1.659 1.931
    3-7    | 1.468 1.159 1.106 1.102 1.202 1.455 1.708
     10    | 2.180 1.574 1.405 1.355 1.446 1.710 1.984
     21    | 3.260 2.254 1.896 1.586 1.579 1.830 2.120
     42    | 4.961 3.368 2.780 2.190 1.874 2.071 2.402
```

The four holding-period books of `docs/sleeves/catalog.md` span intraday (H0) to
2–8 weeks (H3, ~10–40 trading days), so the default must behave over true holds
1..42. Over that range the WORST-CASE null sd is **1.874 at H = 21**, against
2.190 at H = 10, 2.071 at H = 42 and 4.961 at H = 1. **21 is the minimax
choice**, and it is also one calendar month — the standard options management
horizon. The value is test-pinned
(`tests/afml/test_gates.py::TestHacBandwidthResolution::test_default_value_is_pinned`);
moving it is a methodology change that must re-publish this table.

**D1.4** `dsr.deflated_sharpe` SHALL be supplied the AGGREGATED daily series.
Its `(T − 1)` variance denominator then counts trading days, not concurrent
events. **No change to `dsr.py`.**

**D1.4(a) — consequence, stated rather than discovered.** `deflated_sharpe`
raises below `T = 30`, so the existing `STAGE_A_MIN_EVENTS` minimum-observations
precondition now also applies to the **trade-date count**. A campaign with
enough events but too few distinct sessions has no computable DSR, and that
routes to **UNDERPOWERED** — reported, no FAIL, no cemetery row — exactly as too
few events already does. It MUST NOT fall through to FAIL via the non-finite
DSR: a refusal to measure is not a refutation. No new constant is introduced;
the existing `STAGE_A_MIN_EVENTS = 30` is reused unchanged.

**D1.4(b) — this is a DELIBERATE, operator-ratified disposition change, and
here is the class it moves.** Burial disposition is LOCK-surface doctrine
(LOCK-052 D2 required a ratified LOCK to move ONE campaign's disposition), so
this clause names the change explicitly rather than leaving it implicit in
D1.4(a)'s routing:

* **The class:** campaigns with **≥ 30 events** (`n ≥ STAGE_A_MIN_EVENTS`, and
  `n ≥ minBTL`) falling on **< 30 distinct trade dates** — exactly the dense
  concurrent geometry D1 is written for (e.g. 20 legs/day over 25 sessions =
  500 events on 25 dates).
* **Before D1:** the gate evaluated all four metrics on such a campaign and a
  FAIL buried it (cemetery row + moratorium).
* **Under D1:** it routes **UNDERPOWERED** — reported, **no burial**. Both legs
  implement this (`gates.stage_b_gate` adds `n_days < STAGE_A_MIN_EVENTS` to
  the underpowered disjunct; `gates.delta1_oos_verdict` likewise) and NaN the
  DSR below 30 trade dates.
* **Why this is correct and not an escape hatch:** the pre-D1 four-metric
  evaluation of this class was computed on a statistic whose standard error is
  understated 7.5–8.0× at this exact geometry (§1). A burial produced by that
  statistic is not a refutation — it is noise adjudicated as if it were
  measurement. Refusing to adjudicate below 30 distinct sessions is the honest
  disposition; the campaign is neither advanced nor buried, and D1.4(c) makes
  sure the refusal is not a free pass either.
* **The operator ratifying this record ratifies this disposition change
  knowingly.** It is the one place D1 is looser than the pre-D1 gate (see the
  struck scope-note claim above).

**D1.4(c) — re-proposal semantics for a trade-date-UNDERPOWERED campaign:
PARK, never a free re-run.** Mirroring LOCK-052 D3.4: the campaign's trigger /
dedup keys remain **OCCUPIED** in the generated registry — no re-proposal of
the same trigger under a fresh id. A trade-date-UNDERPOWERED campaign
**re-enters via the retest queue under the SAME edge_id when its window
lengthens** — i.e. when accumulated coverage supplies ≥ 30 distinct trade
dates — re-testing on completed data, not double-spending trials. Its trial
count remains on the monotonic high-water counter (LOCK-011/036); the
UNDERPOWERED routing vacates nothing and resets nothing. There is no path by
which going UNDERPOWERED buys a campaign a fresh multiplicity budget or an
immediate re-roll on the same window.

**D1.5** Both verdict dataclasses, the `GateOutcome.metrics` record and the 0DTE
study's `StageBCell` SHALL publish `h_max`, `hac_lag` (`L`), `h_max_declared`,
`n_trade_dates`, `trade_dates_per_year`, `calendar_aggregated`, the naive
`sqrt(events/yr)` Sharpe (`sharpe_naive_events`) and the RATIO
`concurrency_ratio = naive / HAC`, for BOTH legs. A ratio far from 1.0 is the
campaign telling the reader how much of its apparent edge was concurrency.

**Why this and not AFML §4.4 average uniqueness.** Uniqueness is the textbook
object and the right long-run target, but it needs per-event holding spans and
`campaign_runner` populates `exit_times` only for the debit-vertical sim,
leaving `[None] * len(net_pnls)` everywhere else. Same-day aggregation needs
nothing that is not already on the wire, and it handles cross-sectional
concurrency EXACTLY. Multi-day overlap is what the HAC term handles,
approximately. When `exit_times` are populated for every sim, D1.2's bandwidth
should be superseded by the uniqueness estimator (§8 clause 3).

---

## §2 — BEFORE / AFTER, at the fund's own event geometry

Same generator, same seed, same 400 draws, same 251 business days. BEFORE is
`origin/main` at **bcdd5f5**; AFTER is `feat/gate-d1-hac-variance`. "AFTER
(default)" is `H_max = 21` — what a campaign that declares nothing actually runs
at today. "AFTER (declared 7)" is what a 3–7-day-hold campaign gets once it
pre-registers its own horizon, which is the point of D1.3.

### Null standard deviation of the test statistic (1.000 == correctly sized)

| case | BEFORE | AFTER (default H=21) | AFTER (declared H=7) |
|---|---:|---:|---:|
| iid, 1/day, 1-day | 1.019 | 1.267 | 1.102 |
| 20/day, ρ=0.0, 1-day | 1.069 | 1.269 | 1.128 |
| 20/day, ρ=0.6, 1-day | 3.843 | 1.372 | 1.173 |
| **20/day, ρ=0.6, 3–7d** | **7.468** | **1.188** | **1.092** |
| **20/day, ρ=0.7, 3–7d** | **8.018** | **1.187** | **1.090** |
| 20/day, ρ=0.6, 5-day | 8.693 | 1.434 | 1.267 |
| 20/day, ρ=0.6, 10-day | 12.404 | 1.490 | 1.377 |
| 20/day, ρ=0.6, 21-day | 18.276 | 1.619 | 1.734 |

### Fraction of PURE NOISE reporting an annualized Sharpe > `SHIP_SHARPE_MIN`

| case | BEFORE | AFTER (default H=21) | AFTER (declared H=7) |
|---|---:|---:|---:|
| iid, 1/day, 1-day | 0.188 | 0.233 | 0.205 |
| 20/day, ρ=0.0, 1-day | 0.163 | 0.220 | 0.190 |
| 20/day, ρ=0.6, 1-day | 0.415 | 0.225 | 0.193 |
| **20/day, ρ=0.6, 3–7d** | **0.455** | **0.205** | **0.182** |
| **20/day, ρ=0.7, 3–7d** | **0.458** | **0.207** | **0.185** |
| 20/day, ρ=0.6, 5-day | 0.477 | 0.233 | 0.223 |
| 20/day, ρ=0.6, 10-day | 0.485 | 0.237 | 0.237 |
| 20/day, ρ=0.6, 21-day | 0.477 | 0.247 | 0.285 |

### Full delta-1 SURVIVE rate on pure noise (`n_trials = 1`, `binom_p` passing)

| case | BEFORE | AFTER (default H=21) | AFTER (declared H=7) |
|---|---:|---:|---:|
| iid, 1/day, 1-day | 0.072 | 0.072 | 0.072 |
| 20/day, ρ=0.0, 1-day | 0.050 | 0.048 | 0.048 |
| 20/day, ρ=0.6, 1-day | 0.347 | 0.085 | 0.085 |
| **20/day, ρ=0.6, 3–7d** | **0.415** | **0.195** | **0.182** |
| **20/day, ρ=0.7, 3–7d** | **0.425** | **0.198** | **0.185** |
| 20/day, ρ=0.6, 5-day | 0.450 | 0.215 | 0.220 |
| 20/day, ρ=0.6, 10-day | 0.463 | 0.235 | 0.237 |
| 20/day, ρ=0.6, 21-day | 0.472 | 0.247 | 0.285 |

---

## §3 — Verdict against the redraft's own claims

The parent redraft made two quantitative claims about D1. Both are checked here
against the implementation, and **one of them does not survive.**

> **THE OPERATIVE EVIDENCE BASE OF THIS RECORD IS §2's MEASURED TABLES, not the
> parent redraft's claims** (redraft 2026-07-30 per PR #313 decision packet
> blocker 4). Every parent-redraft number that did not reproduce against the
> real gate is STRUCK below and carries no ratification weight. What the
> operator ratifies: SURVIVE on pure noise at the fund's 5-day-hold geometry
> moves **0.450 → 0.215** (2.1×) — ~~0.412 → 0.075 (5.5×)~~ **STRUCK, not
> reproduced** — and the residual size distortion **exceeds the redraft's
> "10–26 %" band at 10–21-day holds (49–62 % at the default bandwidth)** —
> ~~a flat "10–26 % residual"~~ **STRUCK, holds only up to ~1-week holds.**

### Claim 1 — "residual understatement 124–1014 % → 10–26 %"

**PARTIALLY CONFIRMED — the band claim is STRUCK beyond one-week holds.**
Restated as null sd (1.000 == correctly sized), the claim is BEFORE 2.24–11.14,
AFTER 1.10–1.26.

* **BEFORE is worse than claimed.** Measured 3.84–18.28 at ρ > 0 (284 %–1728 %
  understatement), against the claimed 2.24–11.14.
* **AFTER is inside the claimed band at the fund's own shape and outside it at
  longer holds.** At 20/day ρ = 0.6–0.7 with 3–7-day holds — the shape the
  amendment is written about — the residual is **18.8 % at the default H = 21**
  and **9.0–9.2 % with H = 7 declared**. At 10-day holds it is 49.0 % (default)
  / 37.7 % (H = 7); at 21-day holds 61.9 % / 73.4 %. The "10–26 %" band holds
  for holds up to about a week and does not hold beyond it.
* **The default costs size on short-hold campaigns.** At H = 21 the iid row
  moves 1.019 → 1.267: an iid campaign that declares nothing pays 25 % of
  spurious standard-error *widening*. That is conservative (it can only reduce
  advances) but it is a real Type-II cost and it is the price of a
  one-size-fits-all default. Declaring `h_max` removes most of it.

### Claim 2 — the redraft's T1 table ("0.412 → 0.075" at 20/day ρ0.6 5-day)

**NOT REPRODUCED — STRUCK from the ratification evidence base.** Measured
against the real gate: **0.450 → 0.215** at the default and 0.220 at H = 7 — a
2.1× reduction, not the 5.5× the T1 table claims
(`REDRAFT_LOCK-027_amendment_001_gate_power.md:528`). The measured numbers are
what the operator ratifies. Two reasons, both measured, both structural:

1. **The DSR leg is not HAC-corrected, by D1.4's own instruction.** D1.4 hands
   `deflated_sharpe` the daily series and says "no change to `dsr.py`". The
   daily series of a 3–7-day-hold campaign is still positively autocorrelated,
   and the DSR's `(T − 1)` denominator does not price that. The redraft's T1
   numbers are only reachable if the DSR hurdle is ALSO computed on a HAC
   variance, which D1.4 does not authorise. **Whoever ratifies D1 should expect
   0.18–0.22, not 0.075.**
2. **The one-year window has an information floor that no gate change moves.**
   With a correctly sized statistic the standard error of a one-year annualized
   Sharpe is ≈ 1.0, so a Sharpe-1.0 threshold cannot be resolved. Measured on
   the iid row, where there is no concurrency at all to remove: **0.188 of pure
   noise clears Sharpe > 1.0 BEFORE and 0.233 AFTER.** Roughly the whole
   residual at the fund's shape is this floor, not concurrency.

**What D1 does deliver, stated plainly:** the concurrency-driven part of the
false-advance rate is removed almost entirely (ρ = 0.6, 1-day holds:
0.347 → 0.085, a 4.1× reduction, with no window-length confound), and the
reported Sharpe stops being a function of how the day's P&L was sliced. What
remains is a window-length problem and a DSR-variance problem, both named here
so neither can be claimed as fixed.

---

## §3a — Population scope (inscribed 2026-07-30, PR #313 decision packet blocker 3)

**Whom D1 protects, and whom it does not.** Stated so no adjudication decision
can silently assume a calibration this record does not establish.

* **D1 protects FUTURE dense-concurrency geometry** — the ~20-correlated-legs
  -per-session shape the live roster implies (`GEN-termslope-calm-condor-01`
  fires 1285 times in one OOS year on a 20-name universe). That is the
  population §1/§2 measure and the population on which the 7.5–8.0× standard-
  error understatement was real.
* **On the CURRENT archived population D1 is mostly inert.** 44 of 48 archived
  campaigns run ~1 event/session; there D1.1 calendar-day aggregation is a
  cardinality no-op (every event is its own trade date). Measured: SURVIVE is
  **byte-identical BEFORE = AFTER at every span for 1-day holds, and at nearly
  all spans for 3–7-day holds**, on that sparse geometry.
* **What still binds on those 44/48 is the DSR leg — and it is NOT calibrated.**
  `dsr.deflated_sharpe` still divides by `(T − 1)` on a series that D1 makes
  daily but not independent (D1.4's own instruction: no change to `dsr.py`;
  §6 N1). On sparse multi-day-hold campaigns the un-HAC'd DSR leg is the
  binding leg, and pure noise still SURVIVEs **~23–27 % at sparse 3–7-day
  holds** (and ~20 % at fund geometry; the Sharpe leg alone passes pure noise
  18–25 % from the one-year-window information floor, §6 N2).
* **The default bandwidth has a measured cost on exactly that sparse
  population.** At the default `H = 21` (`L = 42`) the Bartlett LRV on short
  iid series RAISES the Sharpe-leg pass rate on pure noise (iid row:
  0.188 → 0.233) and roughly doubles estimator bias at 35-session spans.
  Declaring a campaign's true `h_max` removes most of it (§2). **Default-`h_max`
  policy for sparse short-hold campaigns is an OPEN OPERATOR DECISION** — this
  record ratifies the minimax default for the undeclared case only (D1.3(a)).

**REQUIRED FOLLOW-UP — the DSR-HAC repair.** The DSR variance repair (replacing
the `(T − 1)` per-observation denominator with a HAC long-run variance, or an
equivalent effective-sample-size correction) is hereby named a **required
follow-up amendment**. It MUST carry its own §2-style BEFORE/AFTER measurement
at both the dense and the sparse geometry, and **until it is ratified, no
campaign adjudication may treat the DSR leg as calibrated** — a DSR-leg FAIL on
a sparse multi-day-hold campaign is a verdict from a statistic measured here to
pass pure noise 23–27 %, and must be read with §3a in hand. This binds the
adjudication reader, not the gate code: the gate keeps computing and publishing
the DSR leg exactly as D1.4 states.

**AC — NO CONSTANT MOVES.** No literal in `gates.py`'s pre-registered-threshold
block changes value: `SHIP_AUC_MIN` 0.55, `SHIP_PATH_IC_MIN` 0.04,
`SHIP_DSR_MIN` 0.95, `SHIP_SHARPE_MIN` 1.0, `STAGE_A_MIN_EVENTS` 30,
`STAGE_A_MIN_EFFECT_BPS` 1.0, `STAGE_A_MIN_TSTAT` 2.0, `BH_FDR_Q` 0.10,
`BINOM_ALPHA` 0.05, `TRADING_DAYS_YEAR` 252.0. All ten are asserted unchanged in
`tests/afml/test_gates.py::TestD1MovesNoShipConstant`. `config/ship_rule.yaml`
is untouched, so its `lock_manifest.txt` pin needs no re-etch. **D1 changes the
STATISTIC the thresholds are applied to; it changes no threshold.** → **PASS.**

`DEFAULT_H_MAX_TRADING_DAYS = 21` is a NEW module-level value and the record must
be honest about it: it is a **variance-estimator bandwidth**, it sets no pass/fail
level, it appears in no comparison against a metric, and it is the documented
fallback for a per-campaign PREREG parameter. It lives in `gates.py` because
LOCK-027 §7 requires gate parameters to have exactly one home. If a future
revision moves a threshold, that revision ceases to be an amendment to LOCK-027
and becomes a replacement of it (LOCK-049 §D1.2(c)).

**AC — SIZE.** Under the fund's own event geometry the delta-1 leg's advance rate
at TRUE annualized Sharpe 0 shall be materially reduced and the statistic's null
sd brought near 1.0. *Measured: null sd 7.468 → 1.188 (default) / 1.092
(declared), SURVIVE 0.415 → 0.195 / 0.182.* → **PASS on the size of the
statistic; the residual advance rate is 0.18–0.22, not the redraft's 0.075, and
§3 names why.**

**AC — INERT WHERE THERE IS NO DEPENDENCE.** *Measured: the ρ = 0.0 rows move
0.050 → 0.048 (SURVIVE) and the iid row 0.072 → 0.072.* Genuine independent
breadth is not penalised. → **PASS.**

**AC — MEASURED COST PUBLISHED.** §2 and §5. → **PASS.**

---

## §5 — Type-II cost, and the tests re-measured

### Power harness (`python -m optionsr.lib.afml.power`, seed 20260727, 200 draws)

BEFORE on `origin/main` bcdd5f5, AFTER on the branch, same command, `H_max = 21`
/ `L = 42`. Only the `N = 1` rows that moved are shown; every other cell is
identical to the pre-D1 table.

```
 span_y  N |  MDS@power        pow@ref(1.5)        FPR@0
            BEFORE  AFTER    BEFORE  AFTER     BEFORE  AFTER
 0.9993  1 |  2.53   2.53     0.420  0.420      0.045  0.045
 2.0000  1 |  1.84   1.84     0.655  0.650      0.045  0.040
 3.0000  1 |  1.56   1.56     0.780  0.790      0.020  0.020
 4.0000  1 |  1.41   1.38     0.860  0.885      0.015  0.025
```

The harness's null is **iid by construction**, so there is no concurrency for D1
to remove and the residual drift is the extra estimation noise of a Bartlett LRV
at `L = 42`. Declaring `--h-max 5` puts the four-year row back at 0.865 / 0.015,
within one draw of its pre-D1 values — which is the cleanest evidence available
that the drift is bandwidth noise and not a threshold move.

The UNDERPOWERED cliff probe (`--cliff`) is **byte-identical** before and after:
the cliff is a calendar refusal and D1 touches no calendar input.

### Tests re-measured (the failing of these was the designed signal)

| Test | What moved | Old → new |
|---|---|---|
| `tests/afml/test_gates.py::TestStageBGate::test_annualization_uses_events_per_year_not_252` | Renamed `…_is_hac_on_the_calendar_day_series`. The identity `net_sharpe / sharpe_legacy252 == sqrt(epy/252)` is deliberately gone: the two columns no longer share a denominator. Replaced with the exact D1.1/D1.2/D1.5 definitions, independently recomputed. | `net_sharpe` 2.3090 (literal-252 intermediate) → **1.2389**; `concurrency_ratio` **0.7494** pinned |
| `tests/sims/zero_dte_study/test_stage_b.py::TestRunStageB::test_annualization_is_events_per_year` | Same identity, same replacement. The 0DTE engine now DECLARES `h_max = 1` (it holds nothing overnight), so `L = 2`. | `net_sharpe` 6.3698 → **5.0560**; naive **5.3475**; ratio **1.0577** |
| `tests/afml/test_power.py::TestEventCalendarReachesTheGate::test_low_epy_changes_the_measured_power` | Bandwidth noise on an iid 500-point series; aggregation is a no-op there (every event is its own trade date). | power@1.0 0.450 → **0.550**; the 252-fallback contrast is still 0.925 |
| `tests/afml/test_power.py::TestGoldenPowerProfile::test_four_year_row_is_the_published_acceptance_row` | Same. | power@1.5 0.860 → **0.885**; FPR 0.015 → **0.025** |
| `tests/afml/test_power.py::TestGoldenPowerProfile` (live-window rows) | **UNCHANGED** — 0.045 / 0.235 / 0.420. | — |
| `tests/agents/research/test_loop_end_to_end.py::test_underpowered_cycle_had_all_four_ship_metrics_cleared` | The claim (all four ship metrics clear, and the loop still refuses) is INTACT. Only the pinned Sharpe moved. | `net_sharpe` 7.325 → **1.2347**; `sharpe_naive_events` **7.3254**; `concurrency_ratio` **5.9331** |
| `tests/agents/research/test_loop_end_to_end.py::test_lengthening_the_span_moves_the_boundary` | The SPAN claim is intact and is now asserted DIRECTLY on `min_btl_events` crossing `n_events`, instead of being inferred from a promotion. The stretched-span arm is now `gate_fail`, not `promoted`. | stretched-span `net_sharpe` 3.6627 (naive) → **0.6173** (HAC), below `SHIP_SHARPE_MIN` |
| `tests/agents/research/test_loop_end_to_end.py::test_generated_family_deflation_pushes_a_powered_cycle_back_under_the_floor` | Same: the floor claim is asserted directly; the undeflated arm is `gate_fail`. | — |
| `tests/agents/research/test_loop_end_to_end.py` KNOWN_GOOD / KNOWN_BAD / canary tables | **UNCHANGED.** At the dense 1-day spacing the fixture still clears every ship metric. | — |

**The `_strong_edge` fixture is a finding, not a casualty.** Its `net_pnls` is
`0.04 * (edge − 0.4)` over a monotone edge ramp — a straight line, the most
serially dependent series that exists. The pre-D1 statistic read 240 points of a
straight line as 240 independent observations and reported a Sharpe of 7.3254.
The fixture was deliberately NOT re-cut: re-cutting it to make the old outcomes
reappear would be fitting the fixture to the gate.

**Full suite:** `pytest tests/ -q -p no:randomly` (with the two standing
deselections) — see the PR body for the verbatim tail.

---

## §6 — What D1 does NOT fix

Named so none can be introduced silently.

| # | Not fixed | Why not |
|---|---|---|
| N1 | **The DSR's own variance denominator.** `deflated_sharpe` still divides by `(T − 1)` on a series that D1 has made daily but not independent. This is why §3 Claim 2 does not reproduce. | D1.4 explicitly forbids changing `dsr.py`. A HAC-variance DSR is a separate, verdict-changing amendment that must republish §2. |
| N2 | **The one-year OOS window's information floor.** SE(annualized Sharpe) ≈ 1.0 over one year, so 0.188–0.233 of pure noise clears a Sharpe-1.0 threshold even when the statistic is correctly sized. | Operator decision on `windows.DEFAULT_OOS_SPAN_DAYS`. No gate change reaches it. |
| N3 | **Multiplicity (the parent redraft's D2) and the span refusal (its D3).** | Deliberately out of scope; they must be re-measured at a new OOS window. §8 clause 1. |
| N4 | **Residual HAC size distortion.** Null sd 1.09–1.27 at holds ≤ 1 week, 1.38–1.73 at 10–21-day holds. | Bounded and published (§2). Superseded when `exit_times` are populated everywhere. |
| N5 | **`sigma_SR`.** Nothing populates `trial_sharpes`; the DSR remains an UPPER bound (LOCK-035 am-002 §D2). | Unchanged by D1. An honesty fix, not a power fix; must never be bundled with one. |
| N6 | **`pnl_ci_halfwidth`.** Still `1.96 · std / sqrt(n_events)` on the per-event series, i.e. still concurrency-inflated. | Report-only, named in no gate leg. Not in D1's scope; flagged so it is not mistaken for a corrected figure. |
| N7 | **The Stage-B conjunction** (`auc_leg` / `pic_leg` auto-PASS on constant edges). | A redesign of the decision surface, not a repair. |
| N8 | **The promotion-path minBTL unit mismatch** (`promotion/gate.py` compares trading-day periods against calendar days, loose by 1.449×). | A LOCK-018/LOCK-025 surface. Flagged; must not be bundled. |

---

## §7 — The panel generator, stated so §1–§3 are reproducible

Nothing in it is fitted; every parameter is declared.

`n_days` consecutive BUSINESS days (`pandas.bdate_range` from 2024-07-01), so
the calendar span is honest. For each business day `k` and each of `m_per_day`
names `j`:

```
shock[k, j] = sqrt(rho) * f[k] + sqrt(1 - rho) * e[k, j]
```

with `f` and `e` iid standard normal — one common daily factor, so the
within-day cross-sectional correlation of the shocks is exactly `rho`. An event
is opened on every `(day, name)` pair and held `h` business days:

```
pnl[k, j] = sigma * sum_{i=k}^{min(k+h-1, n_days-1)} shock[i, j]
```

`h` is fixed when `hold_days` is an int and drawn uniformly from the given set
when it is a tuple (the "3–7 day holds" case). **The mean is exactly zero by
construction, so the TRUE annualized Sharpe is 0 and every SURVIVE and every
reported Sharpe above 1.0 is a false positive.**

The statistic whose null sd is reported is the t-statistic implied by the gate's
own published annualized Sharpe: for the pre-D1 gate `net_sharpe · sqrt(span_years)`
(which reduces to the per-event t exactly), for the D1 gate
`net_sharpe · sqrt(n_trade_dates / trade_dates_per_year)`. Both are t-statistics
of the mean and both have null sd 1.000 when correctly sized.

---

## §8 — Conditions (revoke or amend if)

1. **Sequencing is binding.** D1 ships first, or alone. The parent redraft's D2
   and D3 relax the confirmation leg; D1 is the only thing that makes that safe.
   **D1 without D2/D3 is safe and useful; D2/D3 without D1 is not ratifiable.**
   D2/D3 must be re-measured at whatever OOS window the operator ratifies before
   they can be priced, which is why they are not in this record.
2. **Archived verdicts.** Every archived gate verdict was computed on the
   pre-D1 statistic. Re-adjudicating an archived campaign under D1 will change
   its Sharpe and its DSR, and — on the ramp-like, heavily-autocorrelated series
   — can turn an ADVANCE into a FAIL. No archived campaign may be
   re-adjudicated without the operator declaring, in the ratifying record,
   whether the re-adjudication may write a cemetery row.
3. **`exit_times` supersession.** When `campaign_runner` populates `exit_times`
   for every sim, D1.2's HAC bandwidth is superseded by the AFML §4.4
   average-uniqueness estimator, by a new amendment that republishes §2.
4. **`H_max` default supersession.** Any change to `DEFAULT_H_MAX_TRADING_DAYS`
   must republish the D1.3(a) minimax table. The value is test-pinned so the
   change cannot be silent.
5. **`sigma_SR` supersession.** Ratifying an empirical `trial_sharpes` populator
   changes the DSR hurdle and therefore every figure in §2 and §5.
6. **Window supersession.** Any change to `DEFAULT_OOS_SPAN_DAYS` re-measures §5.
7. **LOCK-027 §7 tripwire.** If any future revision of this amendment moves a
   literal in `gates.py`'s constant block, it ceases to be an amendment to
   LOCK-027 and becomes a replacement of it (LOCK-049 §D1.2(c)).
8. **This record resolves no LOCK-051 §D6 parameter.** The parent redraft's §D4
   clause-3 resolution rides on D2/D3, which are not here. IND-10 remains
   blocked by P1–P9.

---

## §9 — Scope and execution

| Change | Path | Owner |
|---|---|---|
| D1.1/D1.2/D1.4/D1.5 (the statistic) | `src/optionsr/lib/afml/gates.py`, `src/optionsr/lib/afml/power.py` | **lead-platform** (`src/optionsr/lib/**`) |
| D1.3 plumbing | `src/optionsr/agents/research/{types,gate,loop,hypothesis,edge_backlog,campaign_runner}.py` | **lead-runtime** (`src/optionsr/agents/**`) |
| D1.5 on the 0DTE engine | `src/optionsr/sims/zero_dte_study/stage_b.py` | **lead-platform** (`src/optionsr/sims/**`) |
| Ratification | `optionsr_logs/decisions/**`, `lock_manifest.txt` | **operator only** (LOCK-040 §D4, am-003 §A1/§A2) |

**No hash-pinned path is touched.** `lock_manifest.txt` contains zero `.py`
entries; `config/ship_rule.yaml` is not edited.

---

## Signatures

| Role | Name | Date | Disposition |
|---|---|---|---|
| Drafted | Research (methodology track) | 2026-07-28 | STAGED — not in force at drafting |
| Implemented + measured | `feat/gate-d1-hac-variance` off `origin/main` bcdd5f5 | 2026-07-28 | PR #313 open, NOT merged |
| Reviewed — statistics + repo | Adversarial verification (EDGE-01 probe, 2026-07-28) + PR #313 decision packet (`optionsr_logs/memos/PR313_DECISION_PACKET_2026-07-30.md`, four blockers verified) | 2026-07-30 | Blockers dispositioned by Option A items B1–B4 in this record and on the branch |
| Rebased + re-measured | branch rebased onto `main` 84664a6; §1/§2 matrix re-run, all cells identical | 2026-07-30 | See "Re-measured post-rebase" provenance note |
| **Ratified — Operator** | Operator directive 2026-07-30: "I agree with your rec" (Option A — fix, then ratify) | 2026-07-30 | Ratification completes on the operator-directed squash-merge of PR #313: the INTEGRATOR moves this file out of `_staging/` into `optionsr_logs/decisions/` and appends its sha256 to `lock_manifest.txt` in the same commit (LOCK-049 §D1.5). |

**END RECORD.**
