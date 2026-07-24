# LOCK-035 amendment 002 — sigma_SR units contract + interim DSR disclosure (R9(a))

**Date:** 2026-07-23
**Lock ID:** LOCK-035 amendment 002

**Status:** RATIFIED — the operator granted the build session explicit in-session
authority to author and ratify LOCK fixes this cycle (SESSION-19, 2026-07-23:
"I give you authority for fixes including lock fixes. please fix."), acting on
the Fable-5 institutional audit
(`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md:144`,
Recommendation **R9(a)**, and Top-Risk finding M1). Ratified via the
LOCK-048 am-002/am-003/am-005 ceremony: the file lands in
`optionsr_logs/decisions/`, this Status line reads RATIFIED, and its sha256 is
appended to `optionsr_logs/decisions/lock_manifest.txt` in the SAME commit.

**Amends:**
1. **LOCK-035** (`optionsr_logs/decisions/LOCK-035_generated_family_multiplicity.md`) —
   the record that owns how the DSR's selection-bias input is sourced. LOCK-035
   binds the trial *count* `N`; this amendment binds the *units and basis* of the
   companion input `sigma_SR`, which multiplies the entire BLdP eq.-17 hurdle
   (`src/optionsr/lib/afml/dsr.py:155` at commit `c3f4d85`).
2. **PHASE0_RULINGS_2026-07-16 Ruling 3 / P-4**
   (`optionsr_logs/decisions/PHASE0_RULINGS_2026-07-16.md:37-46`), which deferred
   empirical cross-trial `Var[SR]` to "backlog E1 … requiring its own LOCK
   amendment (it changes verdict inputs)". That ruling is manifest-pinned in
   `optionsr_logs/decisions/lock_manifest.txt` by the entry
   `e4bf808eb7640c970394ba95d08a333a618fc94a9a7a2df677111d6e92642027  PHASE0_RULINGS_2026-07-16.md`
   (line 138 at `c3f4d85`; the manifest is append-ordered, so the entry is cited
   by its hash, not by a line number that later appends may shift).
   **This is the first half of that deferred amendment: the contract, the
   disclosure, the guard and the inert wiring. It does NOT activate the
   empirical path** — see D4.

**Does NOT amend LOCK-027.** No ship-rule constant (`SHIP_AUC_MIN` 0.55,
`SHIP_PATH_IC_MIN` 0.04, `SHIP_DSR_MIN` 0.95, `SHIP_SHARPE_MIN` 1.0) is touched;
they remain the sole residents of `src/optionsr/lib/afml/gates.py:78-81`. No
verdict changes on any shipped path (D4).

**Citation convention.** Every `path:line` in this amendment was verified against
commit **`c3f4d85`** — the base of the `remediation-t2` branch this amendment
lands on. Line numbers in files this amendment itself patches are the PRE-patch
numbers at that commit. Where a cited artifact is expected to move (the
append-ordered `lock_manifest.txt`), the citation is by content hash instead.

---

## D1 — The sigma_SR units contract (BINDING, effective immediately)

`src/optionsr/lib/afml/dsr.deflated_sharpe` operates **entirely in PER-EVENT
Sharpe units**. At commit `c3f4d85` it computes
`observed_sr = mean(returns) / std(returns, ddof=1)` (`dsr.py:95-96`, `:110`),
derives `sr_std` from that same quantity (`:121`, `:127`), scales the eq.-17
hurdle by `sigma_SR` in those units (`:155`), and standardises by `sr_std`
(`:157`). There is **no `sqrt(252)` and no `sqrt(events/yr)` anywhere in that
module** (four-probe negative recorded in the R9(a) working notes).

Therefore:

1. Any `trial_sharpes` array supplied to `deflated_sharpe` **MUST be per-event**:
   `mean/std` with `ddof=1`, no annualization. The canonical constant is
   `dsr.TRIAL_SHARPE_UNITS == "per_event"` with
   `dsr.TRIAL_SHARPE_PERIODS_PER_YEAR == 1.0`.
