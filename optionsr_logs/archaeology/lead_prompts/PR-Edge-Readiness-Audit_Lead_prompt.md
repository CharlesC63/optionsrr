# PR-Edge-Readiness-Audit — propose only RUNNABLE edges; reclassify EDGE-01 (derived trigger) → BLOCKED_ENGINE

**Branch:** `feat/edge-readiness-audit` off `main`, isolated worktree.
**Lane:** Devs-Runtime — `src/optionsr/agents/research/{hypothesis,edge_backlog}.py` + the
`optionsr_logs/research/EDGE_BACKLOG.md` mirror + tests. **No** registry / LOCK / weights /
`contracts.py` / `lib/afml/gates.py` / runner-logic changes. Open a PR vs `main` and STOP —
operator merges. No Claude trailers. "advancement gate" terminology. `ORATS_BASE_URL` +
`config/costs.yaml` untouched.

## Origin (the 2026-06-08 first supervised smoke)

`smoke_one_cycle.py` ran clean end-to-end (auth → quant agent mechanism → engine →
disposition). Outcome: `stage=blocked` on **EDGE-01-ivfcst-revert-short**. Verified cause:
- EDGE-01's trigger is `monies_forecast.iv_fcst_ratio`. The lake **has** `monies_forecast`
  (15,477 rows for SPY/Jan-2024) but its columns are
  `[trade_date, ticker, tenor_days, moneyness, iv_forecast]` — it serves the **raw**
  forecast IV (`iv_forecast`), **not** the derived ratio `iv_fcst_ratio` (= implied ÷ forecast,
  sliced to a tenor/moneyness point).
- `EdgeCampaignRunner` only does **one raw column from one dataset vs a threshold**
  (`campaign_runner.py` ~277-292: `load_iv(ticker, dataset)` → `trigger_column in df.columns`
  → `cmp(col, threshold)`). It cannot compute a cross-dataset, surface-sliced ratio.
- So EDGE-01 is correctly **blocked** — but it's labelled `RUNNABLE`, which is wrong: this is
  an **engine-capability gap**, i.e. `BLOCKED_ENGINE`.

Second finding: `hypothesis.py::next_candidate_edge` selects the first backlog edge **not in
the cemetery** and does **not** consult `readiness`. So a non-RUNNABLE edge is still proposed
(a wasted Claude call) and only blocks at runtime. The loop never advances past EDGE-01.

## What to change (exactly two edits)

### 1. Selection: only propose RUNNABLE edges (`hypothesis.py::next_candidate_edge`)
Filter the candidate scan by readiness: skip any `edge_id` whose `spec_for(edge_id)` is
`None` or whose `spec.readiness != RUNNABLE`, in addition to the existing cemetery skip.
Return the first **RUNNABLE, non-cemeteried** edge id; return `None` if none qualify (the
loop already handles `None` → no-hypothesis skip). Keep it pure/deterministic. `spec_for` and
the readiness constants are already importable in this module.

### 2. Reclassify EDGE-01 (`edge_backlog.py`)
`EDGE-01-ivfcst-revert-short`: `readiness=RUNNABLE` → `readiness=BLOCKED_ENGINE`. Set its
`blocked_reason` to state precisely: *"trigger `iv_fcst_ratio` is a derived implied÷forecast
ratio; the lake serves raw `monies_forecast.iv_forecast` only, and the single-raw-column
runner cannot compute a cross-dataset ratio. Unblock via PR-Edge-Ratio-Triggers (Path A)."*
**Keep the mechanism text intact** — the edge is sound, just not yet runnable.

### Audit the other RUNNABLE specs (confirm, don't reflexively change)
I verified the current wiring; reconcile each against (a) the single-raw-column runner and
(b) the live lake schema before finalising:

| edge | dataset.column | op / thr | single raw col present? | action |
|---|---|---|---|---|
| EDGE-01 | monies_forecast.**iv_fcst_ratio** | > 1.30 | NO — derived; lake has `iv_forecast` | → **BLOCKED_ENGINE** |
| EDGE-02 | cores.iv_pctile_1y | > 95.0 | YES (0–100 percentile) | keep RUNNABLE (first to run) |
| EDGE-04 | cores.skew_30d | > 1.10 | YES (raw ratio col) | keep RUNNABLE — **verify `skew_30d` scale** vs threshold 1.10 |
| EDGE-09 | cores.iv_pctile_1y | < 10.0 | YES | keep RUNNABLE |
| EDGE-10 | cores.iv_pctile_1y | > 90.0 | YES | keep RUNNABLE |

Operator-verify (not CI — needs the lake) that EDGE-02/04/09/10's columns exist and their
thresholds match the column scale, e.g.:
`load_iv('SPY', <dataset>, ...)[<col>].describe()` for the audit window.

**Flag for Quants (note in the PR body; do NOT fix here):** EDGE-09/EDGE-10 are named
"triple-cheap / triple-rich" (a 3-signal confluence) but their implemented trigger is a
single `iv_pctile_1y` extreme. Mechanism-vs-trigger mismatch — flag for a later spec review;
out of scope for this PR.

Keep `optionsr_logs/research/EDGE_BACKLOG.md` (the human mirror) in sync with the readiness
change.

## Tests (hermetic — no network / lake / key)
- `next_candidate_edge` over the real backlog returns **EDGE-02** (skips EDGE-01 now that it's
  BLOCKED_ENGINE, and any other non-RUNNABLE ahead of it); returns `None` when given a
  backlog of only non-RUNNABLE ids.
- The RUNNABLE set is exactly `{EDGE-02, EDGE-04, EDGE-09, EDGE-10}` and EDGE-01 is
  `BLOCKED_ENGINE` (pins the audit outcome).
- Every `readiness==RUNNABLE` spec's `dataset` ∈ `orats_lake.DATASETS`.
- Existing loop/research tests stay green (this is additive selection logic + a label change).

## Operator proof (after merge — not CI)
`PYTHONPATH=src .venv/bin/python scripts/research/smoke_one_cycle.py` now reaches
**EDGE-02** → a real propose → backtest-over-lake → four-metric advancement gate cycle.
Expect `stage=gate_fail` or `gate_underpowered` (a FAIL/UNDERPOWERED is the healthy proof the
gate fires; nothing should promote). The Board only runs on ADVANCE.

## Follow-up (out of scope — queue as PR-Edge-Ratio-Triggers, "Path A")
Make the derived vol-forecast edges runnable: either extend the runner to support a
ratio/derived trigger (compute `implied(cores) ÷ iv_forecast(monies_forecast)` at a chosen
tenor/moneyness), or materialise an `iv_fcst_ratio` feature column into the lake; then flip
EDGE-01 (and EDGE-03's term-structure ratio) back to RUNNABLE.

## Done means
Two edits + mirror + tests; full suite green; PR open vs `main` (operator merges); the next
supervised smoke reaches EDGE-02 and exercises the gate.
