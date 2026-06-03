# PR-Sleeve-A-Beta-Alpha-Disambiguation — REPORT (final gate on the trend-direction family)

**Date:** 2026-06-03
**Branch:** `feat/sleeve-A-beta-alpha-disambiguation`
**Type:** **DIAGNOSTIC** — no LOCK, no charter/registry mutation, **0 promotable trials, N unchanged**. Placebo draws are a null distribution, not trials. No advancement claim.

**Verdict: BETA.** U0 — the take-all `bull_aligned`-onset signal — is **long-equity beta flattered by the 2021–2026 window**, not trend-timing alpha. Its re-based daily Sharpe (0.673) sits between passive benchmarks (B1 0.589, SPY 0.854), ranks only at the **84th percentile** of a random-timing null (below the pre-registered 95th bar), and its Jensen's alpha over SPY is **not significant** (t = 0.67). **The trend-direction family is closed on this data.**

---

## Why this diagnostic

PR #102 found U0 = 0.981 Sharpe / 0.986 DSR net of 4 bps (per-event annualization) and asked: is that **trend-timing alpha** or **long-equity beta** in a bull window? This is the final gate — it decides whether the trend-direction family gets a cheap-expression trial or is closed. No meta-labeler (proven harmful for direction in #102), no option sim, no ORATS pulls.

## Pre-registered design (frozen before any number)

