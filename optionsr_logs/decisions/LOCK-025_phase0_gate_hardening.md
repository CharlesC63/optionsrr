# LOCK-025 — Phase-0 advancement-gate hardening (DSR σ_SR fix + minBTL guard + PBO/path-IC demotion + Harvey-Liu haircut)

**Date:** 2026-06-03
**Lock ID:** LOCK-025
**Status:** ACTIVE
**Scope:** the OptionsRR advancement-gate instrument — `lib/afml/` primitives,
the production gate `optionsr.promotion.gate`, the §3.4 ship-metrics gate
`optionsr.pipeline.ship_metrics`, and the strategy-local LOCK-018 gate.
**Methodology basis:** AFML §§8, 12, 14.2; Bailey & López de Prado (2014)
"The Deflated Sharpe Ratio"; Bailey, Borwein, López de Prado & Zhu (2014)
"Pseudo-Mathematics and Financial Charlatanism"; Harvey & Liu (2015)
"Backtesting".
**Companion analysis (repo root):** `DSR_FIX_DECISION_RECORD_DRAFT_2026-05-29.md`,
`ROBUST_AND_PROFITABLE_PLAN_2026-05-29.md`, `AUDIT_AND_PLAN_2026-05-29.md`.

> Terminology: "advancement gate" / "LOCK-018 gate" throughout. Where the
> string `optionsr.promotion.gate` / `check_promotion_eligibility` appears it is
> a literal code identifier (the existing module name), not prose.

---

## Decision

The advancement-gate instrument is hardened in seven ways. All parameters are
**pre-registered** here before any future gate run uses them. None of the
changes loosen the gate except the two explicitly-justified demotions of
degenerate statistics; the two new mechanisms (minBTL guard, Harvey-Liu
haircut) can only tighten or add reporting.

### D1 — DSR selection-bias hurdle now scales by σ_SR (the keystone fix)

`lib/afml/dsr.deflated_sharpe` previously used the dimensionless expected-max
order-statistic bracket *directly* as the Sharpe-unit hurdle (i.e. σ_SR ≡ 1),
which made the hurdle ≈2.2 in per-bar-Sharpe units and drove DSR → 0 for **any**
`trial_count > 1` regardless of true skill. Per Bailey & López de Prado (2014)
eq. 17 the bracket lives in units of σ_SR and **must** be scaled by it:

    E[max SR] = σ_SR · ( (1-γ)·Φ⁻¹(1 - 1/N) + γ·Φ⁻¹(1 - 1/(N·e)) )

σ_SR is the empirical cross-trial Sharpe dispersion (`std(trial_sharpes)`) when
supplied (≥2 finite values), else the observed Sharpe's estimation error
`sr_std` — the standard AFML §14.2 simplification under which the trials differ
only by estimation noise. `trial_count == 1` ⇒ hurdle 0 ⇒ DSR equals the
closed-form PSR. Verified: strong edge (per-event SR 0.30, N=40) DSR ≈ 1.000;
modest edge (SR 0.12, N=40) DSR ≈ 0.72 (was 0.0000 under the bug); zero-skill
p ≈ 0.997; deflation smooth + monotone in N.

### D2 — LOCK-018 gate unified on the canonical lib DSR

`strategies/strategy_005_vrp_ic_index/lock_018_gate.py::deflated_sharpe_pvalue`
delegates to `lib/afml/dsr.deflated_sharpe` (single source of truth) for
`n >= 30`, uses the AFML-correct `(raw_kurt - 1)/4` variance term (Pearson
kurtosis), and drops the `max(2, n_trials)` over-deflation floor (`n_trials == 1`
⇒ no deflation). `pvalue = 1 - DSR`.

### D3 — Iron-condor is the only credible label source for a verdict

`scripts/strategy_005/run_lock_018_gate.py` defaults `--label-source` to
`iron_condor`; `straddle_proxy` (a synthetic 5-day proxy that injects ~30% flat
paths to satisfy `num_class=3`) now logs a loud non-credible warning and must
not be used for an advancement verdict. This proxy is the artifact behind the
historical bogus DSR=1.0 / Sharpe=12.58 LIVE reports.

