# LOCK-051 — IND-10 indicator-discovery charter (budget rule, binding leg, and the no-ADVANCE finding)

**Status:** RATIFIED — effective on the operator's squash-merge of the pull request
that lands this file, which `docs/master_plan/MASTER_PLAN_v2.md` §6.4 step 5 defines as
"the constitutional commit". Drafted by the build session under the operator's explicit
in-session delegation of LOCK-fix authority (SESSION-19, 2026-07-23: "I give you
authority for fixes including lock fixes. please fix."), acting on the Fable-5
institutional LOCK/architecture audit
(`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`, Top Risk #6 /
Recommendation **R10**). This is a NEW top-level LOCK, not an amendment: MASTER_PLAN_v2
§6.4 step 4 (Board review for high-stakes LOCKs) therefore applies unless the operator
waives it on the PR. The delegation authorises the DRAFT, not the ratification; the
merge records the Board call either way, and nothing in this file asserts that a Board
review occurred.

**Citation convention (binding on this LOCK).** Every reference to a mutable
source file below is a CONTENT citation: `path` plus the exact symbol, statement
or sentence being relied on, in backticks. Line numbers are used ONLY for
ratified, hash-pinned LOCK ledger entries, which are never edited in place. This
LOCK is itself hash-pinned; a citation that decays on the next refactor would
silently falsify an immutable ledger entry, so none is used.

**Number provenance:** LOCK-048 is the highest LOCK on disk at ratification time.
LOCK-044 is reserved by reference
(`optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:410`;
restated at
`optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:32`
and `:192-196`). LOCK-047 is reserved by reference for the Data Validation
Doctrine
(`optionsr_logs/decisions/LOCK-048_quant_army_activation_and_strikes_universe.md:7-9`;
restated in the LOCK-048 doctrine-ledger row of `docs/master_plan/MASTER_PLAN_v2.md`
§6.3, sentence `LOCK-047 remains reserved by reference for the Data Validation
Doctrine.`). LOCK-049 and LOCK-050 are allocated in the same
governance-remediation tranche as this LOCK. 051 is the next free number.

**Interacts with:** LOCK-027 (gate constants and the minBTL/UNDERPOWERED
mechanism), LOCK-034 D2 + D9 (indicator layer, confirmation-only), LOCK-035
(generated-family cumulative-configuration floor), LOCK-035 amendment 002
(sigma_SR units contract and the staged-inactive `trial_sharpes` path — see D7),
LOCK-048 am-004 (the bars substrate the indicator sub-parts are derived from).

**Supersedes in part:** LOCK-034 D2
(`optionsr_logs/decisions/LOCK-034_charter_v2.md:74`) — indicator sub-parts move
from *meta-labeler confirmation features only* to *discovery-eligible*, bounded
strictly by D5 and D6 below and by nothing else.

---

## D1 — Scope and roster (no judgment)

The IND-10 indicator-discovery family is EXACTLY the 337 clean-room indicator
sub-parts:

- 13 TOS indicators / **225** sub-parts — `optionsr.indicators.tos.ALL_INDICATORS`
  (`docs/indicators/catalog.md`, title `Indicator Catalog — clean-room layer
  optionsr.indicators.tos (13 indicators, 225 sub-parts)`, roster under the
  heading `## The 13 clean-room indicators`, total sentence `**Total: 225 numeric
  sub-parts**`).
- 8 TSP indicators / **112** sub-parts — `optionsr.indicators.tsp.ALL_TSP_INDICATORS`
  (`docs/indicators/catalog.md`, heading `## OHLCV bar indicators
  (ALL_TSP_INDICATORS — 8, 112 sub-parts)` and the roster table directly beneath it).

225 + 112 = **337**. All 337 are OHLCV-bar-derived (that same TSP heading
classifies the set as `OHLCV bar indicators`; the TOS set is likewise computed
from bars). Roster changes reach this charter only by amendment.

---

## D2 — The unit check: cross-sectional breadth does NOT buy multiplicity budget

`false_strategy_min_backtest_length` (`src/optionsr/lib/afml/minbtl.py`) returns
a number of PERIODS, and the gate compares it against a number of EVENTS. That
invites the objection "a panel of 1,500 tickers has far more events, so the
budget is far larger." **The objection is wrong**, and the reason must be
inscribed because neither the master plan nor the Fable-5 audit states it:

`events_per_year` (`src/optionsr/lib/afml/gates.py`, `def events_per_year`)
returns `n / span_years`, measured on the cell's OWN event series (first → last
event). Both gate legs compute
`epy = events_per_year(event_times) if event_times is not None else TRADING_DAYS_YEAR`
and pass that same `epy` into minBTL as `periods_per_year` via
`min_btl_events = false_strategy_min_backtest_length(n_trials=..., target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=epy)`
— once inside `stage_b_gate`, once inside `delta1_oos_verdict`. The power test in
both legs is the `n < min_btl_events` term of
`underpowered = bool(n < STAGE_A_MIN_EVENTS or n < min_btl_events ...)`.
Substituting:

    n < minBTL_years x epy
    n < minBTL_years x (n / span_years)
    1 < minBTL_years / span_years
    span_years < minBTL_years          <-- the test, with n cancelled

