# Bucket D & E Strategy Summary
## Strategies 025–030 | OptionsRR Strategy Research v2.0

---

## Why These Strategies Do NOT Use the Standard AFML Gate

The standard AFML four-metric gate (LOCK-018) requires all four of the following to pass before promotion:

1. **DSR > 0.95** (Deflated Sharpe Ratio)
2. **AUC ≥ 0.55** (meta-labeler classification accuracy)
3. **Path-IC ≥ 0.04** (triple-barrier information coefficient, purged CPCV)
4. **Max-DD / √252 ≤ threshold** (drawdown normalization)

Bucket D and Bucket E strategies are **structurally exempt** from LOCK-018 for different reasons:

### Bucket D (Strategies 025–027) — Benchmark / Feeder Signals

Bucket D strategies are **intentionally expected to fail** the ship-rule gate. They exist for two purposes only:
- **Attribution isolation**: measure each layer's standalone edge (L1, L2, L3 independently)
- **Feature feeding**: their output scores (L1_score, L2_score, L3_score) are fed into the meta-labeler feature store for higher-stack strategies

The memo states explicitly (p. 47): *"Single-layer strategies CANNOT be promoted to current_live. Maximum status: current_paper."* (LOCK-015). Their path-IC values of 0.01–0.03 and DSR values well below 0.95 are **diagnostic outputs**, not gate failures. A separate lightweight gate record (distinct from LOCK-018) is required before wiring into the feature store.

### Bucket E (Strategies 028–030) — Cross-Asset / Macro Overlays

Bucket E strategies operate at the **portfolio/regime level**, not the per-name level. They are **path-IC exempt** per `ship_rule.yaml` for the following reason: IC for an overlay is not a per-name entry signal IC but a portfolio-level hedge or governance effectiveness metric (e.g., `IC_hedge = Corr(hedge_P&L, −R_portfolio)` for strategy 028; `IC_pause = Corr(pause_signal, −D_sleeve_drawdown_5d)` for strategy 029). These require a separate governance decision record. Regime Agent (LOCK-006) validation is mandatory for all M-sleeve activations.

---

## Strategy Inventory

### Bucket D — Single-Layer Benchmark / Feeder Signals

| Field | Strategy 025 | Strategy 026 | Strategy 027 |
|---|---|---|---|
| **ID** | strategy_025_l1_momentum_baseline | strategy_026_l2_vrp_baseline | strategy_027_l3_flow_baseline |
| **Name** | L1-Momentum-Baseline | L2-VRP-Baseline | L3-Flow-Baseline |
| **Bucket** | D | D | D |
| **Layers** | L1 only | L2 only | L3 only |
| **Sleeve** | A (paper only) | D (paper only) | A (paper only) |
| **Purpose** | L1 baseline — feeds L1_score in confluence model | L2 baseline — feeds L2_score in confluence model | L3 baseline — feeds L3_score in confluence model |
| **Expected Sharpe** | 0.3–0.6 (fails DSR) | 0.4–0.7 (fails DSR) | 0.3–0.6 (fails AUC) |
| **Max Promotion** | current_paper | current_paper | current_paper |
| **is_alpha_strategy** | false | false | false |
| **benchmark_only** | true | true | true |

---

### Bucket E — Cross-Asset / Macro Overlay Strategies (M Sleeve)

| Field | Strategy 028 | Strategy 029 | Strategy 030 |
|---|---|---|---|
| **ID** | strategy_028_m_tailhedge_vix | strategy_029_m_regimepause_d | strategy_030_m_congress_sectorrotate |
| **Name** | M-TailHedge-VIX | M-RegimePause-D | M-Congress-SectorRotate |
| **Bucket** | E | E | E |
| **Layers** | L2 + L3 (portfolio-level) | L2 + L3 (portfolio-level) | L4 + L3 (portfolio-level) |
| **Sleeve** | M | M (controls D + MR) | M |
| **Purpose** | Portfolio risk overlay | Portfolio risk overlay | Sector rotation governance |
| **Expected Sharpe** | N/A (negative standalone carry: −0.3 to −0.8; measured as drawdown reduction) | N/A (governance gate; benefit = D-sleeve DSR improvement ≈0.80 → ≈0.95 in vol-spike years) | 0.8–1.5 (when congress clustering is strong; Ziobrowski et al. 2004) |
| **Max Promotion** | current_live (governance) | current_live (governance) | current_live (governance) |
| **is_alpha_strategy** | false | false | false |
| **is_governance_required** | true | true | true |
| **path_ic_exempt** | true | true | true |

