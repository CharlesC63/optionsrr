"""AFML Ch 5 — fixed-window fractional differencing (FFD).

Two public entry points:

* :func:`frac_diff_FFD` — fractionally-differentiated series at a given ``d``
  using the fixed-window method of López de Prado (AFML §5.5).
* :func:`find_min_d` — minimum ``d ∈ [0, 1]`` (searched on a 0.01 grid) such
  that the ADF unit-root test on ``frac_diff_FFD(series, d)`` rejects at the
  given ``adf_threshold``. Returns the smallest ``d`` that achieves
  stationarity while preserving as much memory as possible.

# ---- DIVERGENCE FROM mlfinpy ----
``mlfinpy.util.frac_diff_ffd`` returns a *DataFrame* and accepts only a
``Series`` typed as ``pd.Series``. We thinly wrap it so the public API
returns a ``pd.Series`` (matching AFML's notation in §5.5) with the original
index name preserved. The numeric output is identical; only the container is
flattened.

DEVIATION (i) from OptionsRR manual §10: this module does NOT write the
per-ticker ``d`` value to ``feature_registry/per_ticker/<ticker>.yaml``.
That directory does not yet exist in the repo, and Phase 5's LOCK-005
invariants over ``feature_registry/`` should not be muddled by an
auxiliary write from a math primitive. The disk-write contract belongs to
Phase 7 (signal-sleeve clients). The function returns the chosen ``d``;
callers in Phase 7 will persist it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from mlfinpy.util import frac_diff_ffd as _mlfinpy_frac_diff_ffd
from statsmodels.tsa.stattools import adfuller

__all__ = ["find_min_d", "frac_diff_FFD"]


def frac_diff_FFD(series: pd.Series, d: float, thresh: float = 1e-5) -> pd.Series:
    """Fixed-window fractional differencing (AFML §5.5).

    Args:
        series: A time series indexed by a monotonically increasing index
            (typically a ``DatetimeIndex``). NaN values are tolerated by the
            underlying mlfinpy call but the leading window will be NaN by
            construction.
        d: Differencing amount (any non-negative float; typical range
            ``[0, 1]``).
        thresh: Drop-threshold on the AFML kernel weights; smaller ``thresh``
            yields a wider window.

    Returns:
        Fractionally-differentiated series with the same index as ``series``.
        Leading entries that depend on data outside the input are dropped /
        set to NaN per mlfinpy's convention.

    Raises:
        ValueError: if ``d`` is negative or ``thresh`` is not in ``(0, 1]``.
    """
    if d < 0:
        raise ValueError(f"d must be >= 0, got {d!r}")
    if not 0.0 < thresh <= 1.0:
        raise ValueError(f"thresh must be in (0, 1], got {thresh!r}")
    if not isinstance(series, pd.Series):
        raise TypeError(f"series must be a pd.Series, got {type(series).__name__}")

    # mlfinpy expects a DataFrame-ish object internally and returns a
    # DataFrame even when given a Series; flatten to Series with original
    # index/name.
    frame = _mlfinpy_frac_diff_ffd(series.to_frame(), diff_amt=d, thresh=thresh)
    if isinstance(frame, pd.DataFrame):
        out = frame.iloc[:, 0]
    else:
        out = frame  # pragma: no cover -- defensive; mlfinpy returns DataFrame
    assert isinstance(out, pd.Series)
    out.name = series.name
    return out


def find_min_d(series: pd.Series, adf_threshold: float = 0.01) -> float:
    """Find the smallest ``d`` such that FFD passes ADF stationarity.

    Sweeps ``d`` from ``0.0`` to ``1.0`` in steps of ``0.01`` (inclusive of
    both endpoints) and returns the first value whose ADF p-value on the
    fractionally-differentiated series is ``<= adf_threshold``. The default
    ``adf_threshold = 0.01`` matches AFML's worked example in §5.5.

    Args:
        series: Input series (typically log prices).
        adf_threshold: Required ADF p-value cutoff; lower is stricter.

    Returns:
        The smallest ``d`` on the 0.01 grid passing the test. If no value in
        ``[0.0, 1.0]`` passes, returns ``1.0`` (i.e. fall back to full first
        differencing).

    Raises:
        ValueError: if ``adf_threshold`` is not in ``(0, 1)`` or the series
            is too short for ADF to run.
    """
    if not 0.0 < adf_threshold < 1.0:
        raise ValueError(f"adf_threshold must be in (0, 1), got {adf_threshold!r}")
    if len(series) < 20:
        raise ValueError(f"series too short for ADF test ({len(series)} < 20)")

    # 101 grid points: 0.00, 0.01, ..., 1.00. round() to avoid float repr drift.
    grid = np.round(np.arange(0.0, 1.0 + 1e-9, 0.01), 2)
    best: float = 1.0
    for d in grid:
        diffed = frac_diff_FFD(series, float(d))
        diffed = diffed.dropna()
        if len(diffed) < 20:
            continue
        adf_stat = adfuller(diffed.to_numpy(), maxlag=1, regression="c", autolag=None)
        p_value = float(adf_stat[1])
        if p_value <= adf_threshold:
            best = float(d)
            return best
    return best
