# SIGMA_TRIAL BASELINE — 2026-07-16 (A6)

Cross-trial Sharpe dispersion from the research activity ledger, per
CONSOLIDATED_PLAN_2026-07-16.md Phase D3 (LOCK-048 am-002 A3.2, Consensus D0:
"the single number that decides viability"). Re-runnable each cycle-batch via
`scripts/research/sigma_trial_baseline.py`.

## Command + literal output (R1)

```
$ PYTHONPATH=src /Users/charleslyding/Documents/Projects/optionsrr/.venv/bin/python \
    scripts/research/sigma_trial_baseline.py \
    --ledger-dir /Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/activity/research
sigma_trial baseline — cross-trial Sharpe dispersion from the activity ledger
ledger_dir: /Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/activity/research
files_scanned: 15
gate_result_events_raw: 2
gate_result_events_after_dedup: 2
dedup_rule: keep-first per correlation_id (files sorted by name, lines in file order)
duplicates_dropped: none
trial_logged n-collision (ambiguous trial number, disclosed only): n=5 claimed by CAMP-14b3bce9484748dc, CAMP-1787a8f15e3d40d7

metric: net_sharpe (present+finite on 2/2 events)
  n:                         2
  mean:                      50.7983
  std(ddof=1) [sigma_trial]: 71.5342
  min:                       0.2160
  max:                       101.3807

metric: oos_net_sharpe (present+finite on 2/2 events)
  n:                         2
  mean:                      644.2965
  std(ddof=1) [sigma_trial]: 909.3826
  min:                       1.2659
  max:                       1287.3271
```

Determinism check: two consecutive runs `diff`-ed byte-identical.

## De-duplication rule (stated, deterministic)

Ledger files are read in sorted-filename order, lines in file order (the
ledger is append-only, so this is chronological). The FIRST
`research.gate_result` event per `correlation_id` is kept; any later event
with the same `correlation_id` is dropped and listed in the output. On the
real ledger this rule dropped **zero** gate_result events — the two
gate_result events carry distinct correlation_ids.

The known duplicate/ambiguous **n=5 pair** is in the `research.trial_logged`
events, not the gate_results: both 2026-06-09 campaigns
(`CAMP-14b3bce9484748dc` at 07:57:41Z and `CAMP-1787a8f15e3d40d7` at
22:02:36Z) logged trial-manifest counter `n=5`, while
`optionsr_logs/trial_manifest.json` records only one n=5 increment
(2026-06-09T22:02:36Z). This is an ambiguity in trial *numbering*, not a
duplicated metric row — it is disclosed by the script and no metric event was
dropped for it.

## What the ledger actually contains (vs the ~16-trial expectation)

The trial manifest (`optionsr_logs/trial_manifest.json`) stands at **n=16**
total logged trials. The activity ledger, however, contains exactly **2**
metric-bearing `research.gate_result` events (both 2026-06-09, both from the
EDGE-01-ivfcst-revert-short campaign family). Verified per the four-probe
protocol: (1) `ls` of the exact ledger dir; (2) grep of every
`activity/research/*.jsonl` — 2 hits; (3) sibling dir
`activity/persist/*.jsonl` — 0 hits; (4) recursive grep of `optionsr_logs/`
and `src/ scripts/` — `gate_result` appears elsewhere only in audit/evidence
prose and in the sole emitter (`src/optionsr/agents/research/loop.py:587`).
The other 14 manifest increments (sleeve backtests and pre-ledger trials)
have no per-trial Sharpe recorded in the ledger, so they cannot enter this
baseline.

## Numbers

| metric         | n | mean     | std(ddof=1) = sigma_trial | min    | max       |
|----------------|---|----------|---------------------------|--------|-----------|
| net_sharpe     | 2 | 50.7983  | **71.5342**                | 0.2160 | 101.3807  |
| oos_net_sharpe | 2 | 644.2965 | 909.3826                   | 1.2659 | 1287.3271 |

## Interpretation against the 0.23 / 0.5 thresholds — measured, not claimed

- Plan D3 thresholds: sigma_trial ~0.23 → programme viable at ~100–150
  clustered trials on the 19y panel; ~0.5 → the DSR bar is unreachable and
  the operator must be told (programme redesign).
