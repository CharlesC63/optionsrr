# Bucket B Tier 1 — Triple-Stack Strategies: Summary

**Confluence Grade:** Triple-Stack (L1 + L2 + L3 — all three layers required)  
**Expected post-cost Sharpe (bucket-level):** 0.8–1.5  
**Signal frequency:** Medium (daily to intraday, depending on sleeve)  
**All strategies default to:** `status: paper`, `maximum_promotion: current_paper`

---

## Strategy Index

| # | ID | Name | Sleeve | Tier | Expected Sharpe | Key LOCK Dependencies |
|---|-----|------|--------|------|-----------------|----------------------|
| 1 | strategy_005_vrp_ic_index | VRP-IC-Index | D | 1 | 1.0–1.4 | _(none)_ |
| 2 | strategy_006_a_callspread_fire | A-CallSpread-Fire | A | 1 | 1.0–1.5 | _(none)_ |
| 3 | strategy_007_a2_putspread_fire | A2-PutSpread-Fire | A2 | 1 | 0.9–1.4 | _(none)_ |
| 4 | strategy_008_b1_dipbuy_dp | B1-DipBuy-DP | B1 | 1 | 0.9–1.3 | _(none)_ |
| 5 | strategy_009_0dte_gexdir_fire | 0DTE-GexDir-FIRE | 0DTE-Dir | 1 | 0.8–1.3 | _(none)_ |
| 6 | strategy_010_0dte_pc_gexpos | 0DTE-PC-GexPos | 0DTE-PC | 1 | 0.9–1.4 | _(none)_ |
| 7 | strategy_011_i39_orb_gex | I39-ORB-GEX | I39 | 1 | 0.8–1.2 | _(none)_ |
| 8 | strategy_012_ts_vrp_calendar | TS-VRP-Calendar | D | 1 | 1.0–1.5 | LOCK-013 |
| 9 | strategy_013_i78_gamm_pin_ifly | I78-GammPin-IFly | I78 | 1 | 0.9–1.5 | _(none)_ |

---

## Strategy Details

### Strategy 005 — VRP-IC-Index
- **ID:** strategy_005_vrp_ic_index  
- **Name:** VRP-IC-Index  
- **Sleeve:** D  
- **Tier:** 1  
- **Economic family:** Variance Risk Premium / Iron Condor  
- **Primary question (L2):** Is vol mispriced? (VRP harvesting)  
- **Expected post-cost Sharpe:** 1.0–1.4  
- **Capacity:** $2–5M notional across SPY/QQQ/IWM  
- **Key entry filters:** iv30d / orFcst20d >= 1.10, ivRank1y in [0.30, 0.80], ts_vrp_ratio_band [0.95, 1.10], net_gamma_sign > 0, oscillator NEUTRAL, ADX < 25, |net_prem_ticks_5d| < 0.20, wksNextErn > 3  
- **Trade structure:** 30–45 DTE iron condor, SPY/QQQ/IWM; short strikes ~20-delta; long wings 5 points further; credit target = 30% of width  
- **Key LOCK dependencies:** _(none)_  
- **Binding ship-rule constraint:** DSR > 0.95  
- **UW dependency:** `dealer_gamma` (net_gamma_sign), `net_prem` (net_prem_ticks_5d)  
- **YAML:** `strategy_005_vrp_ic_index.yaml`

---

### Strategy 006 — A-CallSpread-Fire
- **ID:** strategy_006_a_callspread_fire  
- **Name:** A-CallSpread-Fire  
- **Sleeve:** A  
- **Tier:** 1  
- **Economic family:** Trend Continuation / Momentum  
- **Primary question (L1):** What is price doing? (EMA bull stack + squeeze fire)  
- **Expected post-cost Sharpe:** 1.0–1.5  
- **Capacity:** $50–150k per name; top 150 liquid names  
- **Key entry filters:** ema_fib_stack.state == 'bull', ready_aim_fire.values == +3 (FIRE_LONG), squeeze_ultra.values == +1, ivRank1y < 0.70, premium_weighted_side > 0.20, repeat_sweep_count_5d >= 2  
- **Trade structure:** 30–45 DTE OTM call spread; long ATM call, short 5% OTM call; net debit 40–50% of width  
- **Key LOCK dependencies:** _(none)_  
- **Binding ship-rule constraint:** AUC >= 0.55  
- **YAML:** `strategy_006_a_callspread_fire.yaml`

