# STRATEGY_006 — Sleeve A trend meta-label campaign — pre-registration + outcome (FAIL / deprecate-on-data)

**Date:** 2026-06-03
**Sleeve:** A (Strategy 006, A-CallSpread-Fire)
**Charter:** `feature_registry/strategy_charter/strategy_006_a_callspread_fire.yaml` (immutable, LOCK-023 — **not** amended here)
**Status after this record:** `RESEARCH-RESTART` (unchanged; no advancement)
**Origin:** PR-Sleeve-A-Trend-MetaLabel Lead handoff + Cowork M-A4 diagnosis + universe/data audit (2026-06-03)
**Full evidence:** `optionsr_logs/sleeve_A_trend_metalabel/REPORT.md` + `campaign_results.json`

This is a **decision record for a research campaign**, not a LOCK. The campaign
**failed** the advancement gate, so no charter/registry mutation and no LOCK-NN
is created. A *passing* campaign would have required a separate
Group-C-Board-reviewed advancement LOCK PR.

---

## Pre-registration (frozen before any gate result)

Controlled test of whether adding an AFML meta-labeler + the historically-
available signal layer (S-IV, self-computed GEX) turns the Sleeve-A trend
side-model into a strategy that clears the LOCK-025 advancement gate, **judged
on modeled option P&L** (a new directional debit-vertical sim), never on the
underlying price.

- **Universe (frozen):** 23 pilot ETFs (`PILOT_UNIVERSE_23`).
- **Option structure (frozen):** debit call vertical, long ~0.50Δ / short ~0.30Δ, DTE band 18–28.
- **Labels (frozen):** triple-barrier `pt=1.25, sl=1.0, vert=20`, `vol = ewma_100` (`close.pct_change().ewm(span=100).std()`); exit = triple-barrier outcome.
- **CV (frozen):** `PurgedCPCV(6, 2, 0.01)`.
- **Meta-labeler (frozen):** XGBoost binary take/pass over the feature set (S_FLOW_meta hyperparameters; `binary:logistic` because the meta-label is the binary option-PnL win).
- **Trial budget (frozen):** **N = 2** promotable hypotheses (H1, H2). DSR/minBTL deflate at N=2. No iterate-until-pass.
- **Success criterion (frozen):** H1 or H2 clears the full LOCK-025 gate (AUC ≥ 0.55, path-IC ≥ 0.04 / its D4 demotion, DSR > 0.95, post-cost Sharpe ≥ 1.0, history ≥ max(252, minBTL)) **and** shows a clear lift over the H0 baseline.

### Pre-result spec correction (operator-blessed 2026-06-03; N unchanged)

The *literal* pre-registered long trigger — `ready_aim_fire FIRE_LONG (==+3)`
**AND** `ema_fib_stack.bull_aligned` — produces **0 events** across all 23 ETFs
over 5.4 years (raw FIRE_LONG = 36). The two legs are **structurally mutually
exclusive** (FIRE_LONG is a Fisher-oversold turn-up; `bull_aligned` is an
already-established ascending EMA stack). This degeneracy was surfaced to the
operator **before any gate metric was computed**; the operator approved
reverting to the **agreed v2 primary**:

- **Primary side-model = `ema_fib_stack.bull_aligned` ONSET** (False→True transition; trend onset). Long only.
- `ready_aim_fire` + all other indicator sub-parts → **meta-labeler features**.

N is unchanged (= 2). This is a pre-result correction reverting to the v2
spec, **not** a post-hoc search — the exact behaviour LOCK-025's minBTL/DSR
exist to punish was avoided (the trial budget and the corrected definition
were both frozen before peeking).

---

## Outcome — FAIL

1,341 onset events → 1,303 priced by the directional sim (off-chain
mark-to-market dominant; hold median 5 calendar days).

| Hyp | n | taken | win% all→taken | AUC | post-cost Sharpe | DSR (N=2) | gate |
|---|---:|---:|---|---:|---:|---:|:--:|
| H0 (raw, take-all) | 1303 | 1303 | 34.2% | — | −9.83 | ~0 | FAIL |
| H1 (94 indicators + 7 S-IV) | 1303 | 146 | 34.2% → **53.4%** | **0.656** | −0.81 | 0.008 | FAIL |
| H2 (+ 6 GEX) | 1303 | 153 | 34.2% → 51.6% | 0.653 | −0.83 | 0.007 | FAIL |

**Neither H1 nor H2 clears the gate.** The meta-labeler has **genuine ranking
skill** (AUC 0.656 > 0.55, path-IC 0.289 > 0.04, win-rate lift 34%→53%) — a
clear lift over H0 — but the *selected* subset is still **net-negative
post-cost** (Sharpe −0.81), so DSR ≈ 0. minBTL(N=2, SR\*=1.0) ≈ 68 days is
**not** the binding constraint (1,814 days available); the **economics** are.
The trend-onset edge does not survive translation into a 18–28 DTE debit call
vertical: theta + 4-leg crossed bid/ask on ~5-day triple-barrier exits exceed
the rankable edge. GEX adds nothing.

---

## §9 Next action

- **Deprecate the trend-via-indicators thesis** *as a 18–28 DTE debit call
  vertical judged on option P&L* **on this data**. Strategy 006 stays
  `RESEARCH-RESTART`.
- The diagnosis stands: **the historically-available signal layer is too thin
  without Unusual Whales flow**, and the **debit-vertical structure bleeds on
  fast triple-barrier exits**.
- Each of the following is a **separate, freshly pre-registered** trial (new N):
  1. **Forward-UW-capture track** — capture S-FLOW/S-NETP forward so the
     charter's L3 layer becomes testable (primary lever).
  2. **Structure change** — longer-held / different option expression; or the
     **A2 bearish mirror** (FIRE_SHORT fires 439× vs 36 long) as its own trial.
  3. **Different family** — the bull_aligned-onset edge may not monetise as a
     long premium-debit structure after costs.
- Durable artifact: the **directional debit-vertical sim**
  (`src/optionsr/sleeves/A/debit_vertical_sim.py`, 15 unit tests) — the one
  genuinely-new build; reusable by any future directional sleeve.

---

## Cross-references

- Handoff: `optionsr_logs/handoffs/PR-Sleeve-A-Trend-MetaLabel_Lead_prompt.md`
- Gate: LOCK-025 (`LOCK-025_phase0_gate_hardening.md`) — σ_SR-fixed DSR + minBTL guard
- Charter (immutable): `feature_registry/strategy_charter/strategy_006_a_callspread_fire.yaml`
- Indicator catalog §3.4 (native triggers as side-models)
- Companion: `ROBUST_AND_PROFITABLE_PLAN_2026-05-29.md`