2. `gates.net_sharpe` (`sqrt(events/yr)`, LOCK-027 §3, produced by
   `gates._annualized_sharpe` at `src/optionsr/lib/afml/gates.py:266-274` and
   consumed at `:460` / `:562`) and `gates.sharpe_legacy252` (`sqrt(252)`,
   `gates.py:87` `TRADING_DAYS_YEAR = 252.0`) are declared **NON-FEEDABLE** to
   `trial_sharpes`. Passing either multiplies every trial Sharpe by the same
   `sqrt(periods/yr)` — inflating `sigma_SR` by roughly 8.5x–15.9x and driving
   the DSR to ~0 for every candidate. That is the **false-NEGATIVE mirror** of
   the `sigma_SR` bug LOCK-025 repaired, and it is the single most likely way
   this wiring gets implemented wrong (see D3).
3. The contract is enforced **fail-closed and BLOCKING** by
   `dsr.assert_trial_sharpe_units`, called from inside `deflated_sharpe`
   whenever `trial_sharpes is not None`. It raises `ValueError` on:
   a mandatory unit tag that is absent or not `"per_event"`; a
   `periods_per_year` that is not `1.0`; fewer than 2 finite values (this
   **removes** the pre-existing SILENT `ts.size < 2 -> sr_std` downgrade at the
   old `dsr.py:136`); a degenerate reference scale; and a **scale mismatch**.
4. **The scale tripwire is a RATIO, not an absolute magnitude ceiling.** An
   absolute ceiling on `median(|trial_sharpes|)` provably cannot separate the
   two units at this repo's per-event scale: a ~0.1 per-event Sharpe annualized
   by `sqrt(90)` is only 0.949, below any ceiling loose enough not to false-trip.
   A units error multiplies **every** trial by the same `sqrt(periods/yr)` while
   leaving the candidate's own `observed_sr` untouched, so the discriminating
   statistic is
   `median(|trial_sharpes|) / max(|observed_sr|, sr_std)` — the candidate's own
   per-event point estimate, floored by its own estimation error so a candidate
   whose mean is ~0 cannot divide by ~0. The guard raises when that ratio
   exceeds `dsr.TRIAL_SHARPE_SCALE_RATIO_MAX`.
5. **This amendment binds the MECHANISM in D1.4, not the numeric value.**
   `TRIAL_SHARPE_SCALE_RATIO_MAX` is an operator-set **INPUT** guard living in
   `src/optionsr/lib/afml/dsr.py`, explicitly **not** a ship-rule constant and
   explicitly **not** a resident of `gates.py` (LOCK-027 §7 is unaffected: it
   compares an input against nothing that produces a verdict; a violation raises
   rather than returning FAIL). Re-tuning the value is an operator decision
   recorded in the cycle's decision log; it does not require a further LOCK
   amendment, and it can never change a verdict on any path where
   `trial_sharpes is None`.

## D2 — Interim disclosure of the sigma_SR basis (BINDING, effective immediately)

Until D4's activation, **every DSR this repo emits is computed with
`sigma_SR = sr_std`** — the candidate's OWN estimation error, i.e. the AFML
§14.2 simplification under which "trials differ only by estimation noise"
(`dsr.py:129-132`). For a heterogeneous (LLM-mined, multi-family) search the true
cross-trial dispersion is strictly larger than that, so:

> the selection-bias hurdle is a **LOWER bound** and every published DSR is an
> **UPPER bound** on the true deflated value. The current basis is
> **anti-conservative in the false-POSITIVE direction.**

That statement is now a single source of truth, `dsr.SIGMA_SR_BASIS_NOTE`, and
**every surface that publishes a DSR MUST render it.** The surfaces, enumerated
exhaustively at commit `c3f4d85` (pre-patch line numbers):

| # | surface | anchor |
|---|---|---|
| 1 | edge calibration report | `src/optionsr/agents/research/reports.py:315` |
| 2 | quant memo gate table | `src/optionsr/agents/research/memo/composer.py:293`, `:296` |
| 3 | A1 Board packet — four-metric line | `src/optionsr/agents/reporting/a1_pre_paper.py:799-803` |
| 4 | A1 Board packet — metrics-by-window footer | `src/optionsr/agents/reporting/a1_pre_paper.py:503-506` |
| 5 | A1 Board packet — methodology notes (P-4 bullet) | `src/optionsr/agents/reporting/a1_pre_paper.py:349-365` (E1 sentence `:356-358`) |
| 6 | activity ledger `research.gate_result` event (machine-consumed) | `src/optionsr/agents/research/loop.py:838-845` — sole emitter, verified by `grep -rn "research.gate_result" src/ scripts/` |
| 7 | spread-stress table | `src/optionsr/agents/research/spread_stress.py:437`, `:443`, footer at `:445` |
| 8 | payoff-transport tables | `src/optionsr/agents/research/payoff_transport.py:535-538`, `:542-549`, block at `:550` |
| 9 | look-ahead probe table | `src/optionsr/agents/research/lookahead.py:763` |
| 10 | replication per-trial cross-check | `src/optionsr/agents/research/replication.py:1045` |
| 11 | sigma_trial baseline script output | `scripts/research/sigma_trial_baseline.py:177`, `:179` |