---

### Strategy 007 — A2-PutSpread-Fire
- **ID:** strategy_007_a2_putspread_fire  
- **Name:** A2-PutSpread-Fire  
- **Sleeve:** A2  
- **Tier:** 1  
- **Economic family:** Bearish Momentum / Trend Continuation  
- **Primary question (L1):** What is price doing? (EMA bear stack + squeeze fire short)  
- **Expected post-cost Sharpe:** 0.9–1.4  
- **Capacity:** $40–120k per name; top 150 liquid names (bearish mirror of 006)  
- **Key entry filters:** ema_fib_stack.state == 'bear', ready_aim_fire.values == -3 (FIRE_SHORT), squeeze_ultra.values == -1, ivRank1y < 0.70, premium_weighted_side < -0.20, repeat_sweep_count_5d >= 2, ADX > 20  
- **Trade structure:** 30–45 DTE OTM put spread; long ATM put, short 5% OTM put; net debit 40–50% of width  
- **Key LOCK dependencies:** _(none)_  
- **Binding ship-rule constraint:** AUC >= 0.55 (harder due to right-skew of short puts in VIX-spike regimes)  
- **Regime gate:** HMM crisis pause (VIX >= 30); A2 entries halted  
- **YAML:** `strategy_007_a2_putspread_fire.yaml`

---

### Strategy 008 — B1-DipBuy-DP
- **ID:** strategy_008_b1_dipbuy_dp  
- **Name:** B1-DipBuy-DP  
- **Sleeve:** B1  
- **Tier:** 1  
- **Economic family:** Mean Reversion / Dip Buy  
- **Primary question (L1):** What is price doing? (dual-timeframe oversold stochastic)  
- **Expected post-cost Sharpe:** 0.9–1.3  
- **Capacity:** $40–120k per name; broad liquid names  
- **Key entry filters:** hi_lo_pro.values == -1 (OS), ema_fib_stack.state in ['bull', 'mixed'], bars_since_extreme < 5, ivRank1y < 0.70, dp_block_at_level == True (or flow_ok fallback), net_dark_pool_side > 0, stoch_full_14 < 20  
- **Trade structure:** Long call or bull put spread; 5–15 DTE mean-reversion window  
- **Key LOCK dependencies:** _(none)_  
- **Binding ship-rule constraint:** AUC >= 0.55  
- **UW dependency:** `s_dp` (block_size_usd, block_print_level from UW darkpool endpoint)  
- **YAML:** `strategy_008_b1_dipbuy_dp.yaml`

---

### Strategy 009 — 0DTE-GexDir-FIRE
- **ID:** strategy_009_0dte_gexdir_fire  
- **Name:** 0DTE-GexDir-FIRE  
- **Sleeve:** 0DTE-Dir  
- **Tier:** 1  
- **Economic family:** Intraday Directional / Dealer Gamma Amplification  
- **Primary question (L3):** What are dealers doing? (negative-GEX amplification)  
- **Expected post-cost Sharpe:** 0.8–1.3  
- **Capacity:** $500k–2M intraday notional; SPY/QQQ/IWM  
- **Key entry filters:** net_gamma_sign < 0, |net_prem_ticks_session| > 0.30, current_price < gamma_flip_level, |ready_aim_fire_5min.values| >= 2 (AIM/FIRE), ORB break confirmed (price > h1 for longs)  
- **Trade structure:** 0DTE call or put debit spread (directional); all positions closed at session end  
- **Key LOCK dependencies:** _(none)_  
- **Binding ship-rule constraint:** AUC >= 0.55 on 5-min intraday meta-labeler  
- **UW dependency:** `dealer_gamma` (net_gamma_sign, gamma_flip_level) and `net_prem` (net_prem_ticks_session)  
- **YAML:** `strategy_009_0dte_gexdir_fire.yaml`