- The measured value (71.5342) is numerically far above 0.5, but this
  baseline **cannot adjudicate the D3 decision**: n=2, and one of the two
  events is a degenerate trial (`CAMP-14b3bce9484748dc`: net_sharpe 101.3807
  on 7,435,260 events, oos_net_sharpe 1287.3271 — subsequently
  board-blocked: tester FAIL, auditor/risk CONCERNS, edge report outcome
  `board_blocked`). The dispersion is dominated entirely by that single
  pathological outlier, not by cross-trial variation among comparable
  clustered trials, which is what the 0.23/0.5 thresholds assume.
- Honest verdict: **insufficient data — no escalation triggered and no
  viability claim made.** The baseline machinery is in place; the number is
  not yet informative.

## Caveats

1. **4dp rounding floor**: ledger metrics are rounded to 4 decimal places at
   emission (`src/optionsr/agents/research/loop.py:587` event, `:591`
   rounding), placing a quantization floor on any
   dispersion estimate near the 0.23 threshold (irrelevant at n=2, binding
   later).
2. **Best-effort ledger**: the activity ledger is gitignored/append-only
   best-effort; one real 2026-06-09 line carries a bare `NaN` token (dsr).
   The reader is tolerant (skips malformed lines, excludes non-finite
   values) and reports skips.
3. **Small n**: 2 metric-bearing events, not the ~16 the trial manifest
   suggests (see section above). std(ddof=1) at n=2 has essentially no
   statistical power.
4. **Single-strategy-family concentration**: both events come from the same
   EDGE-01-ivfcst-revert-short family, so this is within-family, not
   cross-trial, dispersion.

## Supersession

This baseline uses **ledger-rounded Sharpes** (4dp) from gate_result events.
It will be **superseded by unrounded per-trial SRs once P-1 artifacts
accumulate** (plan Phase D3 re-estimation each cycle-batch; Phase E item 1
feeds `trial_sharpes=` / empirical Var[SR] into DSR under a future LOCK
amendment). Re-run: same command as above.

## R9(a) units correction (appended 2026-07-23, LOCK-035 amendment 002 D3)

The sigma_trial values above — **71.5342** (`net_sharpe`, literal-output block
line 26; summary table line 77) and **909.3826** (`oos_net_sharpe`,
literal-output block line 33; summary table line 78) — are computed on the
activity ledger's `net_sharpe` / `oos_net_sharpe` columns. Those columns are
**sqrt(events/yr)-ANNUALIZED** (LOCK-027 §3;
`src/optionsr/lib/afml/gates.py:266-274` `_annualized_sharpe`, consumed at
`:460` and `:562`) and are rounded to 4dp at emission
(`src/optionsr/agents/research/loop.py:838-845`).

`src/optionsr/lib/afml/dsr.deflated_sharpe` works in **per-event** Sharpe units
(`mean/std` with `ddof=1`; `src/optionsr/lib/afml/dsr.py:95-96`, `:110`, `:155`,
`:157` at commit `c3f4d85` — no `sqrt(252)` and no `sqrt(events/yr)` appear
anywhere in that module). **These numbers must therefore NOT be passed to
`deflated_sharpe(trial_sharpes=...)`.** The correct per-event source is the
campaign artifact's `per_trial.<leg>.sharpe_per_event`
(`src/optionsr/agents/research/campaign_runner.py:121-141`), which is exactly
`mean/std(ddof=1)` with no annualization.

Demonstration (candidate series `_series_with_sr(0.12)` — T=543, seed=3, the
constructor at `tests/afml/test_dsr.py:18-23`; `observed_sr` = 0.12,
`sr_std` = 0.043283557402803284; `trial_count=40`):

| sigma_SR source | sigma_SR | DSR |
|---|---|---|
| fallback `sr_std` (today's shipped basis) | 0.043283557402803284 | 0.7200315203947963 |
| per-event pool `np.linspace(-0.30, 0.30, 40)` | 0.1798531068384634 | 1.2630747716065167e-10 |
| the SAME pool mis-fed annualized (`× sqrt(90)`) | 1.7062363856014486 | 0.0 |

The third row is a universal-FAIL corruption — the false-NEGATIVE mirror of the
sigma_SR bug LOCK-025 repaired. Under LOCK-035 amendment 002 it is now
**unreachable**: `dsr.assert_trial_sharpe_units` raises on it (median|pool| /
max(|observed_sr|, sr_std) = 12.16, above the ratio ceiling 3.0).

This appendix corrects the *interpretation* of the numbers only. The original
numbers, the Supersession section, and the "insufficient data — no escalation
triggered" verdict at lines 93-95 are left byte-untouched; this file is not
manifest-pinned.