### D4 — path_ic in the §3.4 ship-metrics gate is DEMOTED to informational

`pipeline/ship_metrics.path_ic` computes the **overall** OOS rank-IC, not the
per-path IC (AFML §11.4) the 0.04 hurdle was calibrated for. True per-path IC
requires per-fold OOS-prediction attribution that `WalkForwardReport` does not
retain (`paths` are fold-index lists; `FoldResult` has no test indices) —
deferred to phase-9. Applying a per-path threshold to an overall statistic is a
category error, so in `compute_ship_metrics` path_ic is **reported but
non-blocking**; value + threshold remain in the §3.4 JSON (field set
unchanged). The production gate keeps its own grade-conditional path_ic gate
(`config/ship_rule.yaml` `path_ic_exempt_grades`).

### D5 — Single-strategy PBO is DEMOTED to informational

`lock_018_gate.pbo_combinatorial` self-admits it is a degenerate ~0.5
self-consistency proxy for a single strategy (no peers to rank against). It is
**reported but does not drive the verdict**
(`run_lock_018_gate_rerun.py::_hurdle_set_verdict` now excludes it from the
blocking decision). Selection-bias / overfitting control is carried by the
σ_SR-scaled DSR (D1) and the minBTL guard (D6). The genuine multi-strategy PBO
(`lib/afml/pbo.compute_pbo`, CSCV) remains available for when a real
cross-sectional cohort of strategies exists.

### D6 — minBTL hard guard wired into the advancement gate (NEW)

New primitive `lib/afml/minbtl.false_strategy_min_backtest_length` implements
the López de Prado & Bailey False-Strategy-Theorem minimum backtest length
(AFML Ch 12) as a function of the trial count `N`:

    minBTL_years = ( (1-γ)·Φ⁻¹(1 - 1/N) + γ·Φ⁻¹(1 - 1/(N·e)) )² / SR*²

returned in PERIODS via `periods_per_year` (default 252). `check_promotion_eligibility`
now FAILS advancement when `history_days < minBTL_days`. This implements the
manual §5 rule "sleeve with MinBTL > available history not promotable", which
was previously unenforced.

**Pre-registered minBTL parameters:**
- `target_annual_sharpe = ship_rule.post_cost_sharpe_min` (currently 1.0) — a
  **structural floor** keyed to the gate's required Sharpe, independent of the
  (easily inflated) observed Sharpe.
- `periods_per_year = 252` (trading days).
- `n_trials` is the OptionsRR-local trial-manifest count (LOCK-008/011), honest.
- `n_trials == 1` ⇒ minBTL 0 ⇒ no-op (no selection bias).

### D7 — Harvey & Liu (2015) multiple-testing haircut (NEW, REPORT-ONLY)

New primitive `lib/afml/haircut.harvey_liu_haircut` computes the Bonferroni
haircut Sharpe: convert the per-observation Sharpe to `t = SR·√n_obs`, inflate
the one-sided p-value for `N` trials (`p_adj = min(1, N·p)`), and map back to a
haircut Sharpe `SR·(t_adj/t)`. `check_promotion_eligibility` reports
`haircut_sharpe` + `haircut_ratio` alongside the DSR. **REPORT-ONLY:** it never
drives pass/fail — the σ_SR-scaled DSR remains the binding selection-bias
hurdle.

