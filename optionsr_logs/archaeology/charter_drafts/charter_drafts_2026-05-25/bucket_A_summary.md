# Bucket A — Four-Stack Strategies: Summary

**Confluence Grade:** Four-Stack (L1 + L2 + L3 + L4 — all four layers required)  
**Expected post-cost Sharpe (bucket-level):** 1.2–2.0  
**Signal frequency:** Low (1–3 per ticker/month)  
**All strategies default to:** `status: paper`, `maximum_promotion: current_paper`

---

## Strategy Index

| # | ID | Name | Sleeve | Tier | Expected Sharpe | Key LOCK Dependencies |
|---|-----|------|--------|------|-----------------|----------------------|
| 1 | strategy_001_b3_caprev_4stack | B3-CapRev-4Stack | B3 | 1 | 1.2–2.0 | LOCK-010, LOCK-011, LOCK-015 |
| 2 | strategy_002_sm_congress_4stack | SM-Congress-4Stack | B3 / B1 (L4-triggered) | 1 | 1.5–2.5 | LOCK-015 |
| 3 | strategy_003_opex_pin_4stack | OPEX-Pin-4Stack | 0DTE-PC / I78 | 1 | 1.3–2.0 | LOCK-015 |
| 4 | strategy_004_disp_shortcorr_4stack | DISP-ShortCorr-4Stack | DISP | 1 | 0.8–1.5 | LOCK-009, LOCK-015 |

---

## Strategy Details

### Strategy 001 — B3-CapRev-4Stack
- **ID:** strategy_001_b3_caprev_4stack  
- **Name:** B3-CapRev-4Stack  
- **Sleeve:** B3  
- **Tier:** 1  
- **Economic family:** Mean Reversion / Capitulation  
- **Primary question (L1):** What is price doing? (capitulation)  
- **Expected post-cost Sharpe:** 1.2–2.0  
- **Capacity:** $30–100k per name; universe of 150–200 spec targets + 11 sector ETFs  
- **Key entry filters:** b3_ensemble_score ≥ 12.0, hi_lo_pro.stoch_full_14 ≤ 5, reversal_signals.values == +1, Mahalanobis D²_M > 7.81, ivRank1y ≤ 0.85, put_skew_zscore > 2.0, insider_buy_count_30d > 0  
- **Trade structure:** Long ATM call (30–45 DTE) when ivRank1y ≤ 0.60; call debit spread when 0.60 < ivRank1y ≤ 0.85  
- **Key LOCK dependencies:** LOCK-010 (S-SKEW), LOCK-011 (S-FLOW-PERSIST), LOCK-015 (504-day CPCV minimum; paper ceiling)  
- **Ship-rule binding constraint:** Path-IC ≥ 0.04 (small sample due to signal rarity); 252 trading days minimum before live promotion  
- **YAML:** `strategy_001_b3_caprev_4stack.yaml`

---

### Strategy 002 — SM-Congress-4Stack
- **ID:** strategy_002_sm_congress_4stack  
- **Name:** SM-Congress-4Stack  
- **Sleeve:** B3 / B1 (L4-triggered)  
- **Tier:** 1  
- **Economic family:** Insider / Smart-Money  
- **Primary question (L4):** What do insiders know?  
- **Expected post-cost Sharpe:** 1.5–2.5  
- **Capacity:** $20–80k per name; inherently low-frequency, idiosyncratic  
- **Key entry filters:** ema_fib_stack.state in ['bull', 'mixed'], hi_lo_pro.values not overbought, ivRank1y < 0.65, (flow > 0.10 OR dark-pool block), congress_buy_30d > 0 AND insider_buy_count_30d > 0, P(H|both) ≥ 0.70  
- **Trade structure:** Long call or bull put spread, 30–45 DTE, ATM  
- **Key LOCK dependencies:** LOCK-015 (504-day CPCV minimum; AUC ≥ 0.55 binding constraint; paper ceiling)  
- **Ship-rule binding constraint:** AUC ≥ 0.55 (L4 signals rare; requires 2–3 years of history for adequate sample)  
- **YAML:** `strategy_002_sm_congress_4stack.yaml`

