# Auditor Board Report — PR #100 (PR-Phase0-Gate-Hardening)

# VERDICT: PASS

- **Role:** Group C Governance Board — Auditor (AFML methodology + three-group invariants)
- **PR:** https://github.com/CharlesC63/optionsrr/pull/100
- **Branch:** `feat/phase0-gate-fix` → `main`
- **Worktree:** `/Users/charleslyding/Documents/Projects/optionsrr` (read-only review; no source edited, no commits pushed)
- **Commits reviewed (origin/main..feat/phase0-gate-fix):** `4cb8f63`, `49c71eb`, `c5940f6`, `84ed2c5`, `5e33a3d`, `7df1696`, `3d120be`
- **Date:** 2026-06-03
- **Violation count:** 0 (3 non-blocking advisory notes)
- **LOCK files referenced:** LOCK-025 (gate hardening), LOCK-026 (Strategy 005 deprecation), LOCK-024 (structural lock, held), LOCK-009-v2 / UNIVERSE_LOCK_001 (universe identity), LOCK-018 (advancement gate), LOCK-008/011 (honest trial manifest N), SEQUENCE_NOTE_LOCK-021_reserved.

This PASS reflects a full line-by-line walk of every task item, every AFML check, and every three-group invariant. No checks were skipped.

---

## AFML methodology checklist (manual §5)

- [✓] **DSR σ_SR fix (Task 1) — `lib/afml/dsr.py`.** Matches Bailey & López de Prado (2014) eq. 17 verbatim: `E[max SR] = σ_SR·[(1-γ)Φ⁻¹(1-1/N) + γΦ⁻¹(1-1/(N·e))]`. The dimensionless order-statistic bracket is now multiplied by `sigma_sr` to reach Sharpe units (line 141); the prior bug used σ_SR ≡ 1, driving DSR→0 for any N>1. σ_SR = `std(trial_sharpes, ddof=1)` when ≥2 finite values supplied (lines 119–122), else `sr_std` (the §14.2 estimation-noise simplification). N=1 ⇒ `expected_max_sr = 0` ⇒ plain PSR (lines 135–136). Variance is BLdP eq. 9 with Pearson kurtosis `(γ4−1)/4`, γ4 raw/normal=3 (lines 99, 107). `z = (observed_sr − expected_max_sr)/sr_std`; per-bar numerator and denominator are scale-consistent. Numerically reproduced N=1 == closed-form PSR and the σ_SR-dispersion semantics via the committed tests.
- [✓] **minBTL guard (Task 2) — `lib/afml/minbtl.py` + `promotion/gate.py`.** False-Strategy-Theorem `minBTL_years = bracket(N)²/SR*²` is correct (lines 143–148). Reproduced: N=40 @ SR*=1.0 ⇒ bracket 2.1895 ⇒ 4.794 yr ⇒ **1208 trading days** (matches PR/LOCK). N=1 ⇒ 0.0 (line 139–141). Wired into `check_promotion_eligibility` (gate.py lines 232–249): SR* = `ship_rule.post_cost_sharpe_min` (structural floor, conservative — not the inflatable observed Sharpe), 252 periods/yr, **FAILS** advancement when `history_days < minBTL`. Implements the previously-unenforced manual §5 "MinBTL > available history ⇒ not promotable."
- [✓] **Harvey-Liu haircut (Task 3) — `lib/afml/haircut.py`.** Correct Bonferroni: `t = SR·√n_obs`, one-sided `p = norm.sf(t)`, `p_adj = min(1, N·p)`, `t_adj = Φ⁻¹(1−p_adj)`, `haircut_sharpe = SR·(t_adj/t)`; edge that fails the correction → haircut 0 / ratio 1. **REPORT-ONLY**: gate.py lines 205–220 write only `metrics["haircut_sharpe"]` / `metrics["haircut_ratio"]`; never appended to `failures`. Test `test_haircut_reported_but_never_blocks` confirms.
- [✓] **PBO demotion (Task 4) — `lock_018_gate.py` docstring + `run_lock_018_gate_rerun.py::_hurdle_set_verdict`.** Single-strategy `pbo_combinatorial` self-admits it is a degenerate ~0.5 self-consistency proxy (no peers to rank). Verdict now computed over BLOCKING hurdles only (`blocking = {k:v … if k != "pbo"}`). **DOUBLE-RED stands:** directly exercised `_hurdle_set_verdict` on both LOCK-026 rows — in-sample (DSR p=0.1183) → FAIL, OOS (DSR p=0.6719) → FAIL, both driven by `dsr=FAIL`, with PBO tagged `INFORMATIONAL(~0.5)`. A counterfactual with every other hurdle passing still returns FAIL — PBO does not rescue the strategy.
- [✓] **path_ic demotion (Task 5) — `pipeline/ship_metrics.py::compute_ship_metrics`.** `path_ic()` is the OVERALL OOS rank-IC, not the per-path IC the 0.04 hurdle was calibrated for (true per-path IC needs per-fold OOS attribution `WalkForwardReport` does not retain — correctly deferred to phase-9). Now reported-but-non-blocking (warning, not a `failures` append, lines 360–376). **§3.4 JSON field set unchanged**: `path_ic_v` still computed (line 337) and populated in `ShipRuleMetrics(path_ic=…)` (line 397); `path_ic_threshold=0.04` retained in `ShipRuleDecision` (line 404). AUC, DSR, post-cost-Sharpe remain blocking.
- [✓] **No CV leakage / look-ahead introduced.** This PR touches only the post-hoc deflation/selection-bias instrument and reporting; it does not alter labelling, CPCV splitting, purge/embargo, sample weights, or feature construction. Purged-CPCV 6×2 / embargo 1% and triple-barrier params are untouched.

