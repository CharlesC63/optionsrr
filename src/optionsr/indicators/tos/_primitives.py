"""thinkorswim built-in primitives — clean-room from the originals (PR-Indicator-Fresh-Rebuild Task 1).

The highest-risk porting surface, implemented ONCE here and reused by every
clean-room indicator in this package. Each function reproduces a specific TOS
built-in's documented semantics; every one is causal (value at bar t depends
only on bars 0..t) and is covered by a hand-computed unit test in
``tests/indicators/tos/test_primitives.py``.

Conventions
-----------
* All functions take/return ``pd.Series`` aligned to the input index.
* "EXPONENTIAL" / ``ExpAverage`` → :func:`ema` (``adjust=False``, the TOS
  recursive EMA seeded by the first value).
* "WILDERS" smoothing (TOS ``ATR``/``DMI``/``ADX`` default) → :func:`wilders`
  (RMA, ``alpha = 1/length``).
* "SIMPLE" / ``Average`` → :func:`sma`.
* ``GetValue(series, n)`` = value ``n`` bars ago = ``series.shift(n)`` (a LAG,
  not look-ahead) — see :func:`get_value`.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

__all__ = [
    "adx",
    "atr",
    "atr_trailing_stop",
    "crosses_above",
    "crosses_below",
    "ema",
    "fisher_transform",
    "get_value",
    "inertia",
    "minus_di",
    "plus_di",
    "sma",
    "stochastic_full",
    "tema",
    "true_range",
    "wilders",
]


# --- moving averages ---------------------------------------------------------


def ema(series: pd.Series, length: int) -> pd.Series:
    """TOS ``ExpAverage`` / ``AverageType.EXPONENTIAL``.

    Recursive EMA seeded by the first observation (``adjust=False``), so a value
    is defined from the first bar — matching TOS, which back-fills the seed.
    """
    return series.ewm(span=length, adjust=False, min_periods=1).mean()


def sma(series: pd.Series, length: int) -> pd.Series:
    """TOS ``Average`` / ``AverageType.SIMPLE``. NaN until ``length`` bars."""
    return series.rolling(length, min_periods=length).mean()


def wilders(series: pd.Series, length: int) -> pd.Series:
    """TOS ``AverageType.WILDERS`` (RMA): EMA with ``alpha = 1/length``.

    Seeded recursively from the first value (``adjust=False``), matching TOS's
    Wilder smoothing used by ``ATR``/``DMI``/``ADX``.
    """
    return series.ewm(alpha=1.0 / length, adjust=False, min_periods=1).mean()


def tema(series: pd.Series, length: int) -> pd.Series:
    """TOS ``TEMA`` (triple exponential): ``3·E1 − 3·E2 + E3``.

    ``E1 = EMA(x)``, ``E2 = EMA(E1)``, ``E3 = EMA(E2)`` — all EXPONENTIAL.
    """
    e1 = ema(series, length)
    e2 = ema(e1, length)
    e3 = ema(e2, length)
    return 3.0 * e1 - 3.0 * e2 + e3


# --- offsets / crosses -------------------------------------------------------


def get_value(series: pd.Series, offset: int) -> pd.Series:
    """TOS ``GetValue(series, n)`` — the value ``n`` bars ago (``shift(n)``).

    Positive ``offset`` looks BACKWARD (a lag, causal). The first ``offset``
    bars become NaN.
    """
    return series.shift(offset)


def crosses_above(a: pd.Series, b: pd.Series) -> pd.Series:
    """TOS ``a crosses above b``: ``a > b`` now AND ``a <= b`` on the prior bar."""
    return (a > b) & (a.shift(1) <= b.shift(1))


def crosses_below(a: pd.Series, b: pd.Series) -> pd.Series:
    """TOS ``a crosses below b``: ``a < b`` now AND ``a >= b`` on the prior bar."""
    return (a < b) & (a.shift(1) >= b.shift(1))


# --- true range / ATR / DMI / ADX (Wilder) -----------------------------------


def true_range(high: pd.Series, close: pd.Series, low: pd.Series) -> pd.Series:
    """TOS ``TrueRange(high, close, low)`` = max(H−L, |H−C[1]|, |L−C[1]|).

    The first bar uses ``H−L`` only (no prior close).
    """
    prev_close = close.shift(1)
    hl = high - low
    hc = (high - prev_close).abs()
    lc = (low - prev_close).abs()
    # max(axis=1) skips NaN, so the first bar (no prior close -> hc/lc NaN)
    # already resolves to H-L; no explicit first-bar fixup needed.
    return pd.concat([hl, hc, lc], axis=1).max(axis=1)


def atr(high: pd.Series, close: pd.Series, low: pd.Series, length: int = 14) -> pd.Series:
    """TOS ``ATR(length)`` — Wilder-smoothed True Range."""
    return wilders(true_range(high, close, low), length)


def _directional_movement(high: pd.Series, low: pd.Series) -> tuple[pd.Series, pd.Series]:
    up = high.diff()
    down = -low.diff()
    plus_dm = pd.Series(np.where((up > down) & (up > 0), up, 0.0), index=high.index)
    minus_dm = pd.Series(np.where((down > up) & (down > 0), down, 0.0), index=high.index)
    return plus_dm, minus_dm


def plus_di(high: pd.Series, close: pd.Series, low: pd.Series, length: int = 14) -> pd.Series:
    """Wilder ``DI+`` = 100 · Wilder(+DM) / Wilder(TrueRange)."""
    plus_dm, _ = _directional_movement(high, low)
    tr = wilders(true_range(high, close, low), length)
    return 100.0 * wilders(plus_dm, length) / tr.replace(0.0, np.nan)


def minus_di(high: pd.Series, close: pd.Series, low: pd.Series, length: int = 14) -> pd.Series:
    """Wilder ``DI-`` = 100 · Wilder(−DM) / Wilder(TrueRange)."""
    _, minus_dm = _directional_movement(high, low)
    tr = wilders(true_range(high, close, low), length)
    return 100.0 * wilders(minus_dm, length) / tr.replace(0.0, np.nan)


def adx(high: pd.Series, close: pd.Series, low: pd.Series, length: int = 14) -> pd.Series:
    """TOS ``ADX(length)`` — Wilder ADX = Wilder-smoothed DX.

    ``DX = 100·|DI+ − DI-| / (DI+ + DI-)``; ``ADX = Wilder(DX, length)``.
    """
    pdi = plus_di(high, close, low, length)
    mdi = minus_di(high, close, low, length)
    denom = (pdi + mdi).replace(0.0, np.nan)
    dx = 100.0 * (pdi - mdi).abs() / denom
    return wilders(dx.fillna(0.0), length)


# --- StochasticFull (EXPONENTIAL slowing) ------------------------------------


def stochastic_full(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    k_period: int,
    d_period: int = 3,
    slowing: int = 3,
    average_type: str = "ema",
) -> tuple[pd.Series, pd.Series]:
    """TOS ``StochasticFull`` (FullK, FullD).

    ``FastK = 100·(close − Lowest(low, k_period)) / (Highest(high, k_period) −
    Lowest(low, k_period))``; ``FullK = avg(FastK, slowing)``; ``FullD =
    avg(FullK, d_period)``. ``average_type='ema'`` reproduces TOS
    ``averageType = EXPONENTIAL`` (RAF, HiLo Elite); ``'sma'`` for SIMPLE.

    Returns ``(full_k, full_d)``. When used as a scalar in TOS (e.g. RAF's
    ``StochasticFull(...)``), the value is ``full_k``.
    """
    avg = ema if average_type == "ema" else sma
    ll = low.rolling(k_period, min_periods=k_period).min()
    hh = high.rolling(k_period, min_periods=k_period).max()
    span = (hh - ll).replace(0.0, np.nan)
    fast_k = 100.0 * (close - ll) / span
    full_k = avg(fast_k, slowing)
    full_d = avg(full_k, d_period)
    return full_k, full_d


# --- Fisher transform recursion ---------------------------------------------


def fisher_transform(x: pd.Series) -> pd.Series:
    """RAF's Fisher recursion ``f3``: ``f = 0.5·(ln((1+x)/(1−x)) + f[-1])``.

    ``x`` must be in (−1, 1). The recursion carries forward the prior value when
    the new term is NaN (TOS ``IsNaN`` guard). Causal: ``f[t]`` depends only on
    ``x[0..t]``.
    """
    arr = x.to_numpy(dtype=float)
    out = np.empty(len(arr), dtype=float)
    prev = 0.0
    for i, xi in enumerate(arr):
        if np.isfinite(xi) and -1.0 < xi < 1.0:
            term = 0.5 * (np.log((1.0 + xi) / (1.0 - xi)) + prev)
            if np.isnan(term):
                term = prev
        else:
            term = prev
        out[i] = term
        prev = term
    return pd.Series(out, index=x.index)


# --- Inertia (linear-regression endpoint) → TTM_Squeeze histogram ------------


def inertia(series: pd.Series, length: int) -> pd.Series:
    """TOS ``Inertia(y, length)`` — endpoint value of the OLS line over ``length`` bars.

    For a window ``y[t-length+1 .. t]`` regressed on ``x = 0..length-1``, returns
    the fitted value at the last point ``x = length-1``:
    ``endpoint = mean(y) + slope·(length-1)/2`` where
    ``slope = cov(x, y) / var(x)``. NaN until ``length`` bars are available.
    """
    n = length
    x = np.arange(n, dtype=float)
    x_mean = x.mean()
    denom = ((x - x_mean) ** 2).sum()

    def _endpoint(window: np.ndarray) -> float:
        y_mean = window.mean()
        slope = ((x - x_mean) * (window - y_mean)).sum() / denom
        return y_mean + slope * (n - 1 - x_mean)

    return series.rolling(n, min_periods=n).apply(_endpoint, raw=True)


def ttm_squeeze_histogram(
    high: pd.Series, close: pd.Series, low: pd.Series, length: int
) -> pd.Series:
    """TOS ``TTM_Squeeze().Histogram`` (John Carter momentum).

    ``midline = ((Highest(high, n) + Lowest(low, n)) / 2 + SMA(close, n)) / 2``;
    ``Histogram = Inertia(close − midline, n)``. In price units.
    """
    hh = high.rolling(length, min_periods=length).max()
    ll = low.rolling(length, min_periods=length).min()
    midline = ((hh + ll) / 2.0 + sma(close, length)) / 2.0
    return inertia(close - midline, length)


# --- ATR trailing stop (modified trail) --------------------------------------


def atr_trailing_stop(
    high: pd.Series,
    close: pd.Series,
    low: pd.Series,
    atr_period: int = 5,
    atr_factor: float = 3.1,
) -> pd.Series:
    """TOS ``ATRTrailingStop`` (modified trail).

    ``loss = atr_factor · ATR(atr_period)``; the stop ratchets toward price:
    while making higher closes it trails up (``max(prev, close − loss)``), while
    making lower closes it trails down (``min(prev, close + loss)``), and flips
    on a close through the prior stop. Recursive; causal.
    """
    loss = (atr_factor * atr(high, close, low, atr_period)).to_numpy(dtype=float)
    c = close.to_numpy(dtype=float)
    out = np.empty(len(c), dtype=float)
    prev = c[0] - loss[0] if len(c) else np.nan
    for i in range(len(c)):
        ls = loss[i]
        if not np.isfinite(ls):
            out[i] = prev
            continue
        if i == 0:
            out[i] = c[i] - ls
            prev = out[i]
            continue
        if c[i] > prev and c[i - 1] > prev:
            cur = max(prev, c[i] - ls)
        elif c[i] < prev and c[i - 1] < prev:
            cur = min(prev, c[i] + ls)
        elif c[i] > prev:
            cur = c[i] - ls
        else:
            cur = c[i] + ls
        out[i] = cur
        prev = cur
    return pd.Series(out, index=close.index)
