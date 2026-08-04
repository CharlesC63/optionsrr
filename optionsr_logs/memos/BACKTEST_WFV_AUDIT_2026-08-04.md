# Backtesting & Walk-Forward Validation Audit — Adversarial Verification

**Date:** 2026-08-04
**Status:** ADVISORY. This memo binds nothing. It verifies a prior gap analysis
against the working tree, corrects it, and returns proposals. Per LOCK-052 D4.5
no finding here resolves the four-metric ship rule, the confirmatory window, the
multiplicity aggregation mode, or the gate's question — findings only INFORM the
operator's D4.5 determination. Per LOCK-040 §D6.1 no threshold, window, or
parameter VALUE is proposed anywhere in this memo; mechanisms only.
**Method:** every CRITICAL/HIGH "missing capability" claim was four-probed
(exact path, basename find, parent-dir find, symbol grep across src/ scripts/
tests/ docs/ optionsr_logs/); every scorecard "exists" cell relied on for a PASS
was spot-checked for real, wired-in code; every proposed mechanism was checked
against D6.1 and D4.5. The full hermetic afml suite was run:
**310 passed** (`.venv/bin/python -m pytest tests/afml/ -q`, 2026-08-04).

---

## 1. The two direct answers

**Q1 — "Do we have a genuinely proper backtesting system?" YES**, with bounded,
named caveats. One pricing engine (`src/optionsr/agents/research/campaign_runner.py:352`
`run()`) drives seven structure sims off real ORATS chains with crossed-spread
fills; one centralized per-leg cost model
(`src/optionsr/sleeves/_common/sim_helpers.py:119` `CostModel`, loaded from
`config/costs.yaml`; the condor 37–220× understatement was fixed in commit
`ccc381f`); discovery/OOS disjointness is code-checked both directions with
fail-loud window derivation (`src/optionsr/agents/research/windows.py` R10
inequalities; OOS span read fail-loud from `config/research_windows.yaml:38`);
t+1 entry, LOCK-031 dedup, honest attrition accounting
(`campaign_runner.py:1768-1776`), and a single-source gate whose calibration
defects were measured and repaired by three RATIFIED amendments (verified in
git: am-001 `a3e2966`, am-002 `55c2842`, am-003 `4c484ee`). Trial accounting is
append-only, monotonic, and fail-closed (`loop.py:862-890`). The real caveats,
all verified this pass: per-leg liquidity gating exists for 1 of 7 structures;
the gate's "stopfill" series contains no stop mechanics; t+1 is holiday-naive;
the headline noise-calibration harness is prose, not code.

**Q2 — "Does a proper walk-forward validation system exist?" NO**, in any
standard sense, and the operator should not rely on the phrase. What exists is
a well-built ONE-SHOT pooled discovery/OOS split, plus a test-green
`PurgedCPCV` that is combinatorial (folds train on data chronologically after
their test groups), positionally purged (`src/optionsr/pipeline/walk_forward.py:205`
carries the standing `TODO(phase-9): t1-based purging (AFML §7.4.2)`), and
consumed only by the dormant Phase-8 CLI (`scripts/compute_ship_metrics.py:34`)
and, as a report-only fold-stability diagnostic, by the 0DTE study line
(`src/optionsr/sims/zero_dte_study/stage_a.py:6-9`). The generated-campaign/loop
line never performs any time-ordered replay. No retrain-advance-retest harness
has ever existed on main; the nearest historical artifact — the frozen-variant
time-ordered fold replay that produced the Outcome-D catastrophic sign-flip
verdict ("Every Sharpe number flipped sign",
`optionsr_logs/memos/PR-VolSell-Walk-Forward-Expanded-Universe_summary.md:8-11`)
— lives only in `optionsr_logs/archaeology/strategy_005/src_strategy_005_vrp_ic_index/walk_forward.py`
(removed from src by hygiene batch `16a62dc`; the package import fails:
`ModuleNotFoundError: optionsr.strategies.strategy_005_vrp_ic_index`, verified).
The fund can honestly answer "did this edge beat noise on one held-out window,
after costs and multiplicity?" It cannot yet answer "does it persist across
sub-windows, regimes, and re-estimation?" — which is exactly the territory of
the operator's D4.5 review.

---

## 2. Verification outcome: what was killed, demoted, or corrected

