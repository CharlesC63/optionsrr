# Bucket B Tier 2 + Bucket C Strategy Summary

Generated from: `/home/user/workspace/charter_drafts/` strategy YAMLs (014–024)  
Memo source: `OptionsRR_Strategy_Research_v2.0-2-1.pdf`

---

## Flag Legend

| Flag | Meaning |
|------|---------|
| `UW-DEP` | UW-infrastructure dependent — will BLOCK until UW infra is merged to main |
| `EVENT` | Event-driven — activates on a calendar/corporate-action event |
| `RESEARCH` | Tier 3 research-only — `maximum_promotion: current_paper`; insufficient sample to validate |

---

## Strategy Table

| ID  | Name | Sleeve | Tier | Bucket | Confluence | Expected Sharpe (post-cost) | UW-Dep | Event-Driven | Research-Only | Key LOCK Deps |
|-----|------|--------|------|--------|------------|----------------------------|--------|--------------|---------------|---------------|
| 014 | A-FlowPersist-5D | A | 2 | B | triple_stack | 0.8–1.3 | **YES** (flow endpoints: repeat_sweep_count_5d, premium_weighted_side) | No | No | LOCK-011, LOCK-014, LOCK-015 |
| 015 | ERN-Calendar-Crush | B1 | 2 | B | triple_stack | 0.9–1.4 | No | **YES** (pre-earnings; mandatory close 1d before announcement) | No | LOCK-014, LOCK-015 |
| 016 | QB-OBExtreme-Fade | QB | 2 | C | double_stack | 0.6–1.0 | No | No | No | LOCK-014, LOCK-015 |
| 017 | MR-SkewRevert | MR | 2 | C | double_stack | 0.7–1.1 | **YES** (reversal_signals LOHB; S-SKEW LOCK-010 via UW vol/skew) | No | No | LOCK-010, LOCK-014, LOCK-015 |
| 018 | DP-Block-B1 | B1 | 2 | C | double_stack | 0.6–1.0 | **YES** (UW /darkpool/{ticker}: block_size_usd, block_print_level) | No | No | LOCK-014, LOCK-015 |
| 019 | A195-Sweep-Dir | A-195 | 2 | C | double_stack | 0.6–1.0 | **YES** (UW /stock/{ticker}/flow-alerts: net_premium_195min) | No | No | LOCK-014, LOCK-015 |
| 020 | ERN-PostDrift | A | 2 | C | double_stack | 0.6–1.0 | No | **YES** (post-earnings; activates day t+1 after earnings; earnings calendar) | No | LOCK-014, LOCK-015 |
| 021 | FOMC-PreDrift | M | 2 | C | double_stack | 0.6–0.9 | No | **YES** (FOMC T−1; mandatory close before announcement; ≈8/year) | No | LOCK-006, LOCK-014, LOCK-015 |
| 022 | MR-VannaSqueeze | MR | 3 | C | double_stack | 0.5–0.8 | **YES** (UW /stock/{ticker}/spot-exposures/strike: vanna_portfolio, dealer_gamma) | No | **YES** (252-event sample required) | LOCK-014, LOCK-015 |
| 023 | M-BreadthDiv | M | 2 | C | double_stack | 0.5–0.8 | No | No | No | LOCK-014, LOCK-015 |
| 024 | Rebal-Drift | A | 3 | C | double_stack | 0.5–0.8 | No | **YES** (SPX/NDX index addition; corporate action event) | **YES** (5+ years index history required) | LOCK-014, LOCK-015 |

---

## Detailed Notes by Strategy

### 014 — A-FlowPersist-5D (Bucket B, Tier 2, Triple-Stack)
- **UW-DEP**: `s_flow.repeat_sweep_count_5d` and `s_flow.premium_weighted_side` require UW flow endpoints (LOCK-011 gating).
- Alpha decays rapidly at 3–5 days; hard 5-day holding cap per LOCK-011.
- Triple-stack Tier 2 → `maximum_promotion: current_live` (eligible for live if all ship-rules pass).
- κ_shrinkage = 0.25 (pending calibration; no peer-reviewed literature for UW repeat_sweep_count_5d ≥ 3 signal specifically).
- **YAML:** `strategy_014_a_flowpersist_5d.yaml`

---

### 015 — ERN-Calendar-Crush (Bucket B, Tier 2, Triple-Stack)
- **EVENT**: pre-earnings; entry 1–2 weeks before announcement when implied earnings move / earnEffect > 1.10.
- MANDATORY close 1 day before earnings announcement (eliminates binary announcement risk).
- Triple-stack Tier 2 → `maximum_promotion: current_live` (eligible for live if all ship-rules pass).
- ORATS `impliedEarningsMove` and `earnEffect` are primary data sources (proprietary fields).
- **YAML:** `strategy_015_ern_calendar_crush.yaml`

---

### 016 — QB-OBExtreme-Fade (Bucket C, Tier 2, Double-Stack)
- No UW-dependency; no event trigger.
- L2 layer absent — adding S-IV put-skew gate would upgrade to triple-stack and improve Sharpe.
- Double-stack → `maximum_promotion: current_paper` (hard cap per LOCK-015).
- **YAML:** `strategy_016_qb_obextreme_fade.yaml`

---

### 017 — MR-SkewRevert (Bucket C, Tier 2, Double-Stack)
- **UW-DEP**: LOHB reversal signal (`reversal_signals.values`) and S-SKEW z-score (`put_skew_zscore`, LOCK-010).
- Requires daily delta-hedging (delta-neutral entry + daily rebalance).
- Double-stack → `maximum_promotion: current_paper` (hard cap per LOCK-015).
- **YAML:** `strategy_017_mr_skewrevert.yaml`

---