---

## Detailed Notes Per Strategy

### 025 — L1-Momentum-Baseline (Bucket D)

- **Side rule**: `ema_fib_stack.state == 'bull'` AND `ready_aim_fire.values == 3` (FIRE_LONG) — no L2/L3/L4 filters.
- **L1_score formula**: `(1/8) · (raf_norm + su_norm + efs_norm + hlp_norm + txb_norm + mc_norm + rs_norm + b3_norm)` — all sub-parts normalized to [−1,+1].
- **Why NOT standard gate**: Single-layer strategies structurally fail the AFML gate (DSR ≈ 0.36, path-IC 0.01–0.03). Gate failure is expected and diagnostic. LOCK-015 prohibits current_live promotion. A lightweight separate gate record is required before wiring L1_score into the feature store.
- **Edge reference**: Jegadeesh & Titman (1993) gross Sharpe ≈ 0.5–0.8; SR attenuation from options costs ≈ 0.22; DSR correction (skew) ≈ 0.55 × 0.65 ≈ 0.36.

---

### 026 — L2-VRP-Baseline (Bucket D)

- **Side rule**: `iv30d / orFcst20d > 1.15` only — no L1/L3/L4 filters.
- **L2_score formula**: `clip((iv30d/orFcst20d − 1.0) / 0.30, −1, +1)`. Entry threshold 1.15 = upper quartile of VRP richness.
- **VRP identity**: `VRP = E_Q[σ²] − E_P[σ²] ≈ iv30d² − orFcst20d²`.
- **Why NOT standard gate**: Single-layer; DSR ≈ 0.26 (well below 0.95 gate). Demonstrates the need for at minimum a double-stack upgrade. Retained for L2 attribution isolation (feeds L2_score into meta-labeler feature store). LOCK-015 prohibits current_live. Separate lightweight gate record required.
- **Edge reference**: Fallon, Park & Yu (2015) gross SR ≈ 0.6; net SR ≈ 0.37; DSR ≈ 0.26 after skew correction.

---

### 027 — L3-Flow-Baseline (Bucket D)

- **Side rule**: `s_flow.premium_weighted_side > 0.30` only — no L1/L2/L4 filters.
- **L3_score formula**: `clip(s_flow.premium_weighted_side, −1, +1)`. Threshold 0.30 = net bullish premium ≥ 65% of total.
- **Why NOT standard gate**: Single-layer; AUC_L3_alone ≈ 0.51–0.54 (below 0.55 gate); DSR ≈ 0.15; path-IC 0.01–0.02. False sweep rate degrades signal in isolation. Retained as L3 benchmark feeding L3_score into meta-labeler. LOCK-015 prohibits current_live. Separate lightweight gate record required.
- **Edge reference**: r/algotrading (2026) 30-day backtest; gross SR ≈ 0.3–0.6; post-cost SR_net ≈ 0.23.

---

### 028 — M-TailHedge-VIX (Bucket E)