No gap was killed outright. Eleven of eleven survive. Five sub-claims were
corrected:

| # | Original sub-claim | Verified reality | Disposition |
|---|---|---|---|
| 1 | (Gap 1) "archaeologized by PR-CLEAN-002" | PR-CLEAN-002 parked `market_state_producer` (PROGRESS.md:8940); strategy_005 was removed by hygiene batch commit `16a62dc` | citation corrected |
| 2 | (Gap 1) CPCV "wired only to the dormant Phase-8 sleeve CLI" | Also runs report-only fold-stability in the 0DTE study line (`zero_dte_study/stage_a.py:6-9`) — still combinatorial, still never on the generated-campaign line | narrowed, gap stands |
| 3 | (Gap 2) "every wired sim holds to expiry" | `debit_vertical_sim` supports time-based pre-expiry exit (`mtm_chain` / `intrinsic_exit`, `debit_vertical_sim.py:410-420`). No sim anywhere implements a PRICE-TRIGGERED stop; `spec.stops` is read only for display (`hypothesis.py:84`, `reports.py:85`, `memo/composer.py:99`) | overstatement trimmed, gap stands |
| 4 | (Gap 7) falsification audit's 20s cap "can leave null environments uncomputed" reading as clean | `timed_out=True` is recorded on the verdict and rendered in its markdown (`falsification_audit.py:412,425,643`). Missing is per-environment completion detail, not the aggregate flag | sub-claim demoted; core gap (composite gate unmeasured at fund geometry) stands |
| 5 | (Gap 9a) "the LOCK-027 §7 CI tripwire does not police promotion-shaped verdicts" | `tests/afml/test_ship_rule_single_source.py:1-16` pins `promotion.gate` thresholds AND the strict DSR boundary to canonical `lib/afml` values. What actually diverges is the DSR STATISTIC BASIS (iid vs daily-HAC), a divergence the D45 packet already names (`D45_DETERMINATION_PACKET_2026-07-30.md:16`) | reframed; gap stands on the basis divergence + the sleeve-A hand-rolled `annualized_sharpe` (`sleeves/A/campaign.py:89,156`) |

One mechanism parenthetical corrected for factual accuracy (not a D6.1 issue):
Gap 3 said the R5 gate's parameter values live in "operator-owned config" — they
are code-literal function defaults today (`iron_condor_sim.py:319`
`max_leg_rel_spread: float = 0.60`). Any hoist must carry them VERBATIM; moving
them into operator-set config is a separate operator act (§D6.1).

D6.1 / D4.5 compliance of all eleven proposed mechanisms: **clean**. None
proposes a numeric value; every binding decision (fold rule, gated series,
effective-N feed, falsification binding, cadence values) is explicitly left to
the operator; Gaps 1, 2, 6, and 7 explicitly INFORM rather than resolve D4.5
register items.

---

## 3. Corrected scorecard

