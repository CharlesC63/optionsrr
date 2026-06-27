"""Pure axis math for the EOD regime feature surface (LOCK-046, Role 2).

Each public function takes already-sliced close-price ``pandas.Series`` (date
ascending) and returns a :class:`~optionsr.contracts.RegimeAxis`. The functions
are **pure**: no I/O, no global state, no lake access. Orchestration and the
actual lake read live one layer up in ``agents/regime_features.py``; this module
is the ``indicators`` layer per the LOCK-007 import chain and the RESCOPE-v2
forward-compat rule (precedent: ``indicators/b3_ensemble.py``).

Axes (v1):

* :func:`trend` — ^SPX/^NDX/^RUT consensus 20-day log-return z-score.
* :func:`vol`   — VIX-complex + 20d realized-vol composite (vol points).
* :func:`skew`  — trailing 1-year percentile of the ^SKEW index (Q2 proxy).
* :func:`gamma` — stub (``available=False``) until a lake-backed GEX source
  lands post-M1.5. When it does, only this function changes; the contract is
  stable (LOCK-046 §6).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.contracts import RegimeAxis

__all__ = ["gamma", "skew", "trend", "vol"]

#: Minimum clean observations required for the daily-return axes (trend, vol).
_MIN_DAILY_OBS = 30
#: Minimum clean observations required for the 1-year ^SKEW percentile.
_MIN_SKEW_OBS = 252
#: Trading days per year used to annualise realized vol.
_TRADING_DAYS = 252
#: Lookback window (trading days) for the 20-day log-return axis.
_LOGRET_WINDOW = 20


def _clean_close(series: pd.Series | None) -> pd.Series:
    """Return a numeric, NaN-dropped, ascending-sorted close series (possibly empty)."""
    if series is None or len(series) == 0:
        return pd.Series(dtype=float)
    out = pd.to_numeric(series, errors="coerce").dropna()
    return out.sort_index()


def _logret_z20(close: pd.Series) -> float | None:
    """z-score of the latest 20-day log return against its own trailing history."""
    if len(close) < _MIN_DAILY_OBS:
        return None
    logret = np.log(close / close.shift(_LOGRET_WINDOW)).replace([np.inf, -np.inf], np.nan).dropna()
    if len(logret) < 2:
        return None
    mean = float(logret.mean())
    std = float(logret.std(ddof=1))
    if std == 0.0 or np.isnan(std):
        return None
    return (float(logret.iloc[-1]) - mean) / std


def _realized_vol_volpoints(close: pd.Series) -> float | None:
    """Annualised 20-day realized vol (in vol points, i.e. percent) of daily log returns."""
    if len(close) < _MIN_DAILY_OBS:
        return None
    daily = np.log(close / close.shift(1)).replace([np.inf, -np.inf], np.nan).dropna()
    window = daily.iloc[-_LOGRET_WINDOW:]
    if len(window) < 2:
        return None
    std = float(window.std(ddof=1))
    if np.isnan(std):
        return None
    return std * float(np.sqrt(_TRADING_DAYS)) * 100.0


def trend(
    spx_close: pd.Series | None,
    ndx_close: pd.Series | None,
    rut_close: pd.Series | None,
) -> RegimeAxis:
    """Consensus trend axis: mean of the ^SPX/^NDX/^RUT 20-day log-return z-scores.

    ``available`` requires all three indices to carry >= 30 clean observations
    ending on ``as_of`` (the caller slices each series to end on the trade date).
    """
    source = "massive_indices/^SPX+^NDX+^RUT_consensus_z20"
    zs = [
        _logret_z20(_clean_close(spx_close)),
        _logret_z20(_clean_close(ndx_close)),
        _logret_z20(_clean_close(rut_close)),
    ]
    if any(z is None for z in zs):
        return RegimeAxis(value=None, available=False, source=source)
    consensus = float(np.mean([z for z in zs if z is not None]))
    return RegimeAxis(value=consensus, available=True, source=source)


def vol(
    vix_close: pd.Series | None,
    spx_close: pd.Series | None,
    *,
    vix9d_close: pd.Series | None = None,
    vix3m_close: pd.Series | None = None,
) -> RegimeAxis:
    """Composite vol-regime axis (vol points).

    ``value = 0.5 * VIX_level + 0.5 * realized_vol_20d`` (both in vol points),
    adjusted by ``-0.25 * term_slope`` when both ^VIX9D and ^VIX3M are available,
    where ``term_slope = VIX3M_level - VIX9D_level`` (contango lowers the reading,
    backwardation raises it). ^VVIX/^VIX6M are reserved for a later composite.

    ``available`` requires ^VIX and ^SPX to each carry >= 30 clean observations.
    The term-structure inputs degrade gracefully (optional).
    """
    source = "massive_indices/vix_complex_composite"
    vix = _clean_close(vix_close)
    spx = _clean_close(spx_close)
    if len(vix) < _MIN_DAILY_OBS or len(spx) < _MIN_DAILY_OBS:
        return RegimeAxis(value=None, available=False, source=source)

    vix_level = float(vix.iloc[-1])
    realized = _realized_vol_volpoints(spx)
    if realized is None:
        return RegimeAxis(value=None, available=False, source=source)

    value = 0.5 * vix_level + 0.5 * realized

    vix9d = _clean_close(vix9d_close)
    vix3m = _clean_close(vix3m_close)
    if len(vix9d) > 0 and len(vix3m) > 0:
        term_slope = float(vix3m.iloc[-1]) - float(vix9d.iloc[-1])
        value += -0.25 * term_slope

    return RegimeAxis(value=value, available=True, source=source)


def skew(skew_close: pd.Series | None) -> RegimeAxis:
    """^SKEW axis: trailing 1-year percentile in [0, 1] of the current ^SKEW level.

    Q2 ratification: the v1 source is the CBOE ^SKEW index proxy; the provenance
    tag is ``cboe_skew_index``. ORATS-strikes-derived skew lands at M1.5 with no
    contract change. ``available`` requires >= 252 clean observations.
    """
    source = "cboe_skew_index"
    series = _clean_close(skew_close)
    if len(series) < _MIN_SKEW_OBS:
        return RegimeAxis(value=None, available=False, source=source)
    window = series.iloc[-_MIN_SKEW_OBS:]
    current = float(window.iloc[-1])
    percentile = float((window < current).mean())
    return RegimeAxis(value=percentile, available=True, source=source)


def gamma() -> RegimeAxis:
    """GEX/gamma axis stub — unavailable until a lake-backed source exists (post-M1.5)."""
    return RegimeAxis(value=None, available=False, source="not_yet_available")
