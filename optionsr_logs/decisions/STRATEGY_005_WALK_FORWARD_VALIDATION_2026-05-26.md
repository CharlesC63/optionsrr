# Strategy 005 — walk-forward OOS validation (diagnostic 3.8)

**Date (UTC):** 2026-05-26
**Sleeve:** strategy_005_vrp_ic_index
**Branch:** `feat/strategy-005-walk-forward-validation`
**Parent SHA:** `7e3da16` (commit 1 — harness + tests + standing rule)
**Window:** 2021-12-01 → 2026-05-26
**Universe:** TRAINING_UNIVERSE_3 (SPY, QQQ, IWM) — matches PR #94 in-sample reference exactly
**Triggered events (priced):** **758** of 775 raw triggers (17 ORATS chain misses)
**Variant under test (frozen — no per-fold retraining):**
- `wing_delta = 0.08`
- `target_dte = 21`, `dte_band = (18, 28)`
- `management_style = "close_at_30pct"`
- `short_delta = 0.30`, `cost_bps = 5.0`

---

## Verdict: **Outcome C — Marginal. LOCK-024 BLOCKED.**

Pooled OOS Sharpe = **1.116** is in the [1.0, 1.2) "soft pass" band, but fold 2
(2024-06-01 → 2025-05-31) registered **Sharpe = 0.487**, which trips
the "any single fold below 0.5" trigger of Outcome C. The 0.487 sits
0.013 below the cutoff (~2.7% relative) so the classification is at
the edge — but the rule was set in advance and the rule says
**LOCK-024 is blocked.**

Equally important: the shuffle-control fingerprint shows the OOS conclusion
itself is **weakly supported** by the available sample size. The three
random-bucket Sharpes span **0.73 → 1.77** — a factor of 2.4 — and the
shuffle mean (1.16) is within 0.04 of the pooled time-ordered OOS (1.12).
That is the signature of small-sample noise dominating over either pure
overfitting or pure regime shift. f2's weakness is approximately the same
magnitude as the weakest random bucket (b2 = 0.73); the time ordering
contributes little.

### What the data says LOCK-024 should not do

Locking `wing=0.08, dte=21, close_at_30pct` at a forward-expectation Sharpe
of 1.92 — the in-sample number from PR #94 — is **not defensible**. The
pooled OOS Sharpe is 1.12, the worst fold is 0.49, and the shuffle-control
spread is ±0.5 Sharpe. The honest forward-expectation Sharpe is closer to
**0.7 – 1.2** with wide error bars, not 1.92.

### Recommended next-PR direction (per the Outcome C rubric)

The handoff text for Outcome C lists three options:
1. **Widen the locked variant toward less-tuned values** (e.g. 16Δ wings,
   `hold_to_expiry` — closer to retail conventions). This is the cheapest
   experiment: re-replay the walk-forward with PR #93's safer cells and
   pick the one whose OOS pooled Sharpe is highest with the smallest
   per-fold and per-bucket dispersion.
2. **Expand the training universe.** TRAINING_UNIVERSE_3 (SPY/QQQ/IWM) yields
   758 priced events across 4.4 years (~172/year). PILOT_UNIVERSE_23 should
   yield ~6× more triggers if the primary rule's base-rate generalizes. That
   roughly halves the per-fold standard error.
3. **Re-examine band thresholds.** V=1.00, I=[0.20, 0.90], T=[0.90, 1.15]
   were locked in LOCK-023 amendment 004 on a non-OOS basis. Loosening any
   of them could materially change the trigger set and therefore the
   shuffle-control variance.

**Strongest single recommendation:** combine (1) and (2) — re-run the
walk-forward on the 23-ETF pilot universe with a small grid of conservative
variants `{(0.08, 21, close_at_30pct), (0.12, 21, close_at_30pct),
(0.16, 30, hold_to_expiry)}` and pick the variant whose pooled OOS Sharpe
clears the Outcome B bar (≥1.0 across all folds, no fold below 0.5).

---

## In-sample reference vs PR #94 close_at_30pct row