| Capability | Exists? | Verified evidence (this pass) |
|---|---|---|
| Event-driven backtest engine (real chains, t+1, dedup, attrition) | YES | `campaign_runner.py:352` (run), `:1771` (LOCK-031 dedup), `:109-118` (`_next_weekday`, holiday-naive), attrition waterfall `:1768-1776` |
| Realistic frictions (per-leg costs, crossed fills, spread stress) | YES | `sim_helpers.py:119` CostModel from costs.yaml; condor fix `ccc381f`; `spread_stress.py:28-46` real per-event re-price, read-only satellite of the locked gate |
| Per-leg liquidity gating | PARTIAL (1/7) | `_r5_leg_liquidity_gate` only in `iron_condor_sim.py:244`; shared quote hygiene (`_common/quote_filters.py`) imported by only `debit_vertical_sim` + `iron_condor_sim` — the other FIVE sims lack even zero-bid/no-arb filtering; runner pivots OI/volume for all structures (`campaign_runner.py:1844-1855`) so plumbing exists |
| Stop/exit management modeling | NO (misnamed field) | `types.py:80` `oos_net_stopfill`; `campaign_runner.py:502` assigns plain OOS net; `gates.py:27` calls it "true stop-level fill" (false); `spec.stops` prose never read by any sim; time-based exits exist (`debit_vertical_sim.py:410-420`), price-triggered stops nowhere |
| Discovery/OOS split, embargo, window derivation | YES | `windows.py` R10 inequalities, fail-LOUD derivation, no hardcoded fallback; `config/research_windows.yaml:38` `oos_span_days: 1095` (ratified am-002 `55c2842`; header comment stale — still says "PROPOSED") |
| Purged/embargoed CV (t1-based, AFML §7.4.2) | PARTIAL | `pipeline/walk_forward.py:205` TODO(phase-9) verified; positional index-fraction embargo only; same caveat `sleeves/A/campaign.py:20` |
| CPCV (combinatorial, per-fold refit) | YES, sidelined | Wired to `scripts/compute_ship_metrics.py:34` (dormant Phase-8) + 0DTE stage-A fold-stability reporting only; never on the generated-campaign line |
| Chronological walk-forward (retrain-advance-retest) | NO | Never on main; frozen-variant fold replay archaeologized (`optionsr_logs/archaeology/strategy_005/.../walk_forward.py`, removed by `16a62dc`); import of the package fails (verified) |
| Sub-window/regime stability gate on survivors | NO | One pooled window decides; the retired replay caught Outcome-D ("Every Sharpe number flipped sign", PR-VolSell-Walk-Forward-Expanded-Universe memo:8-11) |
| DSR with true trial counts | PARTIAL | No effective-N/ONC symbol anywhere in `lib/afml` (four-probed); `loop.py:885` `effective_n_study = max(local, family_count)` is a raw floor; `dsr.py:40` hac_lag + trial_sharpes RAISES (seam structurally unreachable, `dsr.py:135-136`) |
| Multiplicity aggregation + vacation discipline | YES (mode itself is D4.5) | `loop.py:862-890` fail-closed monotonic family floor, halts on counter regression; `config/generated_multiplicity.yaml` |
| PBO / CSCV | YES, report-only | `pbo.py:34` `compute_pbo`, contiguous S=10 slices, no embargo symbol in file (verified); wired as reported diagnostic `campaign_runner.py:183-195`; binding version unratified |
| Power / Type-II analysis | YES | `power.py` permanent module, 66 test functions in `tests/afml/test_power.py`; null "iid by construction", events sparse so calendar aggregation is a no-op (`power.py:75-79`) — delta-1 leg only |
| Noise-calibration harness (41.5%→6.5% evidence) | PARTIAL | Evidence ratified (commits verified); generator exists only as amendment-record prose + one draw-compatible seed (`tests/afml/test_gates.py:536` `_sparse_37_noise`); no noise module found (four-probed) |
| Look-ahead controls | YES | `tests/indicators/tsp/test_truncation_invariance.py` (blocking CI); `lookahead.py` report-only by design (`lookahead.py:9,621,737`) |
| Trial ledger / cemetery / prereg | YES | `loop.py:862-890` fail-closed halt on manifest regression (LOCK-036); append-only cemetery |
| Family-wise Type-I control (falsification audit) | YES, inert by default | `falsification_audit.py:37-51` both seams default inert, binding OFF; `DEFAULT_MAX_SECONDS=20.0` cap (`:118`); `timed_out` recorded AND rendered (`:412,425,643`) — correction vs prior draft |
| Second gate stack policing | PARTIAL | `tests/afml/test_ship_rule_single_source.py` pins thresholds + DSR boundary across `gates` and `promotion.gate`; the unpoliced divergence is the DSR basis (iid vs HAC, D45 packet:16) and sleeve-A's own `annualized_sharpe` (`sleeves/A/campaign.py:89,156`) |
| Meta-labeling for LOCK-034 D2 system sleeves | NO | H2 sleeve defers it explicitly (`sleeves/H2/weekly_wires/__init__.py:22-23`); the only trained meta-labeler belongs to the CONCLUDED Sleeve-A FAIL (MASTER_LOG 2026-06-03: trend family CLOSED) |
| Capacity / turnover analysis | NO | Named held-back item on the 07-16 scorecard's own MEETS row (`INSTITUTIONAL_GRADE_AUDIT_2026-07-16/scorecard.md:326-328`; note that row also predates `spread_stress.py` — the scorecard is stale in spots) |
| Model refit cadence / decay monitoring | NO | `promote.py` expiry mechanics exist ONLY for the canary manifest (`:1097`, `:1222-1238`); `models/registry.yaml` `regime_v0_1_0` one-shot; no decommission trigger anywhere |
| Independent replication before Board | YES | `loop.py:507` `_run_replication` (A2, commit `5688923`) |