---

### Strategy 010 — 0DTE-PC-GexPos
- **ID:** strategy_010_0dte_pc_gexpos  
- **Name:** 0DTE-PC-GexPos  
- **Sleeve:** 0DTE-PC  
- **Tier:** 1  
- **Economic family:** Premium Collection / Dealer Gamma Pin  
- **Primary question (L3):** What are dealers doing? (positive-GEX stabilization)  
- **Expected post-cost Sharpe:** 0.9–1.4  
- **Capacity:** $1–3M daily credit spread notional; SPY/QQQ/IWM  
- **Key entry filters:** net_gamma_sign > 0, |net_prem_ticks_session| < 0.15, ivRank1y > 0.25, squeeze_ultra_5min.squeeze_type >= 1  
- **Trade structure:** 0DTE credit spread (net short gamma); max 3 concurrent per underlying per session; all positions closed at session end  
- **Key LOCK dependencies:** _(none)_  
- **Binding ship-rule constraint:** AUC >= 0.55 on 5-min intraday meta-labeler; Path-IC >= 0.04 (pt=0.70, sl=0.80, vert=390)  
- **UW dependency:** `dealer_gamma` (net_gamma_sign) and `net_prem` (net_prem_ticks_session)  
- **YAML:** `strategy_010_0dte_pc_gexpos.yaml`

---

### Strategy 011 — I39-ORB-GEX
- **ID:** strategy_011_i39_orb_gex  
- **Name:** I39-ORB-GEX  
- **Sleeve:** I39  
- **Tier:** 1  
- **Economic family:** Intraday Breakout / Gamma Amplification  
- **Primary question (L1):** What is price doing? (39-min ORB breakout)  
- **Expected post-cost Sharpe:** 0.8–1.2  
- **Capacity:** $200k–1M intraday; SPY/QQQ/IWM + top 20 liquid single names  
- **Key entry filters:** current_price > VWAP (L1), current_price > quant_pivots.h1 (L1 ORB break), squeeze_ultra_39min.values == +1 (IDEAL_LONG, L1), ivRank1y < 0.80 (L2), net_gamma_sign < 0 = amplifying (L3)  
- **Trade structure:** Short-DTE call debit spread; position closed at H2 target or end of 39-min bar session  
- **Key LOCK dependencies:** _(none)_  
- **Binding ship-rule constraint:** AUC >= 0.55; Path-IC >= 0.04 (pt=1.00, sl=0.80, vert=195 on 39-min bars)  
- **UW dependency:** `dealer_gamma` (net_gamma_sign) and `uw_vwap` (intraday VWAP endpoint)  
- **YAML:** `strategy_011_i39_orb_gex.yaml`

---

### Strategy 012 — TS-VRP-Calendar
- **ID:** strategy_012_ts_vrp_calendar  
- **Name:** TS-VRP-Calendar  
- **Sleeve:** D  
- **Tier:** 1  
- **Economic family:** Term-Structure / Calendar VRP  
- **Primary question (L2):** Is vol mispriced? (front-month IV richness vs. back-month)  
- **Expected post-cost Sharpe:** 1.0–1.5  
- **Capacity:** $1–3M SPY/QQQ/IWM; $50–150k per top-50 single name  
- **Key entry filters:** atmIv30d / atmIv60d > 1.08 (L2), iv30d / orFcst20d > 1.10 (L2), wksNextErn > 3 (L2 earnings clearance), net_gamma_sign > 0 (L3 stabilizing), |net_prem_ticks_5d| < 0.20 (L3 neutral tide), squeeze_type >= 2 (L1 vol compression)  
- **Trade structure:** Sell front ATM straddle, buy back ATM straddle; hold 10–15 DTE; close when front DTE < 7  
- **Key LOCK dependencies:** LOCK-013 (TS-VRP-Ratio and VRP-Adj feature nomination; prerequisite for live promotion; also required by Strategy 021)  
- **Binding ship-rule constraint:** DSR > 0.95  
- **Regime gate:** Pause new entries when VIX >= 25 (inverted curves change calendar dynamics)  
- **YAML:** `strategy_012_ts_vrp_calendar.yaml`

