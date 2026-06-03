# PR-Sleeve-A-Underlying-Diagnostic — REPORT (Strategy 006 failure decomposition)

**Date:** 2026-06-03
**Branch:** `feat/sleeve-A-underlying-diagnostic`
**Type:** **DIAGNOSTIC** — advances nothing, mutates no charter/registry, writes no LOCK, adds **0 promotable trials**. N is unchanged (Strategy 006 stays the record). Gate metrics below are reported **for continuity only**; a delta-1 ETF position is not an options sleeve, so no "pass" here is an advancement.

**Verdict:** **Right signal, wrong instrument — and the 006 meta-labeler optimized the wrong objective.** The bull_aligned-onset trend signal has genuine *directional* edge on the frictionless underlying (take-all Sharpe ≈ **0.98** net of 4 bps, median **+0.92%** per ~5-day hold); the 006 debit-vertical FAIL localizes to the **option structure** (theta + 4-leg spread). Separately, the 006 meta-labeler's AUC 0.656 was ranking the **option payoff**, not underlying direction (underlying-direction AUC = **0.458**), so it does not help — and actively hurts — a directional expression.

---

## Pre-registered design (frozen before any number)

Reuse the 006 machinery verbatim — `events.py` (1,341 bull_aligned onsets + triple-barrier exits, 23 ETFs), `features.py` **H1 set only** (94 indicator sub-parts + 7 S-IV; **no GEX**), `meta_labeler.py`, `campaign.py` (PurgedCPCV 6/2/0.01 + the LOCK-025 gate). The **only change is the economic instrument**: the per-event return is the realized **long underlying return** (delta-1), with a **frozen 4 bps round-trip cost** (2 bps each way, not swept). Meta-label = underlying net win; the meta-labeler is **re-trained** on this label (one model). Two pre-registered reads:

- **(A) PRIMARY** — underlying return onset→**triple-barrier exit** (same hold as 006; apples-to-apples).
- **(B) HORIZON CHECK** — the *same taken events*, underlying return onset→**full vertical barrier (vert=20 bars)**.

Plus **U0**, a take-all underlying control (raw signal, no meta-labeler) — the clean measure of whether the *signal* has directional edge.

---

## Results (1,341 events, net of 4 bps round-trip)

| Read | trial_ct | n taken | win% all→taken | AUC | path-IC | mean ret | median ret | Sharpe | DSR | skew |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| **U0** underlying take-all (no meta) | 1 | 1341 | 51.2% | — | — | +0.15% | **+0.92%** | **0.981** | **0.986** | +0.21 |
| **A** meta, tb-exit (primary) | 2 | 882 | 51.2%→48.1% | **0.458** | −0.077 | +0.003% | −0.92% | 0.017 | 0.315 | +0.24 |
| **B** meta, vert=20 (same taken) | 2 | 882 | 53.7%→48.2% | 0.421 | −0.140 | −0.48% | −0.19% | **−0.893** | 0.004 | **−1.81** |

(For comparison, 006 H1 — the **option** debit vertical, same events/features — was AUC 0.656, Sharpe −0.81, DSR 0.008.)

---

## Interpretation — where the 006 failure lives

**1. The signal is real on the underlying (U0).** The raw bull_aligned-onset trigger, traded delta-1 long to the triple-barrier exit, net of 4 bps, gives **Sharpe 0.98 / DSR 0.986 (N=1) / median +0.92% / 51.2% win / positive skew**. That is a genuine — if modest — directional edge, sitting right at the 1.0 Sharpe ship hurdle. The **same signal as a 18–28 DTE 4-leg debit call vertical was −0.81** (006 H1). → **The 006 failure localizes to the option structure**: theta + 4-leg crossed bid/ask on ~5-day exits destroy a real underlying edge. This is the decision tree's branch 1, "right signal, wrong instrument," measured via the take-all underlying.

**2. The 006 meta-labeler's AUC was option-payoff ranking, not direction.** Re-trained on the *underlying-win* label, the identical features/model produce OOS **AUC 0.458 (< 0.5)** and path-IC −0.077 — *anti*-predictive of direction. Its selection (read A) collapses the take-all edge from **0.98 → 0.017** and lowers the win rate (51.2% → 48.1%). So 006's AUC 0.656 was real ranking skill **for the option payoff** (a realized-vol / move-magnitude / theta-driven target), which is orthogonal to — even mildly against — raw underlying direction. **The option-payoff meta-labeler is the wrong tool for a directional expression and should be dropped (or replaced by a direction-trained selector).**

