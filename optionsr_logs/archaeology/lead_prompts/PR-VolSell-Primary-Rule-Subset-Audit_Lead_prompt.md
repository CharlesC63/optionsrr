# PR-VolSell-Primary-Rule-Subset-Audit — Lead prompt

**Branch:** `feat/strategy-005-primary-rule-subset-audit`
**Parent:** `main` (HEAD after PR #90 lag-audit merge)
**Scope:** Diagnostic-only. No production code paths change. Single analysis script + one memo + one verdict-style decision record. Answer one question: **are the 9 real L1 indicator features uninformative everywhere, or are they uninformative *only* on the 775 primary-rule-triggered days?**

This is **diagnostic 2 of 4** per the L1WIRED Outcome C verdict. Diagnostic 1 (lag audit, PR #90) ruled out look-ahead misalignment. If subset audit also comes back negative, we escalate to diagnostic 4 (L2/regime feature stack). Iron-condor sim (diagnostic 3) is parallel-safe and runs independently.

---

## Hard constraints

- **NO `Co-Authored-By: Claude`** in commits/PR body
- **NO `🤖 Generated with Claude Code`** in commits/PR body
- **Never write the 8-letter word starting with "promo"** anywhere (`.claude/hooks/ship-rule-check.sh` blocks it). Use "advancement gate" or "LOCK-018 gate"
- ORATS for options; never Polygon/ThetaData
- Do not modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`
- Charter immutability: this PR MUST NOT touch `feature_registry/strategy_charter/`. If you find yourself there, stop.
- No band changes. V=1.00, I=[0.20, 0.90], T=[0.90, 1.15] — locked. Two-recal ceiling already hit.
- No production-code edits to `live_panel.py`, `massive_loader.py`, `run_lock_018_gate.py`, or the indicators. Read-only analysis.
- Stubs `gex_net_sign` and `oscillator_state` remain zero (out of scope).
- Pilot universe stays at 23 ETFs. Training universe stays SPY/QQQ/IWM.
- Use the sys.path shim pattern for the new standalone script:
  ```python
  import sys, pathlib
  _SRC = pathlib.Path(__file__).resolve().parents[2] / "src"
  if str(_SRC) not in sys.path:
      sys.path.insert(0, str(_SRC))
  ```
- AWS access: `AWS_PROFILE=optionsrr` for S3 reads.
- Do not "fix" pre-existing formatter drift on main.

---

## What to build

### 1. Analysis script

File: `scripts/strategy_005/audit_primary_rule_subset.py`

The script reads the same panel that `run_lock_018_gate.py --live` builds (call the same panel-build entry point; do not reimplement). Then partitions rows into:

- **Triggered subset:** rows where the primary VRP+IV+Term rule fires (expected n=775)
- **Non-triggered subset:** rows where it does not (expected n=2,593)

For each of the 9 real L1 meta features:
- `ema_fib_stack__bull_aligned`
- `b3_ensemble__ensemble_score`
- `squeeze_on`
- `hi_lo_pro__stoch_full_14`
- `momentum_continuation__score`
- `quant_pivots__pivot_state`
- `ready_aim_fire__signal`
- `reversal_signals__score`
- `ten_x_bars__signal`

Compute, per subset:
1. **Spearman rank-corr** vs the 5-day forward straddle-PnL proxy label (same label the gate uses; reuse the label pipeline)
2. **Mean** of the feature value
3. **Std** of the feature value
4. **% non-zero** (sanity — confirms the feature actually varies in this subset)
5. **n** observations contributing (after NaN drop)

Output a tidy DataFrame:

| feature | subset | spearman_ic | mean | std | pct_nonzero | n |
|---|---|---:|---:|---:|---:|---:|

Save to `optionsr_logs/audits/strategy_005_primary_rule_subset_2026-05-26.parquet`.

### 2. Bootstrap CI

For each (feature, subset) pair, compute a 1000-iter bootstrap 95% CI on the Spearman IC. A feature whose triggered-subset CI includes 0 is "uninformative within the trigger"; a feature whose non-triggered-subset CI excludes 0 but triggered does not is "regime-mismatched". Use a fixed seed (`np.random.default_rng(20260526)`) for reproducibility.

Add `spearman_ic_ci_low` and `spearman_ic_ci_high` columns to the output.

### 3. Decision record

File: `optionsr_logs/decisions/STRATEGY_005_PRIMARY_RULE_SUBSET_AUDIT_2026-05-26.md`

Mirror the structure of `STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_L1WIRED.md`. Required sections:

- Header (date, sleeve, branch, SHA, panel rows, trigger count — both subsets)
- Verdict line at top: **Outcome A / B / C** classification (defined below)
- Triggered vs non-triggered Spearman IC table (9 rows × the 5 numeric columns + CI)
- A second table: rank features by `|spearman_ic_triggered|` and again by `|spearman_ic_non_triggered|` — first column tells us which features the meta-labeler *should* be learning on within triggers; second tells us which would matter if Vol-Sell fired in different regimes
- 1-paragraph interpretation tied to the outcome
- Suggested next-PR direction

### 4. Outcome classification

Decide based on the count of features where the non-triggered CI excludes 0 AND the triggered CI includes 0:

- **Outcome A — Regime mismatch confirmed:** ≥ 3 features show signal in non-triggered subset (CI excludes 0, |IC| ≥ 0.04) but no signal in triggered subset. Means: L1 features work, just not where Vol-Sell fires. **Next-PR direction:** swap meta-feature stack to L2/regime-aware features (Bucket D/E from charter).
- **Outcome B — Partial:** 1–2 features show the regime-mismatch pattern, or one subset's overall |IC| > 0.04 on average. Mixed signal. **Next-PR direction:** still pursue L2 stack but consider keeping the 1–2 informative L1 features as auxiliaries.
- **Outcome C — L1 family genuinely uninformative for this label:** No feature shows |IC| ≥ 0.04 in either subset. The label itself may be the problem (5-day straddle proxy + 30% flat-path injection). **Next-PR direction:** prioritize iron-condor sim (diagnostic 3) before any further feature work — the AUC/path-IC numbers are not trustworthy until the label is real.

### 5. Memo

File: `optionsr_logs/memos/PR-VolSell-Primary-Rule-Subset-Audit_summary.md`

Short 1-page summary: outcome letter, the 9×2 IC table inline, the top-3 features by |IC| in each subset, and the recommended next PR. Linked from the lock_manifest entry.

### 6. Lock manifest

Append one row:
```
PR-VolSell-Primary-Rule-Subset-Audit | LOCK-018 gate | diagnostic | <commit-sha>
```

---

## Verification

- Unit test: `tests/strategies/strategy_005/test_subset_audit.py`
  - Build a synthetic 3-ticker × 50-day frame where one feature is positively correlated with the label only inside a known mask (the "trigger") and uncorrelated outside
  - Assert the audit script flags that feature with `spearman_ic_triggered` > 0.5 and `spearman_ic_non_triggered` ≈ 0
  - Assert the bootstrap CI on the synthetic correlated feature excludes 0

- Smoke: dry run on SPY only to confirm script wiring before the full 23-ETF read.

- Full run: `AWS_PROFILE=optionsrr PYTHONPATH=src .venv/bin/python scripts/strategy_005/audit_primary_rule_subset.py`. Must complete in < 5 min.

---

## Commit / PR hygiene

- Commit 1: script + unit test
- Commit 2: parquet output + decision record + memo + lock_manifest entry
- PR title: `feat(strategy-005): primary-rule subset audit — diagnostic 2 of 4`
- PR body: paste the verdict block + the 9×2 IC table verbatim. No emoji. No Claude attribution.
- Branch: `feat/strategy-005-primary-rule-subset-audit`.

---

## Done criteria

1. Branch pushed, PR opened against `main`
2. Audit parquet committed under `optionsr_logs/audits/`
3. Decision record committed under `optionsr_logs/decisions/`
4. Summary memo committed under `optionsr_logs/memos/`
5. `lock_manifest.txt` appended
6. Unit test passes
7. Decision record carries explicit Outcome A / B / C classification at top
8. Triggered-subset row count is exactly 775 (sanity vs PR #89 verdict)

Report back with: PR URL, the filled-in 9×2 IC table, the Outcome letter, and the recommended next PR.
