# PR-VolSell-Amendment-004 — Lead-Strategy handoff

**Branch:** `feat/strategy-005-band-loosening-multi-knob`
**Depends on:** PR #86 (band sensitivity sweep + B1_vrp_dominant verdict) merged on `main`
**Campaign:** Strategy 005 build follow-up (Vol-Sell PR-3.8 of N — LOCK-023 amendment 004 + re-run for first real four-metric verdict)
**Output:** Apply the multi-knob band tuple from PR #86 (V=1.00, I=[0.20, 0.90], T=[0.90, 1.15]) via LOCK-023 amendment 004, then re-run `--live` to produce the first AFML four-metric verdict with sufficient joint triggers.

---

## Objective

PR #86's conjunction-aware band sensitivity sweep produced verdict **B1_vrp_dominant**: under the current bands, `vrp_adj >= 1.05` alone kills 937 of the rows that pass the other two filters, while `ivRank1y` and `ts_vrp_ratio` only kill 7 and 8 respectively. The entry-rule AND-conjunction is vrp-bottlenecked — single-knob recalibration (PR #85) was insufficient because the other two bands were simultaneously over-restrictive on their conjunction-relevant region.

PR #86's diagnostic identified the candidate tuple that brings joint triggers comfortably above the LOCK-018 30-floor:

| Knob | Current | Proposed | Conjunction-kill at current |
|------|--------:|---------:|----------------------------:|
| vrp_adj min          | 1.05            | **1.00**            | 937 |
| ivRank1y window      | [0.30, 0.80]    | **[0.20, 0.90]**    | 7   |
| ts_vrp_ratio window  | [0.95, 1.10]    | **[0.90, 1.15]**    | 8   |

