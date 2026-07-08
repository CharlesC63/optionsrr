# PR-NearMiss-OOS-Readjudication — pre-registered OOS re-adjudication of the IC-screen kill backlog (campaign #4 of the 0DTE track)

**Branch:** `feat/nearmiss-oos-readjudication`
**Run order:** ONLY after `PR-Validation-Recalibration` (LOCK-027) merges. One campaign
at a time. **THESIS work. Prereg-first. FAIL is an acceptable, reportable outcome.**

## Why — and the selection-honesty framing (BINDING)

The 2026-06-07 validation audit (`optionsr_logs/audits/VALIDATION_FALSE_NEGATIVE_AUDIT_
2026-06-07.md`) found the all-bars path-IC screen vetoed 12 of the 13 cells that
survived FULL-GRID Bonferroni correction across studies 1–2 — potential false
negatives. Those cells were selected on the discovery window (2024-06-03→2026-06-03),
which is therefore **QUARANTINED** (the #113 precedent — re-testing on discovery data
under new gates would be gate-shopping with a prereg stamp). This campaign tests the
backlog ONLY on disjoint history: SPY 1m **2017-01-03 → 2024-05-31** (already in the
Massive store, integrity-verified by #113). Per the #113 lesson, a FAIL here may mean
"regime-local edge" — that is an honest, recordable outcome, not a grievance.

## Task 0 — backlog derivation (mechanical, frozen rule — commit the list in the prereg)

From the SAVED discovery CSVs (`stage_a_results.csv`, `confluence_stage_a_results.csv`)
derive the backlog with this exact rule, no discretion:
- one-sided binomial p (vs 0.5, as recorded) < 0.05 / grid_size (840 or 320), AND
- recorded path_ic < 0.04 (i.e., killed solely by the IC arm), AND
- family not CLOSED (exclude MomentumContinuation delta-1 — #113), AND
- window ≠ POWER (structurally handicapped per audit Finding 4).
Expected ≈ 8–12 cells incl. EmaFibStack/MIDDAY/h60, MaLines/MIDDAY/h60,
KdeSupportResistance/OPEN/h30, C2-votes@3m/MIDDAY/h60 — but the RULE governs, not this
list. Recompute each cell's discovery stats under the LOCK-027 drift null and report
them in the prereg as reference (several will weaken — record that honestly).
**N_trial4 = the derived cell count.** No additions, no substitutions.

## Task 1 — PREREG COMMIT FIRST

`ZERO_DTE_NEARMISS_OOS_PREREG_<date>.md` BEFORE any runner code: the frozen backlog
(Task 0 output), quarantine argument, OOS window bounds, N_trial4 accounting, gates
below, kill rules, one-pre-result-spec-correction budget, and the declared exclusions:
no AUC (rule-based), no all-bars path-IC gate (LOCK-027), I:SPX unavailable pre-2024 ⇒
**delta-1 SPY expression only** (the #113 convention: engine event mechanics, SPY
entry/exit, net = signed return − 2×$0.01; both `net_engine` and `net_stopfill`
reported, gates on `net_stopfill`; Sharpe annualized √(events/yr)).

## Task 2 — pre-registered success criteria (per cell, OOS window only)

1. n_events ≥ 30, else UNDERPOWERED (reported, no verdict).
2. One-sided binomial p < 0.05 vs the **OOS in-window drift null** (LOCK-027 §1a).
3. mean `net_stopfill` > 0 AND cluster-robust t ≥ 2 (LOCK-027 §1b).
4. BH-FDR q = 0.10 across the N_trial4 cells (LOCK-027 §1c).
5. honest net Sharpe (events/yr) > 1.0 AND `deflated_sharpe(net_stopfill_returns,
   trial_count=N_trial4, "pearson")` > 0.95 **only if n ≥ minBTL** — else the cell's
   maximum attainable verdict is **STAGE-A-CONFIRMED / UNDERPOWERED-FOR-ADVANCEMENT**
   (a real category: it advances to the paper protocol, not to live).

**SURVIVE** ⇒ the cell joins the playbook as a validated OOS delta-1 expression +
N≥50 Wilson paper protocol (LOCK-027 §5) before any advancement decision. **FAIL** ⇒
cemetery row per cell; the IC-screen-false-negative question is CLOSED with evidence.

## Task 3 — runner + tests

Reuse the #113 OOS runner pattern (`oos_trial.py` post-LOCK-027): assert in code that
no bar ≥ 2024-06-03 enters any frame; hermetic tests: quarantine assertion, drift-null
golden, stopfill golden, UNDERPOWERED path, BH-FDR across a synthetic 10-cell fixture.

## Task 4 — run + record

Results CSV under `optionsr_logs/zero_dte_study/` + results decision record (verdict
either way, per cell) + cemetery rows on FAIL + **trial manifest +1**
(`X-Trial-Logged-By: log_trial.py` trailer) + PROGRESS/MASTER_LOG.

## Hard constraints

No options pricing (ORATS untouched); no cells beyond the Task-0 rule's output; no
parameter sweeps; no new indicators; `ib_async` only; no Claude trailers; "advancement
gate" terminology; deterministic; hermetic tests; 9/9 CI green.

## Done means

Prereg committed before runner (git-order proof); backlog derived by the frozen rule;
every cell reported at honest N_trial4; verdicts recorded either way; cemetery/
manifest/logs updated; PR vs `main` 9/9 green; awaiting operator review. **If all
cells FAIL, the audit's false-negative hypothesis is itself refuted — that is a
publishable answer and the systematic track's screens are vindicated.**

---
*Origin: operator 2026-06-07 false-negative audit directive; audit Finding 2 (12/13
familywise-significant cells killed solely by the all-bars IC screen, never
Stage-B-adjudicated).*
