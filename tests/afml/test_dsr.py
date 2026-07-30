"""Tests for :mod:`optionsr.lib.afml.dsr`."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt
import pandas as pd
import pytest
from scipy.stats import kurtosis, norm, skew

from optionsr.lib.afml.dsr import (
    SIGMA_SR_BASIS_NOTE,
    TRIAL_SHARPE_PERIODS_PER_YEAR,
    TRIAL_SHARPE_SCALE_RATIO_MAX,
    TRIAL_SHARPE_UNITS,
    assert_trial_sharpe_units,
    deflated_sharpe,
)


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
        # deflates hard. R9(a) / LOCK-035 amendment 002: the arrays must now
        # carry their unit tags, and the pools must be PER-EVENT plausible --
        # the pre-R9(a) `wide` pool linspace(-1.0, 1.0, 40) had a median |SR| of
        # 0.5128, 4.27x this candidate's own per-event scale of 0.12, which the
        # units tripwire (correctly) rejects as annualized-looking. The narrower
        # per-event pool below preserves both assertions.
        r = _series_with_sr(0.12)
        tight = deflated_sharpe(
            r,
            trial_count=40,
            trial_sharpes=np.full(40, 0.12),
            trial_sharpes_units="per_event",
            trial_sharpes_periods_per_year=1.0,
        )
        wide = deflated_sharpe(
            r,
            trial_count=40,
            trial_sharpes=np.linspace(-0.30, 0.30, 40),
            trial_sharpes_units="per_event",
            trial_sharpes_periods_per_year=1.0,
        )
        assert tight > wide
        assert tight == pytest.approx(deflated_sharpe(r, trial_count=1), abs=1e-9)


class TestHacBasis:
    """STAGED LOCK-027 amendment 003 — the daily-HAC DSR basis.

    ``hac_lag=None`` is the pre-amendment iid basis and MUST stay
    byte-identical (the out-of-scope callers — promotion gate, ship-metrics
    reporting, replication cross-check — ride on it). An integer ``hac_lag``
    standardizes ``observed_sr`` by the Bartlett long-run variance, which is
    what the gate legs pass (``L = 2 * H_max``).
    """

    def _autocorrelated(self, sr_shift: float = 0.004) -> pd.Series:
        # 3-day rolling sums of seeded noise + drift: positively
        # autocorrelated, like the daily series of a multi-day-hold campaign.
        z = np.random.default_rng(7).standard_normal(260)
        return pd.Series(np.convolve(z, np.ones(3), mode="valid") * 0.01 + sr_shift)

    def test_default_none_is_byte_identical_to_the_legacy_basis(self) -> None:
        # Same pins as TestTrialSharpeUnitsContract.test_default_path_is_byte_identical,
        # re-asserted here because amendment 003 is exactly the change that
        # could have moved them.
        r = _series_with_sr(0.12)
        assert deflated_sharpe(r, trial_count=40) == pytest.approx(0.7200315203947963, abs=1e-12)
        assert deflated_sharpe(r, trial_count=1) == pytest.approx(0.9972179007516216, abs=1e-12)

    def test_hac_value_matches_the_independent_formula(self) -> None:
        # DSR(hac_lag=L) recomputed from scratch: observed_sr = mean/sqrt(LRV),
        # eq.-9 variance at that SR with the series' own moments, N=1 hurdle 0.
        from optionsr.lib.afml.hac import bartlett_long_run_variance

        r = self._autocorrelated()
        arr = r.to_numpy()
        lag = 6
        lrv = bartlett_long_run_variance(arr, lag)
        sr = arr.mean() / np.sqrt(lrv)
        g3 = float(skew(arr, bias=False))
        g4 = float(kurtosis(arr, fisher=False, bias=False))
        sr_var = (1.0 - g3 * sr + ((g4 - 1.0) / 4.0) * sr**2) / (arr.size - 1)
        expected = float(norm.cdf(sr / np.sqrt(sr_var)))
        assert deflated_sharpe(r, trial_count=1, hac_lag=lag) == pytest.approx(expected, abs=1e-12)

    def test_hac_basis_prices_persistence(self) -> None:
        # On a positively autocorrelated POSITIVE-MEAN series the long-run
        # variance exceeds the marginal variance, so the HAC DSR must be
        # STRICTLY below the iid reading — that is the entire repair. (On a
        # negative-mean draw the same widening pulls the DSR UP toward 0.5:
        # the HAC basis shrinks |evidence| in both directions, it is not a
        # one-sided haircut.)
        r = self._autocorrelated(sr_shift=0.006)
        assert float(r.mean()) > 0.0
        iid = deflated_sharpe(r, trial_count=1)
        hac = deflated_sharpe(r, trial_count=1, hac_lag=6)
        assert hac < iid
        neg = self._autocorrelated(sr_shift=0.004)
        assert float(neg.mean()) < 0.0
        assert deflated_sharpe(neg, trial_count=1, hac_lag=6) > deflated_sharpe(neg, trial_count=1)

    def test_lag_zero_is_the_population_variance_reading(self) -> None:
        # hac_lag=0 standardizes by gamma0 (1/n), not std (ddof=1): the two
        # differ by exactly sqrt(T/(T-1)) on observed_sr. Pinned so the
        # near-equality of the two bases at L=0 is a measured fact, not an
        # assumption.
        r = self._autocorrelated()
        arr = r.to_numpy()
        sr_pop = arr.mean() / np.sqrt(np.var(arr))
        g3 = float(skew(arr, bias=False))
        g4 = float(kurtosis(arr, fisher=False, bias=False))
        sr_var = (1.0 - g3 * sr_pop + ((g4 - 1.0) / 4.0) * sr_pop**2) / (arr.size - 1)
        expected = float(norm.cdf(sr_pop / np.sqrt(sr_var)))
        assert deflated_sharpe(r, trial_count=1, hac_lag=0) == pytest.approx(expected, abs=1e-12)

    def test_more_trials_still_deflate_on_the_hac_basis(self) -> None:
        r = self._autocorrelated(sr_shift=0.008)
        vals = [deflated_sharpe(r, trial_count=n, hac_lag=6) for n in (1, 5, 40)]
        assert vals[0] > vals[1] > vals[2]

    def test_degenerate_series_still_nan(self) -> None:
        assert np.isnan(deflated_sharpe(pd.Series([0.05] * 60), trial_count=1, hac_lag=6))

    def test_hac_lag_with_trial_sharpes_raises(self) -> None:
        # Fail-closed: the R9(a) per-event units contract has no ratified
        # reconciliation against a per-trade-date HAC observed_sr. The
        # activating amendment (LOCK-035 am-002 D4) must settle the pool's
        # basis before this combination can exist.
        r = _series_with_sr(0.12)
        with pytest.raises(ValueError, match="hac_lag"):
            deflated_sharpe(
                r,
                trial_count=40,
                hac_lag=6,
                trial_sharpes=np.full(40, 0.12),
                trial_sharpes_units="per_event",
                trial_sharpes_periods_per_year=1.0,
            )

    def test_note_names_the_daily_hac_basis(self) -> None:
        assert "daily-aggregated" in SIGMA_SR_BASIS_NOTE
        assert "HAC-standardized" in SIGMA_SR_BASIS_NOTE
        assert "LOCK-027" in SIGMA_SR_BASIS_NOTE


class TestTrialSharpeUnitsContract:
    """R9(a) / LOCK-035 amendment 002 D1-D2 -- the BLOCKING units reconciliation
    and the interim sigma_SR disclosure string."""

    #: Per-event pool: median |SR| = 0.085, 0.71x the 0.12 reference -> passes.
    #: The same pool annualized by sqrt(90) has median |SR| = 0.8063808033429367,
    #: 6.72x the reference -> above TRIAL_SHARPE_SCALE_RATIO_MAX (3.0) -> raises.
    PER_EVENT = np.array([0.05, 0.12, -0.03, 0.20])
    OBSERVED_SR = 0.12
    SR_STD = 0.043283557402803284

    def _check(self, ts: npt.NDArray[np.float64], **kw: object) -> npt.NDArray[np.float64]:
        params: dict[str, object] = {
            "units": "per_event",
            "periods_per_year": 1.0,
            "observed_sr": self.OBSERVED_SR,
            "sr_std": self.SR_STD,
        }
        params.update(kw)
        return assert_trial_sharpe_units(ts, **params)  # type: ignore[arg-type]

    def test_note_names_the_fallback_and_the_direction(self) -> None:
        assert "estimation-noise" in SIGMA_SR_BASIS_NOTE
        assert "lower-bound hurdle" in SIGMA_SR_BASIS_NOTE
        assert "LOWER bound" in SIGMA_SR_BASIS_NOTE
        assert "UPPER bound" in SIGMA_SR_BASIS_NOTE

    def test_contract_constants(self) -> None:
        assert TRIAL_SHARPE_UNITS == "per_event"
        assert TRIAL_SHARPE_PERIODS_PER_YEAR == 1.0
        assert TRIAL_SHARPE_SCALE_RATIO_MAX > 1.0

    def test_per_event_array_passes(self) -> None:
        out = self._check(self.PER_EVENT)
        assert out.size == 4

    def test_wrong_unit_tag_rejected(self) -> None:
        with pytest.raises(ValueError, match="per_event"):
            self._check(self.PER_EVENT, units="annualized")

    def test_untagged_is_rejected_by_deflated_sharpe(self) -> None:
        # The public entry point must fail CLOSED on an untagged array -- no
        # silent fallback to estimation noise (LOCK-035 amendment 002 D1).
        r = _series_with_sr(0.12)
        with pytest.raises(ValueError, match="units"):
            deflated_sharpe(r, trial_count=40, trial_sharpes=np.full(40, 0.12))

    def test_annualized_periods_per_year_rejected(self) -> None:
        with pytest.raises(ValueError, match="periods_per_year"):
            self._check(self.PER_EVENT, periods_per_year=252.0)

    def test_annualized_magnitudes_rejected(self) -> None:
        # THE canonical corruption: correctly tagged, wrongly converted. This is
        # the exact array shape that drives the DSR to ~0 universally.
        with pytest.raises(ValueError, match="ANNUALIZED"):
            self._check(self.PER_EVENT * np.sqrt(90.0))

    def test_fewer_than_two_finite_values_rejected(self) -> None:
        with pytest.raises(ValueError, match=">= 2 finite values"):
            self._check(np.array([0.12, np.nan]))

    def test_degenerate_reference_rejected(self) -> None:
        with pytest.raises(ValueError, match="degenerate"):
            self._check(self.PER_EVENT, observed_sr=0.0, sr_std=0.0)

    def test_default_path_is_byte_identical(self) -> None:
        # FUGU 2026-07-19 condition (b): with no trial_sharpes the value is
        # unchanged by R9(a). Pinned against the closed-form N=1 PSR identity and
        # the pre-existing band assertion at ``test_sigma_sr_scaling_...``.
        r = _series_with_sr(0.12)
        assert deflated_sharpe(r, trial_count=40) == pytest.approx(0.7200315203947963, abs=1e-12)
        assert deflated_sharpe(r, trial_count=1) == pytest.approx(0.9972179007516216, abs=1e-12)
