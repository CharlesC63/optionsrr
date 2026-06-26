"""Tests for ``optionsr.indicators.regime_axes`` (LOCK-046).

Axis functions are pure: they take already-sliced close ``pandas.Series`` and
return a ``RegimeAxis``. Tests exercise the available/unavailable branches, the
contract's typed availability, and the documented provenance tags.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.contracts import RegimeAxis
from optionsr.indicators import regime_axes


def _series(values: list[float] | np.ndarray, *, start: str = "2023-01-02") -> pd.Series:
    idx = pd.bdate_range(start=start, periods=len(values))
    return pd.Series(list(values), index=idx, dtype=float)


def _trending(n: int, base: float, slope: float) -> pd.Series:
    return _series([base * (1.0 + slope * i) for i in range(n)])


# --------------------------------------------------------------------------- #
# trend
# --------------------------------------------------------------------------- #
def test_trend_available_with_enough_data() -> None:
    spx = _trending(60, 5000, 0.001)
    ndx = _trending(60, 17000, 0.0012)
    rut = _trending(60, 2000, 0.0008)
    axis = regime_axes.trend(spx, ndx, rut)
    assert isinstance(axis, RegimeAxis)
    assert axis.available is True
    assert axis.value is not None
    assert np.isfinite(axis.value)
    assert axis.source == "massive_indices/^SPX+^NDX+^RUT_consensus_z20"


def test_trend_unavailable_when_one_index_too_short() -> None:
    spx = _trending(60, 5000, 0.001)
    ndx = _trending(60, 17000, 0.001)
    rut = _trending(10, 2000, 0.001)  # < 30 observations
    axis = regime_axes.trend(spx, ndx, rut)
    assert axis.available is False
    assert axis.value is None


def test_trend_unavailable_on_flat_series() -> None:
    flat = _series([5000.0] * 60)
    axis = regime_axes.trend(flat, flat, flat)  # zero variance -> z-score undefined
    assert axis.available is False
    assert axis.value is None


def test_trend_handles_none_inputs() -> None:
    axis = regime_axes.trend(None, None, None)
    assert axis.available is False
    assert axis.value is None


# --------------------------------------------------------------------------- #
# vol
# --------------------------------------------------------------------------- #
def test_vol_available_with_vix_and_spx() -> None:
    vix = _series(list(15 + np.sin(np.arange(60) / 4.0)))
    spx = _trending(60, 5000, 0.0005)
    axis = regime_axes.vol(vix, spx)
    assert axis.available is True
    assert axis.value is not None
    assert np.isfinite(axis.value)
    assert axis.source == "massive_indices/vix_complex_composite"


def test_vol_unavailable_when_vix_too_short() -> None:
    vix = _series([15.0] * 10)
    spx = _trending(60, 5000, 0.0005)
    axis = regime_axes.vol(vix, spx)
    assert axis.available is False
    assert axis.value is None


def test_vol_term_structure_adjustment_changes_value() -> None:
    vix = _series([15.0 + 0.01 * i for i in range(60)])
    spx = _trending(60, 5000, 0.0005)
    base = regime_axes.vol(vix, spx)
    # Contango (VIX3M > VIX9D) applies a negative -0.25*slope adjustment.
    vix9d = _series([14.0] * 60)
    vix3m = _series([18.0] * 60)
    with_term = regime_axes.vol(vix, spx, vix9d_close=vix9d, vix3m_close=vix3m)
    assert base.value is not None and with_term.value is not None
    assert with_term.value < base.value  # contango lowers the composite


# --------------------------------------------------------------------------- #
# skew
# --------------------------------------------------------------------------- #
def test_skew_available_with_one_year_history() -> None:
    rising = _series([120.0 + 0.05 * i for i in range(300)])  # current == max
    axis = regime_axes.skew(rising)
    assert axis.available is True
    assert axis.value is not None
    assert 0.0 <= axis.value <= 1.0
    assert axis.value > 0.9  # current near the top of the trailing year
    assert axis.source == "cboe_skew_index"


def test_skew_percentile_zero_when_current_is_minimum() -> None:
    falling = _series([200.0 - 0.05 * i for i in range(300)])  # current == min
    axis = regime_axes.skew(falling)
    assert axis.available is True
    assert axis.value == 0.0


def test_skew_unavailable_under_252_days() -> None:
    short = _series([140.0 + 0.1 * i for i in range(200)])
    axis = regime_axes.skew(short)
    assert axis.available is False
    assert axis.value is None


def test_skew_handles_none() -> None:
    axis = regime_axes.skew(None)
    assert axis.available is False
    assert axis.value is None


# --------------------------------------------------------------------------- #
# gamma (stub)
# --------------------------------------------------------------------------- #
def test_gamma_is_unavailable_stub() -> None:
    axis = regime_axes.gamma()
    assert axis.available is False
    assert axis.value is None
    assert axis.source == "not_yet_available"
