"""Tests for :mod:`optionsr.lib.afml.dsr`."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy.stats import kurtosis, norm, skew

from optionsr.lib.afml.dsr import deflated_sharpe


def _gaussian_returns(mean: float, std: float, T: int, seed: int = 0) -> pd.Series:
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(mean, std, size=T))


def _series_with_sr(sr_target: float, T: int = 543, seed: int = 3) -> pd.Series:
    """Construct a return series with per-observation Sharpe == ``sr_target``
    (mean = sr_target, std = 1) so DSR behaviour is deterministic."""
    r = np.random.default_rng(seed).normal(0.0, 1.0, T)
    r = (r - r.mean()) / r.std(ddof=1)
    return pd.Series(r + sr_target)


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

    def test_zero_stdev_returns_nan_not_raises(self) -> None:
        # Constant returns are a degenerate-but-not-illegal input. DSR returns
        # NaN so gates route to UNDERPOWERED/FAIL via ``np.isfinite`` checks
        # rather than crashing the cycle (smoke #3, CAMP-3da2033600d24256).
        constant = pd.Series([0.05] * 60)
        assert np.isnan(deflated_sharpe(constant, trial_count=10))

    def test_zero_returns_returns_nan_not_raises(self) -> None:
        # All-zero returns (no trade hit any threshold) also yield NaN.
        zeros = pd.Series([0.0] * 60)
        assert np.isnan(deflated_sharpe(zeros, trial_count=10))

    def test_returns_in_unit_interval(self) -> None:
        returns = _gaussian_returns(0.03, 0.10, T=300, seed=5)
        for n in [1, 10, 100, 1_000, 10_000]:
            dsr = deflated_sharpe(returns, trial_count=n)
            assert 0.0 <= dsr <= 1.0

    # --- sigma_SR scaling regression suite (guards the LOCK-018 gate bug) ---

    def test_sigma_sr_scaling_modest_edge_not_auto_zeroed(self) -> None:
        # REGRESSION GUARD. A modest real edge (per-event SR ~0.12 over 543
        # events) must NOT collapse to ~0 once we admit more than one trial.
        # The pre-fix hurdle omitted sigma_SR (used sigma_SR == 1), which drove
        # DSR -> ~0.0000 for any N > 1 regardless of true skill. The fixed
        # hurdle scales by sigma_SR (defaulting to sr_std). Verified value
        # ~0.72 at N=40; assert it lands in a sane mid band.
        r = _series_with_sr(0.12)
        dsr = deflated_sharpe(r, trial_count=40)
        assert 0.5 < dsr < 0.95  # was 0.0000 under the bug

    def test_strong_edge_survives_many_trials(self) -> None:
        # A strong edge (per-event SR ~0.30) must still PASS the 0.95 hurdle at
        # N=40 — i.e. the gate can actually advance genuine skill. Impossible
        # under the pre-fix code, which auto-zeroed every N>1 strategy.
        r = _series_with_sr(0.30)
        assert deflated_sharpe(r, trial_count=40) > 0.95

    def test_deflation_smooth_and_monotone_in_trials(self) -> None:
        r = _series_with_sr(0.12)
        vals = [deflated_sharpe(r, trial_count=n) for n in (1, 5, 40, 1000)]
        assert vals[0] > vals[1] > vals[2] > vals[3]  # more trials -> lower DSR
        assert vals[0] - vals[2] > 0.1  # meaningful deflation, not a cliff to 0

    def test_n1_matches_closed_form_psr(self) -> None:
        # N=1 == no selection bias == plain Probabilistic Sharpe Ratio.
        r = _series_with_sr(0.12)
        arr = r.to_numpy()
        T = arr.size
        sr = arr.mean() / arr.std(ddof=1)
        g3 = float(skew(arr, bias=False))
        g4 = float(kurtosis(arr, fisher=False, bias=False))
        psr = float(
            norm.cdf(sr * np.sqrt(T - 1) / np.sqrt(1.0 - g3 * sr + ((g4 - 1.0) / 4.0) * sr**2))
        )
        assert deflated_sharpe(r, trial_count=1) == pytest.approx(psr, abs=1e-9)

    def test_trial_sharpes_dispersion_controls_hurdle(self) -> None:
        # Explicit cross-trial Sharpe dispersion (the true sigma_SR) sets the
        # hurdle: zero dispersion == no selection (equals N=1); wide dispersion
        # deflates hard.
        r = _series_with_sr(0.12)
        tight = deflated_sharpe(r, trial_count=40, trial_sharpes=np.full(40, 0.12))
        wide = deflated_sharpe(r, trial_count=40, trial_sharpes=np.linspace(-1.0, 1.0, 40))
        assert tight > wide
        assert tight == pytest.approx(deflated_sharpe(r, trial_count=1), abs=1e-9)
