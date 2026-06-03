"""Unit tests for the beta/alpha diagnostic primitives (hand-computed)."""

from __future__ import annotations

import numpy as np
import pytest

from optionsr.sleeves.A.beta_alpha import (
    contiguous_runs,
    daily_portfolio_returns,
    ols_beta_alpha,
    placebo_sharpes,
    sharpe,
)

NAN = float("nan")


def test_daily_portfolio_returns_hand_computed() -> None:
    n = 6
    ret_grid = {
        "A": np.array([NAN, 0.10, 0.20, 0.30, 0.40, 0.50]),
        "B": np.array([NAN, 0.01, 0.02, 0.03, 0.04, 0.05]),
    }
    # A held (0,2] → grid days 1,2 ; B held (1,3] → grid days 2,3.
    positions = [("A", 0, 2), ("B", 1, 3)]
    port, tim = daily_portfolio_returns(positions, ret_grid, n, rt_cost=0.0004)
    # day0 flat; day1 only A (0.10-0.0002); day2 A(0.20-0.0002)+B(0.02-0.0002) mean;
    # day3 only B (0.03-0.0002); days4,5 flat.
    expected = np.array(
        [
            0.0,
            0.0998,
            (0.1998 + 0.0198) / 2.0,
            0.0298,
            0.0,
            0.0,
        ]
    )
    assert port == pytest.approx(expected, abs=1e-9)
    assert tim == pytest.approx(3 / 6)


def test_single_day_position_pays_full_round_trip() -> None:
    ret_grid = {"A": np.array([NAN, 0.10, 0.20])}
    port, tim = daily_portfolio_returns([("A", 0, 1)], ret_grid, 3, rt_cost=0.0004)
    assert port[1] == pytest.approx(0.10 - 0.0004)  # entry+exit same day
    assert port[2] == 0.0
    assert tim == pytest.approx(1 / 3)


def test_nan_returns_skipped_in_mean() -> None:
    ret_grid = {
        "A": np.array([NAN, 0.10, 0.20, 0.30]),
        "B": np.array([NAN, NAN, 0.02, 0.03]),  # B missing day1
    }
    port, _ = daily_portfolio_returns([("A", 0, 3), ("B", 0, 3)], ret_grid, 4, rt_cost=0.0)
    # day1: only A valid → 0.10 ; day2: mean(0.20, 0.02) ; day3: mean(0.30,0.03)
    assert port[1] == pytest.approx(0.10)
    assert port[2] == pytest.approx((0.20 + 0.02) / 2)


def test_sharpe_basic() -> None:
    assert sharpe(np.array([0.01, 0.01, 0.01])) == 0.0  # zero variance
    pos = sharpe(np.array([0.01, 0.02, 0.0, 0.015, -0.005] * 10))
    assert pos > 0


def test_contiguous_runs() -> None:
    assert contiguous_runs(np.array([False, True, True, False, True])) == [(1, 2), (4, 4)]
    assert contiguous_runs(np.array([False, False])) == []
    assert contiguous_runs(np.array([True, True, True])) == [(0, 2)]


def test_ols_beta_alpha_recovers_planted_params() -> None:
    rng = np.random.default_rng(0)
    x = rng.normal(0.0, 0.01, size=600)
    y = 1.5 * x + 0.0008 + rng.normal(0.0, 0.002, size=600)
    res = ols_beta_alpha(y, x, nw_lags=5)
    assert res.beta == pytest.approx(1.5, abs=0.15)
    assert res.alpha_daily == pytest.approx(0.0008, abs=0.0004)
    assert res.alpha_annual == pytest.approx(res.alpha_daily * 252, rel=1e-9)
    assert np.isfinite(res.alpha_tstat)
    assert "Newey-West" in res.method


def test_placebo_sharpes_deterministic_and_shaped() -> None:
    n = 60
    rng_ret = np.concatenate([[NAN], np.random.default_rng(1).normal(0.0005, 0.01, n - 1)])
    ret_grid = {"A": rng_ret, "B": rng_ret * 0.5}
    exit_pos = {"A": np.minimum(np.arange(n) + 5, n - 1), "B": np.minimum(np.arange(n) + 5, n - 1)}
    elig = {"A": np.arange(2, n - 6), "B": np.arange(2, n - 6)}
    counts = {"A": 4, "B": 4}
    a = placebo_sharpes(
        tickers=["A", "B"],
        ret_grid=ret_grid,
        exit_pos_by_ticker=exit_pos,
        eligible_by_ticker=elig,
        counts_by_ticker=counts,
        n_days=n,
        n_draws=50,
        seed=7,
    )
    b = placebo_sharpes(
        tickers=["A", "B"],
        ret_grid=ret_grid,
        exit_pos_by_ticker=exit_pos,
        eligible_by_ticker=elig,
        counts_by_ticker=counts,
        n_days=n,
        n_draws=50,
        seed=7,
    )
    assert a.shape == (50,)
    assert np.allclose(a, b)  # same seed → identical