---

## 4. Surviving gaps, ranked (mechanisms are proposals; values are the operator's)

### CRITICAL

**G1 — No chronological walk-forward or sub-window stability validation on
survivors.** A config passes on ONE pooled 3-year window; nothing requires it
to hold across sub-windows. The only machinery that ever did time-ordered fold
replay — the harness that caught the Outcome-D sign-flip a pooled read would
have soft-passed — is in archaeology, and the live CPCV is combinatorial,
positionally purged, and off the campaign line.
*Mechanism:* reinstate a time-ordered fold-replay harness for gate survivors as
a REPORT-ONLY satellite of the locked gate (the `spread_stress.py` pattern:
reuse, never mutate): chronological sub-windows derived from the coverage
registry, frozen surviving spec replayed per sub-window, per-fold economics +
sign-consistency/dispersion published beside the pooled verdict. Whether any
fold statistic binds, and the fold rule itself, are the operator's.
*Boundary:* buildable-now as diagnostic; binding status is operator-decision
and INFORMS the D4.5 review of the gate's form and window (resolves neither).

**G2 — Gate verdicts describe a management-free series while the field is named
`stopfill` and specs pre-register stops.** `types.py:80` /
`campaign_runner.py:502` verified; `gates.py:27` "true stop-level fill" is
false as a description; `spec.stops` prose is display-only; sims support
time-based exits but no price-triggered stop path exists. The first paper
fill's realized P&L will be generated by rules the validation never priced, so
the D5-priority-5 feedback loop would start calibrated against the wrong object.
*Mechanism:* (a) now — rename/alias the field to what it is, and fail-loud any
EdgeSpec declaring stop/management prose: reject or flag UNPRICED-MANAGEMENT in
artifact and memo so no verdict silently ignores a pre-registered rule;
(b) later — add a stop-path settlement mode to the shared sim helpers (the
`mtm_chain` exit machinery is the seam) keyed to the spec's pre-registered
rule, publishing managed and unmanaged series side by side. Which series the
gate consumes is the operator's call.
*Boundary:* (a) buildable-now; (b) buildable-now as an additional published
series; choice of gated series INFORMS the D4.5 gate-question review.

### HIGH

**G3 — Liquidity gate covers 1 of 7 structures; the economics screen inherits a
cross-structure fill-realism bias.** Verified, and slightly worse than first
drafted: five of seven sims lack even the shared zero-bid/no-arb quote hygiene
(`quote_filters` imported only by debit_vertical + iron_condor). LOCK-052 D5
priority 1 would compare liquidity-screened condor economics against
fantasy-liquidity economics everywhere else — bias at the exact decision point.
*Mechanism:* hoist `_r5_leg_liquidity_gate` into `sleeves/_common/sim_helpers.py`
as a shared fail-closed primitive with the same skip-reason taxonomy, called by
every sim's leg-selection path (runner already pivots per-leg OI/volume for all
structures). Carry today's code-default values VERBATIM (they are function
defaults at `iron_condor_sim.py:319`, not config); relocating them to
operator-set config is a separate operator act.
*Boundary:* buildable-now; should land before the economics screen is trusted
for cross-structure ranking.

**G4 — The headline noise-calibration evidence (41.5%→6.5%) is not re-runnable
code.** Four-probed: no generator module exists; the spec lives in the
amendment records; one draw-compatible seed is pinned at
`tests/afml/test_gates.py:536`. Any D4.5-era gate change needs its FPR
re-measured on the SAME null or the before/after is incommensurable.
*Mechanism:* check the generator in as a permanent module beside `power.py`,
implementing the amendment-record spec verbatim, driving the REAL
`delta1_oos_verdict`/`stage_b_gate`, with the published acceptance rows pinned
as golden tests and the existing seed as a draw-compatibility cross-check.
*Boundary:* buildable-now (measurement infrastructure; changes no verdict input).

