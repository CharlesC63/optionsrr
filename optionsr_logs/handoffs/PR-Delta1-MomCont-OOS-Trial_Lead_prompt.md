# PR-Delta1-MomCont-OOS-Trial — pre-registered OUT-OF-SAMPLE confirmatory trial: MomentumContinuation 15m/OPEN/long, expressed delta-1 (SPY)

**Branch:** `feat/delta1-momcont-oos-trial`
**Run AFTER PR #112 merges** (verify `gh pr view 112` shows MERGED; the confluence engine
+ discovery records this trial reuses live on that merge). One campaign at a time.
**THESIS work — third campaign of the 0DTE track.** Prereg-first (commit before ANY new
code, including the runner), bounded, **FAIL is an acceptable, reportable outcome.**

## Why this study exists — and the selection-honesty framing (BINDING)

Study 2 (`ZERO_DTE_CONFLUENCE_STUDY_RESULTS_2026-06-05.md`) FAILED at Stage-A (0/320).
Its INFORMATIONAL delta-1 table flagged `MomentumContinuation@15m / OPEN / long` as the
best post-hoc cell (net Sharpe 2.11 net of 1 tick). That cell was **selected from the
study's full grid on the SAME 2024-06-03 → 2026-06-03 data** — re-testing it on that
window would be circular (it would mechanically reproduce the discovery numbers under a
prereg stamp). **THE DISCOVERY WINDOW IS QUARANTINED.** This trial tests the frozen
hypothesis ONLY on data disjoint from discovery: SPY minute history strictly **before
2024-06-03** (Massive serves ≥5y of SPY 1m; backfill first). Because the holdout is
disjoint, selection on quarantined data does not contaminate it; the binding DSR
deflation count for THIS trial is its own pre-registered cell count, **N_trial3 = 2**.
Note in the prereg: the OOS window (~2021→2024) spans a different regime (incl. the 2022
bear) — that is the point; an edge that exists only in one regime fails honestly.

## The frozen hypothesis (copy these discovery numbers into the prereg verbatim)

From `optionsr_logs/zero_dte_study/confluence_stage_a_results.csv` +
`confluence_delta1_nearmiss.csv` (discovery, 2024-06-03→2026-06-03, reference ONLY):

| Cell | hold | n | Stage-A hit | binom_p | delta-1 net Sharpe | mean net/event |
|---|---|---|---|---|---|---|
| **A** | 1 bar (15 min; the degenerate 5/10/15-nominal collapse) | 159 | 0.6164 | 0.00208 | 2.111 | +2.14 bps |
| **B** | 4 bars (60 min) | 159 | 0.6038 | 0.00546 | 1.606 | +2.32 bps |

(hold-30 had binom_p=0.077 — not significant at discovery → EXCLUDED; do not add it.)

Frozen mechanics — **zero changes, cite the engine commit `2b6cfc6`**:
- Indicator: canonical `MomentumContinuation` (volume gate `volume > SMA(volume,50)`),
  computed on SPY bars (real volume).
- Frame: SPY 1m → 15m via `resample_ohlcv_1m` (study-2 §3.1 rule, same code).
- Window OPEN (09:30–10:15 ET), LONG only, event = M-family fire-bar convention from
  study 2 (same event builder).
- Delta-1 expression: exactly the engine's event mechanics (`spy_entry`/`spy_exit` with
  the level-invalidation stop + time stop) and `delta1_table` cost/metric conventions —
  net = signed return − 2×$0.01/entry; Sharpe = mean/std×√252 on per-event nets (crude
  annualization, kept IDENTICAL for comparability and stated as such).

## Pre-registered success criteria (per cell; all on the OOS window)

1. `n_events ≥ 30` (else cell = UNDERPOWERED — reported, no verdict, no re-run).
2. One-sided binomial p < 0.05 on the Stage-A directional hit-rate, long side.
3. Delta-1 `mean_net_ret > 0` AND `net_sharpe > 1.0` AND `deflated_sharpe(net_returns,
   trial_count=2, "pearson") > 0.95`.
No AUC (rule-based, nothing trained) and no path-IC bar (this is a confirmatory
directional trial, not a screen) — declare both exclusions explicitly in the prereg.

**SURVIVE** (a cell passes all three) → playbook gains a delta-1 MomCont appendix
(honest label: validated OOS as a delta-1 expression; the option-structure expression
remains UNVALIDATED/failed) + the binding N≥30 paper protocol still precedes any
advancement decision. **FAIL** → cemetery rows (`_0DTE` sleeve, one per cell) + the
MomCont-delta-1 family CLOSED (no further re-expressions without out-of-family evidence).

## Tasks (in order)

0. Preflight: verify #112 MERGED; branch off updated main; cemetery check (4 rows, all
   KDE option-structure — this is a different hypothesis family, record the distinction).
1. **PREREG COMMIT FIRST** — `ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_<date>.md`: frozen
   cells A/B, quarantine argument + exact OOS window bounds, gates above, kill rules,
   N_trial3=2 accounting, the one-pre-result-spec-correction budget. No engine/runner
   code before this commit.
2. Data: extend the Massive SPY 1m store backward to max served depth
   (`backfill_massive_intraday.py` is resumable/skip-existing; target ≥36 added months).
   Fail loud if Massive serves no pre-2024 SPY 1m. Integrity report (dups=0, RTH session
   counts vs calendar) gates the run. Pin the ACTUAL earliest served date in the prereg
   as the OOS window start; OOS end = 2024-06-02 (exclusive of discovery start).
3. OOS runner script (reuse the engine; **assert in code that no bar ≥ 2024-06-03 enters
   the OOS frames**) + hermetic tests: synthetic-frame delta-1 golden numbers, the
   quarantine assertion (feeding discovery-window rows must raise), underpowered-cell
   path.
4. Real run → results CSV under `optionsr_logs/zero_dte_study/` + results decision
   record (verdict either way) + cemetery on FAIL + trial manifest +1
   (`X-Trial-Logged-By: log_trial.py` trailer) + PROGRESS/MASTER_LOG.

## Hard constraints
Pure delta-1 — no options pricing anywhere (ORATS untouched, `ORATS_BASE_URL`
untouched); no cells beyond A/B; no parameter sweeps; `ib_async` only; no Claude
trailers; "advancement gate" terminology; deterministic; hermetic tests (no network);
9/9 CI green.

## Done means
Prereg committed before runner (git-order proof); backfill landed + integrity green;
cells A/B reported at honest N_trial3=2; verdict recorded either way; cemetery/manifest/
logs updated; PR vs `main` 9/9 green; awaiting operator review. **A FAIL closes the
family — that is a publishable answer.**

---
*Origin: operator 2026-06-04 — "pre-register the delta-1 MomentumContinuation 15m-OPEN
trial," following study 2's informational delta-1 table
(`ZERO_DTE_CONFLUENCE_STUDY_RESULTS_2026-06-05.md` §delta-1).*
