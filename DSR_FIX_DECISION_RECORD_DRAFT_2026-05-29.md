# LOCK-0NN (DRAFT) · Deflated Sharpe Ratio computation correctness fix
Date: 2026-05-29
Status: DRAFT — awaiting branch + Board review + ratification (assign next free LOCK slot)
Methodology basis: AFML §14.2; Bailey & López de Prado (2014), *The Deflated Sharpe Ratio* eqs. 9 & 17

> This is a **correctness fix to make the code match the already-cited methodology**, not a
> change to promotion thresholds. `config/ship_rule.yaml` (LOCK-018) is **unchanged**; its
> hash-pin is unaffected. No threshold is loosened.

## 1. Decision

Correct `src/optionsr/lib/afml/dsr.py::deflated_sharpe` so the selection-bias hurdle
(expected maximum Sharpe under the null) is scaled by σ_SR, per Bailey-LdP eq. 17:

```
E[max SR] = σ_SR · ( (1−γ)·Φ⁻¹(1−1/N) + γ·Φ⁻¹(1−1/(N·e)) )
```

The prior implementation omitted σ_SR (implicitly σ_SR = 1), leaving the bracket — a
dimensionless quantity in units of σ_SR — in raw per-bar-Sharpe units.

## 2. Defect and impact

- **Defect:** hurdle computed as `(1−γ)·z1 + γ·z2` with no σ_SR factor.
- **Impact:** with a realistic per-event Sharpe (~0.1) and `sr_std` ~0.04, the hurdle was
  ≈2.19 in Sharpe units, so `z = (SR − hurdle)/sr_std ≈ −48` and **DSR ≈ 0 for any
  strategy with `trial_count > 1`, regardless of true skill.** Only `trial_count = 1`
  (hurdle = 0) produced a non-degenerate value — which is also why an `n_trials=1`
  advancement attempt was the only path that could ever pass. The gate that governs all
  advancement was, in effect, miscalibrated to auto-reject every honestly-searched strategy.
- **Scope:** affects the canonical gate path `promotion/gate.py` → `pipeline/ship_metrics.py`
  → `lib/afml/dsr.py`. The strategy-local `lock_018_gate.py::deflated_sharpe_pvalue` already
  scaled by `sr_std`, so the Strategy 005 DOUBLE-RED verdict is **unaffected**.

## 3. Change

1. Compute `sr_std` first; introduce `σ_SR = std(trial_sharpes)` when an optional new
   keyword-only `trial_sharpes` array (≥2 finite values) is supplied, else fall back to
   `σ_SR = sr_std` (the standard AFML §14.2 simplification, consistent with the
   strategy-local gate). `expected_max_sr = σ_SR · bracket`; `N=1 ⇒ hurdle 0` (plain PSR).
2. Public signature change is additive (`trial_sharpes=None`), backward-compatible with both
   existing callers.
3. **Follow-up (same or next PR):** collapse `lock_018_gate.py::deflated_sharpe_pvalue` to
   delegate to the lib (`pvalue = 1 − deflated_sharpe(...)`). The lib's variance term
   `(γ4_raw − 1)/4` is the AFML-correct form; the strategy-local `excess/4` is slightly
   anti-conservative. Delegation unifies on the correct math.

## 4. Evidence (reproduced standalone; `outputs/verify_dsr2.py`)

| per-event SR | N | DSR before | DSR after |
|---|---|---|---|
| 0.12 | 1 | 0.997 | 0.997 |
| 0.12 | 5 | 0.000 | 0.943 |
| 0.12 | 40 | 0.000 | 0.720 |
| 0.12 | 1000 | 0.000 | 0.315 |
| 0.30 | 40 | 0.000 | 1.000 |

- N=1 equals the closed-form PSR to 1e-9.
- After-fix lib matches `lock_018_gate` to ≤3.3e-3 (≤1.3e-6 at SR 0.30).
- Deflation is smooth and strictly monotone decreasing in N; range always [0,1].

## 5. Tests

`tests/afml/test_dsr.py` gains six regression tests, including a guard that fails if a
modest real edge (SR≈0.12, N=40) is ever auto-zeroed again, a strong-edge pass-at-N=40
test, monotonicity-with-meaningful-spread, an N=1-equals-PSR check, and a `trial_sharpes`
dispersion-controls-the-hurdle property test.

## 6. Consequences / required follow-up

1. **Re-run any advancement-gate verdict that used `promotion/gate.py`** (production path)
   under the fixed DSR. Verdicts via the strategy-local gate are unchanged.
2. Strategy 005 deprecation stands (used the ~correct local gate; no edge regardless).
3. Recommend Board review (Auditor: AFML-formula line check; Tester: `pytest tests/afml/test_dsr.py`; Risk: confirm no threshold change).

## 7. Sign-off
- Auditor: __________
- Tester:  __________
- Risk:    __________

— end DRAFT —