---

## Three-group invariant checklist (manual §6.3 + `three_groups.md` + LOCK-001)

- [✓] **No forbidden-path edits.** Diff touches no `src/optionsr/agents/**`, no `infra/**`, and **not** `models/registry.yaml`. All code lands in `lib/afml/**` (Devs-Platform), `pipeline/**`, `promotion/**`, the strategy-005 sleeve, `scripts/`, `tests/`, CI, and decision logs — consistent with a gate-hardening + deprecation PR.
- [✓] **Contract stability.** `src/optionsr/contracts.py` is NOT in the diff, so no new contract-stability LOCK is required. `contract-compat` CI check is green.
- [✓] **Layered import contract.** `PYTHONPATH=src uv run lint-imports` → **6 contracts kept, 0 broken** (Three-groups isolation, strategy-sleeve mutual independence, signal-never-imports-strategy, pipeline isolation, S_FLOW-only pipeline import, labels-writer internal). `lib/afml` sits at the bottom of the layer; the new `haircut`/`minbtl` imports respect it.
- [✓] **Four-metric ship rule not silently loosened beyond LOCK-025.** Thresholds unchanged (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, Sharpe ≥ 1.0, history ≥ 252d + now ≥ minBTL). The two demotions remove degenerate (PBO) / mis-calibrated (overall-IC mislabelled per-path) statistics, each ratified in LOCK-025 D4/D5; the two new mechanisms (minBTL, haircut) only tighten or report. Net effect on the gate is strictly tighter.
- [✓] **n_trials honesty (Task 8).** `run_lock_018_gate_rerun.py` hardcodes `N_TRIALS = 40` with explicit provenance (27 base-edge + 10 management + 3 wing-delta), passes `n_trials=40` to the DSR, and records `n_trials_for_dsr: 40` + justification in the verdict JSON. No laundering of the N=40 campaign into N=1.

---

## LOCK files (Task 6)

- [✓] **LOCK-025** — well-formed; D1–D7 each map to a concrete code change verified above; all parameters pre-registered (minBTL SR*=post_cost_sharpe_min, 252 periods/yr, N=honest manifest; haircut Bonferroni one-sided report-only); thresholds restated unchanged; manifest re-pins and conditions/revoke clauses present. Hash matches `lock_manifest.txt` (`c906a1b…`).
- [✓] **LOCK-026** — well-formed; DOUBLE-RED table consistent with reproduced verdict logic; correctly notes the verdict came from the already-σ_SR-correct strategy-local gate (so the lib-DSR fix does not change it); minBTL independent-confirmation numbers (1208 vs ~1100d) reproduced; LOCK-024 structural params explicitly HELD; honestly records Strategy 005 was never on the production gate / registry. Hash matches (`92db410…`). Charter `status: paper → deprecated` applied in `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml` with LOCK-026 citation.
- [✓] **Manifest integrity.** All six PR-modified manifest entries hash-match committed files (verified via hashlib); CI `lock_integrity` green. `SEQUENCE_NOTE_LOCK-021_reserved.md` is correctly NOT named `LOCK-021.md` — no spurious LOCK / no manifest gap.

---

## Supporting verification run by the Auditor (read-only)

- Changed test suites: `tests/afml/test_dsr.py`, `test_minbtl.py`, `test_haircut.py`, `tests/promotion/test_lock_018_promotion_gate.py`, `tests/pipeline/test_ship_metrics_gate.py` → **63 passed** (`PYTHONPATH=src .venv/bin/python -m pytest`).
- `mypy --strict` on `dsr.py`, `minbtl.py`, `haircut.py` → **0 errors**.
- `lint-imports` → 6 kept, 0 broken.
- Manifest hashes → 6/6 OK.
- CI on PR #100 (authoritative): all 9 checks green incl. `pytest`, `import_linter`, `lock_integrity`, `universe_lock`, `ship-rule`, `trial_manifest_guard`.
- Task-1 gate test builds synthetic in-memory data under `tmp_path`; **no fake parquet committed** (zero `.parquet` files in the diff).

---

## Violations

None.

## Advisory notes (non-blocking — do not affect the PASS)

1. **lock_018_gate back-solve coupling.** For n≥30 the gate back-solves `expected_max_sr = sr − Φ⁻¹(dsr_prob)·sr_std` using a locally recomputed `sr_std`, relying on it being identical to the lib's internal `sr_std`. They coincide today (same BLdP formula, same array), but if the lib's variance formula ever changes, the reported `expected_max_sr` could silently drift from the lib. Consider having the lib expose `sr_std` rather than recomputing. Reporting-only; does not affect the pass/fail (`pvalue = 1 − DSR` comes straight from the lib).
2. **minBTL SR* coupling to `post_cost_sharpe_min`.** Sound and conservative as ratified in LOCK-025 D6, but worth a note: any future relaxation of `post_cost_sharpe_min` would also relax the minBTL floor. This is the intended behaviour (the floor tracks the required Sharpe) — flagging so a future ship-rule edit re-reviews the coupling.
3. **DSR per-bar vs annualized.** `lib/afml/dsr` operates in per-bar Sharpe units throughout (consistent, correct). The strategy-local gate separately annualizes only for the reported `annualised_sharpe`; the p-value path stays per-event. No issue — noted so future readers don't "fix" a non-bug.

## Merge gate status

Auditor: **PASS**. Merge still requires Tester (re-run four metrics on clean clone) and Risk Reviewer PASS per manual §6.3. The LOCK-025 / LOCK-026 Auditor signature lines may be completed with this PASS.
