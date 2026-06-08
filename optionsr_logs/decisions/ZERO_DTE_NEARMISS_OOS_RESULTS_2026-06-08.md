# ZERO_DTE_NEARMISS_OOS — results decision record (campaign #4 of the 0DTE track)

**Date (UTC):** 2026-06-08
**Branch:** `feat/nearmiss-oos-readjudication`
**Pre-registration (frozen, committed first):**
`optionsr_logs/decisions/ZERO_DTE_NEARMISS_OOS_PREREG_2026-06-08.md`
**Engine:** `src/optionsr/sims/zero_dte_study/nearmiss_oos.py` (commit after the prereg —
git-order proof); driver `scripts/zero_dte/run_nearmiss_oos.py`.
**Results CSV:** `optionsr_logs/zero_dte_study/nearmiss_oos_results.csv`
**Trial manifest:** N = 3 → 4. **N_trial4 (DSR deflation / BH-FDR family) = 10.**
**OOS data:** SPY 1m, **724,770 RTH bars, 2017-01-03 → 2024-05-31** (ET date `< 2024-06-03`;
strictly disjoint from the QUARANTINED discovery window 2024-06-03 → 2026-06-03). Frames:
3m = 241,604; 5m = 144,971; 15m = 48,336 bars. Pure delta-1 SPY (no options, no I:SPX,
ORATS untouched). Spec-correction budget: **unused** (zero amendments before results).

---

## Verdict: **0 SURVIVE / 0 STAGE-A-CONFIRMED / 10 FAIL.**

**The IC-screen false-negative hypothesis is REFUTED for this backlog.** Every one of
the 10 cells that survived FULL-GRID Bonferroni on the discovery window — yet was killed
solely by the demoted all-bars path-IC screen (audit Finding 2) — **fails out-of-sample**
on disjoint 2017–2024 SPY history as a tradeable delta-1 expression. Nine of ten do not
even clear the one-sided drift-null binomial; several have a *negative* OOS t-stat (the
discovery-window direction reversed). The samples are large and **powered** (every
`delta1_n` exceeds its minBTL), so these are decisive FAILs, not underpowered abstentions.
The discovery-window edges were **regime-local / selection artifacts**, not generalisable
signal. **The systematic track's screens are vindicated.**

This closes, with evidence, the question raised by the 2026-06-07 validation audit:
demoting the path-IC arm (LOCK-027 §1) did not resurrect a hidden tradeable edge in the
near-miss backlog.

---

## Per-cell OOS results (gate on `net_stopfill`; thresholds = LOCK-027 `gates` constants)

| # | cell | delta1_n | drift_null | binom_p (drift) | t_stat | mean_net (bp) | net_Sharpe | DSR | minBTL | crit: binom/econ/bh/adv | verdict |
|---|------|---------:|-----------:|----------------:|-------:|--------------:|-----------:|----:|-------:|-------------------------|---------|
| 1 | EmaFibStack/MIDDAY/h30 | 3587 | 0.5282 | 0.7062 | −3.067 | −0.65 | −1.219 | 1.4e-06 | 1203 | F/F/F/F | **FAIL** |
| 2 | EmaFibStack/MIDDAY/h60 | 3587 | 0.5367 | 0.7130 | −2.025 | −0.59 | −0.870 | 7.9e-05 | 1203 | F/F/F/F | **FAIL** |
| 3 | KdeSupportResistance/OPEN/h30 | 670 | 0.5239 | **0.0407** | 0.785 | +0.71 | +0.401 | 0.328 | 225 | T/F/F/F | **FAIL** |
| 4 | GannSwing/MIDDAY/h60 | 5988 | 0.5367 | 0.6464 | −1.995 | −0.43 | −0.721 | 2.9e-04 | 2005 | F/F/F/F | **FAIL** |
| 5 | ChandeAdaptiveDonchian/OPEN/h15 | 3297 | 0.5230 | 0.1458 | −0.499 | −0.14 | −0.223 | 1.5e-02 | 1104 | F/F/F/F | **FAIL** |
| 6 | ChandeAdaptiveDonchian/MIDDAY/h30 | 8670 | 0.5282 | 0.9370 | −3.878 | −0.72 | −1.922 | 1.3e-11 | 2904 | F/F/F/F | **FAIL** |
| 7 | ChandeAdaptiveDonchian/MIDDAY/h60 | 8670 | 0.5367 | 0.8444 | −2.053 | −0.58 | −1.248 | 5.4e-07 | 2904 | F/F/F/F | **FAIL** |
| 8 | MaLines/MIDDAY/h60 | 3765 | 0.5367 | 0.4265 | −1.326 | −0.36 | −0.552 | 1.3e-03 | 1262 | F/F/F/F | **FAIL** |
| 9 | C1_confluence@3m/MIDDAY/h60 | 5483 | 0.5374 | 0.4366 | −2.086 | −0.44 | −0.787 | 1.5e-04 | 1837 | F/F/F/F | **FAIL** |
| 10 | C2_mtf@3m/MIDDAY/h60 | 3847 | 0.5374 | 0.3479 | −2.527 | −0.54 | −0.908 | 5.4e-05 | 1290 | F/F/F/F | **FAIL** |

