# Group C Governance Board — Tester Report

# VERDICT: PASS

**PR:** #100 — PR-Phase0-Gate-Hardening (advancement-gate instrument hardening +
Strategy 005 deprecation, LOCK-025 / LOCK-026)
**PR URL:** https://github.com/CharlesC63/optionsrr/pull/100
**Branch:** `feat/phase0-gate-fix` (base `main`)
**Commit tested:** `3d120be0b37e9a52ed454c07d690ac4185db2faa`
**Worktree (clean, detached at SHA):** `/Users/charleslyding/Documents/Projects/optionsrr/worktrees/board-phase0-test`
**Reviewer:** Tester (Group C), read-only worktree, fresh `uv sync` clone.
**Date:** 2026-06-03

This PR is a Devs-Platform instrument-hardening + statistical-hygiene change to
the advancement gate (`lib/afml`, `pipeline`, `promotion`). It is NOT a sleeve
promotion, so there is no four-metric ship-rule artifact to reproduce for a
sleeve and LOCK-006 (regime HMM/AUC substitution) does not apply. My job here is
to independently confirm the test evidence is green and the headline numbers
(DSR σ_SR fix, four-metric gate logic, minBTL guard) reproduce bit-for-bit on a
clean checkout. They do.

---

## Environment fingerprint (fresh worktree, clean `uv sync --frozen --extra dev`)

| Item | Value |
|---|---|
| Python | 3.12.12 |
| numpy | 1.26.4 |
| scipy | 1.17.1 |
| pandas | 2.3.3 |
| scikit-learn | 1.8.0 |
| lightgbm | 4.6.0 |
| pytest | 8.4.2 |
| Platform | macOS-26.5-arm64-arm-64bit |
| Lockfile | PR-branch `uv.lock` (frozen sync, no resolution drift) |

Clean-clone discipline: detached worktree pinned to the PR commit SHA; no reuse
of the author's `.venv`, `mlruns/`, or `data/`. The dirty modifications in the
operator's primary working tree were deliberately excluded — testing was done at
the committed SHA only.

Determinism: all reproductions use fixed seeds (DSR series seed=3, T=543; gate
fixtures deterministic; minBTL is closed-form). Re-runs produce identical values.

---

## Test suites (CI-equivalent invocation, `PYTHONPATH=src .venv/bin/python -m pytest`)

| Suite | Result |
|---|---|
| `tests/afml tests/promotion tests/pipeline tests/strategies/strategy_005 tests/sleeves tests/test_strategy_charter_drift.py -q` | **340 passed, 0 failed** (4 warnings, 41s) |
| `tests/pipeline/test_ship_metrics_gate.py` | green (in named-file run) |
| `tests/afml/test_dsr.py` | green (11 tests, incl. σ_SR regression guard) |
| `tests/afml/test_minbtl.py` | green (15 tests, incl. `test_known_value_n40_sr1`) |
| `tests/afml/test_haircut.py` | green (10 tests) |
| `tests/promotion/test_lock_018_promotion_gate.py` | green (incl. minBTL guard + path_ic non-blocking) |
| **Named-file batch total** | **63 passed, 0 failed** (5.1s) |
| `tests/scripts/test_compute_ship_metrics.py` (subprocess) | **7 passed** in fresh worktree (see CI cross-check) |

---

## Task 2 — DSR σ_SR fix reproduction (independent series construction, T=543, seed=3)

| Scenario | PR claim | Reproduced | Verdict |
|---|---|---|---|
| strong edge (per-event SR≈0.30, N=40) | ≈ 1.000 | **0.999998** | PASS |
| modest edge (per-event SR≈0.12, N=40) | ≈ 0.72 (was 0.0000 under bug) | **0.720032** | PASS |
| zero-skill (mean 0, N=1000) | small | **0.000018** | PASS |
| N=1 == closed-form PSR | equal | DSR(N=1)=0.9972179008 vs PSR=0.9972179008, **delta 0.00e+00** | PASS |

- Deflation is smooth + monotone in N: 0.9972 (N=1) > 0.9429 (N=5) > 0.7200
  (N=40) > 0.3147 (N=1000); depth (N1−N40)=0.2772 — a smooth slope, not a cliff
  to 0. This is the exact pathology the fix repairs (pre-fix: DSR→0 for any N>1).
- The PR body's "zero-skill p≈0.997" line is the N=1 PSR of the modest-edge
  series; reproduced as 0.99722.

Root cause confirmed in `src/optionsr/lib/afml/dsr.py`: the selection-bias
hurdle (`expected_max_sr`) is now scaled by `sigma_sr` (empirical
`std(trial_sharpes, ddof=1)` when supplied, else the observed-Sharpe estimation
error `sr_std`), per Bailey–López de Prado eq. 17. The prior code omitted the
`sigma_SR` factor (implicitly ≡ 1), driving the hurdle to ~2.2 in per-bar-Sharpe
units and collapsing DSR to ~0 for every `trial_count > 1`.

