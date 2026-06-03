# PR-Sleeve-A-Trend-MetaLabel — REPORT (Strategy 006, Sleeve A)

**Date:** 2026-06-03
**Branch:** `feat/sleeve-A-trend-metalabel`
**Sleeve:** A (Strategy 006, A-CallSpread-Fire) — status remains `RESEARCH-RESTART`
**Verdict:** **FAIL** — neither H1 nor H2 clears the LOCK-025 advancement gate. The
trend-via-indicators thesis, expressed as a debit call vertical judged on
*modeled option P&L*, is **deprecated on this data**. The directional
option-expression sim (the one genuinely-new build) ships and is reusable.

> Judged on **modeled option P&L** (the new debit-vertical sim), never on the
> underlying price move — the trap that flattered Strategy 005's +1.16.

---

## 0. Pre-result spec correction (recorded before any gate result)

The literal pre-registered long side-model — `ready_aim_fire` FIRE_LONG
(`state == +3`) **AND** `ema_fib_stack.bull_aligned == 1` — is **empty**:

| Trigger (23 ETFs, 2021-01 → 2026-05) | events |
|---|---:|
| `FIRE_LONG ∧ bull_aligned` (literal pre-reg) | **0** |
| raw `FIRE_LONG` alone | 36 (~1.5/ticker) |
| `FIRE_LONG` then `bull_aligned` within 10 trading days | 0 |
| relaxed `state ≥ +2 ∧ bull_aligned` | 10 |

The two legs are **structurally mutually exclusive**: `FIRE_LONG` is a
Fisher-oversold *turn-up* (`major_buy` = recursive Fisher of the slow
stochastic rising from below −1.2 — a reversal/bottom-fishing signal, e.g. the
Oct-2022 low), while `bull_aligned` requires an *already-established*
`close > EMA8 > … > EMA89` stack. The oversold reversal precedes the stack
turning bull-aligned, so the conjunction never co-occurs (0 even at ±2 trading
days). This is independently reproduced (two separate computations).

**Operator-blessed correction (2026-06-03), reverting to the agreed v2
primary, N unchanged = 2, no further redefinition:**

- **Primary side-model = `ema_fib_stack.bull_aligned` alone**; **event = the
  bar where `bull_aligned` transitions False→True** (trend onset).
- `ready_aim_fire` and all other indicator sub-parts move to the **meta-labeler
  feature set** (they are features, not the trigger).

This is a pre-result spec correction, not iterate-until-pass: it was made
before any H1/H2 gate metric was computed, and the declared trial budget is
unchanged (N = 2; H1, H2).

---

## 1. Frozen design (as run)

| Parameter | Value |
|---|---|
| Universe | 23 pilot ETFs (`PILOT_UNIVERSE_23`) |
| Side-model (primary) | `ema_fib_stack.bull_aligned` onset (long only) |
| Option structure | debit **call vertical**, long ~0.50Δ / short ~0.30Δ, **DTE 18–28** |
| Entry | onset date close; debit = `long_call_ask − short_call_bid` |
| Exit | **triple-barrier** outcome on the underlying (`pt=1.25, sl=1.0, vert=20`, `vol = close.pct_change().ewm(span=100).std()` = the frozen `ewma_100`); settled **off the exit-date chain** (sell long bid / buy short ask), or intrinsic at expiry |
| CV | `PurgedCPCV(n_splits=6, test_groups=2, embargo_pct=0.01)` |
| Meta-labeler | XGBoost **binary** take/pass (S_FLOW_meta hyperparams; `binary:logistic`) |
| Meta-label | option-PnL **win** = `net_pnl > 0` |
| Trial budget | **N = 2** (H1, H2); DSR/minBTL deflate at N=2 |
| Costs | `config/costs.yaml` per leg per side (commission+exchange+clearing+ tier half-spread + sell-side reg fees) |

**Signal sets (the pre-registered hypotheses):**
- **H0 (control, not promotable):** raw bull-onset side-model, take every event.
- **H1:** meta-labeler over **[94 indicator sub-parts + 7 S-IV features]**.
- **H2:** H1 **+ 6 self-computed GEX features** (Task 1b backfill).

**S-IV scope (data reality):** 7 of 10 S-IV features are computable from the
local ORATS cache for all 23 ETFs — f1 `d_cvol_z`, f2 `d_pvol_z`, f3
`volspread`, f4 `volspread_chg`, f5a `term_slope_30_90`, f5b `iv_rank_1y`,
f5e `contango_signed`. Omitted: **f5** smirk (cache strikes lack IV/Δ
columns), **f5c** vrp_30d (`orHv30d` absent), **f5d** earn_effect_norm
(structurally 0 for index ETFs). The charter's L3 S-FLOW layer is **out of
scope** — Unusual Whales has no usable history (a forward-only future track).

