# Sleeve-A data-correction re-certification — split-adjusted reruns (2026-06-03)

**Date:** 2026-06-03
**Type:** DATA CORRECTION of already-run, pre-registered analyses — **NOT new trials.**
**advances nothing, mutates no charter/registry, writes no LOCK, N unchanged everywhere.**
**Origin:** Cowork data-integrity scan 2026-06-03 → PR-Data-Split-Adjustment.
**Code:** `optionsr.data.adjusted.load_adjusted_ohlcv` (six 2:1 splits in
`config/corporate_actions.yaml`); ORATS GEX source sanitization in
`orats_gex_real.py`.

This record exists because three already-completed Sleeve-A analyses (PR #101
006 campaign, PR #102 underlying diagnostic, PR #103 beta-vs-alpha) were run on
an OHLCV cache that carried **six unadjusted 2:1 share splits**. The reruns
below use the **identical pre-registered design** of each analysis with one
input change — split-adjusted OHLCV — to confirm whether each verdict survives
the correction. They are corrections of pre-registered analyses, not a search;
no trial budget is consumed.

## What was corrected

Six 2:1 forward splits were carried as genuine raw prices by both vendors
(Massive close and ORATS cores `pxAtmIv`), each a fake one-day ~−50% return:

| Ticker | Ex-date | Ratio |
|---|---|---|
| SMH | 2023-05-05 | 2:1 |
| XLB, XLE, XLK, XLU, XLY | 2025-12-05 | 2:1 |

Independently verified in both vendors; an exhaustive ">25% one-day move" scan
over all 23 universe tickers / full cache found exactly these six and no
others. Indicators, triple-barrier labels, delta-1 returns, and benchmarks now
read the **adjusted** series; the option sim keeps **raw** spot against raw
contemporaneous chains (no onset hold spans a split ex-date, so raw spot/chains
are always on one scale). Also fixed at source: two ORATS GEX days (XLI
2024-07-22, XLP 2024-02-12) whose degenerate strikes drove `|gex|` to ~1e222.

## Re-certification results (before/after; deltas reported, not editorialized)

### PR #101 — Strategy-006 trend meta-label campaign — verdict **FAIL stands**

Onset events 1,341 → 1,376 (the EMA-89 split shock had suppressed/distorted
onsets on the six split tickers post-split); priced events 1,303 → 1,338.

| Hyp | metric | RAW | ADJUSTED |
|---|---|---:|---:|
| H0 | post-cost Sharpe | −9.83 | −10.07 |
| H0 | DSR | ~0 | ~0 |
| H1 | n taken | 146 | 134 |
| H1 | win% (taken) | 53.4% | 50.8% |
| H1 | AUC | 0.656 | 0.625 |
| H1 | path-IC | 0.289 | 0.245 |
| H1 | post-cost Sharpe | −0.81 | −0.67 |
| H1 | DSR | 0.008 | 0.020 |
| H2 | AUC | 0.653 | 0.632 |
| H2 | post-cost Sharpe | −0.83 | −1.08 |
| H2 | DSR | 0.007 | 0.001 |

Neither H1 nor H2 clears the LOCK-025 gate (both still `lock025_pass=False`).
The meta-labeler still has genuine ranking skill (AUC 0.625 > 0.55, path-IC
0.245 > 0.04, win-rate lift 33.8% → 50.8%) but the selected subset is still
net-negative post-cost, DSR ≈ 0. GEX still adds nothing (H2 ≈ H1). **FAIL.**

### PR #102 — underlying delta-1 diagnostic — verdict **"right signal, wrong instrument" stands**

| Read | metric | RAW | ADJUSTED |
|---|---|---:|---:|
| U0 take-all | Sharpe | 0.981 | 0.978 |
| U0 take-all | DSR | 0.986 | 0.986 |
| U0 take-all | win% | 51.2% | 51.2% |
| Read A (meta) | AUC | 0.458 | 0.460 |
| Read A | Sharpe | 0.017 | −0.262 |
| Read B | Sharpe | −0.893 | −0.027 |
| Read B | skew | −1.81 | +0.27 |

U0 still carries real directional edge (Sharpe 0.978, DSR 0.986 — still ~just
under the 1.0 hurdle); the option-payoff meta-labeler still does not transfer
to direction (Read A AUC 0.460 < 0.5). The largest single correction is **Read
B's skew, −1.81 → +0.27** — the extreme left tail in the raw read was the fake
−50% split returns inside the delta-1 series. **Verdict unchanged.**

### PR #103 — beta-vs-alpha disambiguation — verdict **BETA stands (reinforced)**

| Read | RAW | ADJUSTED |
|---|---:|---:|
| U0 daily Sharpe | 0.673 | 0.587 |
| B1 buy-hold eqw-23 | 0.589 | 0.749 |
| SPY alone | 0.854 | 0.854 |
| B2 regime overlay | 0.416 | 0.453 |
| Placebo-U pctile (95th bar) | 84.0 | 64.0 |
| Placebo-R pctile (80th bar) | 84.7 | 76.3 |
| β to SPY | 0.49 | 0.50 |
| Jensen α (annual) | +3.95% | +2.49% |
| α t-stat | 0.67 | 0.42 |

As the handoff anticipated, B1 buy-and-hold had been **understated** — it ate
the five fake −50% returns on 2025-12-05 plus SMH's. Corrected, B1 rises to
0.749, so U0 (0.587) now sits *below* passive buy-and-hold, ranks at the 64th
percentile of the random-timing null (down from 84th), and its alpha over SPY
is even less significant (t = 0.42). Every branch of the frozen verdict tree
still resolves to **BETA**. SPY-alone is unchanged (SPY had no split).

## Bottom line

**All three verdicts stand on corrected data: 006 FAIL, #102 right-signal-wrong-
instrument, #103 BETA.** No verdict flips; the corrections reinforce #103 and
remove a fake-tail artifact in #102 Read B. No charter, registry, LOCK, or
trial-manifest change. The trend-direction family remains closed on this data
per `STRATEGY_006_SLEEVE_A_BETA_ALPHA_2026-06-03.md`.

## Cross-references

- Handoff: `optionsr_logs/handoffs/PR-Data-Split-Adjustment_Lead_prompt.md`
- Per-analysis addenda: `REPORT.md`, `REPORT_underlying_diagnostic.md`,
  `REPORT_beta_alpha.md` (split-adjusted addendum sections)
- Prior verdicts: `STRATEGY_006_SLEEVE_A_TREND_2026-06-03.md`,
  `STRATEGY_006_SLEEVE_A_UNDERLYING_DIAGNOSTIC_2026-06-03.md`,
  `STRATEGY_006_SLEEVE_A_BETA_ALPHA_2026-06-03.md`
- Corporate actions: `config/corporate_actions.yaml`; loader
  `src/optionsr/data/adjusted.py`
