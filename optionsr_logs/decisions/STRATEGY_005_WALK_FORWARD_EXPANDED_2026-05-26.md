# Strategy 005 — walk-forward on expanded universe (diagnostic 3.9)

**Date (UTC):** 2026-05-26
**Sleeve:** strategy_005_vrp_ic_index
**Branch:** `feat/strategy-005-walk-forward-expanded`
**Parent SHA:** `d71725e` (commit 1 — bootstrap helper + tests + driver)
**Window:** 2021-12-01 → 2026-05-26
**Training universe (this PR):** PILOT_UNIVERSE_23 — all 23 pilot ETFs
**Training universe (PR #95):** TRAINING_UNIVERSE_3 (SPY/QQQ/IWM)
**Triggered events (priced):** **5,952** in-sample, **3,915** pooled OOS (vs PR #95's 758 / 543 — ratio 7.85× / 7.21×, well above handoff's ≥1.8× sanity gate)
**Variant under test (frozen — identical to PR #95, no per-fold retraining):**
- `wing_delta = 0.08`, `target_dte = 21`, `dte_band = (18, 28)`
- `management_style = "close_at_30pct"`, `short_delta = 0.30`, `cost_bps = 5.0`

This PR is the universe-expansion follow-up to PR #95
(`STRATEGY_005_WALK_FORWARD_VALIDATION_2026-05-26.md`) executed under the
standing rule added in that PR: *"any base-strategy parameter selection
touches walk-forward validation before LOCK governance."*

---

## Verdict: **Outcome D — Catastrophic. LOCK-024 INDEFINITELY BLOCKED.**

The (0.08Δ, 21 DTE, close_at_30pct) tuple is **profitable on SPY/QQQ/IWM
and loss-making on the broader 23-ETF pilot universe.** Every single
diagnostic flipped sign:

- In-sample Sharpe collapsed from **+1.94 → -1.86**
- Pooled OOS Sharpe collapsed from **+1.12 → -1.89**
- Mean PnL per event collapsed from **+$67.59 → -$15.65**
- Win rate dropped from **83.6% → 76.8%** (still > 50% — losses come from large
  tail-loss events, not from a low hit rate)

The hypothesis tested in this PR was: *"PR #95's f2 borderline Sharpe of
0.487 was small-sample noise. Expanding training to 23 ETFs ~triples
per-fold sample size and should pull f2 above the 0.5 cutoff."* **The
hypothesis is decisively rejected.** Sample-size expansion didn't pull f2
up — it pulled every fold and the pooled aggregate sharply down, including
the in-sample reference.

### What this actually means

The variant is not noisy at the 3-ETF level — it is **specifically tuned to
SPY/QQQ/IWM's vol structure**. The 20 sector / industry / single-theme
ETFs (XLF, XLE, XLV, XLI, XLC, XLU, XLY, XLP, XLRE, XLB, SMH, XBI, KRE,
ITB, IYR, XOP, GDX, ARKK, DIA, XLK) have wider realised-vol distributions,
fatter tails, and more idiosyncratic moves than broad index ETFs. A wing
that's safely outside SPY's 1σ daily move is comfortably inside XOP's or
GDX's 1σ move. The 8Δ wings get blown through by single-stock-like sector
moves, and the close_at_30pct early exit doesn't help when the entry credit
is small relative to the realised move.

The PR #94 in-sample Sharpe of 1.92 was a real number on the in-sample
universe — but the in-sample universe was narrowly selected. The honest
forward-expectation Sharpe on any reasonable production deployment
universe is the 23-ETF pooled OOS = **-1.89**, not the 3-ETF in-sample
+1.92 nor the 3-ETF OOS +1.12.

LOCK-024 cannot proceed against any of these numbers. The next PR is a
thesis review, not another structural sweep.

---

## In-sample reference reconciliation note

The "in_sample_ref" row here is computed on PILOT_UNIVERSE_23 (5952
events) and so it does NOT match PR #94's close_at_30pct row (758 events
on SPY/QQQ/IWM at Sharpe +1.92). The handoff's literal text said
*"In-sample reference: PR #94 close_at_30pct Sharpe = 1.9165 (computed
on full 23 ETFs)"* — that wording is incorrect; PR #94 was on 3 ETFs.
The correct reference for the 23-ETF in-sample is **-1.86**, computed
in this PR from the full panel. The 3-ETF in-sample number remains
+1.92 but is no longer a meaningful production reference: the
production universe is at minimum the 23-ETF pilot, not just SPY/QQQ/IWM.

---

## Per-fold table — side-by-side with PR #95

| fold_id | OOS window | PR #95 (3 ETFs) n | PR #95 Sharpe | this PR (23 ETFs) n | this PR Sharpe | Δ Sharpe |
|---|---|---:|---:|---:|---:|---:|
| in_sample_ref | 2021-12-01 → 2026-05-06 | 758 | **+1.9395** | 5,952 | **-1.8630** | **-3.80** |
| f1 | 2023-06-01 → 2024-05-31 | 203 | **+2.0348** | 1,323 | **+0.1625** | **-1.87** |
| f2 | 2024-06-01 → 2025-05-31 | 166 | **+0.4874** | 1,370 | **-1.6582** | **-2.15** |
| f3 | 2025-06-01 → 2026-05-26 | 174 | **+1.3193** | 1,222 | **-3.3537** | **-4.67** |
| pooled_oos | 2023-06-01 → 2026-05-26 | 543 | **+1.1159** | 3,915 | **-1.8883** | **-3.00** |

Every single row flipped sign. The "+1.7× variance reduction from √3 events"
mechanism the handoff predicted is irrelevant — the issue is not variance
but **mean**.

### Full metric set (23 ETFs)

| fold_id | n | win_rate | mean_pnl | total_pnl | max_drawdown | base_sharpe | sortino | profit_factor | avg_days_held | pct_mtm_hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| in_sample_ref | 5,952 | 0.7683 | -15.65 | -93,155 | -99,311 | -1.8630 | -1.4092 | 0.8385 | 16.74 | 0.7371 |
| f1 | 1,323 | 0.7853 | +0.92 | 1,212 | -37,830 | +0.1625 | 0.1399 | 1.0138 | 16.52 | 0.7566 |
| f2 | 1,370 | 0.7620 | -14.44 | -19,778 | -54,029 | -1.6582 | -1.1978 | 0.8510 | 16.87 | 0.7204 |
| f3 | 1,222 | 0.7660 | -37.39 | -45,695 | -67,346 | -3.3537 | -2.4970 | 0.7047 | 17.20 | 0.7381 |
| pooled_oos | 3,915 | 0.7711 | -16.41 | -64,262 | -97,931 | -1.8883 | -1.3714 | 0.8287 | 16.86 | 0.7382 |

---

## Shuffle-control table (K=3, stratified by ticker, seed=20260526)

| bucket | n | win_rate | mean_pnl | total_pnl | base_sharpe | sortino |
|---|---:|---:|---:|---:|---:|---:|
| shuffle_b1 | 1,992 | 0.7626 | -15.57 | -31,016 | **-1.0999** | -0.835 |
| shuffle_b2 | 1,987 | 0.7700 | -17.66 | -35,091 | **-1.1646** | -0.866 |
| shuffle_b3 | 1,973 | 0.7724 | -13.71 | -27,048 | **-0.9588** | -0.737 |
| shuffle_mean | 1,984 | 0.7683 | -15.65 | -31,052 | **-1.0744** | -0.813 |

**Sharp contrast with PR #95.** In PR #95 the shuffle range was 0.73 → 1.77
(factor of 2.4) — a small-sample-noise fingerprint. Here the shuffle range
is -1.16 → -0.96 (factor of 1.2) — **tight, uniformly negative**. The
strategy doesn't have a "lucky bucket". Every random partition is loss-
making, by similar magnitude. This is unambiguously a structural problem,
not a sampling problem.

The time-ordered folds show greater dispersion (+0.16 to -3.35) than the
shuffle buckets, but all centred far below zero. This is consistent with
a strategy whose loss profile worsens over time (perhaps as IV regimes
compress) but the structural signal is loss-making across the entire OOS
window regardless of slicing.

---

## Bootstrap 95% CI on f2 Sharpe

Computed via `bootstrap_sharpe_ci(f2_pnl, span_years=1.00, n_iters=1000,
seed=20260526)`:

| | point | 95% CI lower | 95% CI upper |
|---|---:|---:|---:|
| PR #95 f2 (3 ETFs) | +0.487 | (not computed in PR #95) | (not computed in PR #95) |
| this PR f2 (23 ETFs) | **-1.659** | **-3.390** | **+0.100** |

The 95% CI upper bound (+0.10) is well below 0.5, and the lower bound
(-3.39) is deeply negative. Per the handoff's interpretation rubric:

> *"If f2's 95% CI in this PR straddles 0.5 with the lower bound below —
> the borderline outcome is genuine sensitivity, not the noise hypothesis.
> Outcome should be treated as C even if point estimate is above 0.5."*

Here the CI doesn't even reach 0.5 from below. It barely crosses zero on
the upper end. This is the strongest possible rejection of the noise
hypothesis: f2's PR #95 borderline of 0.487 is now decisively below zero
at the broader universe, and the uncertainty band on that estimate cannot
be reconciled with a "weakly profitable" reading.

---

## Sharpe degradation summary

| comparison | Sharpe | vs in-sample (3-ETF) +1.94 | vs in-sample (23-ETF) -1.86 |
|---|---:|---:|---:|
| 3-ETF in-sample (PR #94) | +1.9395 | 1.000 | — |
| 23-ETF in-sample (this PR) | -1.8630 | -0.961 | 1.000 |
| 3-ETF pooled OOS (PR #95) | +1.1159 | 0.575 | — |
| 23-ETF pooled OOS (this PR) | -1.8883 | -0.974 | 1.014 |
| 23-ETF worst fold (f3) | -3.3537 | -1.729 | 1.801 |
| 23-ETF shuffle worst (b2) | -1.1646 | -0.600 | 0.625 |

Outcome rubric reconciliation:
- Outcome A required pooled ≥ 1.2 → **-1.89 fails (catastrophically)**
- Outcome B required pooled ≥ 1.0 and no fold below 0.5 → **fails on both counts**
- Outcome C required pooled ∈ [0.5, 1.0) → **fails**
- Outcome D triggered by pooled < 0.5 OR ≥ 2 folds below 0.5 → **BOTH triggers fire**
  (pooled = -1.89 < 0.5; f2 = -1.66 and f3 = -3.35 both < 0.5; f1 = 0.16 also < 0.5)
  Actually **all 3 folds are below 0.5**, the strongest possible D signal.

---

## Interpretation

The 3-ETF result was not a small-sample artifact in the sense PR #95
hypothesised — it was a **universe-selection artifact**. SPY, QQQ, IWM
are systematically the most heavily-traded, deepest-strike-grid, lowest-
realised-vol ETFs in the pilot universe. They are the *easiest* tickers to
sell vol against. The 8Δ wings work on them because their realised tail
moves are tame; the close_at_30pct early exit captures meaningful credit
because the credits themselves are large relative to actual realised moves.

On the sector ETFs (XLE, XLF, XOP), industry ETFs (KRE, ITB, SMH, ARKK),
and single-theme ETFs (GDX, XBI), the picture inverts. Realised vol is
higher, tail moves more frequent, wing chains thinner, fills less
favourable. The 8Δ wings get tagged. The 30pct profit-target rarely fires
before a wing-tag. The mean PnL per event swings from +$67.59 to -$15.65.

This is a classic **survivorship-bias-by-universe-construction** finding.
The training universe was selected at the start of the campaign (PR
~LOCK-009-v2) to be the 3 most liquid index ETFs precisely because they
would yield the cleanest signal. That clean signal turned out to be
specific to those three names.

---

## LOCK-024 readiness statement

**LOCK-024 is INDEFINITELY BLOCKED.** Per the standing rule
(`optionsr_logs/policies/CAMPAIGN_STANDING_RULES.md` § Walk-forward gate
(post-PR-#94)), no charter amendment may lock structural parameters
without an Outcome A or Outcome B walk-forward pass on record. This PR
returned Outcome D — the most severe rejection possible — and explicitly
shows that the prior PR #95 borderline (Outcome C, f2 = 0.487) was
**masking** the genuine universe-generalisation failure rather than
revealing a noise-bound version of it.

The next PR is **not another structural sweep.** Per the Outcome D
rubric: *"thesis review required."* Specifically:

1. **Decide what universe Strategy 005 actually targets.** If the
   thesis is "sell vol on the 3 large index ETFs only", say so explicitly
   and rename / refold the sleeve. The 3-ETF SPY/QQQ/IWM result is real,
   provided the production universe is explicitly limited to those names
   and the variance of that 3-name basket is acceptable to the operator.
2. **Or, retire the close-at-30pct / 8Δ wing structure** for the broad
   universe and re-explore the structural grid against the 23-ETF panel
   from scratch. The PR #93 / #94 sweep was conducted against 3 ETFs;
   nothing about it survives the universe expansion.
3. **Or, revisit the primary trigger rule (VRP+IV+Term bands).** It is
   possible the bands themselves are over-fit to SPY/QQQ/IWM's regime
   shape; if so, the band-loosening work in earlier PRs needs OOS
   replication on the 23-ETF panel before any LOCK proceeds.

The handoff's option list ("conservative-variant tweak — back off toward
0.12Δ / close_at_25pct") **does not address this finding.** Tweaking the
structural knobs on a tuple that is loss-making by -1.89 Sharpe on the
broader universe is searching the wrong space. The lever is universe
choice and trigger rule, not wing delta or exit threshold.

---

## What this PR did NOT change

- Bands locked at V=1.00, I=[0.20, 0.90], T=[0.90, 1.15].
- L1 indicator code, primary rule, gate runner all unchanged.
- `gex_net_sign` (+1) and `oscillator_state` (0) remain stubbed.
- Pilot universe stays at 23 ETFs; training universe stays SPY/QQQ/IWM for
  the LOCK-protected card; this PR's expanded run is diagnostic only.
- No charter or card YAML edits. No new LOCK contract. No LOCK-018 gate run.
- ORATS exclusively for options data; `ORATS_BASE_URL` untouched.
- No new equity-data source.
- Harness (`walk_forward.py`) reused unchanged from PR #95; only
  `bootstrap_sharpe_ci` was added as a new public helper.

## Caveat (carried from PR #93 + #94 + #95)

Close-at-30% MTM uses the Black-Scholes approximation with per-leg implied
vol back-solved from entry chain mids. The relative ordering across folds,
shuffle buckets, and across tickers is robust to the BS approximation
(same systematic transformation applied everywhere). Absolute exit-timing
accuracy is ~1 trading day. The catastrophic finding here is robust to
this approximation — even if exit-timing were off by 2 trading days, the
mean PnL would not flip from -$15.65 to a meaningfully positive value.

## Cross-references

- PR #95 walk-forward validation: `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_VALIDATION_2026-05-26.md`
- PR #94 management-knob sweep: `optionsr_logs/decisions/STRATEGY_005_MANAGEMENT_KNOB_SWEEP_2026-05-26.md`
- PR #93 base-edge audit: `optionsr_logs/decisions/STRATEGY_005_BASE_EDGE_SWEEP_2026-05-26.md`
- Standing rule: `optionsr_logs/policies/CAMPAIGN_STANDING_RULES.md` § Walk-forward gate (post-PR-#94) — **this PR is the second walk-forward submitted under it; this PR fails it.**