---

## 2. Event set + option sim

- bull_aligned-onset events (23 ETFs, after horizon-edge drop): **1,341**.
- Priced by the directional sim: **1,303** (38 skipped: 32 no-eligible-expiry,
  6 missing-chain).
- Settlement: **1,291 off-chain mark-to-market** + 12 intrinsic-at-expiry.
  Triple-barrier exits are fast (hold median **5**, max 29 calendar days) so
  nearly every spread is closed *before* the 18–28 DTE expiry — off-chain MTM
  (real option marks at exit), not intrinsic, is the dominant settlement.
  Off-chain marks required pulling exit-date chains at DTE band [1,30] so the
  original expiry (1–27 DTE remaining at exit) is present.

---

## 3. Verdict matrix

| | n events | n taken | win% (all → taken) | mean ret/​debit (taken) | AUC | path-IC | post-cost Sharpe | DSR (N) | minBTL req. | gate |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|:--:|
| **H0** (raw, take-all) | 1303 | 1303 | 34.2% | −0.286 | — | — | **−9.83** | ~0 (N=1) | 0 d | **FAIL** |
| **H1** (ind + S-IV) | 1303 | 146 | 34.2% → **53.4%** | −0.074 | **0.656** | 0.289 | **−0.81** | 0.008 (N=2) | 68 d | **FAIL** |
| **H2** (+ GEX) | 1303 | 153 | 34.2% → 51.6% | −0.073 | 0.653 | 0.284 | **−0.83** | 0.007 (N=2) | 68 d | **FAIL** |

LOCK-025 hurdles: AUC ≥ 0.55 · path-IC ≥ 0.04 (informational per D4) · DSR > 0.95 · post-cost Sharpe ≥ 1.0 · history ≥ max(252, minBTL) days. History = **1,814 days** (clears 252 + minBTL 68 d).

**The lift over H0 is real but insufficient.** The meta-labeler has genuine
ranking skill — H1 lifts the win rate **34.2% → 53.4%**, mean ret-on-debit
**−0.286 → −0.074**, AUC **0.656** (> 0.55), path-IC **0.289** (> 0.04). But
the *selected* subset is still **net-negative post-cost** (Sharpe −0.81), so
DSR ≈ 0 and the gate's economic hurdles (Sharpe, DSR) fail. minBTL is **not**
the binding constraint (N=2 needs only 68 days vs 1,814 available) — the
economics are. AUC and path-IC pass; **DSR and Sharpe fail.** This is a
"skill-without-profitability" failure.

**GEX adds nothing** (H2 ≈ H1; `gex_pc_ratio` ranks mid-table but does not
move the verdict). Top meta-labeler features (MDA): `ready_aim_fire__matr`,
`b3_ensemble` trend-z-scores (lookbacks 120/20/40), `ready_aim_fire__minus_di`,
`siv_f3_volspread`.

---

## 4. Diagnosis — why it fails

The bull_aligned-onset *underlying* edge does not survive translation into a
**debit call vertical**:

1. **Theta + spread bleed on fast exits.** Triple-barrier exits land in ~5 days
   (median). A debit vertical entered at ~0.50/0.30Δ pays a 4-leg crossed
   bid/ask (entry + off-chain exit) plus theta; a +1.25σ underlying pt-touch
   over 5 days often does not move the spread enough to clear costs, while
   sl-touches realise near-full debit losses. Net: 34% raw win rate, mean
   −0.29 ret-on-debit.
2. **The meta-labeler can rank but not rescue.** AUC 0.656 shows the feature
   set separates option-winners from losers, but the *best* 11% of onsets
   (taken) still average −0.07 ret-on-debit — the structural cost drag exceeds
   the rankable edge.
3. **Signal layer is thin without UW flow.** Only S-IV (+GEX) are historically
   available; the charter's S-FLOW persistence layer (the intended L3 edge)
   has no history. The diagnosis that "the signal layer is too thin without
   Unusual Whales" stands.

---

## 5. §9 Next action (outcome: FAIL → honest deprecation)

- **Deprecate** the trend-via-indicators thesis *as a 18–28 DTE debit call
  vertical judged on option P&L* on this data. Strategy 006 stays
  `RESEARCH-RESTART`; no advancement, no registry/charter mutation, no LOCK
  required (a passing campaign would have needed a separate Board-reviewed LOCK
  PR; this one fails).
