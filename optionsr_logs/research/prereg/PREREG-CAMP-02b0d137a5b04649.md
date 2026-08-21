# PREREG CAMP-02b0d137a5b04649

**Committed:** 2026-08-21T04:14:38.278046+00:00
**Hypothesis:** H-5bede2cd-BACKLOG
**Sleeve:** EDGE-13-squeeze-ultra-system
**Edge:** EDGE-13-squeeze-ultra-system
**Repo HEAD (campaign start):** abd201645faf133e8854663eb4afff2b4f3b4b45
**config/costs.yaml sha256 (LOCK-005):** 3cd35a87bf882c45daca146ec6fd637a0ff5b95c51cf2d770df8cff045f6f379

## Reproducibility manifest (institutional #34/#71 — additive, report-only)
**PYTHONHASHSEED:** unset (hash randomization active; runner determinism does not rely on it)
**Process-global RNG seeding:** none — the research runner sets no process-global numpy/random seed; the pipeline's stochastic steps use explicitly-seeded local generators (``numpy.random.default_rng`` with fixed integer seeds), so results are deterministic without a process seed.
**Python:** 3.12.12
**numpy:** 1.26.4
**pandas:** 2.3.3
**scipy:** 1.17.1
**Coverage snapshot (registry as-of token):** bars:2016-07-05..2026-07-02,cores:2023-01-01..2024-06-30,dailies:2023-01-01..2024-06-30,iv_surface:2007-01-03..2026-06-24,strikes:2007-01-03..2026-06-24,underlying_features:2016-07-11..2026-07-09

Report-only provenance: this manifest pins the seed policy, environment library versions, and the data-coverage snapshot for third-party recreation; it does NOT enter the deterministic four-metric gate and changes no verdict.

## Pre-registered windows (B2 — the campaign runs EXACTLY these)
**Discovery:** 2022-01-01 .. 2024-04-27
**OOS:** 2024-07-01 .. 2025-06-30
**Source:** env-override (windows.resolve_windows provenance: 'derived' = registry-derived under the R10 inequalities; 'env-override' = the four RESEARCH_* env dates, validated by the same inequalities)

## Pre-registered gate parameters (D1.3 — STAGED LOCK-027 amendment 001)
**H_max (max holding horizon, TRADING DAYS):** 21 — DEFAULT — this hypothesis declares none, so the gate applies `gates.DEFAULT_H_MAX_TRADING_DAYS` = 21
**Newey-West bandwidth L = 2 * H_max:** 42
**Use:** both gate legs SUM all events sharing a trade date and annualize the resulting calendar-day series by `sqrt(trade_dates_per_year) * mean / sqrt(LRV)` at that bandwidth, where `trade_dates_per_year` is the MEASURED trade-date rate (`n_trade_dates / span_years`; ~252 for a session-dense campaign, never a hardcoded 252 — D1.2(a)). H_max is DATA declared here in advance; it is never fitted from the campaign's realized returns, and it moves no LOCK-027 threshold.

## Pre-registered priced object (B2 — what the sims will price)
**Structure:** debit_vertical
**long_delta:** 0.4
**short_delta:** 0.2
**target_dte:** 30
**target_dte_low:** 25
**target_dte_high:** 35
**entry_timing:** t+1 (default; declared only when a seed etches a non-default fill timing — R9 dataset exemptions per the pinned Repo HEAD above)
**Universe:** [] (policy: liquid_chain)
**Exit policy (verbatim):**
deck: 1/3 off at +1.5x ATR(14), 1/3 at +2.5x ATR(14), conditions-stop on EMA-stack break — DOCUMENTED ONLY; the v1 campaign prices the wired sim's own hold/exit semantics (spec.yaml exit_policy)
**Exit-policy sha256:** 6eac25ed9547c3ca058933ebfedbe764033a644fae77c708dcda991aeb9bdf16
**Managed exit pricing (R1):** params managed: true
**Managed exit policy (verbatim, canonical JSON):**
{"favorable_direction": 1, "reference_lots": 3, "rules": [{"atr_multiple": 1.5, "atr_period": 14, "kind": "atr_target", "lots": 1}, {"atr_multiple": 2.5, "atr_period": 14, "kind": "atr_target", "lots": 1}, {"fast_ema": 8, "kind": "ema_cross_stop", "slow_ema": 21}]}
**Managed exit-policy sha256:** 6623fc7e1b46a96064c5eb91e4fa23509062f3a28f229632652c034f66e159c7

## Mechanism (required)
Volatility compression (Bollinger inside the Keltner envelope) marks positioning withdrawal; the release resolves directionally because re-leveraging by systematic vol-target and momentum flows is auto-correlated, and the 8/13/21 pullback entry buys that flow where trend-following funds re-accumulate. Full prereg: sleeves/H3/squeeze_ultra/spec.yaml (etched, hash-pinned).

## Params
{'edge_id': 'EDGE-13-squeeze-ultra-system', 'family': 'system_primary', 'readiness': 'runnable', 'dataset': 'system:squeeze_ultra', 'trigger_column': 'system_score', 'trigger_op': '>', 'trigger_threshold': None, 'trigger': 'system:squeeze_ultra.system_score > grid[50.0, 55.0, 60.0, 65.0, 70.0]', 'structure': 'debit_vertical', 'confirmation': 'the score itself composes squeeze release + EMA-stack alignment + entry-zone proximity (70 = release + full alignment exactly; 50 = half-credit on all components); options-data conditioning (S-IV) is the meta-label phase, not this trigger', 'stops': "deck: 1/3 off at +1.5x ATR(14), 1/3 at +2.5x ATR(14), conditions-stop on EMA-stack break — DOCUMENTED ONLY; the v1 campaign prices the wired sim's own hold/exit semantics (spec.yaml exit_policy)", 'sample_target': 25, 'universe': [], 'trigger_threshold_grid': [50.0, 55.0, 60.0, 65.0, 70.0], 'long_delta': 0.4, 'short_delta': 0.2, 'target_dte': 30, 'target_dte_low': 25, 'target_dte_high': 35, 'universe_policy': 'liquid_chain', 'managed': True, 'exit_policy': {'reference_lots': 3, 'favorable_direction': 1, 'rules': [{'kind': 'atr_target', 'atr_period': 14, 'atr_multiple': 1.5, 'lots': 1}, {'kind': 'atr_target', 'atr_period': 14, 'atr_multiple': 2.5, 'lots': 1}, {'kind': 'ema_cross_stop', 'fast_ema': 8, 'slow_ema': 21}]}, 'correlation_id': 'CAMP-02b0d137a5b04649'}

Committed FIRST, before the campaign runs (the git-order discipline). The deterministic four-metric advancement gate disposes; the Hypothesis agent has zero trading authority.
