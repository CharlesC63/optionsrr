"""Tests for :mod:`optionsr.lib.afml.hac` (STAGED LOCK-027 amendment 003).

The Bartlett long-run variance was EXTRACTED from ``gates.newey_west_tstat``
so the DSR leg can standardize by the same estimator the Sharpe leg
annualizes by. These tests pin (a) the helper's own contract and (b) that the
extraction moved nothing: ``newey_west_tstat`` is byte-identical to its
pre-extraction body.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from optionsr.lib.afml.gates import newey_west_tstat
from optionsr.lib.afml.hac import bartlett_long_run_variance


def _reference_nw_tstat(x: np.ndarray, lag: int) -> float:
    """The pre-extraction ``gates.newey_west_tstat`` body, verbatim."""
    a = np.asarray(x, dtype=np.float64).ravel()
    a = a[np.isfinite(a)]
    n = int(a.size)
    if n < 2:
        return float("nan")
    mean = float(a.mean())
    d = a - mean
    gamma0 = float(d @ d) / n
    if gamma0 <= 0.0:
        return float("nan")
    lrv = gamma0
    bandwidth = int(min(max(0, int(lag)), n - 1))
    for ell in range(1, bandwidth + 1):
        cov = float(d[ell:] @ d[:-ell]) / n
        weight = 1.0 - ell / (bandwidth + 1.0)
        lrv += 2.0 * weight * cov
    if lrv <= 0.0:
        lrv = gamma0
    se = math.sqrt(lrv / n)
    if se == 0.0:
        return float("nan")
    return mean / se


class TestBartlettLongRunVariance:
    def test_lag_zero_is_the_population_variance(self) -> None:
        x = np.random.default_rng(0).normal(0.0, 2.0, 400)
        assert bartlett_long_run_variance(x, 0) == pytest.approx(float(np.var(x)), rel=1e-12)

    def test_persistent_series_has_lrv_above_gamma0(self) -> None:
        # 5-day rolling sums of noise: positive autocorrelation, so the
        # long-run variance exceeds the marginal variance.
        z = np.random.default_rng(1).standard_normal(500)
        x = np.convolve(z, np.ones(5), mode="valid")
        assert bartlett_long_run_variance(x, 10) > bartlett_long_run_variance(x, 0)

    def test_constant_series_is_nan(self) -> None:
        # 1.0 is exactly representable, so gamma0 is exactly 0.0 -> nan. (An
        # inexact constant like 0.05 leaves ~1 ULP of two-pass-mean error in
        # gamma0 — dsr.py's min == max guard handles that case upstream,
        # exactly as it always has for the std == 0.0 reading.)
        assert math.isnan(bartlett_long_run_variance(np.full(50, 1.0), 5))
        assert math.isnan(bartlett_long_run_variance(np.zeros(50), 5))

    def test_short_series_is_nan(self) -> None:
        assert math.isnan(bartlett_long_run_variance([1.0], 5))

    def test_bandwidth_clips_to_n_minus_one(self) -> None:
        x = np.random.default_rng(2).standard_normal(30)
        assert bartlett_long_run_variance(x, 10_000) == pytest.approx(
            bartlett_long_run_variance(x, 29), rel=1e-15
        )

    def test_anti_persistent_series_has_lrv_below_gamma0_but_positive(self) -> None:
        # A strict alternation is maximally anti-persistent: its long-run
        # variance collapses toward 0 (the Bartlett estimator is
        # positive-semidefinite, so it never goes negative — the gamma0
        # fallback in the helper is a defensive inheritance from
        # ``newey_west_tstat``, not a branch reachable on real data). At
        # bandwidth 1 the exact value is gamma0 * (1 - (n-1)/n) = gamma0 / n.
        x = np.tile([1.0, -1.0], 40)
        lrv = bartlett_long_run_variance(x, 1)
        assert 0.0 < lrv < bartlett_long_run_variance(x, 0)
        assert lrv == pytest.approx(float(np.var(x)) / x.size, rel=1e-9)


class TestExtractionMovedNothing:
    """``newey_west_tstat`` after the refactor == its pre-extraction body."""

    def test_byte_identical_across_lags_and_shapes(self) -> None:
        rng = np.random.default_rng(3)
        series = [
            rng.standard_normal(251),
            np.convolve(rng.standard_normal(300), np.ones(5), mode="valid"),
            rng.normal(0.01, 0.02, 40),
        ]
        for x in series:
            for lag in (0, 1, 7, 42, 500):
                assert newey_west_tstat(x, lag) == _reference_nw_tstat(x, lag)

    def test_identity_between_tstat_and_lrv(self) -> None:
        # newey_west_tstat == mean / sqrt(LRV / n): the two exported surfaces
        # are the same estimator, which is the amendment-003 coherence claim.
        x = np.random.default_rng(4).normal(0.003, 0.01, 251)
        n = x.size
        for lag in (0, 6, 42):
            lrv = bartlett_long_run_variance(x, lag)
            assert newey_west_tstat(x, lag) == pytest.approx(
                float(x.mean()) / math.sqrt(lrv / n), rel=1e-12
            )