- The reusable **directional debit-vertical sim** (`sleeves/A/debit_vertical_sim.py`,
  15 unit tests) is the durable deliverable — any future directional sleeve
  (A2 bearish, B1) can reuse it.
- **Candidate next trials (each a separate, freshly pre-registered PR, new N):**
  1. **Forward-UW-capture track** — begin capturing S-FLOW/S-NETP forward so
     the charter's L3 layer becomes testable (the diagnosis's primary lever).
  2. **Structure change** — a longer-held or different option expression
     (the fast triple-barrier exit is hostile to debit verticals); or test the
     **A2 bearish mirror** (FIRE_SHORT fires 439× vs 36 long) as its own trial.
  3. **Different family** — the bull_aligned onset edge may simply not monetise
     as a long premium-debit structure after costs.

---

## 6. Reproduction

```
PYTHONPATH=src .venv/bin/python scripts/sleeve_A/build_events.py      # event panel (cache-only)
PYTHONPATH=src .venv/bin/python scripts/sleeve_A/prewarm_chains.py    # ORATS dte[1,30] chains for event dates
PYTHONPATH=src .venv/bin/python scripts/sleeve_A/backfill_gex.py      # Task 1b: GEX on event dates
PYTHONPATH=src .venv/bin/python scripts/sleeve_A/run_campaign.py --with-h2
```

Artifacts (this directory): `events_panel.parquet` (1,341 events), `sim_pnl.parquet`
(1,303 priced), `sim_skips.parquet`, `gex_features.parquet` (1,251 GEX rows),
`campaign_results.json` (the verdict matrix).

CV caveat (recorded): `PurgedCPCV` purges positionally with a fixed-fraction
embargo (events sorted chronologically pooled across tickers); cross-ticker
label concurrency is not t1-purged — a known limitation of the shared splitter.
Two ORATS GEX days carried garbage open-interest (|gex| ~ 1e222); those are
nulled (treated as missing) by the meta-labeler's float32-overflow guard.

---

## Data-correction re-certification addendum (split-adjusted, 2026-06-03)

Re-run with the **identical pre-registered design** on **split-adjusted** OHLCV (`optionsr.data.adjusted.load_adjusted_ohlcv`; six 2:1 splits in `config/corporate_actions.yaml`). **Data correction of an already-run analysis — not a new trial; N is unchanged (still H1, H2).** Indicator features and the onset/triple-barrier event panel use the adjusted series; the option sim keeps **raw** spot against raw contemporaneous chains (no onset hold spans a split ex-date). The two garbage GEX days are now fixed **at source** (`orats_gex_real.py` drops strikes with `|gamma·OI| > 1e12`) — XLP 2024-02-12 and XLI 2024-07-22 recompute to sane values (≈ +2.9e7 / −6.7e7) instead of ~1e222. Onset events 1,341 → 1,376; priced 1,303 → 1,338 (6 skipped on missing chains, 32 on no-eligible-expiry).

| Hyp | metric | RAW | ADJUSTED | gate |
|---|---|---:|---:|:--:|
| H0 | post-cost Sharpe | −9.83 | −10.07 | FAIL |
| H1 | n taken | 146 | 134 | |
| H1 | win% (taken) | 53.4% | 50.8% | |
| H1 | AUC | 0.656 | 0.625 | |
| H1 | path-IC | 0.289 | 0.245 | |
| H1 | post-cost Sharpe | −0.81 | −0.67 | |
| H1 | DSR (N=2) | 0.008 | 0.020 | **FAIL** |
| H2 | AUC | 0.653 | 0.632 | |
| H2 | post-cost Sharpe | −0.83 | −1.08 | |
| H2 | DSR (N=2) | 0.007 | 0.001 | **FAIL** |

**Verdict stands — FAIL.** Neither H1 nor H2 clears the LOCK-025 gate (both `lock025_pass=False`). The meta-labeler still has genuine ranking skill (AUC 0.625 > 0.55, path-IC 0.245 > 0.04, win-rate lift 33.8% → 50.8%) but the selected subset is still net-negative post-cost, DSR ≈ 0; GEX still adds nothing (H2 ≈ H1). The debit-vertical structure still bleeds on fast triple-barrier exits. Companion: `optionsr_logs/decisions/SLEEVE_A_DATA_CORRECTION_RERUN_2026-06-03.md`.
