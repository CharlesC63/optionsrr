# STRATEGY_006 — Sleeve A beta-vs-alpha (note) — trend-direction family CLOSED on this data

**Date:** 2026-06-03
**Type:** DIAGNOSTIC note — **advances nothing, mutates no charter/registry, writes no LOCK, N unchanged.** Placebo draws are a null distribution, not trials. Strategy 006 stays `RESEARCH-RESTART`.
**Full evidence:** `optionsr_logs/sleeve_A_trend_metalabel/REPORT_beta_alpha.md` + `beta_alpha_results.json`.

## Question

Is U0 (PR #102: take-all `bull_aligned`-onset, long delta-1, ~5-day triple-barrier holds, per-event Sharpe 0.981 net 4 bps) **trend-timing alpha** or **long-equity beta** flattered by the 2021–2026 window? Final gate on the trend-direction family. Pre-registered: re-base everything to a daily equal-weight √252 convention (the per-event 0.981 is not comparable to buy-and-hold), 4 bps frozen; six reads (U0, B1 buy-hold, B2 regime overlay, Placebo-U/R at 1,000 draws seed=7, beta regression); thresholds 95th/80th pct, t≥2, frozen.

## Finding (daily convention, net 4 bps, 23 ETFs, 2021-01→2026-05)

| Read | daily Sharpe |
|---|---:|
| U0 onset take-all | **0.673** (TiM 76%) |
| B1 buy-hold eqw-23 | 0.589 |
| SPY alone | 0.854 |
| B2 regime overlay (leak-free) | 0.416 |

- **Placebo-U:** U0 at **84.0th** percentile (p95 = 0.865) — below the frozen 95th bar.
- **Placebo-R:** U0 at 84.7th percentile (p80 = 0.616).
- **Beta regression (NW HAC, lags=5):** β = 0.49, Jensen α = +3.95%/yr, **α t = 0.67** (≪ 2).

## Verdict — BETA

Per the frozen tree: U0 < 95th percentile of Placebo-U **and** α t < 2 with U0 (0.673) ≈ B1 (0.589) → **BETA**. The PR #102 0.98 was the per-event annualization plus 2021–2026 market drift, not timing alpha: U0 sits between passive benchmarks, fails the random-timing significance bar (84th, not ≥95th), and shows no significant alpha. The regime overlay (B2, leak-free) *underperforms* passive, so neither onset nor regime is the tradeable object.

## Decision + fork

**Close the trend-direction family on this data** (`bull_aligned` onset / regime, any expression — debit vertical #101, delta-1 #102, cheap directional). Per the pre-registered BETA branch, **pivot** to: (a) the **forward-UW-capture track** (capture S-FLOW/S-NETP so the charter's L3 flow layer becomes testable), or (b) the queued **post-earnings IV-crush** candidate (defined-risk, event-driven, clean ORATS data, regime-independent). This stops a cheap-expression trial from chasing market beta.

## Cross-references

- PR #101 (006 option campaign FAIL): `STRATEGY_006_SLEEVE_A_TREND_2026-06-03.md`
- PR #102 (underlying diagnostic — U0 0.981 ambiguous): `STRATEGY_006_SLEEVE_A_UNDERLYING_DIAGNOSTIC_2026-06-03.md`
- Handoff: `optionsr_logs/handoffs/PR-Sleeve-A-Beta-Alpha-Disambiguation_Lead_prompt.md`
- Gate: LOCK-025 (continuity context only; this diagnostic uses the daily-Sharpe convention, not the gate)
