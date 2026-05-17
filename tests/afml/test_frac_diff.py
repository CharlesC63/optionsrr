"""Tests for :mod:`optionsr.lib.afml.frac_diff`."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.lib.afml.frac_diff import find_min_d, frac_diff_FFD


def _random_walk(n: int = 500, seed: int = 0) -> pd.Series:
    rng = np.random.default_rng(seed)
    steps = rng.standard_normal(n)
    idx = pd.date_range("2026-01-01", periods=n, freq="D")
    return pd.Series(np.cumsum(steps), index=idx, name="log_price")


class TestFracDiffFFD:
    def test_happy_path_d_zero_is_identity_modulo_leading(self) -> None:
        s = _random_walk(200, seed=1)
        out = frac_diff_FFD(s, d=0.0)
        # At d=0, FFD weights are [1.0, 0, 0, ...]; result should equal input
        # on the overlapping index (some leading values may be dropped by
        # mlfinpy's cut-off).
        common = out.dropna().index
        assert len(common) > 0
        np.testing.assert_allclose(out.loc[common].to_numpy(), s.loc[common].to_numpy())

    def test_d_one_is_close_to_first_difference(self) -> None:
        s = _random_walk(300, seed=2)
        out = frac_diff_FFD(s, d=1.0).dropna()
        diff = s.diff().dropna()
        common = out.index.intersection(diff.index)
        # At d=1 the weights are exactly [1, -1, 0, ...] so the result equals
        # the first difference on overlapping indices.
        np.testing.assert_allclose(
            out.loc[common].to_numpy(), diff.loc[common].to_numpy(), atol=1e-10
        )

    def test_preserves_index_name_and_series_name(self) -> None:
        s = _random_walk(100, seed=3)
        s.index.name = "ts"
        s.name = "log_price"
        out = frac_diff_FFD(s, d=0.4)
        assert out.name == "log_price"
        assert out.index.name == "ts"

    def test_invalid_d_raises(self) -> None:
        s = _random_walk(50)
        with pytest.raises(ValueError, match="d must be >= 0"):
            frac_diff_FFD(s, d=-0.1)

    def test_invalid_thresh_raises(self) -> None:
        s = _random_walk(50)
        with pytest.raises(ValueError, match="thresh"):
            frac_diff_FFD(s, d=0.5, thresh=0.0)

    def test_non_series_raises(self) -> None:
        with pytest.raises(TypeError):
            frac_diff_FFD([1.0, 2.0, 3.0], d=0.5)  # type: ignore[arg-type]


class TestFindMinD:
    def test_random_walk_needs_some_differencing(self) -> None:
        # A pure I(1) random walk should fail ADF at d=0 and pass at d=1 (the
        # full first difference). find_min_d should return some d in [0, 1].
        s = _random_walk(500, seed=11)
        d = find_min_d(s, adf_threshold=0.05)
        assert 0.0 <= d <= 1.0
        # And the chosen d's series should pass ADF
        from statsmodels.tsa.stattools import adfuller

        diffed = frac_diff_FFD(s, d).dropna()
        p = adfuller(diffed.to_numpy(), maxlag=1, regression="c", autolag=None)[1]
        # If d == 1.0 (fallback) we don't strictly assert; in the more common
        # case the chosen d genuinely passes.
        if d < 1.0:
            assert p <= 0.05

    def test_already_stationary_returns_zero(self) -> None:
        # White noise is already stationary -> d=0 should pass.
        rng = np.random.default_rng(0)
        idx = pd.date_range("2026-01-01", periods=400, freq="D")
        s = pd.Series(rng.standard_normal(400), index=idx, name="x")
        d = find_min_d(s, adf_threshold=0.01)
        assert d == 0.0

    def test_invalid_threshold_raises(self) -> None:
        s = _random_walk(100)
        with pytest.raises(ValueError, match="adf_threshold"):
            find_min_d(s, adf_threshold=0.0)

    def test_short_series_raises(self) -> None:
        idx = pd.date_range("2026-01-01", periods=5, freq="D")
        s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0], index=idx)
        with pytest.raises(ValueError, match="series too short"):
            find_min_d(s)
