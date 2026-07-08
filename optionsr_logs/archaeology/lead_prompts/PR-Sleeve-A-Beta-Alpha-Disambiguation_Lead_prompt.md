# PR-Sleeve-A-Beta-Alpha-Disambiguation — Lead Prompt (DIAGNOSTIC, not an advancement trial)

**Branch:** `feat/sleeve-A-beta-alpha-disambiguation` (off `main`; merge PR #102 first if still open — though nothing here depends on its code: this diagnostic uses **no meta-labeler**)
**Goal:** Decide whether U0 — take-all `bull_aligned`-onset, long delta-1, ~5-day triple-barrier holds, Sharpe 0.981 / DSR 0.986 net 4 bps (PR #102) — is **trend-timing alpha** or **long-equity beta** flattered by the 2021–2026 window. This single question gates whether the trend-direction family gets a cheap-expression trial or is closed.

> **Diagnostic only.** No LOCK, no charter/registry mutation, 0 promotable trials, N unchanged. Placebo draws are a null distribution, not trials. Pre-register everything below before computing any number; the benchmark set is frozen — do not add, drop, or re-tune benchmarks after seeing results.

---

## PRE-REGISTERED DESIGN (freeze before results)

**Inputs (reuse, cache-only, no network):** the 1,341-event panel (`sleeves/A/events.py` / `events_panel.parquet`), massive OHLCV cache, 23-ETF pilot universe. Costs frozen at **4 bps round-trip** per entry/exit (as in PR #102 — do not sweep).

**Measurement convention (CRITICAL — one convention for everything):** PR #102's 0.981 was annualized from per-event returns; benchmarks can't be compared to that. Recompute **all** strategies and benchmarks as **daily portfolio return series**: equal-weight across whatever positions are open that day, flat days = 0, Sharpe = mean/std × √252. Report **time-in-market %** alongside every Sharpe. Same window for everything: 2021-01 → 2026-05, same 23 ETFs.

**Six pre-registered reads:**
1. **U0 (re-based):** take-all onset events, long to triple-barrier exit, 4 bps — on the daily convention.
2. **B1 — buy-and-hold:** equal-weight 23-ETF portfolio, full window (also report SPY alone). The "was the market itself ~1.0 Sharpe?" check.
3. **B2 — regime overlay:** long each ETF every day `bull_aligned == 1` (not just the post-onset window); costs at regime entry/exit only. Isolates the value of the regime filter itself vs passive.
4. **Placebo-U (uniform):** random entry dates, matched per-ticker event counts, same triple-barrier hold rule, same 4 bps. **1,000 draws, seed=7.** Report U0's percentile in the placebo Sharpe distribution. Tests timing skill vs chance (includes regime-avoidance value).
5. **Placebo-R (in-regime):** same as 4 but entries drawn only from `bull_aligned == 1` days. **1,000 draws, seed=7.** Tests whether the *onset* specifically matters or any in-regime day is equally good.
6. **Beta regression:** OLS of U0 daily returns on SPY daily returns → **beta, annualized Jensen's alpha, alpha t-stat** (Newey-West lags=5 if available, else plain OLS — state which).

---

## Pre-registered verdict tree (frozen)

- **TIMING ALPHA** — U0 ≥ 95th percentile of Placebo-U **and** alpha t-stat ≥ 2 **and** U0 daily Sharpe > B1: the signal times entries better than chance and beats passive. → Next (separate, freshly pre-registered trial, new N): cheapest directional expression — delta-1, or deep-ITM / longer-DTE single-leg call — **no meta-labeler**.
- **REGIME, NOT ONSET** — U0 ≥ 95th of Placebo-U but ≤ 80th of Placebo-R, with B2 meaningfully > B1: the tradeable object is the *regime overlay* (be long while bull_aligned), not onset events. → Any expression trial trades the regime (enter at onset, hold while aligned), spec'd separately.
- **BETA** — U0 < 95th of Placebo-U, or alpha t < 2 with U0 ≈ B1: the 0.98 is market drift. → Trend-direction family **closed on this data**; pivot to the forward-UW-capture track or the queued post-earnings IV-crush candidate. This is the higher-value finding if true — write it plainly.
- **Mixed/marginal** — anything between: report all six reads honestly, no retrofitting; the operator decides.

---

## Hard constraints
- Diagnostic only: no LOCK, no charter/registry/feature-slot mutation, no advancement claim, N unchanged.
- Benchmarks, costs (4 bps), placebo design (1,000 draws, seed=7), and thresholds (95th/80th pct, t≥2) are **frozen** — no sweeping any of them to move the verdict.
- New code: only the daily-series builder, the two placebo samplers, the regression, and a thin runner (`scripts/sleeve_A/run_beta_alpha_diagnostic.py`) + unit tests for the daily-series construction (hand-computed case). Reuse `events.py` and the massive loader; no meta-labeler, no option sim, no ORATS pulls.
- No `Co-Authored-By: Claude` / no "Generated with Claude Code"; "advancement gate" terminology; ORATS only (`ORATS_BASE_URL` untouched); `ib_async` only.

## Done means
Branch pushed, PR opened vs `main`, 9/9 CI green, `optionsr_logs/sleeve_A_trend_metalabel/REPORT_beta_alpha.md` with all six reads + the verdict + the recommended fork, a short decision-record note (`optionsr_logs/decisions/STRATEGY_006_SLEEVE_A_BETA_ALPHA_2026-06-03.md`), `PROGRESS.md` + `MASTER_LOG.md` updated, awaiting operator merge. **The alpha-vs-beta verdict is the deliverable.**

---
*Origin: Cowork interpretation of PR #102 (U0 0.981 ambiguous between alpha and beta; meta-labeler proven harmful for direction). Final gate on the trend-direction family.*
