# RESULTS — SPX 0DTE scalp signal study (2026-06-04)

**Verdict: FAIL.** Of 840 pre-registered Stage-A cells, 2 passed the underlying
screen; **0 of the 4 Stage-B cells cleared the four-metric advancement gate** at
the honest trial count N_study = 844. This is the pre-registered kill criterion
(§12) and an **acceptable, reportable outcome** — a broad 21-indicator 0DTE scalp
sweep does not survive realistic spread-crossing costs + DSR deflation. No survivor;
nothing advances; no charter/LOCK/registry/`lock_manifest.txt` mutated.

- **Pre-registration:** `ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md`, committed
  `189014a` **before** any engine code (later commits) — the timestamp ordering is
  the audit anchor. The design was NOT changed after seeing results; one bug fix
  (TrueMomentum sub-part) and one documented data constraint (below) — no grid
  widening, no trigger/threshold search.
- **Reproduce:** `PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_signal_study.py`
  → `optionsr_logs/zero_dte_study/{stage_a_results.csv, stage_b_results.csv}`.

## Tier-H data

I:SPX 5-min RTH bars, 2024-06-03 → 2026-06-03, **38,852 bars, dups=0**
(`load_intraday("I:SPX","5m",source="auto")`). ORATS prior-EOD smiles for the
Stage-B passer dates (39 distinct expiries, cached). SPY×10 proxy NOT used.

## Stage-A (underlying screen) — 840 cells, every cell reported

- **40 cells** reached path-IC ≥ 0.04; **670** had ≥30 events.
- **2 PASSERS** (path-IC ≥ 0.04 AND n ≥ 30 AND one-sided binomial hit-rate > 0.5 at
  p < 0.05):

| indicator | dir | window | hold | n | hit_rate | path-IC | binom p |
|---|---|---|---:|---:|---:|---:|---:|
| KdeSupportResistance | long | OPEN | 5 | 180 | 0.567 | 0.0422 | 0.043 |
| KdeSupportResistance | long | OPEN | 60 | 180 | **0.733** | **0.0455** | 1.5e-10 |

The KDE-support-touch long in the OPEN window shows a genuine *underlying*
directional edge, strongest at the 60-min hold (73% hit-rate, p≈1e-10).

- **Data constraint (documented, not a defect):** **MomentumContinuation fires 0
  times** — its trigger requires a volume surge, and the I:SPX *index* series has
  volume identically 0 (indices don't trade). All volume-gated states are therefore
  inert on I:SPX; those cells report 0 events and FAIL Stage-A on event count. (The
  pre-reg prohibits the SPY proxy for level-anchored work; volume-hybridisation was
  NOT added — that would be post-hoc grid widening.)
- **P = 2 → N_study = 840 + 2·2 = 844** (the binding DSR deflation count).

## Stage-B (option PnL, passers only) — 4 cells, four-metric gate at N_study=844

Both pre-registered structures (debit vertical, credit vertical) on the 180 events
of each passer, frozen prior-EOD ORATS smile + spread-crossing cost model (ATM
half-spread 0.15, 4 crossings/round-trip) + 1-tick floor, NET:

| dir | hold | structure | n | mean PnL (pts) | net Sharpe | DSR @844 | advanced |
|---|---:|---|---:|---:|---:|---:|---|
| long | 5 | debit_vertical | 180 | −0.535 | −15.0 | ~1e-37 | **NO** |
| long | 5 | credit_vertical | 180 | −0.792 | −18.1 | ~1e-66 | **NO** |
| long | 60 | debit_vertical | 180 | −0.302 | −4.3 | ~1e-11 | **NO** |
| long | 60 | credit_vertical | 180 | −0.791 | −9.6 | ~1e-35 | **NO** |

**ADVANCERS: 0.** Every cell has a strongly NEGATIVE net Sharpe and DSR ≈ 0 — they
fail the gate decisively (gate needs net Sharpe > 1.0, DSR > 0.95). AUC/path-IC are
undefined (degenerate — near-uniformly losing PnL), which is itself disqualifying.

## Interpretation — "right signal, wrong instrument"

The KDE underlying edge (path-IC ~0.045) is real but small; expressed as a 0DTE
option structure on 5–60-min holds, **theta + the 4-leg crossed bid/ask
overwhelm it**: a ~0.15-pt ATM half-spread × 4 crossings (~0.6 pts round-trip) on a
5-pt-wide vertical worth a few points is a large fraction of the position, and 0DTE
theta bleeds the long debit while the short credit's gamma risk over the hold is
not compensated. Same pattern the Sleeve-A diagnostics (#102) found for the daily
trend family: a frictionless underlying edge does not survive the option structure.

## Honesty caveats (the verdict is robust to all of them)

- **Frozen-smile pricer** (no intraday IV dynamics) + a **thin cost model** (capture
  store = 1 day) are approximations; pricer error band ≈ 5.98 / ATM 7.57 SPX pts
  (pre-reg §8). These affect the *magnitude* of the negative Sharpe, not its **sign**
  — the costs alone (≈0.6 pts round-trip vs sub-point edge) make the cells negative.
- DSR ≈ 0 is driven by both the negative observed Sharpe AND the N=844 deflation;
  even a *positive* small Sharpe would not clear DSR > 0.95 at N=844 (the honest
  multiple-testing hurdle of a 840-cell sweep).
- This is Tier-H only. **Tier-F forward features are NOT evaluated here** (no
  history) — they are registered (pre-reg §13) and scored forward by the harness
  (`optionsr.sims.zero_dte_study.tier_f`).

## Outcome / next

- **Trend-via-bar-indicators as a 0DTE scalp is deprecated on this data** (Tier-H).
  The 4 Stage-B FAIL cells are recorded in `data/cemetery.parquet` (sleeve `_0DTE`).
- The KDE-support-touch underlying edge is the one durable Tier-H finding; any future
  expression must use a **cheaper, lower-theta instrument** (delta-1 / longer-DTE /
  far fewer trials) and is a separate, freshly-pre-registered trial.
- The real forward opportunity is **Tier-F** (signed delta-flow / GEX regime / charm
  per the evidence grades), which the forward harness + paper protocol adjudicate as
  capture accrues. Nothing here auto-advances; advancement is a separate operator
  decision gated on the forward protocol.
