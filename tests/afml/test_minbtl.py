"""Tests for :mod:`optionsr.lib.afml.minbtl`."""

from __future__ import annotations

import pytest

from optionsr.lib.afml.minbtl import min_backtest_length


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