| metric | PR #94 reported | this PR in_sample_ref | reconciles? |
|---|---:|---:|---|
| n_events | 758 | 758 | ✓ exact |
| win_rate | 0.8364 | 0.8364 | ✓ exact |
| mean_pnl | 67.59 | 67.59 | ✓ exact |
| total_pnl | 51,232 | 51,232 | ✓ exact |
| max_drawdown | -21,546 | -21,546 | ✓ exact |
| profit_factor | 1.5096 | 1.5096 | ✓ exact |
| pct_mtm_target_hit | 0.8074 | 0.8074 | ✓ exact |
| **base_sharpe** | **1.9165** | **1.9395** | +0.023 — annualization-scalar mismatch |

The Sharpe difference comes from the events-per-year denominator: the
walk-forward harness uses the actual span (max_trade_date − min_trade_date
= 4.4 yr → 758/4.4 = 172/yr) while ``sweep_base_edge.summarize_variants``
hard-codes 4.5 yr (758/4.5 = 168/yr). Sharpe ∝ √(events_per_year) so the
ratio is √(172/168) ≈ 1.0117, giving 1.9165 × 1.0117 = 1.939, matching
the harness output to 3 decimals. **The PnL frame is byte-identical** —
this is a pure annualization-scalar reconciliation, not a methodology
difference. The unit test `test_in_sample_reference_matches_management_knob`
compares ``n_events / win_rate / mean_pnl / total_pnl`` (everything except
the Sharpe scalar) and passes at < 1e-6 tolerance.

---

## Per-fold table (time-ordered expanding-window OOS)

| fold_id | OOS start | OOS end | n_events | win_rate | mean_pnl | total_pnl | max_drawdown | base_sharpe | sortino | profit_factor | avg_days_held | pct_mtm_target_hit |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| in_sample_ref | 2021-12-01 | 2026-04-24 | 758 | 0.8364 | 67.59 | 51,232 | -21,546 | **1.9395** | 1.651 | 1.510 | 15.62 | 0.807 |
| f1 | 2023-06-01 | 2024-05-31 | 203 | 0.8374 | 45.98 | 9,334 | -9,937 | **2.0348** | 3.167 | 1.441 | 15.73 | 0.793 |
| f2 | 2024-06-01 | 2025-05-31 | 166 | 0.8313 | 23.70 | 3,934 | -21,048 | **0.4874** | 0.393 | 1.122 | 16.05 | 0.795 |
| f3 | 2025-06-01 | 2026-05-26 | 174 | 0.7816 | 51.30 | 8,926 | -21,546 | **1.3193** | 1.483 | 1.292 | 15.18 | 0.782 |
| pooled_oos | 2023-06-01 | 2026-05-26 | 543 | 0.8177 | 40.87 | 22,194 | -21,546 | **1.1159** | 1.003 | 1.265 | 15.65 | 0.790 |

## Shuffle-control table (stratified by ticker, K=3, seed=20260526)

| fold_id | n_events | win_rate | mean_pnl | total_pnl | max_drawdown | base_sharpe | sortino | profit_factor |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| shuffle_b1 | 254 | 0.8346 | 92.94 | 23,608 | -7,278 | **1.7724** | 1.600 | 1.836 |
| shuffle_b2 | 253 | 0.8221 | 44.69 | 11,305 | -9,950 | **0.7288** | 0.657 | 1.309 |
| shuffle_b3 | 251 | 0.8526 | 65.01 | 16,318 | -10,234 | **0.9789** | 0.787 | 1.457 |
| shuffle_mean | 252 | 0.8365 | 67.55 | 17,077 | n/a | **1.1601** | 1.014 | n/a |

---

## Sharpe degradation summary

| comparison | Sharpe | ratio vs in-sample |
|---|---:|---:|
| in_sample_ref | 1.9395 | 1.000 |
| pooled_oos | 1.1159 | **0.575** |
| worst time fold (f2) | 0.4874 | **0.251** |
| best time fold (f1) | 2.0348 | 1.049 |
| shuffle mean (3 buckets) | 1.1601 | 0.598 |
| shuffle worst (b2) | 0.7288 | 0.376 |
| shuffle best (b1) | 1.7724 | 0.914 |

