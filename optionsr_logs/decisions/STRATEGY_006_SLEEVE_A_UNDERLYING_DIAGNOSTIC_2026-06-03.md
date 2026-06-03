# STRATEGY_006 — Sleeve A underlying diagnostic (note) — failure localizes to option structure

**Date:** 2026-06-03
**Type:** DIAGNOSTIC note — **advances nothing, mutates no charter/registry, writes no LOCK, N unchanged.** Strategy 006 stays `RESEARCH-RESTART` / deprecated-on-data per `STRATEGY_006_SLEEVE_A_TREND_2026-06-03.md`. A delta-1 ETF measurement is not an options sleeve; no gate "pass" here is an advancement.
**Full evidence:** `optionsr_logs/sleeve_A_trend_metalabel/REPORT_underlying_diagnostic.md` + `underlying_diagnostic_results.json`.

## Question

Did the Strategy-006 H1 FAIL (AUC 0.656, but option Sharpe −0.81) come from the **signal** or the **option structure**? Pre-registered: re-run the exact 006 primary/features/meta-labeler but measure on the **frictionless underlying** (delta-1), 4 bps round-trip (frozen), reads (A) to triple-barrier exit and (B) to the vert=20 barrier, plus a take-all control (U0).

## Finding (1,341 events, net 4 bps)

- **U0 take-all underlying:** Sharpe **0.98**, DSR **0.986** (N=1), median **+0.92%** / ~5-day hold, 51.2% win, +skew → **the raw signal has real directional edge on the underlying.**
- **006 as a debit vertical (same events):** Sharpe **−0.81** → the option structure (theta + 4-leg spread on ~5-day exits) destroys that edge.
- **Read A (meta-labeler re-trained on underlying-win):** OOS AUC **0.458** (< 0.5), Sharpe 0.017 → the 006 meta-labeler ranks the **option payoff**, not direction; it does not transfer and actively hurts a directional read.
- **Read B (same taken events, 20-bar horizon):** Sharpe −0.89, skew −1.81 → the longer horizon is worse; the short triple-barrier exit is appropriate (no horizon-mismatch).

## Verdict + fork

**Right signal, wrong instrument** (decision-tree branch 1, measured via U0), with the caveat that the 006 AUC was option-payoff ranking, not direction. The "AUC was a mirage / no edge on any instrument" hypothesis is **rejected** (U0 DSR 0.986). 

**Next move — a separate, freshly pre-registered trial (new N):** express the bull_aligned-onset signal through a **cheaper, lower-theta directional instrument** (delta-1 ETF/future or a single-leg / longer-DTE call) and **drop the option-payoff meta-labeler** (take-all ≈0.98; or build a direction-trained selector). Cost/structure — not signal discovery — is the binding lever (underlying edge is real but ~0.98, just under the 1.0 ship hurdle).

## Cross-references

- 006 campaign decision record: `STRATEGY_006_SLEEVE_A_TREND_2026-06-03.md`
- Handoff: `optionsr_logs/handoffs/PR-Sleeve-A-Underlying-Diagnostic_Lead_prompt.md`
- Gate: LOCK-025 (continuity metrics only; not an advancement)
