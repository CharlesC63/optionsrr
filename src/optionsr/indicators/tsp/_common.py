"""Shared causal primitives for the clean-room TrendSpider layer (``tsp``).

The highest-risk porting surface for the TrendSpider rebuild — implemented ONCE
here and reused by every clean-room ``tsp`` indicator, exactly as
:mod:`optionsr.indicators.tos._primitives` serves the ThinkScript layer. Every
function is **causal** (its value at bar ``t`` depends only on bars ``0..t``) and
is covered by a hand-computed unit test in ``tests/indicators/tsp/test_common.py``.

The central object is the **causal pivot** — the generalisation of the
"Swing-Levels lesson" (see :mod:`optionsr.indicators.tos.swing_levels`): a pivot
that forms at bar ``k`` is *not known* until ``right`` future bars have elapsed,
i.e. at the **confirmation bar** ``c = k + right``. Every ``tsp`` indicator that
keys off pivots (KDE S/R, Gann swing, Harmonic patterns) publishes pivot-derived
state only from the confirmation bar forward, which is what makes the whole layer
truncation-invariant.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

__all__ = [
    "PivotEvents",
    "causal_pivots",
    "floor_pivots",
    "latch_from_confirmation",
    "prior_session_hlc",
    "session_id",
]


@dataclass(frozen=True)
class PivotEvents:
    """Confirmed swing pivots, with the bar each becomes *known* (causal).

    All arrays are 1-D and index-aligned within each side (high / low). A pivot
    at ``*_bar[i]`` carries price ``*_value[i]`` and becomes known at
    ``*_confirm_bar[i] = *_bar[i] + right``. Pivots are sorted by pivot bar (and
    therefore also by confirmation bar, since ``right`` is constant).

    Attributes:
        high_bar: integer positions ``k`` of confirmed swing-high pivots.
        high_value: ``high[k]`` at each high pivot.
        high_confirm_bar: ``k + right`` — the bar the pivot becomes known.
        low_bar / low_value / low_confirm_bar: the swing-low mirror.
        left / right: the pivot window used.
    """

    high_bar: np.ndarray
    high_value: np.ndarray
    high_confirm_bar: np.ndarray
    low_bar: np.ndarray
    low_value: np.ndarray
    low_confirm_bar: np.ndarray
    left: int
    right: int


def causal_pivots(high: pd.Series, low: pd.Series, left: int, right: int) -> PivotEvents:
    """Detect swing pivots with a causal confirmation bar.

    A **swing high** at bar ``k`` requires ``high[k]`` to tie-or-beat every bar in
    the backward window ``[k-left, k-1]`` and to *strictly* beat every bar in the
    forward window ``[k+1, k+right]``::

        high[k] >= max(high[k-left .. k-1])   (weak vs the past)
        high[k] >  max(high[k+1 .. k+right])  (strict vs the future)

    A **swing low** mirrors with ``<=`` backward and ``<`` forward. The
    strict-forward / weak-backward asymmetry (the Swing-Levels convention) means
    that on a plateau of equal extremes the *last* bar of the run is the pivot —
    earlier equal bars fail the strict forward test, which de-duplicates flats.

    Both windows must be complete: a pivot is detectable only for
    ``left <= k <= n-1-right``. Its **confirmation bar** is ``k + right`` — no
    pivot-derived value may be published before then (that is the look-ahead the
    original repaint tools commit). Detection here is forward-looking by
    construction; *publication* is deferred by the consumers via
    :func:`latch_from_confirmation`.

    Args:
        high: per-bar highs (will be cast to float).
        low: per-bar lows.
        left: bars required before the pivot (>= 1).
        right: bars required after the pivot (>= 1); also the confirmation lag.

    Returns:
        A :class:`PivotEvents` with confirmed high/low pivots.
    """
    if left < 1 or right < 1:
        raise ValueError("left and right must be >= 1")

    h = high.to_numpy(dtype=float)
    lo = low.to_numpy(dtype=float)
    n = h.shape[0]

    high_bars: list[int] = []
    high_vals: list[float] = []
    low_bars: list[int] = []
    low_vals: list[float] = []

    for k in range(left, n - right):
        hk = h[k]
        back_hi = h[k - left : k]
        fwd_hi = h[k + 1 : k + 1 + right]
        if hk >= back_hi.max() and hk > fwd_hi.max():
            high_bars.append(k)
            high_vals.append(hk)

        lk = lo[k]
        back_lo = lo[k - left : k]
        fwd_lo = lo[k + 1 : k + 1 + right]
        if lk <= back_lo.min() and lk < fwd_lo.min():
            low_bars.append(k)
            low_vals.append(lk)

    high_bar = np.asarray(high_bars, dtype=int)
    low_bar = np.asarray(low_bars, dtype=int)
    return PivotEvents(
        high_bar=high_bar,
        high_value=np.asarray(high_vals, dtype=float),
        high_confirm_bar=high_bar + right,
        low_bar=low_bar,
        low_value=np.asarray(low_vals, dtype=float),
        low_confirm_bar=low_bar + right,
        left=int(left),
        right=int(right),
    )


def latch_from_confirmation(
    n: int,
    confirm_bars: np.ndarray,
    values: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Causally latch a level from its confirmation bar forward.

    Given events that become known at ``confirm_bars[i]`` with payload
    ``values[i]``, build three per-bar arrays of length ``n``:

    * ``latched[t]`` — the payload of the most recent event with
      ``confirm_bar <= t`` (NaN before the first such event).
    * ``bars_since[t]`` — ``t - last_confirm_bar`` (0 on a confirmation bar; NaN
      before the first).
    * ``confirmed[t]`` — ``1.0`` on a bar where a new event is confirmed, else
      ``0.0``.

    Events whose confirmation bar is ``>= n`` are dropped (not yet knowable). If
    two events share a confirmation bar the later one (latest in ``confirm_bars``)
    wins. Causal by construction: ``latched[t]`` reads only events confirmed at
    or before ``t``.
    """
    latched = np.full(n, np.nan, dtype=float)
    bars_since = np.full(n, np.nan, dtype=float)
    confirmed = np.zeros(n, dtype=float)

    conf_value: dict[int, float] = {}
    for c, v in zip(confirm_bars.tolist(), values.tolist(), strict=True):
        c = int(c)
        if 0 <= c < n:
            conf_value[c] = float(v)

    cur = np.nan
    last_conf: int | None = None
    for t in range(n):
        if t in conf_value:
            cur = conf_value[t]
            last_conf = t
            confirmed[t] = 1.0
        latched[t] = cur
        if last_conf is not None:
            bars_since[t] = float(t - last_conf)
    return latched, bars_since, confirmed


