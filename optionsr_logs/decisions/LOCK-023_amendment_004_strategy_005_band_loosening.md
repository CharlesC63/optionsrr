# LOCK-023 Amendment 004 — Strategy 005 Multi-Knob Band Loosening

**Date:** 2026-05-26
**Status:** Proposed for amendment
**Author:** Lead-Strategy
**LOCK:** LOCK-023 (Strategy Charter Immutability)
**Scope:** Strategy 005 (VRP-IC-Index / Vol-Sell)
**Source evidence:** PR #86 — `STRATEGY_005_BAND_SENSITIVITY_2026-05-25.md`
(hash-pinned in `lock_manifest.txt`, entry 69; commit `150bd98`)
**Prior amendment:** LOCK-023 amendment 003 (PR #85, commit `6ce8d74`) —
single-knob `vrp_adj` 1.10 → 1.05; verdict on the recalibrated threshold
was `INSUFFICIENT_TRIGGERS` (5 / 3,368), exposing the methodological gap
that this amendment closes.

**Affected canonical files:**
- `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`
  (`entry_filters.iv30d_ratio_min`, `entry_filters.ivRank1y_band`,
  `entry_filters.ts_vrp_ratio_band`)
- `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`
  (same three fields)
- `src/optionsr/strategies/strategy_005_vrp_ic_index/primary_rule.py`
  (literal thresholds + Patch-3 sanity assertion)

---

## 1. Proposal

Loosen all three of Strategy 005's ORATS-real entry bands simultaneously:

| Knob | Current (post-PR #85) | Proposed |
|------|----------------------:|---------:|
| `iv30d_ratio_min` (vrp_adj)     | 1.05            | **1.00**            |
| `ivRank1y_band`                 | [0.30, 0.80]    | **[0.20, 0.90]**    |
| `ts_vrp_ratio_band`             | [0.95, 1.10]    | **[0.90, 1.15]**    |

## 2. Evidence

PR #86's conjunction-aware sensitivity sweep evaluated each knob's
marginal kill **against rows already passing the other two filters**
(3,368 panel rows, training universe SPY/QQQ/IWM, Dec 2021 → May 2026):

| Tier at card bands | Count |
|---|---:|
| Pass all 3 (= live triggers) | 5 |
| Pass 2/3, fail vrp_adj only | **937** |
| Pass 2/3, fail ivRank1y only | 7 |
| Pass 2/3, fail ts_vrp_ratio only | 8 |
| Pass ≤ 1/3 | 2,411 |

Per-band kill rates: vrp_adj **96.3%**, ivRank1y 57.1%, ts_vrp_ratio 45.1%.

The conjunction-aware analysis falsified the PR #85 surface-attribution
that ivRank1y and ts_vrp_ratio were the next bottleneck. vrp_adj alone
killed **117× more** of the 2-of-3-passing rows than either band peer.
The greedy round-robin loosening from PR #86's `_pick_balanced_candidate`
selected the tuple **V=1.00, I=[0.20, 0.90], T=[0.90, 1.15]** which
yields **775 joint triggers** — well above the LOCK-018 DSR-stability
floor of 30 and AFML CPCV k=5's per-fold positive-count minimum.

## 3. Justification for selecting this tuple (not wider, not narrower)

- **Sample-size for CPCV.** AFML CPCV k=5-fold requires ≥10 positive
  samples per fold. 775 triggers ≈ 155/fold — robust validation
  headroom, with no per-fold class imbalance risk on the 3-class
  triple-barrier labels.
- **Per-ticker breadth.** At the proposed tuple every (ticker, year)
  cell in the training universe fires ≥1 trigger; no degenerate cells
  for the meta-labeler to stumble on during cross-ticker pooling.
- **Cross-regime coverage.** Triggers fire across all observed
  regimes: 2022 (vol spike), 2023 (calm), 2024 (recovery), 2025
  (calm), 2026 YTD. Full regime envelope, no dormant year.
- **Economic interpretation per knob.**
  - `vrp_adj >= 1.00`: IV at or above forecast — any positive risk
    premium qualifies. Index ETFs structurally carry tighter VRP than
    single names; insisting on richer VRP excludes the bulk of the
    historical opportunity set.
  - `ivRank1y in [0.20, 0.90]`: avoid only the calmest-decile (when
    nothing moves) and panic-decile (when crash risk dominates) IV
    regimes.
  - `ts_vrp_ratio in [0.90, 1.15]`: term structure near flat or mildly
    contangoed — excludes only severe backwardation (regime change in
    progress) or steep contango (term-premium anomaly).
- **Methodological lesson encoded.** PR #84's single-knob sweep gave a
  misleadingly clean answer; PR #85 acted on it and produced 5 / 3,368
  joint triggers. PR #86's conjunction-aware sweep is the
  evidence-grade fix. Amendment 004 acts on PR #86's verdict, not on
  the surface-attribution of PR #85.

## 4. Risks accepted

- **Thinner edge per trade.** vrp_adj at 1.00 admits zero-VRP entries.
  The meta-labeler must filter aggressively. This is exactly what
  LOCK-018's AFML gate (AUC / path-IC / DSR / Sharpe) exists to
  verify; the verdict — not the proposal — is authoritative.
- **More marginal entries.** 775 triggers includes more marginal
  entries than the original 1.10 / [0.30, 0.80] / [0.95, 1.10] design.
  The primary→meta labeler chain (per AFML §3.5) is the architectural
  defense.
- **Threshold-drift risk.** Two recalibrations (amendments 003 + 004)
  on the same strategy is the **maximum permitted** by this PR's
  governance. Any future regime change must be addressed via
  regime-aware features (e.g., the Bucket D/E primaries from the
  charter) or universe expansion (per UNIVERSE_LOCK_001), not further
  threshold tuning.
- **Single-name extrapolation caveat.** These bands are calibrated for
  liquid index ETFs (SPY/QQQ/IWM). If Strategy 005 is ever extended to
  single names, the bands must be re-derived from a single-name
  conjunction-aware sweep — these values do not transfer.

## 5. Implementation scope (this PR)

- **Charter YAML:** three `entry_filters` fields updated.
- **Card YAML:** same three fields updated (card↔charter agreement per
  LOCK-023 amendment 001 §3).
- **Code:** three literal thresholds in `primary_rule.py` updated; the
  Patch-3 sanity assertion bumped from `1.05` to `1.00`. The
  `IV30D_RATIO_MIN`, `IV_RANK_MIN`, `IV_RANK_MAX`, `TS_VRP_RATIO_MIN`,
  `TS_VRP_RATIO_MAX` constants are loaded from the card, so the
  runtime values flow automatically from the YAML edits; the literal
  assertion is the drift-guard sentinel.
- **`lock_manifest.txt`:** charter hash re-pinned; card hash re-pinned;
  this amendment record pinned; the resulting `_LIVE_BANDS` verdict
  record pinned in the same PR.
- **Re-run `--live` LOCK-018 gate** on the recalibrated bands.
- **Write** `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_BANDS.md` decision
  record — **the first real four-metric AFML verdict on disk** for
  Strategy 005 (no more INSUFFICIENT_TRIGGERS).

## 6. Out of scope

- No change to other entry filters (`avg_oi_min`, `dte_window`, etc.).
- No change to universe (SPY/QQQ/IWM training, 23-ETF pilot per
  UNIVERSE_LOCK_001).
- No change to PnL labeling (still the 5-day straddle proxy from PR
  #82; the iron-condor sim is a separate follow-up PR).
- No meta-labeler hyperparameter tuning (the gate verdict drives that
  decision; tuning to chase PASS is explicitly forbidden by the
  handoff).

## 7. Amendment-procedure compliance (LOCK-023 §amendment_procedure)

- Decision record (this file) written before any canonical-file edit.
- Charter modification carries the
  `LOCK-023 charter amendment per decision record` tagline on its
  commit (`.claude/hooks/charter-immutable.sh` requirement).
- All three canonical files (charter, card, primary_rule.py) modified
  in the same PR.
- `lock_manifest.txt` re-pinned for charter, card, and this amendment
  record.
- Drift gate (`tests/test_strategy_charter_drift.py`) auto-picks up
  the new charter hash via `shasum -c lock_manifest.txt` — no test
  changes required there.

## 8. Cross-references

- LOCK-016 — Strategy 005 card adoption (the operational copy).
- LOCK-018 — advancement gate (AUC / path-IC / DSR / post-cost
  Sharpe).
- LOCK-023 — Strategy Charter Immutability (this amendment extends).
- `LOCK-023_amendment_001_strategy_005_card_reconciliation.md` —
  card ↔ charter reconciliation rules.
- `LOCK-023_amendment_003_strategy_005_vrp_threshold_recal.md` — prior
  single-knob amendment (PR #85; insufficient).
- `STRATEGY_005_LOCK_018_GATE_2026-05-25.md` — prior synthetic FAIL
  (PR #82).
- `STRATEGY_005_LOCK_018_GATE_2026-05-25_LIVE.md` — prior --live
  INSUFFICIENT_TRIGGERS at the 1.10 threshold (PR #83).
- `STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_RECAL.md` — prior
  --live INSUFFICIENT_TRIGGERS at the 1.05 single-knob threshold
  (PR #85).
- `STRATEGY_005_VRP_SENSITIVITY_2026-05-25.md` — single-knob vrp_adj
  sweep (PR #84).
- `STRATEGY_005_BAND_SENSITIVITY_2026-05-25.md` — conjunction-aware
  band sweep (PR #86) — the evidence backing this amendment.
- `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_BANDS.md` — the first real
  four-metric verdict (written by this PR's --live re-run).
- UNIVERSE_LOCK_001 — pilot 23-ETF universe (data scope).