Projected joint triggers at new tuple: **775** (vs 5 at current bands per PR #85 `_LIVE_RECAL`). 775 supports CPCV k=5 with ~155 positives/fold — well past AFML sample-size minimums.

This PR proposes the multi-knob loosening via the proper governance path:

1. **LOCK-023 amendment 004** — formal decision record proposing all three band changes simultaneously with conjunction-aware evidence linkage to PR #86's sweep.
2. **Charter edit** — `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml` updated; hash re-pinned; charter-immutable hook tagline included on the commit.
3. **Card edit** — `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` updated; hash re-pinned.
4. **Strategy 005 entry-rule code edit** — bump all three band literals in the primary-rule module.
5. **Re-run `--live` LOCK-018 gate** on the recalibrated bands. Write a new `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_BANDS.md` decision record. Hash-pin it.
6. **Update PROGRESS.md** with the new verdict.

The deliverable is **the first real four-metric verdict on disk** (AUC / path-IC / DSR / post-cost Sharpe). Whether the verdict PASSes or FAILs LOCK-018, that's the meaningful result this campaign has been driving toward since PR #82.

---

## Deliverables

### 1. LOCK-023 amendment record

`optionsr_logs/decisions/LOCK-023_amendment_004_strategy_005_band_loosening.md`

Structure (follow the pattern from `LOCK-023_amendment_003_strategy_005_vrp_threshold_recal.md`):

```markdown
# LOCK-023 Amendment 004 — Strategy 005 Multi-Knob Band Loosening (2026-05-26)

**Status:** Proposed for amendment
**Author:** Lead-Strategy
**Source evidence:** PR #86 — `STRATEGY_005_BAND_SENSITIVITY_2026-05-25.md` (hash-pinned)
**Prior amendment:** LOCK-023 amendment 003 (PR #85) — single-knob vrp_adj 1.10 → 1.05 (insufficient; 5/3,368 joint triggers)
**Affected canonical files:**
  - `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml` (entry_filters: iv30d_ratio_min, iv_rank_window, ts_vrp_ratio_window)
  - `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` (same)
  - `src/optionsr/strategies/strategy_005_vrp_ic_index/primary_rule.py` (literal thresholds)

## Proposal

Loosen all three entry-band knobs for Strategy 005 (VRP-IC-Index) simultaneously:

| Knob | Current | Proposed |
|------|--------:|---------:|
| `iv30d_ratio_min` (vrp_adj)     | 1.05         | **1.00** |
| `iv_rank_window` (ivRank1y)     | [0.30, 0.80] | **[0.20, 0.90]** |
| `ts_vrp_ratio_window`           | [0.95, 1.10] | **[0.90, 1.15]** |

## Evidence

PR #86's conjunction-aware sweep evaluated each knob's marginal kill against rows
already passing the other two filters (3,368 panel rows, training universe
SPY/QQQ/IWM, Dec 2021 → May 2026):

| Knob | Marginal kill (current bands) | Kill at proposed band |
|------|-------------------------------:|----------------------:|
| vrp_adj          | **937** | ~70  |
| ivRank1y         | 7       | ~3   |
| ts_vrp_ratio     | 8       | ~5   |

Single-knob recalibration (PR #85) misdiagnosed the bottleneck: relaxing
vrp_adj alone from 1.10 → 1.05 produced only 5 joint triggers because the
other two bands were independently over-restrictive on the conjunction-relevant
region. Joint trigger projection at the proposed tuple: **775**.

## Justification for selecting this tuple (not wider, not narrower)

- **Sample-size for CPCV.** AFML CPCV k=5-fold requires ≥10 positive samples per
  fold. 775 triggers gives ~155/fold — robust validation headroom.
- **Per-ticker breadth.** At the proposed tuple every (ticker, year) cell in
  the training universe fires ≥1 trigger; no degenerate cells.
- **Cross-regime coverage.** Triggers fire in 2022 (vol spike), 2023, 2024
  (recovery), 2025 (calm), 2026 — full regime envelope.
- **Economic interpretation.**
  - `vrp_adj >= 1.00`: IV at-or-above forecast (any positive risk premium qualifies).
  - `ivRank1y in [0.20, 0.90]`: avoid only the calmest-decile and panic-decile regimes.
  - `ts_vrp_ratio in [0.90, 1.15]`: term structure near flat or mildly contangoed —
    excludes only severe backwardation or steep contango.
  These are the empirical-boundary bands for liquid index ETFs, which carry
  structurally tighter VRP than single names.

## Risks accepted

- **Thinner edge per trade.** vrp_adj at 1.00 admits zero-VRP entries; the
  meta-labeler must filter aggressively. This is exactly what LOCK-018's AFML
  gate exists to verify (AUC / DSR / Sharpe).
- **More false signals.** 775 triggers includes more marginal entries vs the
  original 1.10/[0.30,0.80]/[0.95,1.10] design. The primary→meta labeler chain
  (per AFML methodology) is the defense.
- **Threshold drift risk.** Two recalibrations (amendments 003 + 004) on the
  same strategy is the maximum allowable; future regime changes must be
  addressed via regime-aware features (e.g., Bucket D/E primaries from charter),
  not further threshold tuning.
- **Single-name extrapolation caveat.** These bands are calibrated for liquid
  index ETFs. If Strategy 005 is ever extended to single names, the bands must
  be re-derived from a single-name conjunction sweep.

## Implementation scope (this PR)

- Charter YAML: 3 entry-filter fields updated
- Card YAML: same 3 fields updated
- Code: 3 literals updated in primary-rule module
- Both file hashes re-pinned in `lock_manifest.txt`
- Re-run `--live` LOCK-018 gate on recalibrated bands
- Write `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_BANDS.md` decision record

## Out of scope

- No change to other entry filters (avg_oi_min, dte_window, etc.)
- No change to universe (SPY/QQQ/IWM training, 23-ETF pilot)
- No change to PnL labeling (still 5-day straddle proxy; iron-condor sim PR follows separately)
- No meta-labeler tuning (gate verdict drives that decision)
```

### 2. Charter edit

`feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`

Three field changes:
```yaml
entry_filters:
  iv30d_ratio_min: 1.00      # was 1.05 — see LOCK-023 amendment 004
  iv_rank_window: [0.20, 0.90]   # was [0.30, 0.80]
  ts_vrp_ratio_window: [0.90, 1.15]  # was [0.95, 1.10]
```

(Adapt field names to whatever the charter actually uses — confirm with `grep -n "iv_rank\|ts_vrp\|iv30d_ratio" feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`.)

**Commit message MUST contain the tagline** (charter-immutable hook requirement):
```
LOCK-023 charter amendment per decision record — Strategy 005 multi-knob band loosening (vrp_adj, ivRank1y, ts_vrp_ratio)
```

### 3. Card edit

`feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`

Same three field changes. Card↔charter must agree (per LOCK-023 amendment 001 reconciliation rules).

### 4. Code edit

Find the three literals in Strategy 005's primary-rule code:

```bash
grep -rn "1\.05\|0\.30\|0\.80\|0\.95\|1\.10" src/optionsr/strategies/strategy_005_vrp_ic_index/ scripts/strategy_005/ tests/strategies/test_strategy_005_*
```

Be cautious — there may be band references in tests (fixtures, expected values) that should NOT be changed if they encode prior-band expectations specifically. **Only change live entry-rule thresholds**, not test fixtures designed around old bands.

Better practice: read from card/charter spec directly. If primary_rule.py already does that, the YAML edits alone are enough. If literals are hardcoded, update them all together with the YAMLs.

### 5. Re-pin both YAML files in lock_manifest

```bash
cd optionsr_logs/decisions
H_CHARTER=$(shasum -a 256 ../../feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml | awk '{print $1}')
H_CARD=$(shasum -a 256 ../../feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml | awk '{print $1}')
H_AMEND=$(shasum -a 256 LOCK-023_amendment_004_strategy_005_band_loosening.md | awk '{print $1}')
```

Replace existing charter + card hashes; add new amendment entry. Verify all entries with `shasum -c`. Manifest should grow from 70 → ~73 (amendment + new charter + new card + new verdict record at step 6).

### 6. Re-run --live gate on recalibrated bands

```bash
.venv/bin/python scripts/strategy_005/run_lock_018_gate.py --live --start 2021-12-01
```

Expected behavior:
- Pull cached panel (no API hit; parquet cache from PR #83/#86 covers it)
- Apply new bands → ~775 joint triggers fire
- Run triple-barrier labeling on straddle PnL proxy
- Train meta-labeler via CPCV walk-forward (k=5 folds, ~155 positives/fold)
- Compute AUC, path-IC, DSR, post-cost Sharpe
- Write `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_BANDS.md`

Decision record must include:
- The four-metric verdict snapshot
- Band comparison rows (original / 1.05 single-knob INSUFFICIENT / new multi-knob actual numbers)
- Sample sizes per fold (positive count + total)
- PASS/FAIL per metric vs LOCK-018 thresholds
- Raw `ShipMetricsReport` JSON appendix

**Hash-pin the new record.**

### 7. PROGRESS.md update

Append entry documenting:
- Amendment shipped (LOCK-023 amendment 004)
- Multi-knob bands applied (charter + card + code)
- New `--live` verdict snapshot (four metrics, PASS/FAIL)
- Manifest growth (70 → ~73 entries)
- Note: this is the **first real four-metric verdict** on Strategy 005 (no more INSUFFICIENT_TRIGGERS)

---

## Path adaptations (none needed beyond prior PRs)

All paths already exist on the local repo:
- `optionsr_logs/decisions/` (existing)
- `feature_registry/strategy_charter/` (existing, 30 etched, LOCK-023 governed)
- `feature_registry/feature_cards/` (existing)
- `data/cache/orats/` (existing, populated through Dec 2021 → May 2026)

---

## Acceptance criteria

1. Amendment record shipped: `LOCK-023_amendment_004_strategy_005_band_loosening.md`.
2. Charter YAML: 3 entry-filter fields updated per amendment.
3. Card YAML: same 3 fields updated.
4. Code: 3 literals updated in Strategy 005 primary-rule path (or N/A if already YAML-driven).
5. lock_manifest.txt: charter hash + card hash re-pinned; amendment + new verdict record pinned; **all entries `shasum -c` verify**.
6. Drift gate test (`tests/test_strategy_charter_drift.py`) still passes.
7. `--live` re-run completes end-to-end with ~775 joint triggers (NO INSUFFICIENT_TRIGGERS).
8. New decision record `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_BANDS.md` on disk + pinned.
9. PR description includes:
   - Multi-knob band change summary
   - Four-metric verdict table (PASS/FAIL per metric)
   - Sample size + folds + positive-count info
   - Comparison: 1.10 INSUFFICIENT (PR #83) → 1.05 INSUFFICIENT (PR #85) → multi-knob four-metric verdict (this PR)
10. Full `pytest tests/` green (drift gate auto-picks up new hash; Strategy 005 fixtures fixed if needed).
11. **`ORATS_BASE_URL` untouched.**
12. **No `Co-Authored-By: Claude` / `🤖 Generated with Claude Code` trailers.**
13. Charter edit commit MUST include the LOCK-023 charter amendment tagline (charter-immutable hook enforces this).
14. Draft PR; STOP for operator approval before merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR #86 merged.
2. Branch `feat/strategy-005-band-loosening-multi-knob`.
3. Write amendment record. Commit:
   - `LOCK-023 amendment 004 — Strategy 005 multi-knob band loosening (per PR #86 B1_vrp_dominant)`
4. Edit charter YAML. Commit (TAGLINE REQUIRED):
   - `LOCK-023 charter amendment per decision record — Strategy 005 multi-knob band loosening`
5. Edit card YAML. Commit:
   - `strategy-005: card entry bands loosened multi-knob (per LOCK-023 amendment 004)`
6. Edit primary-rule code if literals exist. Commit:
   - `strategy-005: primary rule entry bands multi-knob update (per LOCK-023 amendment 004)`
7. Re-pin charter, card, amendment record in `lock_manifest.txt`. Commit:
   - `LOCK-023 lock_manifest re-pin — amendment 004 + updated card/charter hashes`
8. Run `pytest tests/` — confirm green. Fix fixtures if needed. Commit if any:
   - `strategy-005: test fixtures track new multi-knob bands`
9. Run `--live` gate:
   ```bash
   .venv/bin/python scripts/strategy_005/run_lock_018_gate.py --live --start 2021-12-01
   ```
10. Inspect verdict. Write decision record. Hash-pin in manifest. Commit:
    - `strategy-005: --live LOCK-018 verdict on multi-knob bands (first real four-metric verdict)`
11. Update `PROGRESS.md`. Commit:
    - `strategy-005: PROGRESS.md — Vol-Sell PR-3.8 (multi-knob bands + first four-metric verdict)`
12. Pre-flight: trailer check.
13. Push branch.
14. `gh pr create --draft --title "PR-VolSell-Amendment-004: LOCK-023 multi-knob band loosening + first real four-metric --live verdict"`.
15. Monitor CI. All 9 green required.
16. Report PR URL + four-metric verdict table + PASS/FAIL summary. **STOP for operator approval.**

---

## Hygiene

- `.venv/bin/python` (3.12.12)
- No NEW LOCK contract created (amendment record extends LOCK-023)
- No other charter or card YAML touched
- No existing test logic modified (only fixture values that hardcoded old bands)
- `config/ship_rule.yaml` untouched
- Pre-existing ~50-file formatter drift on `main` left alone
- ORATS exclusively; `ORATS_BASE_URL` untouched
- ORATS cache reused (no new API pulls expected)
- Charter-immutable hook tagline required on the charter-edit commit
- The "advancement gate" / "LOCK-018 gate" language replaces the 8-letter forbidden word
- Pre-existing 5 test failures on `tests/scripts/test_compute_ship_metrics.py` left alone

---

## Notes on expected verdict

This is the elusive **first real four-metric verdict** after three INSUFFICIENT_TRIGGERS attempts (PR #82 synthetic, PR #83 live@1.10, PR #85 live@1.05). 775 joint triggers comfortably clears the LOCK-018 30-floor and the AFML CPCV sample-size minimums.

**Outcome A — PASS (all 4 metrics clear LOCK-018):**
- Strategy 005 earns its first AFML stamp under the bands actually justified by data.
- Card status stays `paper` (LOCK-018 advancement is a separate governance step).
- Next PR: iron-condor sim — replaces straddle proxy and re-runs to confirm robustness under realistic PnL.

**Outcome B — FAIL (one or more metrics miss):**
- The specific metric points to the weakness:
  - Low AUC → primary rule isn't discriminating; band loosening admitted too much noise; feature engineering needed.
  - Low path-IC → ordering is poor; meta-labeler needs richer inputs.
  - Low DSR → not enough strategy-positive signal vs noise even with 775 triggers; structural edge issue.
  - Low post-cost Sharpe → edge too thin to survive frictions; iron-condor sim might recover this (4-leg structure costs different from straddle proxy).
- Next PR: depends on the metric. Iron-condor sim addresses post-cost Sharpe; feature engineering addresses AUC.

**Outcome C — Marginal mix (some PASS, some FAIL):**
- Most likely. AUC and path-IC reasonable; DSR or Sharpe borderline.
- Iron-condor sim is the obvious next move; better PnL accuracy will tighten DSR/Sharpe estimates.

**Whatever the verdict, this PR ships it.** No tuning to chase PASS. Document, ship, and let the next PR address what the verdict reveals.