**G5 — Purging is positional, not t1-based; PBO's CSCV halves have no embargo.**
`walk_forward.py:205` TODO verified; `pbo.py` contiguous slices, no embargo.
Multi-day-hold options events with uneven density are the textbook leak case;
any future D2-sleeve meta-labeler would be evaluated on leaked folds.
*Mechanism:* t1-aware purging — carry each event's label end-time (sims already
know exit/expiry) into the splitter, purge training events whose label interval
overlaps a test-group interval, embargo defined in event time; same
interval-overlap exclusion between CSCV halves. PBO bindingness remains a
separate operator decision.
*Boundary:* buildable-now (labels.py triple-barrier primitives already produce t1).

**G6 — No effective-N under trial correlation; DSR deflates by raw cumulative
configurations.** Four-probed: no effective-N/ONC symbol in `lib/afml`;
`loop.py:885` floor is raw; the empirical Var[SR] seam is structurally
unreachable (`dsr.py:40` mutual exclusion with hac_lag). Over-deflation burns a
tiny multiplicity budget on phantom trials — false negatives that starve the
pipeline that must produce the one paper fill.
*Mechanism:* persist per-trial return series (P-1 plumbing exists), compute a
correlation-clustered effective trial count and/or empirical cross-trial
Var[SR] as REPORTED diagnostics beside the raw-N DSR, so divergence is measured
before anything binds. The binding change routes through the already-ruled
backlog-E1 + LOCK-035/027 amendment path; note the `dsr.py` mutual exclusion
means the HAC repair and the empirical-Var repair cannot coexist without a
further amendment.
*Boundary:* diagnostic buildable-now; feeding the DSR is operator-decision and
INFORMS the D4.5 multiplicity-aggregation review (does not resolve it).

### MEDIUM

**G7 — The full composite gate is unmeasured at fund geometry; family-wise
Type-I control is inert by default.** Verified: `power.py` measures the delta-1
leg on iid nulls at sparse geometry; the falsification audit defaults binding
OFF with a wall-clock cap. CORRECTION: a capped run does self-flag
(`timed_out` recorded and rendered) — the residual ask is per-environment
completion detail plus the composite-geometry measurement itself.
*Mechanism:* extend the (to-be-checked-in) noise harness to drive the complete
selection+gate conjunction end-to-end on correlated panels matching measured
event geometry, reporting composite FPR and power; add per-environment
completion status to the audit verdict. Binding status stays with the operator.
*Boundary:* buildable-now as measurement; results INFORM the D4.5 review of the
conjunction's form.

**G8 — Holiday-naive t+1 entry drops events clustered around market holidays.**
`campaign_runner.py:109-118` verified; a pre-holiday signal targets a
non-session date and dies as a skip. Holiday-adjacent sessions are not
exchangeable with average sessions; near the n≈30 power floor a handful of
correlated missing events moves verdicts.
*Mechanism:* replace weekday arithmetic with an exchange-session next-session
function — note `exchange_calendars` is ALREADY a repo dependency
(`src/optionsr/data/intraday.py:203`), so this is repo-native, no vendor call —
and add a distinct "holiday-shifted entry" skip reason so the attrition
waterfall measures the before/after.
*Boundary:* buildable-now.

