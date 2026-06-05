# RESULTS — OUT-OF-SAMPLE delta-1 trial: MomentumContinuation 15m/OPEN/long (2026-06-05)

**Verdict: FAIL. Both cells FAIL out-of-sample; the MomCont-delta-1 family is
CLOSED.** The study-2 informational delta-1 finding (`MomentumContinuation@15m /
OPEN / long`, discovery net Sharpe 2.11) **does not survive on data disjoint from the
window it was selected on.** This is the pre-registered kill rule (§6) and an
**acceptable, reportable outcome** — a post-hoc cell selected on 2024–2026 does not
generalise to 2017–2024. No survivor; nothing advances; no charter / LOCK / registry
/ `lock_manifest.txt` mutated; the playbook is **not** amended.

- **Pre-registration:** `ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_2026-06-05.md`, committed
  `b6b95dc` **before** any runner/engine code (engine+runner `08d8ea9`) — the git
  timestamp ordering is the audit anchor. The design was NOT changed after seeing
  results; the only pre-result prereg edits were data-determined / non-design (§9: the
  OOS start pinned to 2017-01-03 from the backfill). No design spec-correction used.
- **Reproduce:** `PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_delta1_momcont_oos.py`
  → `optionsr_logs/zero_dte_study/delta1_momcont_oos_results.csv`.

## OOS data (disjoint from discovery — the quarantine held)

Massive SPY 1m backfilled to the plan floor: **2017-01-03 → 2026-06-03, 1,909,277
bars, dups=0**. The runner filters to **ET date < 2024-06-03** and the engine
**asserts in code** that no bar ≥ 2024-06-03 enters the OOS frames (hermetic test
covers the raise). OOS frame: **724,770 RTH 1m bars → 48,336 RTH 15m bars,
2017-01-03 → 2024-05-31** — ~7.4 years spanning the 2018 vol spikes, the 2020 COVID
crash, and the 2022 bear. The discovery window (2024-06-03 → 2026-06-03) was **never
touched** by this trial.

## Result — the discovery edge vanishes OOS (both cells, well-powered)

| Cell | hold | n | Stage-A hit | binom p | delta-1 mean net/event | delta-1 net Sharpe | DSR @N=2 | verdict |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **A** | 1 bar (15 min) | 532 | **0.5038** | 0.448 | −0.69 bps | **−0.64** | 0.073 | **FAIL** |
| **B** | 4 bars (60 min) | 532 | **0.5113** | 0.317 | +0.02 bps | +0.01 | 0.307 | **FAIL** |

Side-by-side with discovery (reference only, the quarantined window):

| Cell | discovery hit / Sharpe (2024–26) | **OOS hit / Sharpe (2017–24)** |
|---|---|---|
| A | 0.6164 / **+2.111** | **0.5038 / −0.642** |
| B | 0.6038 / +1.606 | **0.5113 / +0.010** |

Both cells are **well-powered** (n=532 ≫ 30 — NOT underpowered), so this is the
strongest possible refutation, not an inconclusive one. Cell A's 61.6% discovery
hit-rate collapses to a **coin flip (50.4%, p=0.448)**; its delta-1 net Sharpe goes
from **+2.11 to −0.64**. Cell B is a flat zero (51.1%, Sharpe +0.01). **No cell clears
any §5 gate** (directional binomial p<0.05 fails; delta-1 mean>0 & Sharpe>1 &
DSR>0.95 fails). path-IC (informational, not a gate): A 0.0037, B 0.0079 — also null.

## Interpretation — the discovery cell was a selection artifact, exactly as feared

Study 2's delta-1 table was **informational and explicitly flagged** as post-hoc,
undeflated, and multiple-testing-exposed (selected from 320 cells × the near-miss
table on one 2-year regime). This OOS trial is the honest test the framing demanded:
on ~7.4 years of disjoint history across multiple regimes, the "edge" is **gone**.
The 2024–2026 discovery numbers were a property of that window, not a durable
directional signal in `MomentumContinuation@15m/OPEN/long`. The quarantine design
(test only off the selection data) is what makes this conclusion trustworthy.

## Outcome / next

- **The MomCont-delta-1 family is CLOSED** (pre-reg §6): no further re-expressions of
  this hypothesis without **out-of-family** evidence. The two cells are recorded in
  `data/cemetery.parquet` (`sleeve_id="_0DTE"`):
  `0dte_delta1_MomentumContinuation_15m_OPEN_long_cellA_hold15` and `…_cellB_hold60`
  (cemetery now 6 `_0DTE` rows: 4 study-1 KDE option-structure + these 2).
- The discretionary playbook (`docs/zero_dte/DISCRETIONARY_PLAYBOOK.md`) is **NOT**
  amended — there is no validated delta-1 appendix to add.
- The 0DTE-option-structure expression of MomentumContinuation was already
  UNVALIDATED (study 1 & 2); the delta-1 expression is now **refuted OOS** too. Both
  expressions of this indicator-as-0DTE-signal are closed on this data.
- Tier-F forward features (flow / GEX / charm) remain the live forward opportunity,
  unchanged and unevaluated here. Nothing auto-advances.

## Honesty notes

- **N_trial3 = 2** is the binding DSR deflation count (the two pre-registered cells);
  both DSRs (0.073, 0.307) are far below 0.95 even before deflation matters — the
  observed Sharpes are ≤0.01, so the verdict is robust to the trial count.
- The per-event `×√252` annualisation is the crude study-2 comparator (kept identical
  for comparability), not a calendar Sharpe — but the OOS Sharpes are ≤0 / ~0, so no
  annualisation convention rescues them.
- Pure delta-1: **no options priced, ORATS untouched** (`build_confluence_events` ran
  with its I:SPX-spot argument fed the SPY frame; those columns are unused).
