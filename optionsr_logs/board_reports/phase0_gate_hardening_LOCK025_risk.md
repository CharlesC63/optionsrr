# Risk Reviewer Board Report — PR #100 (PR-Phase0-Gate-Hardening, LOCK-025 / LOCK-026)

**Verdict: PASS**

- **Reviewer:** Group C Governance Board — Risk Reviewer
- **PR:** https://github.com/CharlesC63/optionsrr/pull/100
- **Branch:** `feat/phase0-gate-fix` → base `main`
- **Worktree:** `/Users/charleslyding/Documents/Projects/optionsrr` (read-only review; no edits, no commits)
- **Date:** 2026-06-03
- **Source of truth:** `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §5 (5.8 MinBTL, 5.10 Kelly), §6.3, §7;
  `optionsr_logs/decisions/LOCK-025_phase0_gate_hardening.md`; `optionsr_logs/decisions/LOCK-026_strategy_005_deprecation.md`;
  `config/ship_rule.yaml`; `config/costs.yaml`; `models/registry.yaml`.

This PR hardens the advancement-gate instrument and deprecates Strategy 005. **No new live sleeve is advanced**,
so the standard live-sleeve correlation/regime/Kelly checks are N/A by construction. The review focuses on the
operational-safety implications of the gate changes and the deprecation.

---

## 1. Do the gate changes loosen risk control? — NET TIGHTENING confirmed

| Change | Effect on gate | Risk verdict | Evidence |
|---|---|---|---|
| D1 — DSR σ_SR scaling fix | Corrects a bug that auto-rejected everything (DSR→0 for any N>1). Re-admits genuine multi-trial skill **only**. | ✓ Not too permissive | `src/optionsr/lib/afml/dsr.py`; numeric check below |
| D6 — minBTL hard guard (NEW) | New blocking hurdle: `history_days < minBTL(N)` ⇒ FAIL. | ✓ Strictly tightens | `src/optionsr/promotion/gate.py` |
| D7 — Harvey-Liu haircut (NEW) | Report-only; never gates. | ✓ Report-only | `src/optionsr/lib/afml/haircut.py`, `gate.py` |
| D5 — single-strategy PBO demotion | Removes a degenerate ~0.5 self-consistency proxy from the verdict. | ✓ No weakening (DSR+minBTL carry it) | `lock_018_gate.py` / `run_lock_018_gate_rerun.py` |
| D4 — path_ic demotion (in `compute_ship_metrics` only) | Stops applying a per-path 0.04 hurdle to an overall-IC statistic (category error). | ✓ No weakening (production gate keeps its own) | `src/optionsr/pipeline/ship_metrics.py` |

### D1 — σ_SR fix does NOT make the gate permissive

I ran the corrected `deflated_sharpe` directly (`PYTHONPATH=src .venv/bin/python`):

- **Zero-skill still FAILS, and harder with more trials:** DSR = 0.500 (N=1) → 0.117 (N=5) → 0.029 (N=20)
  → 0.014 (N=40) → 0.006 (N=100). All far below the unchanged **0.95** pass bar. The fix does not admit no-skill.
- **Deflation is monotone non-increasing in N** — more trials ⇒ a strictly harder hurdle (BLdP eq. 17 selection-bias penalty preserved).
- **Genuine edge re-admitted only:** strong edge clears at N=40; modest edge no longer auto-zeroed (was DSR=0 under the bug).
- The bracket is now scaled by `sigma_SR` (empirical cross-trial dispersion when ≥2 finite trial Sharpes are
  supplied, else the AFML §14.2 `sr_std` fallback) before comparison with the observed Sharpe — matching
  Bailey & López de Prado (2014) eq. 17 (`LOCK-025` D1). Strict-greater `DSR > 0.95` is unchanged.

### D6 — minBTL is a new HARD block (strictly tightens)

`check_promotion_eligibility` now appends a failure when `inputs.history_days < false_strategy_min_backtest_length(n_trials, SR* = post_cost_sharpe_min)`.
Verified numerically: N=1 ⇒ 0 days (no-op), then 358d (N=5), 910d (N=20), **1208d (N=40 @ SR*=1.0)**, 1614d (N=100) —
monotone-increasing in N, matching the value LOCK-026 cites against Strategy 005. This is a structural floor keyed to
the **required** Sharpe (1.0), independent of the easily-inflated observed Sharpe. This directly enforces manual §5.8 line 342:
"A sleeve with MinBTL > available history is not promotable" — previously unenforced. Pure tightening.

### D7 — Harvey-Liu haircut is report-only

`gate.py` writes `metrics["haircut_sharpe"]` / `metrics["haircut_ratio"]` and never appends to `failures`.
`haircut.py` docstring and `LOCK-025` D7 both state report-only. No risk-control surface touched.

### D5 / D4 — demotions do not weaken overfitting control

- **PBO (D5):** the demoted statistic is the *single-strategy* `lock_018_gate.pbo_combinatorial` proxy (≈0.5 by
  construction — no peer cohort to rank against). Selection-bias control is carried by the σ_SR-scaled DSR (D1) +
  minBTL (D6). The genuine multi-strategy CSCV `lib/afml/pbo.compute_pbo` remains available for real cohorts. No loss.
- **path_ic (D4):** demoted to informational **only** in `compute_ship_metrics` (§3.4), because `path_ic()` returns
  the *overall* OOS rank-IC, not the per-path IC the 0.04 hurdle was calibrated for (per-fold OOS attribution not
  retained by `WalkForwardReport` — deferred to phase-9). The value + threshold remain in the §3.4 JSON. AUC, DSR,
  and Sharpe remain blocking. The **production gate** `optionsr.promotion.gate` keeps its own grade-conditional
  path_ic gate governed by `config/ship_rule.yaml` `path_ic_exempt_grades`. No loss of the production blocking hurdle.

### No threshold in `config/ship_rule.yaml` was loosened

Read directly and confirmed **untouched by this PR** (`git diff origin/main...FETCH_HEAD -- config/ship_rule.yaml`
returns empty). Thresholds remain: `auc_min 0.55`, `path_ic_min 0.04`, `dsr_min 0.95` (strict-greater),
`post_cost_sharpe_min 1.0`, `history_min_days 252`. Four-metric ship rule (manual §0 invariant #2) intact.

**All 63 tests in the five touched suites pass** (`test_dsr`, `test_minbtl`, `test_haircut`,
`test_lock_018_promotion_gate`, `test_ship_metrics_gate`).

---

## 2. Deprecation portfolio impact — NONE

- `models/registry.yaml`: `current_live: {}` (empty); `current_paper:` contains **only `regime_v0_1_0`**. Strategy 005
  does not appear anywhere in the registry. It was **never live and never in paper via the production gate** — so the
  `paper → deprecated` charter move has **zero live-portfolio impact and zero correlation impact**.
- LOCK-024 structural parameters are **held unchanged**: charter `structural_lock` still reads `wing_delta 0.08`,
  `target_dte 21`, `management_style close_at_30pct`, `short_delta 0.30`, `cost_bps 5.0`; `universe [SPY, QQQ, IWM]`;
  `universe_lock LOCK-024`. The only charter edits are `status: paper → deprecated` and an appended LOCK-026 comment
  block. This is a statistical-hygiene verdict, not a parameter rejection (consistent with LOCK-026).
- Independent confirmation under the hardened gate stands: Strategy 005's ~1100-day window is below the
  minBTL(N=40, SR*=1.0) ≈ 1208-day floor (verified above), and the DOUBLE-RED was produced by the strategy-local gate
  that was already σ_SR-correct, so the LOCK-025 lib-DSR fix does not change it.

---

## 3. Slippage / cost assumptions — UNTOUCHED, more conservative default

- `config/costs.yaml`: **untouched** by this PR (diff empty). Half-spread-crossed model, mega-cap tier (SPY/QQQ) and
  IV-rank spread multipliers intact. The slippage model used for the post-cost Sharpe is unchanged.
- Gate `cost_bps = 5.0`: preserved verbatim in the Strategy 005 `structural_lock` (LOCK-024). Not modified.
- Label-source default `straddle_proxy → iron_condor` (`scripts/strategy_005/run_lock_018_gate.py`): this is the
  **more conservative / credible** path. The deprecated `straddle_proxy` injected ~30% synthetic flat paths (the
  artifact behind the historical bogus DSR=1.0 / Sharpe=12.58 reports); it now logs a loud non-credible warning and is
  barred from advancement verdicts. The iron-condor source prices off ORATS strikes with no flat-path injection.
  **Stated cost ≥ modeled cost: PASS** (no "frictionless" path can produce a verdict).

**Slippage delta (stated − my model): 0.0 bps** — cost model and `cost_bps` are byte-for-byte unchanged; the change
removes an optimistic synthetic path rather than altering the cost figure.

---

## 4. Correlation to existing live sleeves — N/A (no advancement)

No sleeve is being advanced and `current_live` is empty, so there is no candidate OOF return series to correlate and
no live cohort to correlate against. **Highest pairwise correlation against live sleeves: N/A (0 live sleeves).**
No concentration concern arises from deprecating a never-live sleeve. The genuine multi-strategy CSCV PBO remains
available for the day a real cohort exists.

---

## Risk-cap checklist (per role spec; scoped to this gate-hardening PR)

- ✓ Per-sleeve / portfolio risk caps — N/A (no new sleeve); no cap config touched.
- ✓ Fractional Kelly (`f = 0.25 × kelly_full`, manual §5.10) — not touched; `config/risk.yaml` untouched.
- ✓ Stop-loss / max-drawdown — N/A for a gate-instrument PR.
- ✓ No sleeve > 25% portfolio risk — N/A (no new trading sleeve).
- ✓ Slippage — `config/costs.yaml` untouched; iron_condor default is more conservative.
- ✓ Regime conditioning — N/A (no new sleeve); `regime_v0_1_0` unaffected.
- ✓ Drift response — N/A; this PR adds *upstream* selection-bias gating (minBTL, σ_SR-DSR), which strengthens
  pre-promotion hygiene. Monitor/Risk-Agent auto-pause (manual §10 Phase 12) is unaffected and out of scope.

## Governance integrity checks

- ✓ `lock_manifest.txt` re-pins verified: charter `614e054b…`, `run_lock_018_gate.py` `ef9b1623…`,
  LOCK-025 `c906a1b9…`, LOCK-026 `92db410b…` — all recomputed from the PR blobs and **match** the manifest entries.
- ✓ `lock_018_gate.py` and `run_lock_018_gate_rerun.py` manifest hashes also updated in the same PR.
- ✓ Pre-registration: all seven D-parameters are fixed in LOCK-025 before any future gate run uses them.

---

## Required fixes

None. No risk-control surface is loosened. The two net changes that touch the verdict (D4/D5 demotions) remove
degenerate statistics whose selection-bias role is fully carried by the σ_SR-scaled DSR (D1) and the new minBTL hard
guard (D6); the two new mechanisms only tighten (minBTL) or add reporting (Harvey-Liu). `config/ship_rule.yaml` and
`config/costs.yaml` thresholds are unchanged.

**Risk Reviewer signature: PASS.** (This written report is the sole valid PASS; no verbal PASS is binding.)