**G9 — Gate-stack basis divergence and silent spec-parameter drops.**
REFRAMED after verification: thresholds ARE single-source-pinned across both
stacks (`test_ship_rule_single_source.py`); the real leaks are (a) the DSR
statistic-basis divergence between the promotion-gate lineage (iid) and the
amended campaign lineage (daily-HAC), already named in the D45 packet, plus
sleeve-A's hand-rolled `annualized_sharpe` on a CONCLUDED campaign
(`sleeves/A/campaign.py:89,156`; Sleeve-A FAILed and closed 2026-06-03); and
(b) verified parameter forwarding: deltas reach 6/7 sims, `target_dte*` reaches
2/7, iron_condor receives neither (`campaign_runner.py:1424-1478`; the code
self-documents the DTE gap as "a follow-up PR" at `:1463`) — a spec declaring a
parameter the dispatched sim cannot honor is silently priced at the default.
*Mechanism:* (a) formally retire `sleeves/A/campaign.py` with its concluded
campaign or route it through `lib/afml/gates`; put the basis divergence on the
D4.5 evidence pile (it is the operator's to unify). (b) make each sim's
spec-forwardable parameters explicit and have the runner raise or hard-flag the
trial when a declared parameter cannot be honored.
*Boundary:* buildable-now; the basis unification itself is inside the D4.5
determination and is not resolved here.

**G10 — No refit cadence, decay monitoring, or outcomes-analysis frame for
promoted models.** Verified: expiry mechanics exist only for the canary
manifest (`promote.py:1097,1222-1238`); `regime_v0_1_0` promoted one-shot; no
decommission rule anywhere. Load-bearing exactly at D5 priority 5.
*Mechanism:* add a refresh/expiry field to registry entries written by the
sole-writer `promote.py` (staleness visible and queryable); SPECIFY the
paper-vs-backtest outcomes-analysis harness now as the designed consumer of the
fill-feedback loop, BUILD it when a fill exists to feed it. Cadence values and
decommission triggers are the operator's.
*Boundary:* registry field buildable-now; the harness is sequenced BEHIND the
fill per D5 (governance never ahead of priorities 1–3).

### LOW

**G11 — Dead and drifting provenance surfaces.** All verified this pass:
`scripts/eod_backtester_greenlight.py` imports the removed strategy_005 package
(import lines 73–87; `ModuleNotFoundError` reproduced) while presenting as an
end-to-end verification harness — exactly what a hurried pre-fill session might
try to run; `gates.py:100` still says the authorising amendment is "STAGED and
UNRATIFIED" though am-001/002/003 are ratified in git (`a3e2966`, `55c2842`,
`4c484ee`); `config/research_windows.yaml:30` header still calls 1095 the
"PROPOSED successor" while `:38` carries it live; the 07-16 scorecard predates
the 07-30 gate rebuild and `spread_stress.py` (its MEETS row still says "no
spread-stress harness exists").
*Mechanism:* delete or archaeologize the broken script; reconcile the three
stale status strings against the ratification commits; queue a scorecard
re-baseline of only the rows the 07-30 amendments touched.
*Boundary:* hygiene buildable-now; scorecard re-baseline is operator-decision
on effort allocation.

---

## 5. What to build next, in what order — PROPOSALS ONLY

Explicitly subordinate to the LOCK-052 D5 priority ladder and to the operator's
D4.5 determination. Nothing below is a plan of record until the operator adopts
it; items that touch the gate change nothing binding without the amendment
paths already ruled.

**Tranche A — inside D5 priorities 1–2 (the economics screen and the condor
path), before the screen's output is trusted:**
1. **G3** hoist the per-leg liquidity gate to all seven sims (values carried
   verbatim). The economics screen's cross-structure ranking is biased until
   this lands.
2. **G8** exchange-calendar next-session entry + "holiday-shifted" skip reason,
   with a measured before/after. Cheap, repo-native, de-biases every per-event
   mean the screen consumes.
3. **G2(a)** rename/alias `net_stopfill` + fail-loud UNPRICED-MANAGEMENT
   flagging. Prevents the screen and any memo from mis-describing what was
   priced.
4. **G9(b)** raise/hard-flag on un-honorable spec parameters. Prereg integrity
   for every campaign the screen runs.

**Tranche B — before/with D5 priority 3 (one strategy to a paper fill), so the
survivor that takes the slot was examined for regime luck:**
5. **G1** report-only chronological fold-replay satellite on gate survivors.
6. **G2(b)** stop-path settlement series published beside hold-to-settlement.
7. **G11** delete/archaeologize the broken greenlight script (so the pre-fill
   verification step cannot reach for a dead harness) + the three status-string
   reconciliations.

**Tranche C — measurement infrastructure feeding the operator's D4.5
determination (report-only; no verdict input changes):**
8. **G4** check in the noise-calibration generator with golden-row pins.
9. **G7** composite-gate FPR/power at measured fund geometry (built on G4).
10. **G6** effective-N / empirical Var[SR] as reported diagnostics; binding only
    via the already-ruled E1 amendment path.
11. **G5** t1-aware purging + CSCV embargo (prerequisite for any future
    D2-sleeve meta-labeler evaluation).

**Tranche D — sequenced BEHIND the fill (D5 priority 5), designed not built:**
12. **G10** registry staleness field now; outcomes-analysis harness specified
    now, built when realized fills exist; **G9(a)** sleeve-A retirement folded
    into the D4.5 change set the operator ratifies.

*End of memo. Advisory only; no LOCK, no config, no counter was touched.*