The ledger row (#6) additionally carries `sharpe_units` and
`dsr_sigma_sr_basis` string fields, so no future `sigma_trial` reader can
mistake the unit of the `net_sharpe` / `oos_net_sharpe` columns it consumes.
Both fields are additive; the ledger is append-only JSONL with a tolerant
reader.

**Scope ruling on `deflated_sharpe` call sites.** There are five in `src/` at
`c3f4d85`. Three are *gate* calls in the A6 sense of
`optionsr_logs/INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md:593`
("every live `deflated_sharpe(...)` gate call passes `trial_sharpes=`"):
`src/optionsr/lib/afml/gates.py:473` (Stage-B) and `:565` (delta-1) — both
STAGED by D4 — plus `src/optionsr/promotion/gate.py:200`, which is the
LOCK-018 promotion gate on a *realised* series and is **out of scope for R9(a)**
(it deflates realised paper/live PnL, not a discovery search, and LOCK-035's
family multiplicity does not apply to it). The remaining two are report-only
diagnostics and are ruled **OUT** of the A6 criterion:
`src/optionsr/pipeline/ship_metrics.py:267` (metric computation for the ship-rule
reporting layer) and `src/optionsr/agents/research/replication.py:705` — the
`deflated_sharpe(...)` call inside `_recompute_dsr`, which is defined at
`replication.py:698` and feeds only the per-trial cross-check section of the
replication report; that module "computes no advancement verdict of its own"
(`replication.py:46-48`). Both nonetheless carry the D2 disclosure where they
render (#10, #11). **This scope ruling is recorded so the A6 exit criterion is
closable rather than perpetually open on an unenumerated call site — the earlier
R9(a) working draft enumerated only four call sites and missed
`replication.py:705`.**

## D3 — Correction of record: the published sigma_trial is in the WRONG unit

`optionsr_logs/build_2026_07_10/SIGMA_TRIAL_BASELINE_2026-07-16.md` publishes
`std(ddof=1) [sigma_trial]: 71.5342` for `net_sharpe` — **at line 26 (the literal
command-output block) and line 77 (the summary table)** — and
`909.3826` for `oos_net_sharpe` at **line 33 and line 78**. (An earlier draft of
this finding mis-cited 71.5342 to `:33-38`; line 33 carries the *oos* number.
The citation above is the verified one.)

Both are computed by `scripts/research/sigma_trial_baseline.py:177`/`:179` from
the activity ledger's `net_sharpe` / `oos_net_sharpe` columns, which are
`sqrt(events/yr)`-**ANNUALIZED** (D1.2) and 4dp-rounded at emission. **Neither
number is a valid `trial_sharpes` input.** The correct per-event source is the
campaign artifact's `per_trial.<leg>.sharpe_per_event`
(`src/optionsr/agents/research/campaign_runner.py:121-141`; the P-1 persistence
comment begins at `:115` and the emission is at `:159`), which is byte-for-byte
the same statistic `deflated_sharpe` calls `observed_sr`, including the identical
`min == max` degeneracy guard.

Reproducible demonstration (candidate series `_series_with_sr(0.12)` —
`T=543`, `seed=3`, the constructor at `tests/afml/test_dsr.py:18-23`;
`observed_sr = 0.12`, `sr_std = 0.043283557402803284`; `trial_count = 40`):

| sigma_SR source | sigma_SR | DSR |
|---|---|---|
| fallback `sr_std` (today's shipped basis) | 0.043283557402803284 | 0.7200315203947963 |
| per-event pool `np.linspace(-0.30, 0.30, 40)` | 0.1798531068384634 | 1.2630747716065167e-10 |
| the SAME pool mis-fed annualized (`x sqrt(90)`) | 1.7062363856014486 | 0.0 |

Row 2 shows the real, verdict-changing consequence of correct wiring (D4 —
which is why it is not activated here). Row 3 is the corruption: a universal
FAIL. **Under D1 row 3 is now unreachable** — `assert_trial_sharpe_units` raises,
because `median(|pool|) / max(|observed_sr|, sr_std) = 12.16` exceeds the ratio
ceiling.

A correction appendix is appended to the baseline artifact (which is **not**
manifest-pinned — verified by grep of `optionsr_logs/decisions/`, `.github/` and
`tests/`); its original numbers, its Supersession section (`:115-121`) and its
"insufficient data — no escalation triggered" verdict (`:93-95`) are left
byte-untouched. That artifact already disclosed `n=2` and named the
`trial_sharpes` successor path; **what is new here is the UNITS statement only.**

## D4 — Activation is STAGED and NOT IN FORCE

What ships under this amendment is: the D1 contract + blocking guard, the D2
disclosure, the D3 correction, and **inert wiring**. Specifically:

- `stage_b_gate` and `delta1_oos_verdict`
  (`src/optionsr/lib/afml/gates.py`) gain three `None`-defaulted keyword
  parameters (`trial_sharpes`, `trial_sharpes_units`,
  `trial_sharpes_periods_per_year`) that are forwarded verbatim to
  `deflated_sharpe`.
- `CampaignResult` (`src/optionsr/agents/research/types.py`) gains four
  `None`-defaulted fields carrying the two per-leg arrays **and their unit tags
  as DATA**. The tags are deliberately carried, not synthesized at the gate
  router (`src/optionsr/agents/research/gate.py`), so a future populator that
  fills the arrays but forgets to tag them fails CLOSED inside
  `assert_trial_sharpe_units` instead of being tautologically blessed.
- **Nothing populates those fields.** The populator (a
  `per_event_trial_sharpes(...)` collector reading `per_trial.<leg>.sharpe_per_event`)
  is deliberately NOT built this cycle.

**The three conditions of the FUGU scoped exception for `gates.py`
(`optionsr_logs/FUGU_TRANSITION_PROMPT_2026-07-19.md:124-128`) are all met, not
partially met:**

- **(a) constants byte-identical** — no `SHIP_*` constant, no
  `STAGE_A_MIN_*`, no `BH_FDR_Q`, no `BINOM_ALPHA`, no `TRADING_DAYS_YEAR` is
  touched (`gates.py:78-87`).
- **(b) default behavior byte-equivalent with no `trial_sharpes`, proven by a
  regression test** — `tests/afml/test_dsr.py::TestTrialSharpeUnitsContract::test_default_path_is_byte_identical`
  pins `deflated_sharpe(_series_with_sr(0.12), trial_count=40) == 0.7200315203947963`
  and `trial_count=1 == 0.9972179007516216` to `1e-12`.
- **(c) the empirical path activates only behind the CONFIG SEAM** — a real
  config seam ships: `config/sigma_sr_empirical.yaml` (`binding: false`), read
  by `src/optionsr/agents/research/sigma_sr_seam.py::sigma_sr_empirical_binding`
  and evaluated by the loop immediately before `cfg.gate_fn(campaign)`. Flipping
  it to `true` without the populator and an activating amendment **HALTS the
  cycle loudly** (`research.loop_halt`) rather than silently doing nothing. The
  seam is fail-safe-inert: a missing or unreadable file reads as `false`.

**Activation requires a FURTHER ratified amendment** recording that the DF-6
precondition set has bound
(`optionsr_logs/INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md:803`), and
specifically the A6 minimum slice at `:589-595`: `trial_sharpes` wired **and**
sigma_trial measured on the first ~100 **CLUSTERED** trials **and** K_eff built
**and** the `n_study` hybrid-floor policy ruled. That amendment must also settle,
on the record: the raw-vs-K_eff-clustered pool; include-self vs leave-one-out;
and leg matching between the discovery and OOS pools. It must replace
`SIGMA_SR_BASIS_NOTE` with an empirical-basis string in the same commit — the
disclosure must stop claiming a lower bound the moment the empirical path is
live. **No gate constant changes at activation**; the verdict change comes
entirely from `sigma_SR` (demonstrated in D3, row 1 -> row 2).

## D5 — Standing obligations

1. `optionsr_logs/research/KILL` stays present and the loop stays hard-paused;
   nothing in this amendment resumes it.
2. Any new DSR-emitting surface must render `SIGMA_SR_BASIS_NOTE` (D2) until
   the activating amendment retires it.
3. Any new `deflated_sharpe` call site must be classified — gate call vs
   report-only diagnostic — in the amendment that introduces it (D2 scope
   ruling).