def floor_pivots(
    prior_high: float | np.ndarray,
    prior_low: float | np.ndarray,
    prior_close: float | np.ndarray,
) -> dict[str, float | np.ndarray]:
    """Classic floor-trader (5-point) daily pivots from a prior session's HLC.

    ``P  = (H + L + C) / 3``
    ``R1 = 2P - L``        ``S1 = 2P - H``
    ``R2 = P + (H - L)``   ``S2 = P - (H - L)``
    ``R3 = H + 2(P - L)``  ``S3 = L - 2(H - P)``

    Works elementwise on scalars or aligned arrays. Causal when ``prior_*`` is a
    *completed prior* session (see :func:`prior_session_hlc`).
    """
    h = np.asarray(prior_high, dtype=float)
    lo = np.asarray(prior_low, dtype=float)
    c = np.asarray(prior_close, dtype=float)
    p = (h + lo + c) / 3.0
    rng = h - lo
    return {
        "P": p,
        "R1": 2.0 * p - lo,
        "S1": 2.0 * p - h,
        "R2": p + rng,
        "S2": p - rng,
        "R3": h + 2.0 * (p - lo),
        "S3": lo - 2.0 * (h - p),
    }


def session_id(index: pd.DatetimeIndex) -> np.ndarray:
    """Per-bar calendar-date key (an RTH session id) as ``int64`` ``yyyymmdd``.

    Groups intraday bars into trading sessions by calendar date. For a daily
    index each bar already sits in its own session, so prior-session logic
    degenerates to "the prior bar" — the daily and intraday paths share one
    implementation.
    """
    norm = index.normalize()
    return (norm.year * 10000 + norm.month * 100 + norm.day).to_numpy(dtype=np.int64)


def prior_session_hlc(
    high: pd.Series, low: pd.Series, close: pd.Series
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per-bar (high, low, close) of the **prior completed RTH session**.

    For each bar ``t`` in session ``D`` returns the aggregated high (max), low
    (min) and session close (last bar) of the most recent *completed* session
    ``D-1``. Constant within a session, NaN during the first session (no prior).

    Causal: the prior session is fully complete before the current session opens,
    so no value at ``t`` depends on any bar ``> t``. Requires a ``DatetimeIndex``.
    """
    if not isinstance(high.index, pd.DatetimeIndex):
        raise TypeError("prior_session_hlc requires a DatetimeIndex")

    sid = session_id(high.index)
    h = high.to_numpy(dtype=float)
    lo = low.to_numpy(dtype=float)
    c = close.to_numpy(dtype=float)
    n = sid.shape[0]

    out_h = np.full(n, np.nan, dtype=float)
    out_l = np.full(n, np.nan, dtype=float)
    out_c = np.full(n, np.nan, dtype=float)

    # Aggregate each completed session as we cross its boundary, then stamp the
    # next session's bars with it. Single forward pass — causal.
    prev_h = prev_l = prev_c = np.nan
    cur_h = cur_l = cur_c = np.nan
    cur_sid = sid[0]
    for t in range(n):
        if sid[t] != cur_sid:
            # Session boundary: the session we just finished becomes "prior".
            prev_h, prev_l, prev_c = cur_h, cur_l, cur_c
            cur_h = cur_l = cur_c = np.nan
            cur_sid = sid[t]
        out_h[t], out_l[t], out_c[t] = prev_h, prev_l, prev_c
        # Fold bar t into the running current session AFTER stamping (so the
        # stamp reflects only completed sessions).
        cur_h = h[t] if np.isnan(cur_h) else max(cur_h, h[t])
        cur_l = lo[t] if np.isnan(cur_l) else min(cur_l, lo[t])
        cur_c = c[t]
    return out_h, out_l, out_c