---

### Strategy 013 — I78-GammPin-IFly
- **ID:** strategy_013_i78_gamm_pin_ifly  
- **Name:** I78-GammPin-IFly  
- **Sleeve:** I78  
- **Tier:** 1  
- **Economic family:** Dealer Positioning / Pin Risk  
- **Primary question (L3):** What are dealers doing? (gamma pin iron fly)  
- **Expected post-cost Sharpe:** 0.9–1.5  
- **Capacity:** $200k–1M per I78 activation; SPY/QQQ/IWM primary  
- **Key entry filters:** |current_price − S*| / S* < 0.005 (within 0.5% of max-OI strike, L3 primary), net_gamma_sign > 0 (L3 positive GEX = stabilizing), |VWAP_78min − S*| / S* < 0.003 (L1 VWAP proximity), ivRank1y > 0.25 (L2 premium gate)  
- **Trade structure:** Iron fly centered at S* (max-OI strike); wings at ±(quant_pivots.ave_up × period_open); closed at 78-min bar end or price deviation > 1% from S*  
- **Key LOCK dependencies:** _(none)_  
- **Binding ship-rule constraint:** AUC >= 0.55; Path-IC >= 0.04 (pt=0.75, sl=0.90, vert=78 on 78-min bars)  
- **UW dependency:** `s_gex.max_oi_strike` (UW gex_strike endpoint) and `uw_vwap` — BLOCKS until UW infra merged  
- **OPEX-related filter:** Pin effects strongest near OPEX; OPEX-proximity weighting in meta-labeler recommended  
- **YAML:** `strategy_013_i78_gamm_pin_ifly.yaml`

---

## LOCK Reference Map

| LOCK | Strategies Affected | Description |
|------|--------------------|-----------------------------------------|
| LOCK-013 | 012, 021 | TS-VRP-Ratio (atmIv30d/atmIv60d) and VRP-Adj (iv30d/orFcst20d) nomination for Discovery Swarm pipeline. Both features must pass LOCK-008 validation gate before Strategy 012 can promote beyond paper. |
| LOCK-015 | 005–013 (all Tier-1) | Minimum CPCV history requirements; `current_paper` promotion ceiling for all non-live strategies. |

---

## UW-Dependency Flag Map

| Strategy | UW Endpoints Required | Blocked Until |
|----------|-----------------------|---------------|
| 009 | net_gamma_sign, gamma_flip_level, net_prem_ticks_session | UW GEX + NETP infra merged |
| 010 | net_gamma_sign, net_prem_ticks_session | UW GEX + NETP infra merged |
| 011 | net_gamma_sign, uw_vwap (intraday VWAP) | UW GEX + VWAP infra merged |
| 013 | s_gex.max_oi_strike (gex_strike endpoint), uw_vwap | UW gex_strike + VWAP infra merged |

Strategies 005, 006, 007, 008, 012 have no blocking UW dependency (UW endpoints used are supplementary, not primary entry gate).

---

*Source: OptionsRR Strategy Research v2.0, Bucket B Tier 1 section, pp. 17–32*  
*Memo path: `/home/user/workspace/OptionsRR_Strategy_Research_v2.0-2-1.pdf`*
