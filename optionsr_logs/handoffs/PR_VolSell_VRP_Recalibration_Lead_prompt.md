# PR-VolSell-VRP-Recalibration — Lead-Strategy handoff

**Branch:** `feat/strategy-005-vrp-threshold-recal`
**Depends on:** PR #84 (sensitivity sweep + H2_calibration verdict) merged on `main` at `08ed62a`
**Campaign:** Strategy 005 build follow-up (Vol-Sell PR-3.6 of N — LOCK-023 amendment + re-run)
**Output:** Recalibrate `vrp_adj` entry threshold 1.10 → 1.05 in both card and charter (governance-compliant via LOCK-023 amendment), then re-run `--live` to produce the first real four-metric AFML verdict on disk.

---

## Objective

PR #84's sensitivity sweep produced verdict **H2_calibration**: the card's `vrp_adj >= 1.10` threshold is empirically too tight on liquid index ETFs. Across 4.5 years and 3,368 panel rows, only 11 triggers fired at 1.10; at 1.05, 123 triggers fire with a healthy distribution across years and tickers (IWM 2024: 25, QQQ 2025: 15, SPY 2025: 17).

This PR proposes the recalibration via the proper governance path:

1. **LOCK-023 amendment 003** — formal decision record proposing the threshold change with evidence linkage to PR #84's sensitivity matrix.
2. **Charter edit** — `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml` updated; hash re-pinned in `lock_manifest.txt`; charter-immutable hook tagline included on the commit.
3. **Card edit** — `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` updated; hash re-pinned.
4. **Strategy 005 entry-rule code edit** — bump the literal `1.10` to `1.05` in the primary-model rule (likely in `src/optionsr/strategies/strategy_005_vrp_ic_index/primary_rule.py` from PR #77).
5. **Re-run `--live` LOCK-018 gate** on the recalibrated threshold. Write a new `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_RECAL.md` decision record. Hash-pin it.
6. **Update PROGRESS.md** with the new verdict.

The deliverable is **the first real four-metric verdict on disk** (AUC / path-IC / DSR / post-cost Sharpe) — no more INSUFFICIENT_TRIGGERS. Whether the verdict PASSes or FAILs LOCK-018, that's the meaningful result this campaign has been driving toward.

---

## Deliverables

### 1. LOCK-023 amendment record

`optionsr_logs/decisions/LOCK-023_amendment_003_strategy_005_vrp_threshold_recal.md`

Structure (follow the pattern from `LOCK-023_amendment_001_strategy_005_card_reconciliation.md`):

```markdown
# LOCK-023 Amendment 003 — Strategy 005 vrp_adj Threshold Recalibration (2026-05-25)

**Status:** Proposed for amendment
**Author:** Lead-Strategy
**Source evidence:** PR #84 — `STRATEGY_005_VRP_SENSITIVITY_2026-05-25.md` (hash-pinned, manifest entry 66)
**Affected canonical files:**
  - `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml` (entry_filters.iv30d_ratio_min)
  - `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` (entry_filters.iv30d_ratio_min)
  - `src/optionsr/strategies/strategy_005_vrp_ic_index/primary_rule.py` (literal threshold)

## Proposal

Change `vrp_adj` entry threshold from `1.10` → `1.05` for Strategy 005 (VRP-IC-Index).

## Evidence

PR #84 swept thresholds across [1.05, 1.07, 1.10, 1.12, 1.15] over the full
training universe (SPY/QQQ/IWM) for Dec 2021 → May 2026 (3,368 panel rows):

| Threshold | Total triggers | Max (ticker, year) cell |
|-----------|---------------:|------------------------:|
| 1.05      | 123            | 25 (IWM 2024)           |
| 1.07      | 41             | 10                      |
| 1.10 (current) | 11        | 3                       |
| 1.12      | 3              | 2                       |
| 1.15      | 0              | 0                       |

## Justification for selecting 1.05 (not 1.07)

- **Sample-size for CPCV.** AFML CPCV k=5-fold requires ≥10 positive samples per
  fold. 1.10 produces 11 total triggers; 1.07 produces 41 (8 per fold avg);
  1.05 produces 123 (24 per fold avg). Only 1.05 supports robust validation.
- **Per-ticker breadth.** At 1.05, every ticker fires in every active year
  (no degenerate (ticker, year) cells). At 1.07, SPY 2021, QQQ 2021, QQQ
  2023 still produce 0 triggers — too sparse for cross-ticker pooling.
- **Cross-regime coverage.** At 1.05, triggers fire in 2022 (vol spike), 2024
  (recovery), 2025 (calm), 2026 (recent). 1.07 misses 2022 entirely on IWM
  and QQQ, indicating the strategy would be dormant exactly when VRP-rich
  conditions theoretically exist.
- **Economic interpretation.** 1.05 means "IV is 5%+ rich vs forecast" — still
  selling rich-IV, just at the realistic empirical boundary for liquid index
  ETFs (which have tighter VRP than single names).

## Risks accepted

- **Lower edge per trade.** Selling 5% IV-rich is a thinner edge than 10%; the
  meta-labeler must filter aggressively. This is exactly what LOCK-018's AFML
  gate exists to verify (AUC / DSR / Sharpe).
- **More false signals.** 123 triggers includes more marginal entries. The
  primary→meta labeler chain (per AFML methodology) is the defense.
- **Threshold drift risk.** Recalibrating once is justified; recalibrating
  again would suggest the methodology is unstable. This is the only
  recalibration; future regime changes should be addressed via regime-aware
  features, not threshold tuning.

## Implementation scope (this PR)

- Charter YAML: `entry_filters.iv30d_ratio_min: 1.10 → 1.05`
- Card YAML: `entry_filters.iv30d_ratio_min: 1.10 → 1.05`
- Code: literal `1.10` → `1.05` in primary-rule module
- Both file hashes re-pinned in `lock_manifest.txt`
- Re-run `--live` LOCK-018 gate on recalibrated threshold
- Write `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_RECAL.md` decision record

## Out of scope

- No change to other entry filters (avg_oi_min, dte_window, etc.)
- No change to universe (SPY/QQQ/IWM training, 23-ETF pilot)
- No change to PnL labeling (still 5-day straddle proxy until iron-condor PR lands)
- No meta-labeler tuning (gate verdict drives that decision separately)
```

### 2. Charter edit

`feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`

Single field change:
```yaml
entry_filters:
  iv30d_ratio_min: 1.05   # was 1.10 — see LOCK-023 amendment 003
```

**Commit message MUST contain the tagline** (charter-immutable hook requirement):
```
LOCK-023 charter amendment per decision record — Strategy 005 vrp_adj threshold 1.10 → 1.05
```

### 3. Card edit

`feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`

Same field change as charter. Card↔charter must agree (per LOCK-023 amendment 001 reconciliation rules).

### 4. Code edit

Find the literal `1.10` in Strategy 005's primary-rule code:

```bash
grep -rn "1\.10\|1\.1[^0-9]" src/optionsr/strategies/strategy_005_vrp_ic_index/ scripts/strategy_005/ tests/strategies/test_strategy_005_*
```

Edit cautiously — there may be 1.10 references in tests (test fixtures, expected values) that should NOT be changed if they encode prior-threshold expectations. **Only change the live entry-rule threshold**, not test fixtures that were specifically designed around 1.10.

If `src/optionsr/strategies/strategy_005_vrp_ic_index/primary_rule.py` (or wherever PR #77 placed it) hardcodes `1.10`, that's the line to bump. Better practice would be to read from the card/charter spec — but that's a refactor; for this PR, just update the literal in code + the YAMLs together.

### 5. Re-pin both YAML files in lock_manifest

```bash
cd optionsr_logs/decisions
H_CHARTER=$(shasum -a 256 ../../feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml | awk '{print $1}')
H_CARD=$(shasum -a 256 ../../feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml | awk '{print $1}')
H_AMEND=$(shasum -a 256 LOCK-023_amendment_003_strategy_005_vrp_threshold_recal.md | awk '{print $1}')
```

Replace the existing charter + card hashes in `lock_manifest.txt`; add the new amendment entry. Verify all 67 (or 68, depending on amendment-record handling) entries with `shasum -c`.

### 6. Re-run --live gate on recalibrated threshold

```bash
.venv/bin/python scripts/strategy_005/run_lock_018_gate.py --live --start 2021-12-01
```

This time the gate should:
- Pull cached panel (no API hit; PR #83's parquet cache covers it)
- Apply new 1.05 threshold → ~123 triggers fire
- Run triple-barrier labeling on straddle PnL proxy
- Train meta-labeler via CPCV walk-forward (k=5 folds, ~24 positives/fold)
- Compute AUC, path-IC, DSR, post-cost Sharpe
- Write `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_RECAL.md`

Decision record must include:
- The four-metric verdict snapshot
- Threshold comparison row (1.10 INSUFFICIENT vs 1.05 actual numbers)
- Sample sizes per fold (positive count + total)
- PASS/FAIL per metric vs LOCK-018 thresholds
- Raw `ShipMetricsReport` JSON appendix

**Hash-pin the new record.**

### 7. PROGRESS.md update

Append entry documenting:
- Amendment shipped (LOCK-023 amendment 003)
- Threshold change applied (charter + card + code)
- New `--live` verdict snapshot (four metrics, PASS/FAIL)
- Manifest growth (66 → ~69 entries: amendment record + new charter hash + new card hash + new `_LIVE_RECAL` record)

---

## Path adaptations (none needed beyond prior PRs)

All paths already exist on the local repo:
- `optionsr_logs/decisions/` (existing)
- `feature_registry/strategy_charter/` (existing, 30 etched)
- `feature_registry/feature_cards/` (existing, 30 cards)
- `data/cache/orats/` (existing, populated)

---

## Acceptance criteria

1. Amendment record shipped: `LOCK-023_amendment_003_strategy_005_vrp_threshold_recal.md`.
2. Charter YAML: `iv30d_ratio_min: 1.05` (was 1.10).
3. Card YAML: `iv30d_ratio_min: 1.05` (was 1.10).
4. Code: literal `1.10` updated to `1.05` in Strategy 005 primary-rule path.
5. lock_manifest.txt: charter hash + card hash re-pinned; amendment + new verdict record pinned; **all entries `shasum -c` verify**.
6. Drift gate test (`tests/test_strategy_charter_drift.py`) still passes — the auto-discovery picks up the new charter hash; the test reads the pinned hash from `lock_manifest.txt`, so this is automatic IF re-pinning happened correctly.
7. `--live` re-run completes end-to-end (no INSUFFICIENT_TRIGGERS this time).
8. New decision record `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_RECAL.md` on disk + pinned.
9. PR description includes:
   - Threshold change summary
   - Four-metric verdict table (PASS/FAIL per metric)
   - Sample size + folds + positive-count info
   - Comparison: 1.10 INSUFFICIENT → 1.05 four-metric verdict
10. Full `pytest tests/` green (drift gate auto-picks up new hash; Strategy 005 tests may need fixture updates if they hardcode 1.10 — fix them and commit separately with prefix `strategy-005: test fixtures track new threshold`).
11. **`ORATS_BASE_URL` untouched.**
12. **No `Co-Authored-By: Claude` / `🤖 Generated with Claude Code` trailers.**
13. Charter edit commit MUST include the LOCK-023 charter amendment tagline (charter-immutable hook enforces this).
14. Draft PR; STOP for operator approval before merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR #84 (`08ed62a`) merged.
2. Branch `feat/strategy-005-vrp-threshold-recal`.
3. Write amendment record. Commit:
   - `LOCK-023 amendment 003 — Strategy 005 vrp_adj threshold 1.10 → 1.05 (per PR #84 H2_calibration)`
4. Edit charter YAML. Commit (TAGLINE REQUIRED):
   - `LOCK-023 charter amendment per decision record — Strategy 005 vrp_adj threshold 1.10 → 1.05`
5. Edit card YAML. Commit:
   - `strategy-005: card iv30d_ratio_min 1.10 → 1.05 (per LOCK-023 amendment 003)`
6. Edit primary-rule code (literal 1.10 → 1.05). Commit:
   - `strategy-005: primary rule threshold 1.10 → 1.05 (per LOCK-023 amendment 003)`
7. Re-pin charter, card, amendment record, and (later) verdict record in `lock_manifest.txt`. Commit:
   - `LOCK-023 lock_manifest re-pin — amendment 003 + updated card/charter hashes`
   (Or split: do the first 3 pins now, then the verdict pin after step 9.)
8. Run `pytest tests/` — confirm green. If Strategy 005 fixtures hardcode 1.10 and fail, fix them. Commit:
   - `strategy-005: test fixtures track new 1.05 threshold` (if needed)
9. Run `--live` gate:
   ```bash
   .venv/bin/python scripts/strategy_005/run_lock_018_gate.py --live --start 2021-12-01
   ```
10. Inspect the verdict. Write decision record. Hash-pin it. Commit:
    - `strategy-005: --live LOCK-018 verdict on recalibrated 1.05 threshold (first real four-metric verdict)`
11. Update `PROGRESS.md`. Commit:
    - `strategy-005: PROGRESS.md — Vol-Sell PR-3.6 (threshold recal + first four-metric verdict)`
12. Pre-flight: trailer check.
13. Push branch.
14. `gh pr create --draft --title "PR-VolSell-VRP-Recalibration: LOCK-023 amendment 003 + first real four-metric --live verdict"`.
15. Monitor CI. All 9 green required.
16. Report PR URL + four-metric verdict table + PASS/FAIL summary. **STOP for operator approval.**

---

## Hygiene

- `.venv/bin/python` (3.12.12)
- No NEW LOCK contract created (amendment record extends LOCK-023)
- No other charter or card YAML touched
- No existing test logic modified (only fixture values that hardcoded the old threshold)
- `config/ship_rule.yaml` untouched
- Pre-existing ~50-file formatter drift on `main` left alone
- ORATS exclusively; `ORATS_BASE_URL` untouched
- ORATS cache reused (no new API pulls expected)
- Charter-immutable hook tagline required on the charter-edit commit
- The "advancement gate" language replaces the 8-letter forbidden word

---

## Notes on expected verdict

The four-metric verdict will be one of three outcomes:

**Outcome A — PASS (all 4 metrics clear LOCK-018 thresholds):**
- Strategy 005 just earned its first AFML stamp.
- Card status stays `paper` (LOCK-018 governs advancement separately).
- Next PR: iron-condor sim — replaces straddle proxy and re-runs to confirm verdict robustness under realistic PnL.

**Outcome B — FAIL (one or more metrics miss):**
- Specific metric tells us where the strategy weakness lies.
  - Low AUC → primary rule isn't discriminating; need better features.
  - Low path-IC → primary rule's ordering is poor; meta-labeler needs help.
  - Low DSR → not enough strategy-positive signal vs noise; sample size or edge issue.
  - Low post-cost Sharpe → edge too thin to survive transaction costs; iron-condor sim might recover this.
- Next PR: depends on which metric failed. Iron-condor sim addresses post-cost Sharpe; feature engineering addresses AUC.

**Outcome C — Marginal mix (some PASS, some FAIL):**
- Most likely. AUC and path-IC reasonable; DSR or Sharpe borderline.
- Iron-condor sim is the obvious next move; it'll improve realized PnL accuracy.

**Whatever the verdict, this PR ships it.** No tuning to chase PASS. The discipline is: data drives decisions, decisions drive PRs, PRs drive verdicts. Document, ship, and let the next PR address what the verdict reveals.