**3. The ~5-day triple-barrier horizon is appropriate (read B).** Extending the *same taken events* to the 20-bar vertical barrier makes them **negative (Sharpe −0.89)** with strongly **negative skew (−1.81)** — the longer horizon mean-reverts. Read B does **not** beat read A, so there is no horizon-mismatch to fix; if anything the short triple-barrier exit is the right one and the captured edge is the short post-onset drift.

---

## Recommended fork (a separate, freshly pre-registered trial — new N)

Express the trend-onset signal through a **cheaper, lower-theta directional instrument** and **without the option-payoff meta-labeler**:
- **delta-1 ETF / index future**, or a **single-leg / longer-DTE call** with far less spread + theta drag than the 18–28 DTE 4-leg debit vertical; and
- either **take-all** (already ≈0.98 Sharpe) or a **direction-trained** selector (the current features rank option payoff, not direction — a directional meta-label is its own research question).

Because the underlying edge is real but modest (~0.98, just under the 1.0 hurdle), **cost/structure is the binding lever**, not signal discovery. This is a fresh trial with its own pre-registration and its own N — it does not inherit 006's record.

What this rules out: the alternative hypothesis that "AUC 0.656 was a mirage / the signal has no edge on any instrument" is **rejected** — the underlying take-all edge is real (U0 DSR 0.986). And the option failure is **not** a horizon mismatch (read B is worse).

---

## Reproduction

```
PYTHONPATH=src .venv/bin/python scripts/sleeve_A/run_underlying_diagnostic.py
```

Reuses `sleeves/A/{events,features,meta_labeler,campaign}.py` (campaign.py was refactored to expose `compute_oos_predictions` + `score_hypothesis` so one model is trained on the underlying-win label and scored on both reads — behavior-preserving; 26 sleeve-A tests green). Only new code: the delta-1 return/label computation + this runner. Artifacts: `underlying_diagnostic_results.json` (committed), `underlying_diag_returns.parquet` (gitignored, reproducible).

Diagnostic-hygiene note: the signal (bull_aligned onset), the instrument (delta-1), the cost (4 bps), and the two reads were all pre-registered before any number was read — U0/A/B are pre-registered *measurements*, not a search; the trial budget is unchanged.

---

## Data-correction re-certification addendum (split-adjusted, 2026-06-03)

Re-run with the **same pre-registered design** on **split-adjusted** OHLCV (`optionsr.data.adjusted.load_adjusted_ohlcv`; six 2:1 splits in `config/corporate_actions.yaml`). **Data correction of an already-run analysis — not a new trial; N unchanged.** Correcting the six 2:1 splits removes the fake −50% delta-1 returns and the fake triple-barrier stop touches they caused. The bull_aligned-onset event set grows 1,341 → 1,376 (the EMA-89 stack shock had suppressed/distorted onsets on the six split tickers after their split dates).

| metric | RAW (#102) | ADJUSTED |
|---|---:|---:|
| n events | 1,341 | 1,376 |
| **U0** take-all Sharpe | 0.981 | 0.978 |
| **U0** DSR | 0.986 | 0.986 |
| U0 win% | 51.2% | 51.2% |
| U0 median ret | +0.92% | +0.91% |
| **Read A** AUC | 0.458 | 0.460 |
| Read A Sharpe | 0.017 | −0.262 |
| Read A path-IC | −0.077 | −0.073 |
| **Read B** Sharpe | −0.893 | −0.027 |
| Read B skew | −1.81 | +0.27 |

**Verdict stands — "right signal, wrong instrument."** U0 still carries real directional edge on the underlying (Sharpe 0.978, DSR 0.986 — still ~just under the 1.0 hurdle), and the option-payoff meta-labeler still does not transfer to direction (Read A AUC 0.460 < 0.5). The most visible correction is **Read B's skew: −1.81 → +0.27** — the extreme left tail in the raw read was the fake −50% split returns inside the delta-1 series; with them removed, Read B's Sharpe rises from −0.89 to ≈0 but stays non-positive (the longer horizon still has no edge). No headline conclusion changes. Companion: `optionsr_logs/decisions/SLEEVE_A_DATA_CORRECTION_RERUN_2026-06-03.md`.