Outcome rubric reconciliation:
- Outcome A required pooled/in-sample ≥ 0.65 → **0.575 fails**.
- Outcome B required no fold below 0.5 → **f2 = 0.487 fails**.
- Outcome C triggered by "any single fold below 0.5 (but not all)" → **f2 < 0.5, others ≥ 0.5: triggers C**.
- Outcome D required pooled < 0.5 or ≥ 2 folds below 0.5 → **does not fire**.

---

## Interpretation

The in-sample 1.92 was meaningfully inflated by parameter overfitting on a
single 4.5-year panel. Three independent lines of evidence converge:

1. **Pooled OOS Sharpe 1.12 vs in-sample 1.94** — a 42% degradation. That
   is consistent with the published-vs-realized gap on parameter-tuned
   options strategies, but it puts the variant in the soft-pass band, not
   the strong-pass band.
2. **Per-fold dispersion is large** — f1 = 2.03, f2 = 0.49, f3 = 1.32.
   That is a factor-of-4 range across years. A live deployment of this
   variant would have to survive a year like f2 (~$3.9k total PnL across
   166 events on three of the largest US ETFs, with a -$21k drawdown
   driven by a small handful of tail trades).
3. **Shuffle-control variance matches time-ordered variance** —
   shuffle range 0.73 → 1.77 brackets the time-ordered range 0.49 → 2.03.
   The shuffle mean (1.16) is within noise of the pooled OOS (1.12).
   This is the small-sample-noise fingerprint, not the
   regime-shift fingerprint.

The third point is the most important: if the time-ordered folds had
degraded but the shuffle-control folds had held, that would point to a
genuine regime shift (the rule worked in early years and broke in late
years). But the random shuffles also produce a 0.73-Sharpe bucket. That
means the per-fold noise is dominated by per-event tail variance with
n ≈ 170-250, not by time-ordering effects. Increasing n is the lever.

## LOCK-024 readiness statement

**LOCK-024 is BLOCKED.** No charter amendment may lock the
(0.08, 21, close_at_30pct) tuple at the in-sample Sharpe of 1.92, nor at
the pooled OOS Sharpe of 1.12 with the f2 = 0.49 outlier on record. The
next PR must either:

- (a) widen the locked variant toward less-tuned values and re-run the
  walk-forward, or
- (b) expand to the 23-ETF pilot universe to halve the per-fold standard
  error and re-run the walk-forward, or
- (c) both.

Per the standing rule added in this PR (CAMPAIGN_STANDING_RULES.md
"Walk-forward gate (post-PR-#94)"), no LOCK that pins a structural parameter
may proceed without an Outcome A or Outcome B walk-forward pass on record.
This PR's Outcome C does not satisfy that rule.

---

## What this PR did NOT change

- Bands locked at V=1.00, I=[0.20, 0.90], T=[0.90, 1.15].
- L1 indicator code, primary rule, gate runner all unchanged.
- `gex_net_sign` (+1) and `oscillator_state` (0) remain stubbed.
- Pilot universe stays at 23 ETFs; training universe stays SPY/QQQ/IWM.
- No charter or card YAML edits. No new LOCK contract. No LOCK-018 gate run.
- ORATS exclusively for options data; `ORATS_BASE_URL` untouched.
- No new equity-data source.

## Caveat (carried from PR #93 + #94)

Close-at-30% MTM uses the Black-Scholes approximation with per-leg implied
vol back-solved from entry chain mids; intermediate-day ORATS chains are
not pulled. The walk-forward inherits this approximation in all six
partitions, so the relative ordering across folds and shuffle buckets is
robust to the BS approximation (same transformation applied
everywhere). Absolute exit-timing accuracy remains ~1 trading day.

## Cross-references

- PR #94 management-knob sweep: `optionsr_logs/decisions/STRATEGY_005_MANAGEMENT_KNOB_SWEEP_2026-05-26.md`
- PR #93 base-edge audit: `optionsr_logs/decisions/STRATEGY_005_BASE_EDGE_SWEEP_2026-05-26.md`
- PR #92 iron-condor PnL sim: `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_L1WIRED.md`
- Standing rule: `optionsr_logs/policies/CAMPAIGN_STANDING_RULES.md` § Walk-forward gate (post-PR-#94)