The event COUNT cancels exactly. The only thing that buys multiplicity budget is
the **calendar span of the event series**. Adding tickers, strikes, or
timeframes buys none.

Two corollaries follow and are binding on all IND-10 work:

1. The relevant span is the span of the campaign's own EVENT SERIES, which is
   bounded above by the span of the resolved window it lives in. A window is a
   ceiling, never a guarantee.
2. `n < STAGE_A_MIN_EVENTS` (`STAGE_A_MIN_EVENTS = 30` in
   `src/optionsr/lib/afml/gates.py`) is an INDEPENDENT floor that applies on both
   legs regardless of span, and is the FIRST disjunct of the same `underpowered`
   expression.

---

## D3 — The BINDING leg is the disjoint delta-1 OOS window, not the discovery window

`evaluate_gate` (`src/optionsr/agents/research/gate.py`, `def evaluate_gate`)
runs BOTH legs and routes **the same `n_study`** into each:

- `stage_b_gate(..., event_times=campaign.event_times, n_study=campaign.n_study, ...)`
- `delta1_oos_verdict(..., event_times=campaign.oos_event_times, n_trials=campaign.n_study, ...)`
- `advanced = stage_b.verdict == "ADVANCE" and delta1.verdict == "SURVIVE"`

`delta1_oos_verdict` (`src/optionsr/lib/afml/gates.py`) applies the identical
minBTL power test to the OOS event series — the same
`min_btl_events = false_strategy_min_backtest_length(n_trials=n_trials, target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=epy)`
followed by `underpowered = bool(n < STAGE_A_MIN_EVENTS or n < min_btl_events)` —
and an UNDERPOWERED delta-1 verdict (`if underpowered: verdict = "UNDERPOWERED"`)
is not `SURVIVE`, so `advanced` is False.

For generated / floored families the cumulative-configuration floor is applied to
`campaign.n_study` BEFORE the gate is called —
`effective_n_study = max(local_n_study, family_count)` in
`src/optionsr/agents/research/loop.py`, written back by
`campaign = replace(campaign, n_study=effective_n_study)`, with the gate invoked
downstream at `gate = cfg.gate_fn(campaign)` under the comment
`# 6. evaluate the deterministic gate (BINDING; lib/afml/gates.py only)`. The
cumulative floor therefore flows into the OOS leg as well.

**Consequence.** Because the disjoint OOS window is roughly one year while the
discovery window is roughly nine, the OOS leg is the binding constraint by an
order of magnitude, and it has been invisible in every prior statement of the
indicator budget.

### The budget RULE (this is the binding text)

