"""Tests for :mod:`optionsr.lib.afml.pbo`."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.lib.afml.pbo import compute_pbo


def _series(values: np.ndarray) -> pd.Series:
    idx = pd.RangeIndex(len(values))
    return pd.Series(values, index=idx)


class TestComputePBO:
    def test_genuinely_distinct_strategies_have_low_pbo(self) -> None:
        # One persistently good strategy (alpha well above noise) + noisy
        # peers => CSCV should recognise it as consistently above the median
        # OOS, giving a low PBO.
        rng = np.random.default_rng(0)
        T = 400
        good = rng.normal(0.5, 1.0, size=T)
        noisy = [rng.normal(0.0, 1.0, size=T) for _ in range(9)]
        pbo = compute_pbo([_series(good), *[_series(x) for x in noisy]])
        assert 0.0 <= pbo <= 1.0
        assert pbo < 0.3  # winner with sizeable alpha should rarely fail OOS

    def test_pure_noise_yields_high_pbo(self) -> None:
        # Many indistinguishable random strategies => CSCV winner is
        # essentially random => PBO should be near 0.5 or higher.
        rng = np.random.default_rng(1)
        T = 400
        strategies = [_series(rng.normal(0.0, 1.0, size=T)) for _ in range(20)]
        pbo = compute_pbo(strategies)
        assert 0.30 <= pbo <= 0.70

    def test_returns_in_unit_interval(self) -> None:
        rng = np.random.default_rng(2)
        strategies = [_series(rng.normal(0.0, 1.0, size=200)) for _ in range(5)]
        pbo = compute_pbo(strategies)
        assert 0.0 <= pbo <= 1.0

    def test_too_few_strategies_raises(self) -> None:
        with pytest.raises(ValueError, match="at least 2 strategies"):
            compute_pbo([_series(np.zeros(100))])

    def test_mismatched_lengths_raise(self) -> None:
        with pytest.raises(ValueError, match="identical length"):
            compute_pbo([_series(np.zeros(100)), _series(np.zeros(99))])

    def test_too_short_series_raises(self) -> None:
        with pytest.raises(ValueError, match="too short"):
            compute_pbo([_series(np.zeros(3)), _series(np.zeros(3))])
