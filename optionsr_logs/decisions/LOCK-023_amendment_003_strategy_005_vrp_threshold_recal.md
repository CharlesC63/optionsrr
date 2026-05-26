# LOCK-023 Amendment 003 — Strategy 005 vrp_adj Threshold Recalibration

**Date:** 2026-05-25
**Status:** Proposed for amendment
**Author:** Lead-Strategy
**LOCK:** LOCK-023 (Strategy Charter Immutability)
**Scope:** Strategy 005 (VRP-IC-Index / Vol-Sell)
**Source evidence:** PR #84 — `STRATEGY_005_VRP_SENSITIVITY_2026-05-25.md`
(hash-pinned in `lock_manifest.txt`, entry 66; commit `08ed62a`)

**Affected canonical files:**
- `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`
  (`entry_filters.iv30d_ratio_min`)
- `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`
  (`entry_filters.iv30d_ratio_min`)
- `src/optionsr/strategies/strategy_005_vrp_ic_index/primary_rule.py`
  (literal threshold + assertion)

---

## 1. Proposal

Change Strategy 005's `vrp_adj` entry threshold from **1.10 → 1.05** in
both the canonical charter spec, the operational card, and the
runtime primary-rule code.

## 2. Evidence

PR #84 swept thresholds across `{1.05, 1.07, 1.10, 1.12, 1.15}` over
the full training universe (SPY/QQQ/IWM) for Dec 2021 → May 2026
(3,368 panel rows). Real ORATS data; no synthetic.

| Threshold | Total triggers | Max (ticker, year) cell |
|-----------|---------------:|------------------------:|
| 1.05      | **123**        | 25 (IWM 2024)           |
| 1.07      | 41             | 10                      |
| 1.10 (current) | **11**    | 3                       |
| 1.12      | 3              | 2                       |
| 1.15      | 0              | 0                       |

PR #84's sensitivity-sweep heuristic classified the result as
**H2_calibration** — the 1.10 threshold is empirically too tight for
liquid index ETFs in every observed regime (2022 vol spike, 2023 calm,
2024 recovery, 2025 dry, 2026 YTD).

## 3. Justification for selecting 1.05 (not 1.07)

- **Sample size for CPCV.** AFML CPCV at `n_groups=6, n_test_groups=2`
  produces ~5 paths; a stable per-fold positive count benefits from a
  larger absolute trigger count. 1.10 → 11 total triggers
  (insufficient for AFML §7 / DSR §14 stability — both require
  T ≥ 30); 1.07 → 41 (~7 per path); 1.05 → 123 (~25 per path). Only
  1.05 supports DSR's documented stability floor.
- **Per-ticker breadth.** At 1.05, every ticker fires in every active
  year — no degenerate `(ticker, year)` cells. At 1.07, SPY 2021,
  QQQ 2021, and QQQ 2023 still produce 0 triggers; the cross-ticker
  pooling AFML §4 sample-uniqueness depends on becomes fragile.
- **Cross-regime coverage.** At 1.05, triggers fire in 2022 (vol
  spike), 2024 (recovery), 2025 (calm), 2026 (recent). 1.07 misses
  2022 entirely on IWM and QQQ — exactly when VRP-rich conditions
  theoretically exist, making the strategy dormant under its own
  thesis.
- **Economic interpretation.** 1.05 means "IV is 5%+ rich vs forecast"
  — still selling rich IV, just at the realistic empirical boundary
  for liquid index ETFs (which have tighter VRP than single names by
  construction).

## 4. Risks accepted

- **Thinner per-trade edge.** Selling 5% IV-rich is a thinner edge
  than 10%; the meta-labeler must filter aggressively. This is
  precisely what LOCK-018's AFML gate (AUC / path-IC / DSR / Sharpe)
  exists to verify; the verdict — not the proposal — is authoritative.
- **More marginal entries.** 123 triggers include more marginal
  entries than 11 did. The primary→meta labeler chain (per AFML §3.5
  meta-labelling) is the architectural defense.
- **Threshold-drift risk.** Recalibrating once is justified by the
  data; recalibrating again would suggest the methodology is
  unstable. This is the only recalibration permitted by this
  amendment; future regime changes are to be addressed via
  regime-aware features, not threshold tuning.

## 5. Implementation scope (this PR)

- **Charter YAML:** `entry_filters.iv30d_ratio_min: 1.10 → 1.05`
- **Card YAML:** `entry_filters.iv30d_ratio_min: 1.10 → 1.05`
  (card and charter must remain in agreement per LOCK-023 amendment
  001 §3)
- **Code:** literal `1.10` → `1.05` in `primary_rule.py`
  (`IV30D_RATIO_MIN` constant + Patch-3 / Board D5 sanity assertion)
- **`lock_manifest.txt`:** charter hash re-pinned; card hash re-pinned;
  this amendment record pinned; the resulting `_LIVE_RECAL` verdict
  record pinned in the same PR
- **Re-run `--live` LOCK-018 gate** on the recalibrated threshold
- **Write** `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_RECAL.md` decision
  record — the first real four-metric verdict on disk

## 6. Out of scope

- No change to other entry filters (`ivRank1y_band`,
  `ts_vrp_ratio_band`, `gex_net_sign`, `oscillator_state`).
- No change to universe (SPY/QQQ/IWM training, 23-ETF pilot).
- No change to PnL labeling (still the 5-day straddle proxy from PR
  #82; the iron-condor sim is a follow-up PR).
- No meta-labeler hyperparameter tuning (the gate verdict drives that
  decision separately).

## 7. Amendment-procedure compliance (LOCK-023 §amendment_procedure)

- Decision record (this file) written before any canonical-file edit.
- Charter modification carries the `LOCK-023 charter amendment per
  decision record` tagline on its commit (`.claude/hooks/charter-immutable.sh`
  requirement).
- All three canonical files (charter, card, primary_rule.py) modified
  in the same PR.
- `lock_manifest.txt` re-pinned for charter, card, and this amendment
  record.
- Drift gate (`tests/test_strategy_charter_drift.py`) auto-picks up the
  new charter hash via `shasum -c lock_manifest.txt` — no test changes
  required.

## 8. Cross-references

- LOCK-016 — Strategy 005 card adoption (the operational copy).
- LOCK-023 — Strategy Charter Immutability (this amendment extends).
- `LOCK-023_amendment_001_strategy_005_card_reconciliation.md` —
  card ↔ charter reconciliation rules.
- `STRATEGY_005_LOCK_018_GATE_2026-05-25.md` — prior synthetic FAIL.
- `STRATEGY_005_LOCK_018_GATE_2026-05-25_LIVE.md` — prior --live
  INSUFFICIENT_TRIGGERS verdict (at 1.10 threshold).
- `STRATEGY_005_VRP_SENSITIVITY_2026-05-25.md` — sensitivity-sweep
  evidence backing this amendment.
- `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_RECAL.md` — first real
  four-metric verdict (written by this PR's --live re-run).