---

### Strategy 003 — OPEX-Pin-4Stack
- **ID:** strategy_003_opex_pin_4stack  
- **Name:** OPEX-Pin-4Stack  
- **Sleeve:** 0DTE-PC / I78  
- **Tier:** 1  
- **Economic family:** Dealer Positioning / Event-Driven  
- **Primary question (L3):** What are dealers doing? (gamma pin)  
- **Expected post-cost Sharpe:** 1.3–2.0 (on OPEX-specific days)  
- **Capacity:** $500k–2M per OPEX; SPY/QQQ/IWM only  
- **Key entry filters:** OPEX day only (12 monthly + 4 quarterly), squeeze_type ≥ 2, proximity to max-OI strike < 0.3%, ivRank1y > 0.25, net_gamma_sign > 0, |net_prem_ticks_current_session| < 0.15, insider_sell_count_10d == 0  
- **Trade structure:** 0DTE iron fly or credit spread centered at max-OI strike; wing width = 1-day expected move from quant_pivots.ave_up  
- **Key LOCK dependencies:** LOCK-015 (3-year CPCV minimum ≈ 52 OPEX events; paper ceiling)  
- **Ship-rule binding constraint:** Small sample (~52 OPEX days/year); needs minimum 3 years data for reliable CPCV splits  
- **YAML:** `strategy_003_opex_pin_4stack.yaml`

---

### Strategy 004 — DISP-ShortCorr-4Stack
- **ID:** strategy_004_disp_shortcorr_4stack  
- **Name:** DISP-ShortCorr-4Stack  
- **Sleeve:** DISP (new — LOCK-009)  
- **Tier:** 1  
- **Economic family:** Dispersion / Correlation Premium  
- **Primary question (L2):** Is vol mispriced? (index vs. component correlation premium)  
- **Expected post-cost Sharpe:** 0.8–1.5 (base dispersion Sharpe 0.34–0.40 improved by L3 timing and L1 regime filter)  
- **Capacity:** $2–5M (vega-balanced, top-30 SPX components)  
- **Key entry filters:** ema_fib_index.state in ['mixed', 'none'], squeeze_type ≥ 1, impl_corr_proxy > 0.45, dspx_percentile > 0.60, CRP > 0.06, index_put_prem_ratio > 0.55, single_name_net_prem_avg > -0.10, universe_net_insider_buy_30d > -5  
- **Trade structure:** Short SPX vol / long component basket (vega-balanced); 20–30 DTE holding window  
- **Key LOCK dependencies:** LOCK-009 (DISP sleeve formalization), LOCK-015 (504-day CPCV minimum; paper ceiling)  
- **Ship-rule binding constraint:** All four ship-rule metrics must pass simultaneously — hardest strategy to ship; memo recommends 18-month paper-trading period before live promotion  
- **YAML:** `strategy_004_disp_shortcorr_4stack.yaml`

---

## LOCK Reference Map

| LOCK | Strategies Affected | Description (inferred from memo context) |
|------|--------------------|-----------------------------------------|
| LOCK-009 | 004 | DISP sleeve formalization |
| LOCK-010 | 001 | S-SKEW: put_skew_zscore feature definition |
| LOCK-011 | 001 | S-FLOW-PERSIST: repeat_sweep_count_5d feature definition |
| LOCK-015 | 001, 002, 003, 004 | Minimum CPCV history requirements; current_paper promotion ceiling for all non-live strategies |

---

*Source: OptionsRR Strategy Research v2.0, Bucket A section, pp. 8–16*  
*Memo path: `/home/user/workspace/OptionsRR_Strategy_Research_v2.0-2-1.pdf`*
