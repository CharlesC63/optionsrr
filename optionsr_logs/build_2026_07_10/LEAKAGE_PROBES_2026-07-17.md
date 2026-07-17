# P-6 Leakage Probes — SHUFFLED-TRIGGER + ONE-BAR-SHIFT

- Generated (UTC): `2026-07-17T18:46:07.796041+00:00`
- Seed: `20260717`
- Universe: `SPY, QQQ, IWM, DIA, XLE, XLF`
- Edge under test: `iv_surface.iv_pctile_1y > 50.0` / `long_call` (provenance: EDGE-SIM01-long_call (CAMPAIGN-CAMP-3aaa4e0220b44cda))
- Discovery window: `['2023-01-01', '2023-06-30']`  OOS window: `['2023-07-01', '2023-12-31']`
- Lake root: `/Users/charleslyding/Documents/Projects/optionsrr/data/cache/orats_lake/historical`
- Bars root: `/Users/charleslyding/Documents/Projects/optionsrr/data/cache/massive_bars/massive-stocks/by-ticker`
- Scratch artifact dir: `/Users/charleslyding/Documents/Projects/optionsrr/.claude/worktrees/wf_88863a57-ee1-5/optionsr_logs/build_2026_07_10/_leakage_probe_scratch`

## Verdict

- **Overall PASS: `true`**
- Probe (a) shuffled-trigger gate-clean: `true`
- Probe (b) one-bar-shift clean (no advance, no improvement): `true`
- Production manifests byte-unchanged: `true`

> Binding PASS = both probes do not advance, (b) shows no improvement on the primary discovery risk/robustness metrics (net Sharpe, DSR), and the production manifests are byte-identical before/after. Any metric that ticked up under the +1-day shift is enumerated VERBATIM in probe (b) review_flags and surfaced for operator review — not softened by the binding verdict.

## Probe (a) — SHUFFLED-TRIGGER

Trigger column permuted WITHIN each window (seeded) so triggers fire on random dates decoupled from the real IV signal; priced by the real `long_call` sim over the real chain. Expected GATE-CLEAN: no advance, discovery leg finds nothing.

| metric | baseline | shuffled |
| --- | --- | --- |
| status | ok | ok |
| gate_verdict | FAIL | FAIL |
| advanced | false | false |
| stage_b_verdict | FAIL | FAIL |
| delta1_verdict | SURVIVE | FAIL |
| underpowered | false | false |
| n_events_discovery | 36 | 31 |
| n_events_oos | 59 | 60 |
| net_sharpe | 3.05924 | -2.40513 |
| auc | 0.34375 | 0.453333 |
| path_ic | -0.0335994 | 0.222794 |
| dsr | 0.906598 | 0.0751945 |
| oos_net_sharpe | 14.9756 | 3.94898 |
| oos_dsr | 1 | 0.999873 |
| oos_hit_rate | 0.745763 | 0.4 |
| binom_p_oos | 0.000101861 | 0.95377 |
| net_pnl_sum_discovery | 1957.97 | -1951.79 |
| net_pnl_sum_oos | 58247.1 | 17613 |

- Shuffled advanced: `false`
- Probe (a) PASS: `true`

## Probe (b) — ONE-BAR-SHIFT

Every trade entered ONE trading day later than the runner's R9 `t+1` entry (execution on a staler signal, `t+2`); signal date / windows / edges / `event_times` unchanged. Shifted must NOT improve vs baseline (improvement = leakage smell).

| metric | baseline (t+1) | shifted (t+2) |
| --- | --- | --- |
| status | ok | ok |
| gate_verdict | FAIL | FAIL |
| advanced | false | false |
| stage_b_verdict | FAIL | FAIL |
| delta1_verdict | SURVIVE | SURVIVE |
| underpowered | false | false |
| n_events_discovery | 36 | 36 |
| n_events_oos | 59 | 58 |
| net_sharpe | 3.05924 | 1.55044 |
| auc | 0.34375 | 0.394231 |
| path_ic | -0.0335994 | 0.103637 |
| dsr | 0.906598 | 0.735811 |
| oos_net_sharpe | 14.9756 | 16.2482 |
| oos_dsr | 1 | 1 |
| oos_hit_rate | 0.745763 | 0.775862 |
| binom_p_oos | 0.000101861 | 1.5058e-05 |
| net_pnl_sum_discovery | 1957.97 | 884.11 |
| net_pnl_sum_oos | 58247.1 | 61632.4 |

Deltas (shifted t+2 minus baseline t+1):

- net Sharpe: `-1.5088`  DSR: `-0.170787`
- AUC: `0.0504808`  path-IC: `0.137236`
- OOS net Sharpe: `1.27259`  OOS hit-rate: `0.0300994`
- Shifted advanced: `false`
- Primary risk/robustness metrics (net Sharpe, DSR) improved beyond tol (1e-06): `false`

**Review flags (verbatim, un-softened) — anomalies present: `true`:**

- auc improved under +1-day staleness: 0.34375 -> 0.394231 (delta +0.0504808); still on the same side of its 0.55 ship threshold
- path_ic improved under +1-day staleness: -0.0335994 -> 0.103637 (delta +0.137236); CROSSES its 0.04 ship threshold in isolation
- oos_net_sharpe improved under +1-day staleness: 14.9756 -> 16.2482 (delta +1.27259)
- oos_hit_rate improved under +1-day staleness: 0.745763 -> 0.775862 (delta +0.0300994)

Context for operator adjudication (objective facts, not a dismissal):

- The binding advancement verdict is UNCHANGED: both variants FAIL, neither advances. The composite four-metric gate is a conjunction; AUC (0.39 < 0.55) and DSR (0.74 < 0.95) keep the shifted variant FAIL even though path-IC crosses 0.04 in isolation.
- The primary risk/robustness metrics (net Sharpe 3.06 -> 1.55, DSR 0.907 -> 0.736) DEGRADE under staleness — the direction a legitimate contemporaneous signal is expected to move.
- Edge magnitudes (|signal - threshold|) are IDENTICAL across variants (same signals, same windows; only the execution date differs), so the AUC / path-IC upticks are a per-event PnL re-timing on a 36-event discovery sample, not a change in signal content.
- The OOS leg is a single long call held through the 2023-H2 SPY/QQQ rally, so OOS Sharpe/hit-rate are dominated by long-call market beta; a one-day entry shift in a trending tape moves terminal payoff little.
- These flags remain OPEN for operator review; the harness does not adjudicate them away.

- Probe (b) binding PASS: `true`

## Ledger / manifest guard

> Null probes are NOT research trials. This harness calls EdgeCampaignRunner.run + evaluate_gate directly (never the loop); the runner's only durable write is the campaign artifact, pointed at the scratch dir above. No trial_manifest.json / generated_trial_manifest.json writer is imported or invoked.

| manifest | sha256 before | sha256 after | unchanged |
| --- | --- | --- | --- |
| `generated_trial_manifest.json` | `33de6dc8304221e18285085585775c0d11a607ea011bf73a03ed45b6e693a09b` | `33de6dc8304221e18285085585775c0d11a607ea011bf73a03ed45b6e693a09b` | true |
| `trial_manifest.json` | `e95147f432f8c8e25e3ce0562a688ac27d394e0750f76bc775dc5c4368e3bd1a` | `e95147f432f8c8e25e3ce0562a688ac27d394e0750f76bc775dc5c4368e3bd1a` | true |

- All manifests unchanged: `true`