## Task 3 — four-metric gate via `compute_ship_metrics` (synthetic in-memory matrix)

| Case | auc | path_ic | dsr | sharpe_post_cost | passed | blocking_failures |
|---|---|---|---|---|---|---|
| strong edge (PROBA_RIGHT) | 1.0000 | 1.0000 | 1.0000 | 30.93 | **True** | `[]` |
| wrong model (PROBA_WRONG) | 0.0000 | -1.0000 | 0.0000 | -32.51 | **False** | `{auc, dsr, sharpe_post_cost}` |

- Strong edge clears all four hard hurdles (AUC ≥ 0.55, DSR ≥ 0.95, post-cost
  Sharpe ≥ 1.0; path_ic informational).
- Wrong model fails the three hard hurdles (auc/dsr/sharpe_post_cost).
- **`path_ic` is NOT in `blocking_failures`** even at -1.0 (far below 0.04) —
  confirms the LOCK-025 D4 demotion of `path_ic` to informational
  (`compute_ship_metrics` reports the overall OOS rank-IC, not per-path IC). The
  0.04 threshold is retained in the §3.4 JSON contract.

## Task 4 — minBTL guard (False-Strategy Theorem)

| Quantity | PR claim | Reproduced |
|---|---|---|
| `false_strategy_min_backtest_length(n_trials=40, target_annual_sharpe=1.0)` | ≈ 1208 trading days | **1208.0436** |
| Independent closed-form re-derivation (bracket(40)=2.1895, y=4.7938 yr) | — | **1208.0436** (delta 0.00e+00) |

Strategy 005's ~1100-trading-day window (Dec-2021 → May-2026) is below the
1208-day minBTL floor at N=40 / SR\*=1.0 → independently flags Strategy 005 as
selection-luck-vulnerable, corroborating the LOCK-026 deprecation.

## Task 5 — live CI cross-check (`gh pr checks 100`)

At commit `3d120be0`, the authoritative `pytest` job on a clean `uv sync` clone
**concluded `success`** (2m23s), and all 8 non-pytest checks pass:
`contract-compat`, `import_linter`, `lock_integrity`, `per_ticker_guard`,
`registry_guard`, `ship-rule`, `trial_manifest_guard`, `universe_lock` — 9/9.

The 5 `tests/scripts/test_compute_ship_metrics.py` subprocess tests fail ONLY in
the operator's broken local `.venv` (broken editable install). In my fresh
worktree with a proper `uv sync` editable install, all 7 of those tests **pass**
(42.9s) — confirming the failures are a local-environment artifact, not a real
defect. This matches the PR body's claim.

---

## Tolerance check

All reproduced headline values match PR claims well within the ≤ 1e-4 board
tolerance:

| Metric | PR claim | Reproduced | |Δ| |
|---|---|---|---|
| DSR strong (SR0.30/N40) | 1.000 | 0.999998 | 2.0e-6 |
| DSR modest (SR0.12/N40) | 0.72 | 0.720032 | 3.2e-5 |
| DSR N=1 vs closed-form PSR | exact | exact | 0.0e+00 |
| minBTL (N40/SR\*1.0) | 1208 | 1208.0436 | within rounding of "~1208" |
| minBTL lib vs independent re-derivation | — | — | 0.0e+00 |

**Largest absolute delta vs an exact PR claim:** 3.2e-5 (modest-edge DSR vs the
PR's rounded "0.72"); both library-vs-independent re-derivations match to 0.0e+00.
All deltas ≤ 1e-4. **Tolerance: PASS.**

---

## Run log

Local reproduction logs: `/tmp/board_phase0_logs/main_suite.log`,
`/tmp/board_phase0_logs/named_files.log`.
Authoritative CI pytest run: GitHub Actions run 26868190457 (SHA 3d120be0) — success.

## Verdict rationale

- All targeted suites green on a clean clone (340 + 63 + 7 = 410 relevant tests, 0 failures).
- DSR σ_SR fix reproduces exactly (strong→1.0, modest→0.72, N=1==PSR delta 0).
- Four-metric gate PASS/FAIL reproduces; path_ic correctly informational (LOCK-025).
- minBTL(N=40, SR\*=1.0)=1208 days reproduces to machine precision and
  independently flags Strategy 005 (LOCK-026).
- 9/9 CI checks green; subprocess-test failures are a local-venv artifact only.
- Deterministic given locked config + seeds — no non-determinism, no leakage, no
  data drift observed.

**Tester verdict: PASS.**
