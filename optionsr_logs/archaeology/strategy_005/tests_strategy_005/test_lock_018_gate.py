"""Unit tests for the LOCK-018 gate hurdle helpers."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.strategies.strategy_005_vrp_ic_index.lock_018_gate import (
    bootstrap_sharpe_ci,
    cv_purged_embargoed,
    deflated_sharpe_pvalue,
    pbo_combinatorial,
)


def _strong_positive_pnl(n: int = 500, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.normal(loc=100.0, scale=200.0, size=n)


def _zero_skill_pnl(n: int = 500, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.normal(loc=0.0, scale=200.0, size=n)


def test_dsr_passes_on_strong_signal() -> None:
    res = deflated_sharpe_pvalue(
        _strong_positive_pnl(),
        span_years=2.0,
        n_trials=40,
    )
    assert res.dsr_pvalue < 0.05, f"strong-signal DSR p={res.dsr_pvalue} should be < 0.05"
    assert res.annualised_sharpe > 1.0


def test_dsr_fails_on_zero_skill() -> None:
    res = deflated_sharpe_pvalue(
        _zero_skill_pnl(),
        span_years=2.0,
        n_trials=40,
    )
    assert res.dsr_pvalue > 0.05, f"zero-skill DSR p={res.dsr_pvalue} should be > 0.05"


def test_dsr_handles_small_n() -> None:
    """N<4 returns degenerate output without raising."""
    res = deflated_sharpe_pvalue(
        np.array([1.0, -1.0]),
        span_years=1.0,
        n_trials=40,
    )
    assert res.dsr_pvalue == 1.0


def test_pbo_returns_nan_on_too_small_series() -> None:
    res = pbo_combinatorial(np.arange(5, dtype=np.float64), n_sub_periods=10)
    assert np.isnan(res.pbo)


def test_pbo_below_half_on_consistent_strategy() -> None:
    """A positive-mean i.i.d. series should not exhibit overfitting (PBO < 0.5)."""
    res = pbo_combinatorial(_strong_positive_pnl(n=300), n_sub_periods=10)
    assert res.pbo < 0.5, f"PBO {res.pbo} should be < 0.5 for a stationary positive strategy"
    assert res.n_partitions == 252  # C(10,5)


def test_bootstrap_ci_reproducible_and_brackets_point() -> None:
    pnl = _strong_positive_pnl(n=400, seed=1)
    a = bootstrap_sharpe_ci(pnl, span_years=2.0, n_iters=500, seed=20260526)
    b = bootstrap_sharpe_ci(pnl, span_years=2.0, n_iters=500, seed=20260526)
    assert (a.point_sharpe, a.lower, a.upper) == (b.point_sharpe, b.lower, b.upper)
    assert a.lower <= a.point_sharpe <= a.upper
    # Lower bound positive on a strong-signal series.
    assert a.lower > 0


def test_bootstrap_ci_can_straddle_zero_on_zero_skill() -> None:
    res = bootstrap_sharpe_ci(_zero_skill_pnl(n=200), span_years=2.0, n_iters=500)
    # CI should include zero (or very close) for a zero-mean series.
    assert res.lower < 0.5 and res.upper > -0.5


def test_cv_consistency_passes_on_positive_signal() -> None:
    res = cv_purged_embargoed(
        _strong_positive_pnl(n=500),
        span_years=2.0,
        n_folds=5,
        embargo_events=5,
    )
    assert res.n_folds == 5
    assert res.consistent_folds >= 4, f"only {res.consistent_folds}/5 folds positive"
    assert res.mean_fold_sharpe > 0.5


def test_cv_consistency_handles_too_small() -> None:
    res = cv_purged_embargoed(np.array([1.0, 2.0, 3.0]), span_years=0.1, n_folds=5)
    # n=3 < n_folds=5 → returns empty tuple gracefully.
    assert res.per_fold_sharpe == tuple()
    assert res.consistent_folds == 0


def test_dsr_pandas_series_input() -> None:
    """Accepts pd.Series as well as np.ndarray."""
    s = pd.Series(_strong_positive_pnl(n=200, seed=5))
    res = deflated_sharpe_pvalue(s, span_years=1.0, n_trials=40)
    assert res.n_observations == 200
    assert not np.isnan(res.dsr_pvalue)


def test_pbo_partition_count_for_M_8() -> None:
    """C(8,4) = 70 partitions when n_sub_periods=8."""
    res = pbo_combinatorial(_strong_positive_pnl(n=200), n_sub_periods=8)
    assert res.n_partitions == 70


@pytest.mark.parametrize("ci_level,alpha_tail", [(0.95, 0.025), (0.90, 0.05)])
def test_bootstrap_ci_level_widens_with_alpha(ci_level: float, alpha_tail: float) -> None:
    pnl = _strong_positive_pnl(n=300, seed=2)
    res = bootstrap_sharpe_ci(pnl, span_years=2.0, n_iters=300, ci_level=ci_level, seed=20260526)
    assert res.ci_level == ci_level
    # 95% CI is wider than 90%.
    if ci_level == 0.95:
        r90 = bootstrap_sharpe_ci(pnl, span_years=2.0, n_iters=300, ci_level=0.90, seed=20260526)
        assert (res.upper - res.lower) >= (r90.upper - r90.lower) - 1e-9
