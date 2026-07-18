"""Hermetic tests for :mod:`optionsr.lib.afml.lo_sharpe` (Lo 2002 eta(q) SR).

REPORT-ONLY statistic: these tests exercise the correction math only; the Lo
adjustment is never a gate input and the four-metric ship-rule constants
(lib/afml/gates) are untouched. Fixtures are hand-computable so the expected
eta(q)/√q factor is verified against a closed-form autocorrelation, never a
golden dump.

Hand-computed reference (biased sample autocorrelation, the estimator Lo uses):

    series [1, 2, 3, 4], mean 2.5, deviations [-1.5, -0.5, 0.5, 1.5]
    c0 = 1.5² + 0.5² + 0.5² + 1.5² = 5.0
    c1 = (-0.5)(-1.5) + (0.5)(-0.5) + (1.5)(0.5) = 1.25   -> rho_1 = 0.25
    c2 = (0.5)(-1.5) + (1.5)(-0.5) = -1.5                 -> rho_2 = -0.30

    q=2: eta(2)/√2 = √(2 / (2 + 2·1·rho_1)) = √(2/2.5)         = 0.894427…
    q=3: eta(3)/√3 = √(3 / (3 + 2·(2·rho_1 + 1·rho_2))) = √(3/3.4) = 0.939336…

    series [0, 1, 0, -1], mean 0, rho_1 = 0 -> q=2 factor = √(2/2) = 1.0 exactly
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from optionsr.lib.afml.lo_sharpe import (
    DEFAULT_Q,
    LoSharpeResult,
    lo_serial_correlation_sharpe,
)

_TREND = np.array([1.0, 2.0, 3.0, 4.0])  # positively autocorrelated
_ZERO_AC = np.array([0.0, 1.0, 0.0, -1.0])  # rho_1 == 0 exactly


class TestHandComputed:
    def test_q2_trend_matches_closed_form(self) -> None:
        res = lo_serial_correlation_sharpe(_TREND, q=2)
        assert isinstance(res, LoSharpeResult)
        assert res.q == 2
        assert res.autocorrelations == pytest.approx((0.25,))
        assert res.correction_factor == pytest.approx(math.sqrt(2.0 / 2.5))
        assert res.correction_factor == pytest.approx(0.8944271909999159)

    def test_q3_trend_uses_q_minus_k_weighting(self) -> None:
        res = lo_serial_correlation_sharpe(_TREND, q=3)
        assert res.autocorrelations == pytest.approx((0.25, -0.30))
        # denom = 3 + 2·(2·0.25 + 1·(-0.3)) = 3.4 exercises the (q-k) weights.
        assert res.correction_factor == pytest.approx(math.sqrt(3.0 / 3.4))
        assert res.correction_factor == pytest.approx(0.939336436627744)

    def test_independent_series_factor_is_one(self) -> None:
        res = lo_serial_correlation_sharpe(_ZERO_AC, q=2)
        assert res.autocorrelations[0] == pytest.approx(0.0)
        assert res.correction_factor == pytest.approx(1.0)

    def test_positive_autocorrelation_shrinks_below_one(self) -> None:
        assert lo_serial_correlation_sharpe(_TREND, q=2).correction_factor < 1.0

    def test_internal_consistency_of_reported_fields(self) -> None:
        res = lo_serial_correlation_sharpe(_TREND, q=3)
        assert res.correction_factor == pytest.approx(res.eta / math.sqrt(res.q))
        assert res.naive_annualized_sharpe == pytest.approx(math.sqrt(res.q) * res.naive_sharpe)
        assert res.lo_annualized_sharpe == pytest.approx(res.eta * res.naive_sharpe)
        assert res.lo_annualized_sharpe == pytest.approx(
            res.correction_factor * res.naive_annualized_sharpe
        )


class TestSeriallyCorrelatedSamples:
    def _ar1(self, phi: float, n: int = 4000, seed: int = 11) -> np.ndarray:
        rng = np.random.default_rng(seed)
        eps = rng.standard_normal(n)
        out = np.empty(n)
        out[0] = eps[0]
        for t in range(1, n):
            out[t] = phi * out[t - 1] + eps[t]
        return out

    def test_iid_series_factor_near_one(self) -> None:
        rng = np.random.default_rng(3)
        iid = rng.standard_normal(4000)
        res = lo_serial_correlation_sharpe(iid, q=12)
        assert res.correction_factor == pytest.approx(1.0, abs=0.06)

    def test_positive_ar1_factor_below_one(self) -> None:
        res = lo_serial_correlation_sharpe(self._ar1(0.6), q=2)
        assert res.autocorrelations[0] > 0.4  # sample rho_1 tracks phi=0.6
        assert res.correction_factor < 1.0

    def test_negative_ar1_factor_above_one(self) -> None:
        res = lo_serial_correlation_sharpe(self._ar1(-0.5), q=2)
        assert res.autocorrelations[0] < 0.0
        assert res.correction_factor > 1.0


class TestDegenerateAndErrors:
    def test_zero_variance_returns_nan_factor(self) -> None:
        res = lo_serial_correlation_sharpe(np.full(15, 5.0), q=12)
        assert math.isnan(res.naive_sharpe)
        assert math.isnan(res.correction_factor)
        assert math.isnan(res.eta)
        assert res.autocorrelations == ()

    def test_q_below_two_raises(self) -> None:
        with pytest.raises(ValueError, match="q must be >= 2"):
            lo_serial_correlation_sharpe(_TREND, q=1)

    def test_too_short_for_horizon_raises(self) -> None:
        with pytest.raises(ValueError, match="length must be >= q"):
            lo_serial_correlation_sharpe(np.array([1.0, 2.0]), q=2)  # n=2 < q+1=3

    def test_non_finite_entries_are_dropped(self) -> None:
        clean = lo_serial_correlation_sharpe(_TREND, q=2)
        withnan = lo_serial_correlation_sharpe(np.array([1.0, 2.0, np.nan, 3.0, 4.0]), q=2)
        assert withnan.correction_factor == pytest.approx(clean.correction_factor)


class TestArrayLikeAndDefaults:
    def test_default_q_is_lo_canonical_twelve(self) -> None:
        assert DEFAULT_Q == 12

    def test_accepts_list_and_pandas_series(self) -> None:
        from_list = lo_serial_correlation_sharpe([1.0, 2.0, 3.0, 4.0], q=2)
        from_series = lo_serial_correlation_sharpe(pd.Series([1.0, 2.0, 3.0, 4.0]), q=2)
        assert from_list.correction_factor == pytest.approx(from_series.correction_factor)
        assert from_series.correction_factor == pytest.approx(0.8944271909999159)
