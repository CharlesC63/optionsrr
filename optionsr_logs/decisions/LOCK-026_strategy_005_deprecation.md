# LOCK-026 — Strategy 005 (VRP-IC-Index) DEPRECATED — DOUBLE-RED under honest deflation

**Date:** 2026-06-03
**Lock ID:** LOCK-026
**Status:** ACTIVE
**Sleeve:** strategy_005_vrp_ic_index
**Charter file:** `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`
**Basis:** PR-VolSell-LOCK-018-Gate-Rerun §9 Outcome D (DOUBLE-RED); the LOCK-018
gate rerun on the LOCK-024-locked variant.
**Hardened-gate context:** LOCK-025 (Phase-0 advancement-gate hardening).

---

## Decision

**Strategy 005 (VRP-IC-Index) is DEPRECATED.** Advancement is frozen; the
charter `status` is moved `paper → deprecated` by amendment in this PR. The
strategy fails the AFML statistical-hygiene gate **even on its own in-sample
data** once the campaign's honest trial count (N=40) is deflated for. The
structural parameters locked in LOCK-024 are **held unchanged** — this is a
statistical-hygiene verdict, not a parameter rejection.

---

## The DOUBLE-RED verdict (LOCK-018 gate rerun)

Run on the two label sets of the LOCK-024-locked `(0.08Δ wing, 21 DTE,
close_at_30pct, 0.30 short, SPY/QQQ/IWM)` variant, **n_trials = 40** (27
base-edge variants + 10 management thresholds + 3 wing deltas — no laundering
into N=1):

| Set | N | DSR p-value | PBO (informational) | Bootstrap 95% CI | CV folds | Verdict |
|---|---:|---|---|---|---|---|
| OOS (PR #95 walk-forward) | 543 | **p = 0.6719 [FAIL]** | 0.50 | [-0.053, 2.630] | 4/5 | **FAIL** |
| In-sample (PR #95 shuffle union) | 758 | **p = 0.1183 [FAIL]** | 0.50 | [0.923, 3.186] | 5/5 | **FAIL** |

The annualised Sharpes (OOS +1.167, IS +1.939) are **not statistically
distinguishable from chance** after deflating for the 40 trials this campaign
searched. The in-sample failure (p = 0.118 > 0.05) is the decisive signal: the
strategy fails AFML hygiene even on home data.

---

## Why the deprecation stands under the fixed DSR (LOCK-025 D1)

The DOUBLE-RED was produced by the **strategy-local** gate
(`strategies/strategy_005_vrp_ic_index/lock_018_gate.deflated_sharpe_pvalue`),
which was **already σ_SR-correct** (it scaled the selection hurdle by `sr_std`).
The σ_SR bug fixed in LOCK-025 D1 lived in the **lib** DSR
(`lib/afml/dsr.deflated_sharpe`) and the production path
(`optionsr.promotion.gate`) — **not** in the path that produced this verdict.
Re-running under the LOCK-025-unified gate therefore reconfirms FAIL; the
verdict is unaffected by the fix.

## Independent confirmation under the LOCK-025 hardened gate

- **minBTL guard (LOCK-025 D6):** `false_strategy_min_backtest_length(N=40,
  SR*=1.0) ≈ 1208 trading days`. Strategy 005's available window (Dec-2021 →
  May-2026 ≈ 1100 trading days) is **below** this floor — it independently fails
  the new minBTL non-promotable guard.
- **Faithful economics:** the faithful iron-condor simulation prices a -1.75
  Sharpe (`AUDIT_AND_PLAN_2026-05-29.md`); the "profitable" reading relied on
  optimistic Black-Scholes-mid fills and a hand-picked 3-ETF universe selected
  *after* the 23-ETF universe failed at -1.89 OOS Sharpe (LOCK-024 / PR #96).

---

## LOCK-024 structural parameters — held unchanged

The universe lock (SPY/QQQ/IWM) and the `structural_lock` block (wing_delta
0.08, target_dte 21, dte_band [18,28], close_at_30pct, short_delta 0.30,
cost_bps 5.0) remain on record exactly as etched. Deprecation does not amend
them; it freezes the sleeve's lifecycle.

## "Re-run verdicts via the production gate" (handoff Task 4)

Strategy 005 was **never** advanced through the production gate
(`optionsr.promotion.gate`); `models/registry.yaml` carries only
`regime_v0_1_0` in `current_paper`, not Strategy 005. There is therefore no
Strategy 005 production-gate verdict to re-run. As a precaution, any **other**
sleeve advanced through the production path under the pre-LOCK-025 lib DSR
(notably `regime_v0_1_0`) should be re-checked in a follow-up; note that with
`trial_count == 1` the buggy lib DSR equals the corrected DSR (the hurdle is 0
either way), so no status change is expected. That re-check is a separate
sleeve's concern and is out of scope for this gate-hardening PR.

---

## Charter amendment in this PR

`feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`:
- `status: paper` → `status: deprecated` (inline comment cites LOCK-026).
- Comment-block entry at end documenting the deprecation, the DOUBLE-RED
  verdict, and that LOCK-024 structural parameters are held unchanged.

The commit carries the LOCK-023 charter-amendment tagline and the charter is
re-pinned in `lock_manifest.txt`. This LOCK-026 record is appended to the
manifest.

---

## Conditions (revoke / reinstate if)

Strategy 005 may only be reinstated by a fresh advancement-gate **PASS** under
the LOCK-025 hardened gate — i.e. a materially different edge (better label
quality, a longer ORATS history that clears minBTL for the honest trial count,
or a genuinely smaller search). Reinstatement requires a new decision record
superseding this LOCK and a Group C Board review.

## Cross-references

- LOCK-024 (universe + structural lock; unchanged): `LOCK-024_decision_record.md`
- LOCK-025 (advancement-gate hardening): `LOCK-025_phase0_gate_hardening.md`
- DOUBLE-RED rerun report: `optionsr_logs/strategy_005/lock_018_rerun/REPORT.md`
- Companion analysis: repo-root `ROBUST_AND_PROFITABLE_PLAN_2026-05-29.md`,
  `AUDIT_AND_PLAN_2026-05-29.md`.

## Signatures (Group C Governance Board — recorded on advancement PR #100, 2026-06-03)

- Auditor: **PASS** — verified the DOUBLE-RED stands independent of PBO (in-sample DSR p=0.1183, OOS p=0.6719 both FAIL); LOCK-024 params held byte-for-byte.
- Tester:  **PASS** — reproduced minBTL(40, 1.0)=1208.04 days vs the ~1100-day window; charter `status: deprecated`; 9/9 CI green.
- Risk:    **PASS** — deprecation has no live-portfolio impact (Strategy 005 never live; `current_live` empty).
