"""Tests for :mod:`optionsr.lib.afml.minbtl`."""

from __future__ import annotations

import math

import pytest

from optionsr.lib.afml.minbtl import (
    false_strategy_min_backtest_length,
    min_backtest_length,
)


class TestMinBacktestLength:
    def test_happy_path_returns_positive_int(self) -> None:
        # observed > target with default Gaussian kurtosis.
        n = min_backtest_length(target_sharpe=1.0, observed_sharpe=1.5)
        assert isinstance(n, int)
        assert n > 0
        # At α=0.05, z=1.6448... With gap=0.5, kurt=3, factor=1+(2/4)*2.25=2.125,
        # min_t = 1 + 2.7055 * 2.125 / 0.25 = 1 + 22.997 ≈ 24.
        assert 20 <= n <= 30

    def test_observed_equals_target_raises(self) -> None:
        with pytest.raises(ValueError, match="strictly greater"):
            min_backtest_length(target_sharpe=1.0, observed_sharpe=1.0)

    def test_observed_below_target_raises(self) -> None:
        with pytest.raises(ValueError, match="strictly greater"):
            min_backtest_length(target_sharpe=1.0, observed_sharpe=0.5)

    def test_invalid_kurtosis_raises(self) -> None:
        with pytest.raises(ValueError, match="kurtosis"):
            min_backtest_length(target_sharpe=0.0, observed_sharpe=1.0, kurtosis=0.0)

    def test_larger_gap_requires_fewer_observations(self) -> None:
        small_gap = min_backtest_length(target_sharpe=0.0, observed_sharpe=0.5)
        large_gap = min_backtest_length(target_sharpe=0.0, observed_sharpe=2.0)
        assert large_gap < small_gap

    def test_higher_kurtosis_requires_more_observations(self) -> None:
        normal = min_backtest_length(target_sharpe=0.0, observed_sharpe=1.0, kurtosis=3.0)
        heavy = min_backtest_length(target_sharpe=0.0, observed_sharpe=1.0, kurtosis=9.0)
        assert heavy > normal


class TestFalseStrategyMinBacktestLength:
    def test_single_trial_has_no_selection_floor(self) -> None:
        assert false_strategy_min_backtest_length(n_trials=1, target_annual_sharpe=1.0) == 0.0

    def test_monotone_increasing_in_trials(self) -> None:
        vals = [
            false_strategy_min_backtest_length(n_trials=n, target_annual_sharpe=1.0)
            for n in (2, 5, 10, 40, 200)
        ]
        assert all(vals[i] < vals[i + 1] for i in range(len(vals) - 1))

    def test_decreasing_in_target_sharpe(self) -> None:
        # A higher claimed Sharpe is easier to distinguish from selection luck.
        low = false_strategy_min_backtest_length(n_trials=40, target_annual_sharpe=1.0)
        high = false_strategy_min_backtest_length(n_trials=40, target_annual_sharpe=2.0)
        assert high < low

    def test_known_value_n40_sr1(self) -> None:
        # bracket(40) ≈ 2.190 → minBTL_years ≈ 4.79 → ~1208 trading days.
        days = false_strategy_min_backtest_length(n_trials=40, target_annual_sharpe=1.0)
        assert 1180.0 < days < 1230.0

    def test_periods_per_year_scales_linearly(self) -> None:
        d252 = false_strategy_min_backtest_length(
            n_trials=40, target_annual_sharpe=1.0, periods_per_year=252.0
        )
        d504 = false_strategy_min_backtest_length(
            n_trials=40, target_annual_sharpe=1.0, periods_per_year=504.0
        )
        assert d504 == pytest.approx(2.0 * d252)

    def test_quadratic_in_inverse_target(self) -> None:
        # MinBTL ∝ 1/SR*², so halving the target quadruples the requirement.
        base = false_strategy_min_backtest_length(n_trials=10, target_annual_sharpe=1.0)
        half = false_strategy_min_backtest_length(n_trials=10, target_annual_sharpe=0.5)
        assert half == pytest.approx(4.0 * base)
        assert math.isfinite(half)

    def test_invalid_n_trials_raises(self) -> None:
        with pytest.raises(ValueError, match="n_trials"):
            false_strategy_min_backtest_length(n_trials=0, target_annual_sharpe=1.0)

    def test_non_positive_target_raises(self) -> None:
        with pytest.raises(ValueError, match="target_annual_sharpe"):
            false_strategy_min_backtest_length(n_trials=10, target_annual_sharpe=0.0)

    def test_non_positive_periods_per_year_raises(self) -> None:
        with pytest.raises(ValueError, match="periods_per_year"):
            false_strategy_min_backtest_length(
                n_trials=10, target_annual_sharpe=1.0, periods_per_year=0.0
            )
