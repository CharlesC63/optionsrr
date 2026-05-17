"""Tests for :mod:`optionsr.lib.afml.dsr`."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.lib.afml.dsr import deflated_sharpe


def _gaussian_returns(mean: float, std: float, T: int, seed: int = 0) -> pd.Series:
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(mean, std, size=T))


class TestDeflatedSharpe:
    def test_strong_sharpe_few_trials_yields_near_one(self) -> None:
        # Mean 0.10, std 0.10 -> per-bar SR=1.0, very strong over 500 bars.
        returns = _gaussian_returns(0.10, 0.10, T=500, seed=0)
        dsr = deflated_sharpe(returns, trial_count=1)
        assert 0.95 < dsr <= 1.0

    def test_zero_alpha_many_trials_yields_near_zero(self) -> None:
        # Zero mean returns with very many trials -> DSR collapses.
        returns = _gaussian_returns(0.0, 0.10, T=500, seed=1)
        dsr = deflated_sharpe(returns, trial_count=1000)
        assert 0.0 <= dsr <= 0.5

    def test_more_trials_lower_dsr_monotone(self) -> None:
        returns = _gaussian_returns(0.05, 0.10, T=500, seed=2)
        dsr_low = deflated_sharpe(returns, trial_count=1)
        dsr_high = deflated_sharpe(returns, trial_count=500)
        assert dsr_high < dsr_low

    def test_pearson_vs_fisher_kurtosis_agree(self) -> None:
        # The two kurtosis conventions should produce identical DSRs because
        # the formula always uses raw (Pearson) kurtosis internally.
        returns = _gaussian_returns(0.02, 0.10, T=400, seed=4)
        dsr_p = deflated_sharpe(returns, trial_count=10, kurtosis_method="pearson")
        dsr_f = deflated_sharpe(returns, trial_count=10, kurtosis_method="kurtosis")
        assert dsr_p == pytest.approx(dsr_f, abs=1e-10)

    def test_invalid_trial_count_raises(self) -> None:
        returns = _gaussian_returns(0.01, 0.10, T=100)
        with pytest.raises(ValueError, match="trial_count"):
            deflated_sharpe(returns, trial_count=0)

    def test_invalid_kurtosis_method_raises(self) -> None:
        returns = _gaussian_returns(0.01, 0.10, T=100)
        with pytest.raises(ValueError, match="kurtosis_method"):
            deflated_sharpe(returns, trial_count=1, kurtosis_method="foo")  # type: ignore[arg-type]

    def test_short_series_raises(self) -> None:
        returns = pd.Series([0.01] * 10)
        with pytest.raises(ValueError, match="length must be"):
            deflated_sharpe(returns, trial_count=1)

    def test_zero_std_raises(self) -> None:
        returns = pd.Series([0.01] * 50)
        with pytest.raises(ValueError, match="zero standard deviation"):
            deflated_sharpe(returns, trial_count=1)

    def test_returns_in_unit_interval(self) -> None:
        returns = _gaussian_returns(0.03, 0.10, T=300, seed=5)
        for n in [1, 10, 100, 1_000, 10_000]:
            dsr = deflated_sharpe(returns, trial_count=n)
            assert 0.0 <= dsr <= 1.0