**One measurement convention for everything** (PR #102's per-event annualization is *not* comparable to buy-and-hold): all strategies/benchmarks are **daily equal-weight portfolio return series** (equal-weight across positions open that day, flat days = 0, Sharpe = mean/std·√252), **time-in-market** reported alongside, same window **2021-01 → 2026-05**, same 23 pilot ETFs, **4 bps round-trip** (frozen, not swept). Placebos: **1,000 draws, seed = 7**; thresholds **95th / 80th percentile, t ≥ 2** — all frozen.

## The six reads (daily convention, net 4 bps)

| # | Read | daily Sharpe | time-in-market | notes |
|---|---|---:|---:|---|
| 1 | **U0** — onset take-all, long to triple-barrier exit | **0.673** | 75.9% | (PR #102 per-event was 0.981 — annualization artifact) |
| 2 | **B1** — buy-and-hold, equal-weight 23 ETFs | 0.589 | 100% | passive baseline |
| — | **B1′** — SPY alone | 0.854 | 100% | the market itself |
| 3 | **B2** — regime overlay (long while `bull_aligned==1`) | 0.416 | 81.9% | **worse than passive** |
| 4 | **Placebo-U** — random entry timing, matched counts | U0 at **84.0th pct** | — | p50 = 0.41, p95 = 0.865, mean = 0.406 |
| 5 | **Placebo-R** — random entry, in-regime days only | U0 at **84.7th pct** | — | p80 = 0.616 |
| 6 | **Beta regression** — OLS U0 ~ SPY (Newey-West HAC, lags = 5) | — | — | **β = 0.49, α = +3.95%/yr, α t = 0.67** |

## Verdict tree evaluation (frozen)

- **TIMING ALPHA** (U0 ≥ 95th Placebo-U **and** α t ≥ 2 **and** U0 > B1): **NO** — U0 is at the 84th percentile (< 95) and α t = 0.67 (< 2).
- **REGIME, NOT ONSET** (U0 ≥ 95th Placebo-U, ≤ 80th Placebo-R, B2 > B1): **NO** — U0 is below the 95th Placebo-U bar, and B2 (0.416) is *below* B1 (0.589), not above.
- **BETA** (U0 < 95th Placebo-U, **or** α t < 2 with U0 ≈ B1): **YES** — both disjuncts hold (84th < 95th; α t = 0.67, U0 0.673 ≈ B1 0.589).

→ **BETA.**

## Interpretation

1. **The 0.98 was annualization + market drift.** Re-based onto the daily √252 convention, U0 is **0.673** — *between* the equal-weight 23-ETF buy-and-hold (0.589) and SPY (0.854). With β = 0.49 to SPY and 76% time-in-market long, U0 is largely passive market exposure during a window where the market itself ran ~0.85 Sharpe.
2. **The timing skill is weak and not significant.** U0 beats the random-timing median (0.406) — there is *some* timing — but it ranks only **84th percentile**, short of the pre-registered 95th bar, and its **alpha over SPY is +3.95%/yr at t = 0.67** (far below t ≥ 2). We cannot reject "U0 = beta + noise."
3. **Neither the onset nor the regime is the tradeable object.** Onset entries are no better than random in-regime days (Placebo-R 84.7th, not ≤ 80th), and the leak-free regime overlay (B2 = 0.416) *underperforms* passive — being long while `bull_aligned` adds nothing over buy-and-hold once you hold into regime-break days.

(Note: a first B2 pass scored an implausible 5.47 — a look-ahead from earning a regime run only through its last in-regime day, silently skipping the break-day loss. Fixed to hold into the break day `e+1` → 0.416. U0/B1/placebos/regression were unaffected — the triple-barrier exit is observable in real time. The verdict is BETA either way, since the REGIME branch requires U0 ≥ 95th Placebo-U first, which fails.)

## Recommended fork

**Close the trend-direction family on this data.** The `bull_aligned`-onset signal — in any expression (debit vertical per #101, delta-1 per #102, or the cheap directional structure #102 floated) — does **not** carry demonstrable timing alpha; its apparent edge is long-equity beta in the 2021–2026 window. Per the pre-registered BETA branch, **pivot** to:
- the **forward-UW-capture track** (begin capturing S-FLOW / S-NETP so the charter's L3 flow layer becomes testable), or
- the queued **post-earnings IV-crush** candidate (defined-risk, event-driven, clean ORATS data, regime-independent).

This is the higher-value outcome: it stops the project from spending a cheap-expression trial chasing market beta, and redirects to families with a structural edge thesis.

## Reproduction

```
PYTHONPATH=src .venv/bin/python scripts/sleeve_A/run_beta_alpha_diagnostic.py
```

New code: `src/optionsr/sleeves/A/beta_alpha.py` (daily-series builder, placebo samplers, NW-HAC OLS; 7 unit tests incl. a hand-computed daily-series case) + the thin runner. Reuses `events.py` + the massive loader; no meta-labeler, no option sim, no ORATS pulls. Artifacts: `beta_alpha_results.json` (committed). 36/36 sleeve-A tests; import-linter 6/6.

Pre-registration hygiene: the benchmark set, costs (4 bps), placebo design (1,000 draws, seed 7), and thresholds (95th/80th, t ≥ 2) were frozen before any number was computed; none were swept to move the verdict.

---

## Data-correction re-certification addendum (split-adjusted, 2026-06-03)

Re-run with the **same pre-registered design** (same daily convention, 4 bps, 1,000 placebo draws seed = 7, frozen 95th/80th/t ≥ 2 thresholds) on **split-adjusted** OHLCV (`optionsr.data.adjusted.load_adjusted_ohlcv`; six 2:1 splits in `config/corporate_actions.yaml`). **This is a data correction of an already-run analysis — not a new trial; N is unchanged.** It is exactly the case this report's own footnote about B1 flagged: the raw run's equal-weight buy-and-hold **ate the five fake −50% returns on 2025-12-05 (≈ −10.9% fake portfolio day) plus SMH's 2023-05-05** — so the passive benchmark was understated. Onset positions 1,341 → 1,376.

| read | RAW (#103) | ADJUSTED |
|---|---:|---:|
| U0 daily Sharpe | 0.673 | 0.587 |
| B1 buy-hold eqw-23 | 0.589 | **0.749** |
| SPY alone | 0.854 | 0.854 |
| B2 regime overlay | 0.416 | 0.453 |
| Placebo-U pctile (95th bar) | 84.0 | **64.0** (p95 0.889) |
| Placebo-R pctile (80th bar) | 84.7 | 76.3 (p80 0.619) |
| β to SPY | 0.49 | 0.50 |
| Jensen α (annual) | +3.95% | +2.49% |
| α t-stat | 0.67 | **0.42** |
| **verdict** | BETA | **BETA** |

**Verdict stands — BETA, reinforced.** With the splits corrected, the equal-weight buy-and-hold benchmark rises to 0.749 (it had been depressed by the fake −50% returns), so **U0 (0.587) now sits *below* passive buy-and-hold**, ranks only at the **64th percentile** of the random-timing null (down from 84th), and its alpha over SPY is even less significant (t = 0.42). Every branch of the frozen verdict tree still resolves to BETA; the correction makes the call more decisive, not less. SPY-alone is unchanged (SPY had no split). Companion: `optionsr_logs/decisions/SLEEVE_A_DATA_CORRECTION_RERUN_2026-06-03.md`.
