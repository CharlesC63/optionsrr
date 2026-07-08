# PR-Gate-DSR-zero-stdev-guard — Lead Prompt

## Context
Smoke #3 (cid `CAMP-3da2033600d24256`, 2026-06-08 20:25 ET) became the **first cycle in OptionsRR history to reach gate evaluation**. The autonomous loop:
1. Pulled lake data (post EDGE-01 derived columns from PR #126),
2. Ran the iron-condor simulator over the OOS window,
3. Called `delta1_oos_verdict` from `gates.py`,
4. Crashed inside `deflated_sharpe` at `src/optionsr/lib/afml/dsr.py:94` with `ValueError: returns have zero standard deviation`.

This is **not a loop/data bug**. It is a missing degenerate-input guard in DSR. Iron-condor PnL on the sample window came out constant across all `n` trades (every trade had identical net P&L). `np.std(arr, ddof=1) == 0.0` ⇒ DSR raises ⇒ gate explodes ⇒ no `final_report.md` is written ⇒ cycle is unreviewable.

## Why a guard is the correct fix (not a silent recompute)

`gates.py:delta1_oos_verdict` (line 547+) and `gates.py:stage_b_verdict` (line 395+) **both** already handle a non-finite DSR correctly:

```python
# gates.py:472-481 (Stage B)
dsr = (
    float(deflated_sharpe(pd.Series(arr), trial_count=n_study, kurtosis_method="pearson"))
    if n >= STAGE_A_MIN_EVENTS
    else float("nan")
)
...
underpowered = bool(n < STAGE_A_MIN_EVENTS or n < min_btl_events or not np.isfinite(dsr))
if underpowered:
    return StageBGateResult(..., "UNDERPOWERED")
```

```python
# gates.py:564-585 (Delta-1 OOS)
dsr = (
    float(deflated_sharpe(pd.Series(arr), trial_count=n_trials, kurtosis_method="pearson"))
    if n >= STAGE_A_MIN_EVENTS
    else float("nan")
)
...
underpowered = bool(n < STAGE_A_MIN_EVENTS or n < min_btl_events)
crit_delta1 = bool(... and np.isfinite(dsr) and dsr > SHIP_DSR_MIN)
if underpowered:
    verdict = "UNDERPOWERED"
elif crit_binom and crit_delta1:
    verdict = "SURVIVE"
else:
    verdict = "FAIL"
```

If DSR returned `nan` on zero-stdev, **Delta-1 would correctly route to FAIL** (mean=0, sharpe=0, DSR=nan ⇒ `crit_delta1` is False, and `underpowered` is False if `n>=30`), and **Stage B would route to UNDERPOWERED** via the `not np.isfinite(dsr)` term.

This matches the existing pathological-variance branch in DSR (lines 102-105):

```python
if sr_var <= 0.0:
    # Pathological: heavy-skew + heavy-kurt with extreme SR can drive
    # the analytical variance negative. Clip to a tiny positive number
    # so the DSR returns a degenerate ~1 or ~0 rather than NaN.
    sr_var = 1e-12
```

DSR already chooses "return a degenerate number" over "raise" for other pathological inputs. The zero-stdev case is the lone holdout and was an oversight.

## The Fix

`src/optionsr/lib/afml/dsr.py`, around line 91-94 — replace:

```python
mean = float(np.mean(arr))
std = float(np.std(arr, ddof=1))
if std == 0.0:
    raise ValueError("returns have zero standard deviation")
```

with:

```python
mean = float(np.mean(arr))
std = float(np.std(arr, ddof=1))
if std == 0.0:
    # Degenerate: every observation is identical. The "true Sharpe positive"
    # question is ill-posed (variance is zero, so any positive mean is
    # infinitely Sharpe and any zero/negative mean is unscored).
    # Returning NaN routes upstream gate logic to UNDERPOWERED / FAIL via
    # ``np.isfinite(dsr)`` checks (see gates.delta1_oos_verdict and
    # gates.stage_b_verdict) rather than crashing the cycle.
    return float("nan")
```

Update the docstring `Raises:` section: remove the "zero standard deviation" raise from the contract (it now returns NaN); keep `trial_count < 1` and `kurtosis_method` and `T < 30` raises (these are upstream contract errors, not data degeneracies).

## Tests

Add to `tests/lib/afml/test_dsr.py`:

```python
def test_zero_stdev_returns_nan_not_raises():
    """Constant returns are a degenerate-but-not-illegal input. DSR returns
    NaN so gates can route to UNDERPOWERED/FAIL via ``np.isfinite`` checks."""
    constant = pd.Series([0.05] * 60)
    result = deflated_sharpe(constant, trial_count=10)
    assert np.isnan(result)


def test_zero_returns_returns_nan_not_raises():
    """All-zero returns (no trades hit any threshold) also yield NaN."""
    zeros = pd.Series([0.0] * 60)
    result = deflated_sharpe(zeros, trial_count=10)
    assert np.isnan(result)
```

Add to `tests/lib/afml/test_gates.py` (or wherever delta1_oos_verdict is exercised):

```python
def test_delta1_oos_verdict_handles_constant_pnl():
    """Smoke #3 regression: when iron-condor sim produces identical PnL across
    all trades, gate must produce a verdict rather than raise."""
    arr = np.array([5.0] * 60)  # 60 identical wins
    result = delta1_oos_verdict(
        net_stopfill=arr,
        n_trials=10,
        binom_p=0.5,
        event_times=None,
    )
    # mean > 0, sharpe = inf/nan, DSR = nan ⇒ crit_delta1 False ⇒ FAIL
    # (n=60 >= STAGE_A_MIN_EVENTS=30 ⇒ not UNDERPOWERED)
    assert result.verdict in ("FAIL", "UNDERPOWERED")
    # crucial: this call must not raise
```

## Branch + Commit

- Branch: `fix/gate-dsr-zero-stdev-guard` off `main` (currently `0a8a8eb`).
- Commit message:

```
fix(afml): return NaN on zero-stdev returns instead of raising

The DSR's zero-stdev raise was a lone holdout: every other
pathological-input branch in deflated_sharpe (notably sr_var <= 0)
already returns a degenerate finite/NaN value rather than crashing.
Both callsites in gates.py (stage_b_verdict and delta1_oos_verdict)
already check np.isfinite(dsr) and route to UNDERPOWERED/FAIL
accordingly — so a NaN return is the correct contract.

Crash surfaced in smoke #3 (CAMP-3da2033600d24256) when the
iron-condor simulator produced constant P&L across all OOS trades,
breaking gate evaluation and preventing the autonomous loop from
writing a final report.

The constant-P&L upstream condition is a separate (and likely real)
bug in the simulator's stop/target wiring. That will be addressed
in a follow-on PR. This PR ensures the LOCK-018 advancement gate is
robust to any zero-variance input regardless of root cause.
```

- **NO** `Co-Authored-By: Claude`, **NO** `🤖 Generated with Claude Code`. Hook will block; the verbal label is "LOCK-018 gate" or "advancement gate".

## Verification

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
git fetch origin && git worktree add -B fix/gate-dsr-zero-stdev-guard worktrees/dsr-guard origin/main
cd worktrees/dsr-guard
# apply the edit + tests
.venv/bin/python -m pytest tests/lib/afml/test_dsr.py tests/lib/afml/test_gates.py -xvs
.venv/bin/python -m pytest -x  # full suite
git add -A && git commit  # message above, NO Claude attribution
gh pr create --base main --title "fix(afml): return NaN on zero-stdev returns instead of raising" --body-file - <<'EOF'
## Summary
Returns `float("nan")` instead of raising `ValueError` when input returns have zero standard deviation. Both `gates.stage_b_verdict` and `gates.delta1_oos_verdict` already check `np.isfinite(dsr)` and route to UNDERPOWERED/FAIL — NaN is the correct contract.

## Why
Smoke #3 crashed inside DSR when the iron-condor simulator produced constant P&L across all OOS trades. This PR makes the gate robust to any zero-variance input.

## Follow-up
The upstream constant-P&L from `iron_condor_sim` is a separate bug (likely stop/target mechanics not firing) and will be addressed in a follow-on PR.

## Tests
- `test_zero_stdev_returns_nan_not_raises`
- `test_zero_returns_returns_nan_not_raises`
- `test_delta1_oos_verdict_handles_constant_pnl`
EOF
```

## Then

After merge, re-run smoke. Expected: cycle reaches gate, gate verdict = FAIL (constant P&L → no edge), `final_report.md` is written. Then open follow-on PR **PR-IC-Sim-Variance** to diagnose why iron-condor sim produces constant P&L (most likely cause: stop-loss / profit-target mechanics not wired into `simulate_iron_condor_pnl`).
