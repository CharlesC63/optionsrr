# PREREG CAMP-8c00c20719e543e5

**Committed:** 2026-08-20T17:49:35.672771+00:00
**Hypothesis:** H-b2719007-BACKLOG
**Sleeve:** EDGE-15-weekly-wires-system
**Edge:** EDGE-15-weekly-wires-system
**Repo HEAD (campaign start):** 89bea2815b7506a80b9f8ef4e566cc7fd1414796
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
**Structure:** put_credit_vertical
**long_delta:** 0.3
**short_delta:** 0.5
**target_dte:** 21
**target_dte_low:** 15
**target_dte_high:** 30
**entry_timing:** t+1 (default; declared only when a seed etches a non-default fill timing — R9 dataset exemptions per the pinned Repo HEAD above)
**Universe:** [] (policy: liquid_chain)
**Exit policy (verbatim):**
deck: GTC buyback at 80% max profit, out by Wednesday of expiry week, never hold to expiration — DOCUMENTED ONLY; the v1 campaign prices the wired sim's own hold-to-expiry intrinsic settlement (spec.yaml exit_policy)
**Exit-policy sha256:** 7136784fb66c5a4222d935451138f01f08e9bedc95ea1e63b7f163ded4a166af
**Managed exit pricing (R1):** params managed: true
**Managed exit policy (verbatim, canonical JSON):**
{"favorable_direction": 1, "reference_lots": 1, "rules": [{"fraction": 0.8, "kind": "profit_target"}, {"dte_days": 2, "kind": "exit_at_dte"}]}
**Managed exit-policy sha256:** 4c5730ea8a1cd3350cda84e852fbeae5275738c494b1530e942e10bfac8b39cc

## Mechanism (required)
Completed-period statistical levels (L1/L2) are focal points: dip-buyers, systematic rebalancers, and market-maker inventory mean-reversion supply bounce demand at first tests, while hedgers bid short-dated put premium for protection exactly there; selling the put spread at the first test monetizes that fear premium with defined risk. Full prereg: sleeves/H2/weekly_wires/spec.yaml (etched, hash-pinned).

## Params
{'edge_id': 'EDGE-15-weekly-wires-system', 'family': 'system_primary', 'readiness': 'runnable', 'dataset': 'system:weekly_wires', 'trigger_column': 'system_score', 'trigger_op': '>', 'trigger_threshold': None, 'trigger': 'system:weekly_wires.system_score > grid[50.0, 55.0, 60.0, 65.0, 70.0]', 'structure': 'put_credit_vertical', 'confirmation': 'the score itself composes weekly-trend qualification + level-test proximity + first-touch ordinal; options-data conditioning (S-IV) is the meta-label phase, not this trigger', 'stops': "deck: GTC buyback at 80% max profit, out by Wednesday of expiry week, never hold to expiration — DOCUMENTED ONLY; the v1 campaign prices the wired sim's own hold-to-expiry intrinsic settlement (spec.yaml exit_policy)", 'sample_target': 25, 'universe': [], 'trigger_threshold_grid': [50.0, 55.0, 60.0, 65.0, 70.0], 'long_delta': 0.3, 'short_delta': 0.5, 'target_dte': 21, 'target_dte_low': 15, 'target_dte_high': 30, 'universe_policy': 'liquid_chain', 'managed': True, 'exit_policy': {'reference_lots': 1, 'favorable_direction': 1, 'rules': [{'kind': 'profit_target', 'fraction': 0.8}, {'kind': 'exit_at_dte', 'dte_days': 2}]}, 'correlation_id': 'CAMP-8c00c20719e543e5'}

Committed FIRST, before the campaign runs (the git-order discipline). The deterministic four-metric advancement gate disposes; the Hypothesis agent has zero trading authority.