- **Activation**: HMM crisis posterior P(crisis) > 0.60 AND `atmIv30d_VIX / atmIv60d_VIX > 1.10` (inverted VIX term structure) AND `s_netp.net_prem_ticks_5d < −0.30` for ≥3 consecutive sessions.
- **Trade**: Buy SPX put spread or VIX calls. Sized at 3–8% of NAV.
- **Sizing**: `z = 0.65·z_L3_crisis + 0.35·z_L2_VIX`; w* per Roncalli (2023) optimal hedge weight formula.
- **Why NOT standard gate**: Portfolio-level overlay; path-IC exempt. IC is assessed as `IC_hedge = Corr(hedge_P&L, −R_portfolio)`; target ≤ −0.15. Standalone Sharpe is negative by design (theta decay in calm regimes). Benefit is drawdown reduction, not standalone return. Requires separate governance decision record; LOCK-006 Regime Agent validation mandatory.

---

### 029 — M-RegimePause-D (Bucket E)

- **Pause trigger** (OR logic): `P_HMM(high_vol) > 0.65` OR `net_prem_ticks_5d < −0.30 for ≥5 sessions`.
- **Action on trigger**: Immediately close all D and MR sleeve entries at market on open. No new positions until resume.
- **Resume condition**: `P_HMM(calm) > 0.70` AND `net_prem_ticks_5d > −0.10 for ≥3 sessions`.
- **VIX hedge during pause**: Inherited from Strategy 028 (M-TailHedge-VIX).
- **Why NOT standard gate**: This is a **risk governance gate, not an alpha signal**. Standalone return is not the relevant metric. IC assessed at D-sleeve level: `IC_pause = Corr(pause_signal, −D_sleeve_drawdown_5d)`; target ≤ −0.10. Benefits: improves D-sleeve DSR from ≈0.80 to ≈0.95 in vol-spike years. Path-IC exempt (portfolio-level IC). Separate governance decision record required; LOCK-006 mandatory.

---

### 030 — M-Congress-SectorRotate (Bucket E)

- **Trigger**: ≥2 congress members from same committee purchase same sector ETF within 30 days (L4) AND sector `net_prem_ticks_5d > 0` for ≥5 days (L3) AND `P_HMM(calm) > 0.60` (macro regime gate).
- **Trade**: Buy calls on the sector ETF (30–60 DTE holding window).
- **Sizing**: `z = 0.20·z_L2_regime + 0.30·z_L3_sector_tide + 0.50·z_L4_cluster`; chair signals get z_L4 × 1.5 boost; cap ≤ 0.40% NAV per sector ETF; max 3 concurrent overlays.
- **Seniority scaling**: `s_sm.congress_member_seniority_score`; chair ≈ 3.5, member ≈ 2.0.
- **Why NOT standard gate**: Portfolio-level / event-driven overlay; path-IC exempt at per-name level. Path-IC ≥ 0.04 IS evaluated via triple-barrier at congress-cluster event level (vert = 30). AUC ≥ 0.55 is binding (small-sample constraint). Events are sparse (15–25/year across 11 sector ETFs); minimum 5-year history for reliable CPCV. Requires separate governance decision record; LOCK-006 mandatory.
- **Edge reference**: Ziobrowski et al. (2004) sector-level alpha ≈ 8–12%/yr; lag decay ≈ 20% from 2-day filing window.

---

## LOCK Dependencies Summary

| Strategy | LOCK-006 | LOCK-011 | LOCK-015 |
|---|:---:|:---:|:---:|
| 025 L1-Momentum-Baseline | — | — | ✓ |
| 026 L2-VRP-Baseline | — | — | ✓ |
| 027 L3-Flow-Baseline | — | ✓ (diagnostic) | ✓ |
| 028 M-TailHedge-VIX | ✓ | — | — |
| 029 M-RegimePause-D | ✓ | — | — |
| 030 M-Congress-SectorRotate | ✓ | — | — |

**LOCK-006**: HMM Regime Agent (mandatory for all M-sleeve activations)
**LOCK-011**: S-FLOW-PERSIST (`repeat_sweep_count_5d`) — diagnostic reference for 027
**LOCK-015**: Single-layer cap at current_paper (no current_live for Bucket D)

---

*Source: OptionsRR Strategy Research v2.0, pp. 47–54 (`/home/user/workspace/OptionsRR_Strategy_Research_v2.0-2-1.pdf`)*
