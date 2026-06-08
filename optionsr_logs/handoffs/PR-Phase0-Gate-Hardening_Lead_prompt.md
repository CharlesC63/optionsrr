# PR-Phase0-Gate-Hardening — Lead Prompt

**Branch:** `feat/phase0-gate-fix` (create off latest `main`)
**Goal:** finish hardening the advancement-gate instrument. The keystone DSR fix is already done (uncommitted in the working tree from a Cowork session); this PR commits it, makes the gate logic actually run in CI, and lands the literature-driven gate upgrades, plus the universe-integrity fixes from the 2026-06-03 universe audit (also already applied, uncommitted). Do NOT run the n_trials=1 theory-rederive.

> Context: a Cowork session (offline, Python 3.10, no git write) applied and standalone-verified the fixes in Task 0 but could not run the 3.12 suite, commit, or delete files. Everything below has been specified to the file/line. `origin` and local are both at the 2026-05-29 handoff state — no divergence.

## Task 0 — commit the already-applied + verified fixes
These edits exist uncommitted in the working tree. Review the diffs, then commit:
```
git checkout -b feat/phase0-gate-fix
git add src/optionsr/lib/afml/dsr.py tests/afml/test_dsr.py \
  src/optionsr/strategies/strategy_005_vrp_ic_index/lock_018_gate.py \
  scripts/strategy_005/run_lock_018_gate.py .gitignore
git commit -m "fix(afml): scale DSR hurdle by sigma_SR; unify LOCK-018 gate on lib; default iron_condor labels"
```
What they do:
- `lib/afml/dsr.py` — selection-bias hurdle now scales by `sigma_SR` (empirical `trial_sharpes` std when supplied, else `sr_std`), per Bailey-LdP eq. 17. Fixes the bug where DSR collapsed to ~0 for any `trial_count > 1`. New keyword-only `trial_sharpes` arg; signature backward-compatible.
- `tests/afml/test_dsr.py` — 6 regression tests (incl. a guard that fails if a modest edge SR≈0.12/N=40 is ever auto-zeroed again).
- `lock_018_gate.py::deflated_sharpe_pvalue` — now delegates to `lib/afml/dsr.deflated_sharpe` (single source of truth), uses the AFML-correct `(raw_kurt-1)/4` variance term, and drops the `max(2, n_trials)` over-deflation floor. `pvalue = 1 - DSR`.
- `run_lock_018_gate.py` — default `--label-source` flipped from `straddle_proxy` to `iron_condor` (the credible path); `straddle_proxy` now logs a loud non-credible warning. This is the artifact behind the bogus DSR=1.0 / Sharpe=12.58 LIVE reports.
- `.gitignore` — ignores `optionsr_logs/**/*.parquet`.

**Verify first thing:** `pytest tests/afml/test_dsr.py tests/strategies/strategy_005/test_lock_018_gate.py -q` (must be green on 3.12). Standalone numbers already confirmed: strong signal p=0.0000 / annualised Sharpe 7.37; zero-skill p=0.9973; deflation smooth + monotone in N; N=1 equals closed-form PSR.

## Task 0b — commit the universe-integrity fixes (also already applied + verified)
From the 2026-06-03 universe audit. Uncommitted in the working tree; commit as a second logical commit in the same PR:
```
git add src/optionsr/strategies/strategy_005_vrp_ic_index/universe.py \
  .github/workflows/universe_lock.yml \
  optionsr_logs/decisions/STRATEGY_005_REGIME_COVERAGE_2026-06-03.md
git commit -m "fix(universe): pin universe_v2.yaml in CI + assert 23-ticker identity; record regime-coverage decision"
```
What they do:
- `universe.py` — runtime guard now asserts the pilot's 23-ticker **identity** (`_EXPECTED_PILOT_SET`), not just the count, so a same-count ticker swap in `config/universe_v2.yaml` raises `UniverseLockMismatch` at import. Import-tested: passes on the current config, resolves 23, `STRATEGY_005_UNIVERSE` alias intact.
- `.github/workflows/universe_lock.yml` — now also hash-pins `config/universe_v2.yaml` (the file that actually drives the tested pilot universe; previously only the legacy 113-ticker `universe.yaml` was pinned). Expected sha256 `e73eb667ac8148ce05fd5dadbf8608eed7f060bfbb8cbaf8f6ea4e502c724845` is embedded with update instructions. Optional governance follow-up: mirror the pin into `LOCK-009-v2.md` + `lock_manifest.txt` to match the v1 pattern.
- `STRATEGY_005_REGIME_COVERAGE_2026-06-03.md` — records the operator-accepted regime coverage (2022 bear, Aug-2024 yen-carry VIX≈65, Apr-2025 tariff — each with condor entry-date evidence) and the pre-2022 (2018/2020) residual risk.

Audit verdict (context, no action needed): universe wiring is correct — the locked gate runs SPY/QQQ/IWM, the 23-ETF pilot is quarantined to the PR #96 falsification path, and the stale 113-ticker universe never reaches Strategy 005. The "incomplete strikes data" flag was a false alarm: strikes are cached on-demand per trade (775 files = 775 raw triggers, only 17 chain misses), not a coverage gap.