`mean_net (bp)` is mean `net_stopfill` × 1e4 (per-event, after the 2×$0.01 round-trip cost).
`crit` legend: binom = drift-null one-sided p < 0.05; econ = mean>0 AND HAC t ≥ 2;
bh = Benjamini-Hochberg survival across the 10; adv = net_Sharpe>1 AND DSR>0.95 (powered).
Grid-level BH-FDR (q=0.10) across the 10 drift-null p-values rejects **0** cells (the
smallest OOS p is 0.041; the BH threshold for rank 1 of 10 is 0.01).

---

## Reading the result (honest interpretation, per the #113 lesson)

- **Direction did not generalise.** On discovery the cells hit 0.55–0.67; OOS they revert
  to ≈ the in-window drift null (0.523–0.537). Eight of ten have an OOS mean `net_stopfill`
  **< 0**; the two non-negative (KdeSR +0.71 bp, and no other) are economically trivial.
- **The single survivor of the per-cell binomial (KdeSupportResistance/OPEN/h30, p=0.041)**
  has t=0.78 (< 2), DSR=0.33, net Sharpe 0.40 — it fails the economic-effect leg, the
  family-wise BH control, and the advancement economics. It is **not** a hidden edge.
- **This is the expected shape if the discovery screen was correctly conservative.** The
  audit (Finding 2) showed the path-IC arm was a structurally miscalibrated *mechanism*;
  LOCK-027 correctly demoted it. But demotion exposed these cells to the proper drift-null
  + economic + FDR screen on **disjoint** data, and they did not survive. The all-bars IC
  screen happened to veto cells that were, in fact, OOS-empty here — a *correct rejection
  for the wrong reason*. The new screen reaches the same kills on sound grounds.
- **Drift-null reference (discovery, from the prereg) already foreshadowed this:** 3 of 10
  cells failed the drift-null binomial even on discovery, and most had HAC t < 2. The OOS
  test confirms the weakness was real, not regime-specific to the gate.

## Comparison: discovery vs OOS hit-rate (illustrates the collapse)

| cell | discovery hit | discovery binom_p (vs 0.5) | OOS hit≈drift | OOS binom_p (drift-null) |
|------|--------------:|---------------------------:|--------------:|-------------------------:|
| EmaFibStack/MIDDAY/h60 | 0.591 | 9.4e-09 | ≈0.537 | 0.713 |
| KdeSupportResistance/OPEN/h30 | 0.672 | 2.2e-06 | ≈0.524 | 0.041 |
| ChandeAdaptiveDonchian/MIDDAY/h30 | 0.538 | 2.6e-05 | ≈0.528 | 0.937 |
| C2_mtf@3m/MIDDAY/h60 | 0.576 | 8.6e-07 | ≈0.537 | 0.348 |

---

## Actions taken (per the prereg §6/§7)

- **Results CSV** written: `optionsr_logs/zero_dte_study/nearmiss_oos_results.csv` (10 rows,
  full per-cell statistics).
- **Cemetery:** one row per FAIL cell appended to `data/cemetery.parquet` (10 rows;
  `triggering_detector = "run_nearmiss_oos.py"`, schema `cemetery_entry.v1`). UNDERPOWERED /
  STAGE-A-CONFIRMED cells would have been spared — there are none.
- **Trial manifest:** +1 (N: 3 → 4) via `scripts/log_trial.py --increment`
  (`X-Trial-Logged-By: log_trial.py` trailer).
- **No charter, no `models/registry.yaml`, no LOCK file, no historical study record edited.**
  ORATS untouched; `ORATS_BASE_URL` untouched; `ib_async` only. No sleeve advancement is
  proposed (all FAIL).

## Scope / what this does NOT claim

- This refutes a tradeable **delta-1 SPY** OOS edge for **these 10 cells**. It does not
  re-open #110/#112/#113 (those records STAND, per LOCK-027). It does not re-test on
  discovery data (quarantined). It does not evaluate any option-structure expression.
- The path-IC demotion (LOCK-027 §1) remains correct methodology; this campaign tested its
  *consequence* (false negatives) and found none in this backlog.

---

*Origin: operator 2026-06-07 false-negative audit directive; handoff
`optionsr_logs/handoffs/PR-NearMiss-OOS-Readjudication_Lead_prompt.md`.*
