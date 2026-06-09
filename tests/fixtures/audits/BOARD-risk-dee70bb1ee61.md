# Board review — risk

**Verdict:** CONCERNS

## Rationale

I'll review this promotion candidate. Let me start by flagging what's immediately visible in the metrics, then work through my risk checklist.

## Immediate red flags in the deterministic metrics

Before any correlation or slippage modeling, the reported metrics are **physically implausible** and demand explanation:

| Metric | Reported | Problem |
|---|---|---|
| `net_sharpe` | **101.38** | A post-cost Sharpe of 101 is not a tradable edge — it is a methodology artifact. No defined-risk vol-selling sleeve produces this. |
| `oos_net_sharpe` | **1287.33** | OOS Sharpe *higher than IS* and at 1287 is a flashing siren for label leakage, overlapping-sample inflation, or path-dependent sizing not being de-overlapped (AFML §4 — sample uniqueness / concurrency). |
| `dsr` / `oos_dsr` | **1.0000 / 1.0000** | DSR pinned exactly at 1.0 means the deflation is saturating, not discriminating. A real DSR is < 1 and reflects trials. This reads as a degenerate/short-circuited computation. |
| `min_btl_events` | **0.0000** | Backtest-length / minimum-events-for-Sharpe gate at zero — suggests the BTL check did not actually bind. |
| `n_events` | **7,435,260** | 7.4M "events" for a 25–45 DTE iron condor sleeve whose own falsifiable prediction is framed around "**≥25 instances**." That is a ~300,000× mismatch between the economic unit of the edge (per-entry condor) and the counting unit in the stats. This is almost certainly per-row/per-bar counting, which destroys sample independence and is exactly what inflates Sharpe to 1287. |

These are not risk-domain objections per se — they are AFML methodology objections — but per the merge gate I am instructed to return PASS only if AFML methodology, the recompute, **and** risk all clear. The metric profile here is consistent with **overlapping-label Sharpe inflation** (AFML §4.5 concurrency, §4.6 sequential bootstrap) and **non-independent event counting**. I cannot clear it.

## Risk checklist (what I *can* assess from the mechanism doc)

**1. Risk caps — PARTIAL / cannot confirm.** The mechanism specifies a sound per-trade structure (30Δ short / 16Δ wing, defined risk, STOP −200% credit, SCALE +50%, force-close 5 DTE). But the artifact gives me **no per-sleeve max position size, no Kelly multiplier, and no portfolio-level cap**. Manual §7 requires fractional-Kelly bounds and the ≤25% single-trade portfolio-risk cap to be in `config/sleeves/EDGE-01-ivfcst-revert-short.yaml`. Not shown. ✗ until the sleeve YAML is provided.

**2. Slippage — FAIL as presented.** A `net_sharpe` of 101 mathematically cannot survive a realistic short-condor cost model: 4-leg structure, two short legs at 30Δ, bid/ask + assignment/early-exercise drag, and the −200% stop forcing exits into widening spreads (you pay the worst slippage precisely when stopped). Manual §10 Phase 10 requires conservative slippage; a Sharpe this high means the stated cost drag is effectively frictionless or the events are mis-counted. **The slippage delta (stated − my model) cannot be reconciled** with the reported Sharpe. ✗

**3. Correlation to live sleeves — cannot compute.** No OOF prediction series was provided against `models/registry.yaml.current_live`. I cannot produce the pairwise correlation table. **Highest pairwise correlation: UNKNOWN.** Note the structural concern: this is a short-VRP sleeve; if any existing live sleeve is also short variance, the > 0.6 duplicate-exposure and aggregate-concentration risks are live. Cannot clear blind. ✗

**4. Regime conditioning — PARTIAL.** The mechanism explicitly carries the right killer risk (the >1.15 ratio is rich *because* the market anticipates an event the forecast underweights) and proposes EDGE-02 confirmation (`iv_pctile_1y` elevated, term structure **not** inverted) plus the −200% stop as adverse-selection screens. This is good economic hygiene. But it does **not** specify which of the 4 HMM regime states the sleeve may trade, nor its drift behavior (pause/shrink/continue) per manual §5. ✗ until specified.

**5. Drift response — not shown.** No Monitor Agent thresholds (CUSUM / Page-Hinkley / SPRT) and no Risk-Agent auto-pause wiring (manual §10 Phase 12) in the artifact. ✗

---

## VERDICT: **BLOCK** (Risk Reviewer → FAIL)

I cannot return PASS. I cannot override the deterministic ADVANCE gate, but my Board role gates the merge, and I am returning **FAIL**.

**Primary basis:** the metric profile (`net_sharpe=101`, `oos_net_sharpe=1287`, `dsr`/`oos_dsr` pinned at 1.0, `min_btl_events=0`, `n_events=7.4M` against an edge whose own prediction is stated in "≥25 instances") is the signature of **overlapping-label / per-bar Sharpe inflation and a non-binding deflation/BTL check** — AFML §4.5–4.6. A risk system cannot size off a Sharpe that is a counting artifact.

**Secondary basis:** no sleeve YAML (caps/Kelly/25% rule), no OOF series for correlation, no regime-state permission list, no drift thresholds, no auto-pause wiring.

### Required fixes before re-review
1. **De-overlap the events.** Count one P&L observation per condor entry, not per bar/row. Re-run with AFML sequential-bootstrap / sample-uniqueness weighting; expect `n_events` to collapse toward the hundreds–low-thousands and Sharpe to land in a plausible single-digit range.
2. **Re-derive DSR with the true trial count** so it is < 1 and actually deflates.
3. Provide `config/sleeves/EDGE-01-ivfcst-revert-short.yaml` with per-sleeve max size, fractional-Kelly multiplier (§7 bounds), stop/drawdown rules, and the ≤25% single-trade portfolio-risk cap.
4. Apply the conservative 4-leg short-condor slippage model (stop-exit drag included) and re-report post-cost Sharpe; stated cost must be ≥ my model.
5. Supply OOF predictions for the pairwise correlation table vs all `current_live` sleeves — confirm no pairwise > 0.6 and aggregate increase ≤ 5%, with explicit attention to any other short-variance sleeve.
6. Declare permitted HMM regime states + drift behavior (§5), and wire Monitor thresholds → Risk-Agent auto-pause (§10 Phase 12).

### Output discipline
- **Worktree path:** read-only board worktree (no source touched).
- **PR URL:** not provided in request — pending.
- **Verdict:** **FAIL / BLOCK**
- **Highest pairwise correlation vs live sleeves:** UNKNOWN — OOF series not provided (cannot clear).
- **Slippage delta (stated − my model):** cannot reconcile — reported Sharpe of 101 is inconsistent with any conservative short-condor cost model; treat as effectively negative/unverified.
- **Board report path:** `optionsr_logs/board_reports/EDGE-01-ivfcst-revert-short_current_paper_risk.md`

The economic thesis is genuinely well-constructed (clear loss-side, persistence-via-risk-transfer, falsifiable, adverse-selection caveat carried into validation). The *statistics* are not. Fix the event de-overlapping first — everything else is secondary to that.