### 018 — DP-Block-B1 (Bucket C, Tier 2, Double-Stack)
- **UW-DEP**: `s_dp.block_size_usd` and `s_dp.block_print_level` from UW `/darkpool/{ticker}` endpoint.
- Block size scales m linearly up to $5M (no additional signal above $5M).
- L2 absent — adding S-IV check would upgrade to triple-stack.
- Double-stack → `maximum_promotion: current_paper` (hard cap per LOCK-015).
- **YAML:** `strategy_018_dp_block_b1.yaml`

---

### 019 — A195-Sweep-Dir (Bucket C, Tier 2, Double-Stack)
- **UW-DEP**: `s_flow.net_premium_195min` from UW `/stock/{ticker}/flow-alerts` endpoint.
- Single large-sweep alpha decays faster than repeat-sweep (half-life ≈ 2.3 days); hold ≤ 3 days.
- Double-stack → `maximum_promotion: current_paper` (hard cap per LOCK-015).
- **YAML:** `strategy_019_a195_sweep_dir.yaml`

---

### 020 — ERN-PostDrift (Bucket C, Tier 2, Double-Stack)
- **EVENT**: post-earnings; activates at t+1 after announcement; tied to earnings calendar.
- Universe restricted to large-cap (≥ $5B market cap) for reliable PEAD effect.
- Double-stack → `maximum_promotion: current_paper` (hard cap per LOCK-015).
- **YAML:** `strategy_020_ern_postdrift.yaml`

---

### 021 — FOMC-PreDrift (Bucket C, Tier 2, Double-Stack)
- **EVENT**: FOMC meeting T−1 (≈8 events/year per FOMC calendar).
- MANDATORY close before FOMC announcement; HMM calm-regime gate (LOCK-006) required.
- Pre-drift phenomenon per Lucca & Moench (2015): E[r_{T−1}] ≈ +0.49% per FOMC meeting day (1994–2011).
- Also requires LOCK-013 output (TS-VRP-Ratio-MR reference in memo p. 128).
- Double-stack → `maximum_promotion: current_paper` (hard cap per LOCK-015).
- **YAML:** `strategy_021_fomc_predrift.yaml`

---

### 022 — MR-VannaSqueeze (Bucket C, Tier 3, Double-Stack)
- **UW-DEP**: `s_gex.vanna_portfolio` and `s_gex.dealer_gamma` from UW `/stock/{ticker}/spot-exposures/strike`.
- **RESEARCH-ONLY**: rare event; insufficient sample (<252 events). No live promotion until AUC validated.
- No L1 confirmation yet specified in memo.
- Tier 3 hard cap → `maximum_promotion: current_paper` (cannot promote regardless of ship-rule outcome).
- **YAML:** `strategy_022_mr_vannasqueeze.yaml`

---

### 023 — M-BreadthDiv (Bucket C, Tier 2, Double-Stack)
- Negative standalone carry; value measured as portfolio-level Sharpe improvement (protection/hedging overlay).
- RSI sourced from UW `/stock/{sector_etf}/technicals` (L3-adjacent per memo notation).
- Double-stack → `maximum_promotion: current_paper` (hard cap per LOCK-015).
- **YAML:** `strategy_023_m_breadthdiv.yaml`

---

### 024 — Rebal-Drift (Bucket C, Tier 3, Double-Stack)
- **EVENT**: SPX/NDX index addition corporate action; 5–10 additions/quarter per index.
- **RESEARCH-ONLY**: very sparse sample; requires 5+ years of index history for reliable CPCV per AFML Ch. 7.
- Tier 3 hard cap → `maximum_promotion: current_paper` (cannot promote regardless of ship-rule outcome).
- **YAML:** `strategy_024_rebal_drift.yaml`

---

## Counts

| Category | Count |
|----------|-------|
| Bucket B (Tier 2, triple-stack) | 2 (014, 015) |
| Bucket C (Tier 2, double-stack) | 7 (016, 017, 018, 019, 020, 021, 023) |
| Bucket C (Tier 3, double-stack) | 2 (022, 024) |
| UW-dependent (blocking) | 5 (014, 017, 018, 019, 022) |
| Event-driven | 4 (015, 020, 021, 024) |
| Research-only (Tier 3 hard cap) | 2 (022, 024) |
| `maximum_promotion: current_live` eligible | 2 (014, 015 — Tier 2 triple-stack) |
| `maximum_promotion: current_paper` hard cap | 9 (016–024) |

---

## LOCK Reference Map

| LOCK | Strategies Affected | Description |
|------|--------------------|-----------------------------------------|
| LOCK-006 | 021 | HMM regime-switching model: calm-regime posterior probability gate (P(calm) > 0.60) |
| LOCK-010 | 017 | S-SKEW: put_skew_zscore derived feature definition; 252-day rolling normalization |
| LOCK-011 | 014 | S-FLOW-PERSIST: repeat_sweep_count_5d empirical basis; alpha decay half-life; 5-day holding cap |
| LOCK-013 | 021 (reference) | TS-VRP-Ratio-MR sub-feature nomination; required upstream by Strategy 012 (see Bucket B T1 summary) |
| LOCK-014 | 014–024 (all) | Triple-barrier labeling standards; CPCV path-IC ≥ 0.04 binding requirement |
| LOCK-015 | 014–024 (all) | Minimum CPCV history requirements; `current_paper` hard cap for double-stack and Tier-3; Tier-2 triple-stack eligible for `current_live` |

---

*Source: OptionsRR Strategy Research v2.0, Bucket B Tier 2 and Bucket C sections*  
*Memo path: `/home/user/workspace/OptionsRR_Strategy_Research_v2.0-2-1.pdf`*  
*YAML sources: `/home/user/workspace/charter_drafts/strategy_014_*.yaml` through `strategy_024_*.yaml`*