## Task 1 (P0.4) — make the four-metric gate logic run in CI
The `ship-rule.yml` skip at lines 90-95 is INTENTIONAL (real feature data isn't in the repo; real runs are the phase-9 scheduled job, issue #27). Don't fight that. Instead exercise the gate's CODE PATH in the pytest CI that already runs:
- Add `tests/pipeline/test_ship_metrics_gate.py` that builds a small synthetic in-memory feature matrix + label set and runs the `scripts/compute_ship_metrics.py` pipeline functions (or `optionsr.promotion.gate.check_promotion_eligibility` + `pipeline.ship_metrics`) end-to-end, asserting one known-PASS and one known-FAIL case across all four metrics.
- This validates AUC / path-IC / DSR / post-cost-Sharpe wiring on every PR without committing fake parquet. (Optional alternative: commit a tiny hive-partitioned fixture under `data/_features/<sleeve>/feature=.../as_of=.../part.parquet` + `data/_labels/...` and drop the skip guard — heavier, and puts synthetic data in the repo.)
- Also fix the mislabeled `path_ic` in `pipeline/ship_metrics.py:193-218`: it computes one overall Spearman, not true per-path IC. Either implement per-path IC or mark it documented/exempt so the 0.04 hurdle isn't applied to a weaker statistic.

## Task 2 (P0.8) — gate hardening (LOCK + Board review required)
`lib/afml/minbtl.py` and `lib/afml/pbo.py` already exist. Decisions to ratify:
- **Single-strategy PBO** in `lock_018_gate.py` is a degenerate ~0.5 self-consistency proxy (its own docstring admits it). Demote it to informational, OR replace with a label-permutation null distribution (shuffle labels, recompute the gate statistic K times, report the percentile).
- **Wire minBTL** as a guard: require `history_days >= minBTL(trial_count)` (López de Prado & Bailey False-Strategy-Theorem) before any advancement.
- **Add a Harvey & Liu (2015) multiple-testing haircut** helper to `lib/afml/` and report the haircut Sharpe alongside DSR.
- Consider adopting the 2026 López de Prado "Sharpe Ratio Inference" standard as the gate's reference.
These change/augment the gate's hurdles → new LOCK-0NN + Board (Auditor/Tester/Risk) review. Pre-register parameters before running.

## Task 3 — hygiene (sandbox couldn't delete)
```
rm "tests/strategies/strategy_005/test_lock_018_gate 2.py" \
   "scripts/strategy_005/run_lock_018_gate_rerun 2.py" \
   "scripts/strategy_005/run_walk_forward_expanded 2.py" \
   "scripts/strategy_005/run_walk_forward_validation 2.py" \
   "optionsr_logs/decisions/LOCK-015 2.md" \
   "optionsr_logs/policies/CAMPAIGN_STANDING_RULES 2.md" \
   "optionsr_logs/decisions/STRATEGY_005_MANAGEMENT_KNOB_SWEEP_2026-05-26 2.md" \
   "optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_EXPANDED_2026-05-26 2.md" \
   "optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_VALIDATION_2026-05-26 2.md" \
   "optionsr_logs/audits/strategy_005_management_knob_sweep_events_2026-05-26 2.parquet" \
   "optionsr_logs/audits/strategy_005_walk_forward_shuffle_2026-05-26 2.parquet" \
   .__wtest
git rm --cached optionsr_logs/**/*.parquet   # 16 tracked audit parquets; now gitignored
```
Also investigate the missing `LOCK-021` (sequence jumps 020 → 022).

## Task 4 — re-run verdicts under the fixed DSR
Any advancement verdict computed through `promotion/gate.py` (the production path that used the buggy lib DSR) must be re-run. The Strategy 005 DOUBLE-RED used the strategy-local gate (already ~correct), so its deprecation stands — write the Strategy 005 deprecation LOCK (handoff §9 Outcome C/D).

## Hard constraints
- No `Co-Authored-By: Claude` / no "Generated with Claude Code" in any commit or PR body.
- Do not use the 8-letter word starting with "promo" — say "advancement gate" / "LOCK-018 gate".
- `ib_async`, never `ib_insync`. Do not modify `S_IV/client.py` `ORATS_BASE_URL`. ORATS only.
- `n_trials` honesty: no laundering a multi-variant search into `n_trials=1`.

## Done means
9 CI checks green (pytest on 3.12 included), branch pushed, PR opened against `main` with the verdict/diff summary, awaiting your merge approval. Decision records for the gate-hardening LOCK committed. Companion analysis: repo-root `ROBUST_AND_PROFITABLE_PLAN_2026-05-29.md`, `DSR_FIX_DECISION_RECORD_DRAFT_2026-05-29.md`, `AUDIT_AND_PLAN_2026-05-29.md`; universe: `optionsr_logs/decisions/STRATEGY_005_REGIME_COVERAGE_2026-06-03.md`.