> For a campaign whose cumulative configuration count is N, the gate leg L
> (Stage-B on the discovery event series, delta-1 on the OOS event series) is
> UNDERPOWERED unless
>
>     span_years(L's event series) >= minBTL_years(N)
>
> where `minBTL_years(N) = false_strategy_min_backtest_length(n_trials=N,
> target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=252) / 252`
> (`false_strategy_min_backtest_length` in `src/optionsr/lib/afml/minbtl.py`;
> `SHIP_SHARPE_MIN = 1.0` in `src/optionsr/lib/afml/gates.py`).
>
> An ADVANCE requires BOTH legs. The **binding ceiling** is therefore
>
>     N_max = max { N : minBTL_years(N) <= span_years(OOS event series) }
>
> and the discovery-panel ceiling is the LOOSER of the two. Both ceilings are
> DERIVED at campaign time from `resolve_windows()`
> (`def resolve_windows` in `src/optionsr/agents/research/windows.py`) reading
> `config/data_coverage.yaml`; neither is a constant. Every IND-10 packet MUST
> publish both, recomputed, and MUST label which one binds.

### Dated snapshot — ILLUSTRATIVE ONLY, NOT the binding text

Computed 2026-07-23 against `config/data_coverage.yaml` at this commit:

| Leg | Derived window | Span (years) | Cumulative-config ceiling |
|---|---|---:|---:|
| delta-1 OOS (**BINDING**) | 2025-04-21 → 2026-04-20 | 0.99658 | **N ≤ 3** |
| Stage-B discovery (looser) | 2016-07-05 → 2025-02-14 | 8.61328 | N ≤ 340 |

Supporting minBTL values (years, SR\* = 1.0, 252 periods/yr):
N=1 → 0.0 · N=2 → 0.2701 · N=3 → 0.7273 · **N=4 → 1.1070** · N=21 → 3.6945 ·
N=337 → 8.5959 · N=340 → 8.6121 · N=341 → 8.6175 · N=720 → 9.9888 ·
N=1000 → 10.5958.

These scalars move whenever coverage is re-stamped — the DF-5 registry
reconciliation will move them, and the `underlying_features` entry of
`config/data_coverage.yaml` still reads `status: pending-first-derivation`. They
are recorded as a dated snapshot for audit reproducibility and MUST NOT be quoted
as the budget. The RULE above is the budget.

---

## D4 — Finding: IND-10 has NO ADVANCE PATH under the current wiring

Directly from D3: with a binding ceiling of N ≤ 3 cumulative configurations, any
IND-10 programme large enough to be worth running (a one-champion-per-cluster
screen is already 21 configurations, minBTL 3.6945y against a 0.99658y OOS
window) is **permanently UNDERPOWERED on the delta-1 leg**. It can never return
`advanced = True` (the `advanced = stage_b.verdict == "ADVANCE" and
delta1.verdict == "SURVIVE"` conjunction in
`src/optionsr/agents/research/gate.py`), and therefore can never reach the Board.

This is an arithmetic fact about the code as written, not a policy preference.
It is inscribed here so that no IND-10 campaign is ever run, reported, or read as
if an ADVANCE were attainable.

**Therefore, and until amended:**

1. IND-10 is chartered as **DISCOVERY-ONLY**. No IND-10 campaign may be routed
   to the Board, to `models/registry.yaml`, to a promotion path, or to the
   cemetery on the strength of a gate verdict.
2. Every IND-10 packet MUST carry, verbatim, the sentence: *"IND-10 has no
   ADVANCE path under LOCK-051 D4; the delta-1 OOS leg is UNDERPOWERED by
   construction at this configuration count."*
3. The four candidate resolutions — (a) keep IND-10 discovery-only; (b) amend
   LOCK-027 so the OOS leg's `n_trials` is decoupled from the cumulative
   discovery floor; (c) lengthen the OOS window by amendment; (d) cap IND-10 at
   N ≤ 3 lifetime — are **NOT resolved by this LOCK**. Resolution (b) in
   particular is a LOCK-027 change touching `gates.py` and `gate.py` and is far
   outside this charter's blast radius. Whichever is chosen arrives as its own
   ratified amendment.

---

## D5 — Correction: the 19.47y chain panel is NOT available to the indicator family

`optionsr_logs/INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md` clause
DF-4(d) (the `| **DF-4** | **IND-10** — materialize the 21 indicators into the
lake |` row) and its restatement in the `**The discovery budget is FINITE**`
bullet of the same document direct the widest indicator searches at the "19.47y
chain panel (S1b, ~10^5-config headroom)". **That escape hatch does not exist for
this family.**

All 337 sub-parts are OHLCV-bar-derived and structurally confined to the Massive
bars substrate, whose vendor floor is 2016-07-05 and is not reconstructable. The
19.47-year ORATS chain panel and its ~1.1e5-configuration headroom are available
only to chain-derived (`strikes` / `iv_surface`) families. A campaign that claims
chain-panel headroom for a bars-derived feature is a charter violation under this
LOCK.

Both master-plan clauses named above are re-pointed at this LOCK in the same
commit that ratifies it.

Separately: the "~1,000 cumulative configurations" figure quoted at those two
master-plan clauses is **not** sourced from `config/generated_multiplicity.yaml`.
That file's only occurrence of the string is `aggregation:
cumulative_configurations` — the aggregation MODE, not a numeric floor. The
figure is the master plan's own arithmetic against a ~10-year raw bars panel; the
gate never evaluates on that panel (D2, D3).

---

## D6 — Programme parameters are DEFERRED, not decided here

This charter deliberately fixes **no** quantitative programme parameter. The
following are all threshold / policy choices reserved to the operator and are
enumerated so that none can be introduced silently:

| # | Deferred parameter |
|---|---|
| P1 | IND-10 opening balance on the shared cumulative-configuration floor, and whether void pre-DF-1 campaigns retain their multiplicity spend |
| P2 | Champion sub-part selection rule for cluster-level screening |
| P3 | Stage-2 / Stage-3 grid caps (clusters × sub-parts, finalists × cells) |
| P4 | Absolute IND-10 lifetime configuration cap |
| P5 | K_eff estimator, linkage, distance cutoff, correlation window, and random seed |
| P6 | Orthogonalization method against the literature anchor set, and the incremental-value bar |
| P7 | Whether ACTIVATING the empirical sigma_SR path (D7) — populating `CampaignResult.trial_sharpes` / `oos_trial_sharpes` with tagged per-event arrays AND flipping the `config/sigma_sr_empirical.yaml` seam — is a hard precondition for the first IND-10 campaign or parallel work |
| P8 | PBO threshold, and whether it is a reported diagnostic or a gate leg |
| P9 | Resolution of the D4 no-ADVANCE finding — options (a)/(b)/(c)/(d) |

**No IND-10 campaign may be run, and no IND-10 configuration may be counted
against any multiplicity ledger, until P1–P9 are ratified in an amendment to
this LOCK.** P1–P9 are recorded here as an exhaustive list precisely so that the
amendment that resolves them can be checked for completeness; this LOCK asserts
no default value for any of them.

---

## D7 — The empirical sigma_SR path is PLUMBED but UNPOPULATED; DSR remains an upper bound

**What this decision guarantees.** No IND-10 artifact may present a DSR as if its
selection-bias hurdle had been measured. Under LOCK-035 amendment 002 the
`sigma_SR` used by `deflated_sharpe` falls back to the analytic, noise-only
estimation error of the candidate's own Sharpe whenever no `trial_sharpes` array
is supplied. For a family of 337 heterogeneous features that fallback is
anti-conservative in a known direction: the hurdle is a LOWER bound and the
published DSR is an UPPER bound on the true deflated value.

**State of the code as of this ratification (post-LOCK-035 amendment 002).** The
earlier drafting of this decision asserted that "neither gate leg ever passes"
`trial_sharpes`. That is **no longer true and is struck.** Amendment 002 plumbs
the argument into BOTH legs:

- `src/optionsr/agents/research/gate.py`, `def evaluate_gate` — the `stage_b_gate(...)`
  call carries `trial_sharpes=campaign.trial_sharpes`, and the
  `delta1_oos_verdict(...)` call carries `trial_sharpes=campaign.oos_trial_sharpes`;
  both carry `trial_sharpes_units=` and `trial_sharpes_periods_per_year=` off the
  same campaign.
- `src/optionsr/lib/afml/gates.py` — both the `stage_b_gate` and the
  `delta1_oos_verdict` `deflated_sharpe(...)` calls forward
  `trial_sharpes=trial_sharpes`, `trial_sharpes_units=trial_sharpes_units`,
  `trial_sharpes_periods_per_year=trial_sharpes_periods_per_year`.

**The guarantee nevertheless survives, because the path is STAGED INACTIVE.**
The defect is now "wired but unpopulated", not "not wired":

1. `CampaignResult.trial_sharpes`, `.oos_trial_sharpes`, `.trial_sharpes_units`
   and `.trial_sharpes_periods_per_year` (`src/optionsr/agents/research/types.py`)
   all default to `None`, and no non-test producer in `src/` or `scripts/`
   assigns them.
2. `evaluate_gate` itself records this in-line: `R9(a) STAGED, INACTIVE (LOCK-035
   amendment 002 D4). PLUMBING ONLY ... All None today (nothing populates them)
   -> byte-identical to pre-R9(a).`
3. `deflated_sharpe` (`src/optionsr/lib/afml/dsr.py`) enters the empirical branch
   only under `if trial_sharpes is not None:`; with `None` it takes the
   documented fallback to `sr_std`.
4. `dsr.SIGMA_SR_BASIS_NOTE` records the same finding as a mandatory disclosure
   string: the empirical cross-trial dispersion is *plumbed through the gate but
   unpopulated* — `gates.py` forwards `trial_sharpes` into `deflated_sharpe`, but
   the `CampaignResult` arrays default to None so the `trial_sharpes is not None`
   branch is never taken — and therefore `this DSR is an UPPER bound on the true
   deflated value`. (The note was corrected in this same tranche to drop the
   earlier "inert at `lib/afml/gates.py`" wording, which D7 above struck.)

**Binding on IND-10.** Every IND-10 DSR is an upper bound and MUST be rendered
alongside `SIGMA_SR_BASIS_NOTE` for as long as no per-event, unit-tagged
`trial_sharpes` array reaches `deflated_sharpe`. The upper bound is enforced by
the sole `if trial_sharpes is not None:` guard in `deflated_sharpe`
(`src/optionsr/lib/afml/dsr.py`): `CampaignResult.trial_sharpes` /
`.oos_trial_sharpes` default to None and no non-test producer assigns them, so the
guard always takes the noise-only `sr_std` fallback. Flipping the
`config/sigma_sr_empirical.yaml` seam does NOT lift this and is not part of the
enforcement — `sigma_sr_empirical_binding()` HALTS the loop fail-closed
(`src/optionsr/agents/research/loop.py`) because the populator is deliberately
unbuilt, so the empirical branch is unreachable while any campaign runs. The
upper-bound status ends only when a real per-event, unit-tagged array is supplied
to `deflated_sharpe` under a ratified activating amendment — never on a seam flip
alone. No IND-10 packet may describe its sigma_SR as measured cross-trial
dispersion. Whether activation gates the first IND-10 campaign is deferred (D6 P7).

One improvement is recorded in R9a's favour and is binding here: supplying an
untagged or wrongly-scaled `trial_sharpes` array now RAISES rather than silently
falling back (`assert_trial_sharpe_units` in `src/optionsr/lib/afml/dsr.py`), so
a future populator cannot activate the path incorrectly and quietly.

---

## D8 — What this LOCK actually changes today

1. Indicator sub-parts become discovery-eligible in principle (superseding
   LOCK-034 D2 in part), bounded by D4 (discovery-only, no Board path) and D6
   (no campaign before P1–P9 ratify). Net operational effect today: **zero
   campaigns are unblocked.**
2. The budget RULE (D3) and the unit check (D2) become binding doctrine.
3. The chain-panel escape hatch is struck for bars-derived families (D5).
4. The no-ADVANCE finding (D4) becomes a mandatory disclosure on every IND-10
   artifact.
5. The upper-bound status of every IND-10 DSR (D7) becomes a mandatory
   disclosure, discharged by rendering `dsr.SIGMA_SR_BASIS_NOTE`.

Nothing in this LOCK modifies `src/optionsr/lib/afml/gates.py`, the four-metric
ship rule, `config/ship_rule.yaml`, `models/registry.yaml`, the cemetery, or any
promotion path. No gate constant is touched.

---

## Provenance

- Fable-5 institutional audit, `optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`
  — Top Risk #6, Recommendation R10.
- Master plan DF-4 / IND-10 — the `| **DF-4** | **IND-10** — materialize the 21
  indicators into the lake |` row and the `**The discovery budget is FINITE**`
  bullet of `optionsr_logs/INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md`.
- Doctrine ledger row: `docs/master_plan/MASTER_PLAN_v2.md` section 6.3
  (added in the ratifying commit; `lock-ledger-disk-sync` enforces it).
- D7 is stated against LOCK-035 amendment 002 as ratified in the same tranche;
  if that amendment is withdrawn, D7's "plumbed but unpopulated" finding reverts
  to "not wired" and the guarantee is unchanged either way.
- Arithmetic in D3 reproduced by:
  `false_strategy_min_backtest_length(n_trials=N, target_annual_sharpe=1.0, periods_per_year=252) / 252`
  and `resolve_windows("config/data_coverage.yaml", env={})`.