**Pre-registered haircut parameters:** Bonferroni (most conservative of the
Harvey-Liu trio), one-sided (matching the gate's one-sided Sharpe/DSR framing),
report-only.

---

## Pre-registered ship-rule (unchanged thresholds)

The four-metric ship rule is unchanged: AUC ≥ 0.55, path-IC ≥ 0.04 (now
informational in the §3.4 gate per D4; still enforced in the production gate
per grade), DSR > 0.95 strict, post-cost Sharpe ≥ 1.0, history ≥ 252 trading
days (now additionally ≥ minBTL per D6).

---

## Public API (new + changed)

```python
# lib/afml/minbtl.py
def false_strategy_min_backtest_length(
    *, n_trials: int, target_annual_sharpe: float, periods_per_year: float = 252.0
) -> float: ...

# lib/afml/haircut.py
@dataclass(frozen=True, slots=True)
class HaircutResult:
    observed_sharpe: float; haircut_sharpe: float; haircut_ratio: float
    single_pvalue: float; adjusted_pvalue: float; n_trials: int; method: str

def harvey_liu_haircut(
    *, observed_sharpe: float, n_obs: int, n_trials: int,
    method: Literal["bonferroni"] = "bonferroni",
) -> HaircutResult: ...

# lib/afml/dsr.py — signature extended (backward-compatible, keyword-only)
def deflated_sharpe(
    returns, trial_count, kurtosis_method="pearson", *,
    trial_sharpes: pd.Series | npt.NDArray[np.float64] | None = None,
) -> float: ...
```

Both new functions are exported from `optionsr.lib.afml` and are mypy-strict
clean (the afml package passes `mypy --strict` with 0 errors).

---

## Test pattern (must pass)

- `tests/afml/test_dsr.py` — 6 σ_SR-scaling regression tests incl. the guard
  that a modest edge (SR≈0.12, N=40) is never auto-zeroed again.
- `tests/afml/test_minbtl.py::TestFalseStrategyMinBacktestLength` — 9 tests
  (N=1 no-op; monotone in N; 1/SR*² scaling; known value N=40/SR*=1 ≈ 1208
  days; periods_per_year linearity; input validation).
- `tests/afml/test_haircut.py` — 10 tests (more trials → harder haircut; strong
  edge survives; weak edge fully hair-cut; unit-interval ratio; N=1 no penalty;
  input validation).
- `tests/promotion/test_lock_018_promotion_gate.py` — minBTL guard blocks short
  history (sole blocker), N=1 no-op, haircut report-only-never-blocks.
- `tests/pipeline/test_ship_metrics_gate.py` — four-metric gate end-to-end
  PASS/FAIL; path_ic never a blocking failure.

---

## Manifest re-pins (governance)

The following manifest-pinned files are modified under this LOCK; their
`lock_manifest.txt` hashes are re-pinned in the same PR to their post-LOCK-025
state:

- `src/optionsr/strategies/strategy_005_vrp_ic_index/lock_018_gate.py`
- `scripts/strategy_005/run_lock_018_gate.py`
- `scripts/strategy_005/run_lock_018_gate_rerun.py`

This LOCK-025 record is itself appended to `lock_manifest.txt`.

---

## Cross-references

- LOCK-003 (AFML primitive contracts; afml is mypy-strict).
- LOCK-008 / LOCK-011 (trial-count N rate-limit + honest trial manifest, the
  `N` fed to DSR and minBTL).
- LOCK-018 (the advancement-gate hurdle suite this hardens).
- LOCK-026 (Strategy 005 deprecation — the DOUBLE-RED verdict, which used the
  already-σ_SR-correct strategy-local gate, stands under the hardened gate).

## Future consideration (NOT adopted in this LOCK)

The 2026 López de Prado "Sharpe Ratio Inference" standard is noted as a
candidate reference for a future LOCK. It is **not** adopted here; the gate's
reference remains Bailey-LdP (2014) DSR + AFML Ch 12 minBTL.

## Conditions (revoke / amend if)

- A future PR-K change exposes per-fold OOS-prediction attribution in
  `WalkForwardReport` → re-promote path_ic from informational to a true
  per-path IC blocking hurdle (D4 reopens).
- A real cross-sectional cohort of candidate strategies exists → replace the
  informational single-strategy PBO (D5) with `lib/afml/pbo.compute_pbo`.
- Adoption of the 2026 LdP Sharpe-Ratio-Inference standard supersedes D1/D7.

## Signatures (Group C Governance Board — recorded on advancement PR #100, 2026-06-03)

- Auditor: **PASS** — `optionsr_logs/board_reports/phase0_gate_hardening_LOCK025_auditor.md` (0 violations; 3 non-blocking advisories)
- Tester:  **PASS** — `optionsr_logs/board_reports/phase0_gate_hardening_LOCK025_tester.md` (DSR/minBTL/four-metric reproduced ≤1e-4; 9/9 CI green)
- Risk:    **PASS** — `optionsr_logs/board_reports/phase0_gate_hardening_LOCK025_risk.md` (no risk control loosened; no live-portfolio impact)
