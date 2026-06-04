"""Swing Levels — clean-room causal rebuild of the ThinkScript "Swing Levels" study.

Ground truth: ``docs/indicators/originals/ORIGINALS_thinkscript.md`` (section 10,
lines 793-814). The original ThinkScript::

    input lookForward = 100;
    input lookBackward = 100;
    def fLow  = Lowest(low,  lookForward)[-lookForward];
    def bLow  = Lowest(low,  lookBackward)[1];
    def sLow  = if low < fLow and low <= bLow then 1 else 0;
    def fHigh = Highest(high, lookForward)[-lookForward];
    def bHigh = Highest(high, lookBackward)[1];
    def sHigh = if high > fHigh and high >= bHigh then 1 else 0;
    def priorSL = if IsNaN(close[-lookForward]) then priorSL[1]
                  else if sLow  then low  else priorSL[1];
    def priorSH = if IsNaN(close[-lookForward]) then priorSH[1]
                  else if sHigh then high else priorSH[1];
    plot swingHigh = if !IsNaN(close) then priorSH else double.nan;
    plot swingLow  = if !IsNaN(close) then priorSL else double.nan;

Semantics of the original (a *chart-repaint* tool with 100 bars of look-ahead):

* ``Lowest(low, N)`` at bar ``j`` = ``min(low[j-N+1 .. j])``.
* ``[-N]`` is a FORWARD reference (look-ahead): the value ``N`` bars in the
  future. So ``fLow[t] = Lowest(low,100)`` evaluated at ``t+100`` =
  ``min(low[t+1 .. t+100])`` — the lowest low over the next ``lookForward``
  bars (the current bar excluded).
* ``bLow[t] = Lowest(low,100)[1]`` = ``min(low[t-100 .. t-1])`` — the lowest low
  over the previous ``lookBackward`` bars (the current bar excluded).
* A *swing low* is confirmed at bar ``t`` when
  ``low[t] < min(low[t+1 .. t+100])`` AND ``low[t] <= min(low[t-100 .. t-1])``
  — i.e. ``t`` is the unique strict minimum of its forward window and ties-or-
  beats every bar in its backward window. Swing high is the mirror with
  ``high > ...`` (strict forward) and ``high >= ...`` (ties-or-beats backward).
* ``priorSL`` latches the ``low`` of the most recent swing-low bar and holds it
  flat until the next one. The ``IsNaN(close[-lookForward])`` guard freezes the
  latched level over the final ``lookForward`` bars (where the forward window is
  incomplete and ``fLow`` is undefined) — the original simply repeats the last
  known level there.

CAUSAL-BY-DESIGN DEVIATION (CRITICAL)
-------------------------------------
The original's ``[-lookForward]`` is a 100-bar LOOK-AHEAD; the plotted level at
bar ``t`` depends on bars ``t+1 .. t+100``. That is a repaint tool and is
forbidden here (value at bar ``t`` may depend only on bars ``0..t``).

This rebuild keeps the SAME pivot DEFINITION but defers when a pivot becomes
*known*. A swing-low pivot at bar ``k`` is **confirmed only once
``lookForward`` future bars have elapsed**, i.e. at confirmation bar
``k + lookForward``. Its level enters the latched series AT bar
``k + lookForward`` — never at bar ``k``. Therefore::

    swing_low[t]  = low[k]  for the most recent swing-low pivot k with
                    k + lookForward <= t   (NaN before the first confirmation)

This is causal and truncation-invariant: truncating the frame after bar ``t``
never changes ``swing_*[t]`` (the only inputs are bars ``0..t``). The price the
level reports (``low[k]``/``high[k]``) is exactly the original's; only the bar
at which it appears is shifted forward by ``lookForward``.

Note on the strict/weak asymmetry: the forward comparison is STRICT
(``low[k] < fLow``) while the backward comparison is WEAK (``low[k] <= bLow``).
Consequently, on a run of equal lows, the *last* bar of the run is the pivot
(it strictly beats the forward window; earlier equal bars fail the strict
forward test). This matches the original exactly.

Sub-parts exposed in ``metadata`` (the new causal feature surface):

* ``swing_high`` — last CONFIRMED swing-high level (causal latch); primary
  ``values`` mirrors this.
* ``swing_low`` — last confirmed swing-low level (causal latch).
* ``bars_since_swing_high`` — bars since the confirming bar of the latched
  swing high (0 on a confirmation bar; grows by 1 each bar; NaN before first).
* ``bars_since_swing_low`` — same for swing lows.
* ``swing_high_confirmed`` — 1.0 on bars where a NEW swing high is confirmed
  (a pivot's confirmation bar ``k + lookForward``), else 0.0.
* ``swing_low_confirmed`` — 1.0 on swing-low confirmation bars, else 0.0.
* ``swing_high_pivot`` — the raw pivot ``high[k]`` placed at the PIVOT bar ``k``
  (diagnostic; NaN elsewhere). Look-ahead-free to *read* only at/after ``k +
  lookForward``; provided for research alignment, not for trading at ``k``.
* ``swing_low_pivot`` — raw pivot ``low[k]`` at the pivot bar ``k``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult


@dataclass(frozen=True)
class SwingLevelsParams:
    """Canonical DAILY parameters: ``SwingLevels(100, 100)``."""

    look_forward: int = 100
    look_backward: int = 100


class SwingLevels(Indicator):
    """Causal swing-high / swing-low levels (clean-room of TOS "Swing Levels").

    A swing low at bar ``k`` requires ``low[k]`` to be the strict minimum of the
    forward window ``[k+1, k+look_forward]`` and ``<=`` the minimum of the
    backward window ``[k-look_backward, k-1]``. It is *confirmed* — and its level
    latched into the output — at bar ``k + look_forward`` (causal). Swing highs
    mirror with strict forward ``>`` and weak backward ``>=``.
    """

    name = "Swing Levels"

    def __init__(self, params: SwingLevelsParams | None = None) -> None:
        self.params = params or SwingLevelsParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)

        lf = int(self.params.look_forward)
        lb = int(self.params.look_backward)
        if lf < 1 or lb < 1:
            raise ValueError("look_forward and look_backward must be >= 1")

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        idx = df.index
        n = len(df)

        # --- pivot detection at the PIVOT bar k (uses forward window) ----------
        # fLow[k]  = min(low[k+1 .. k+lf]) ; defined only when k+lf <= n-1.
        # bLow[k]  = min(low[k-lb .. k-1]) ; defined only when k-1 >= 0
        #            AND a full backward window exists (k >= lb), matching the
        #            original's Lowest(low, lb)[1] which is NaN until lb bars.
        #
        # Forward window: take the rolling min over the NEXT lf bars. Computed by
        # reversing -> trailing rolling -> reversing back (still only references
        # future bars relative to k, which is fine: confirmation is deferred).
        rev_low = low.iloc[::-1]
        rev_high = high.iloc[::-1]
        # rolling over lf bars then shift(1) so it excludes the current bar:
        f_low = rev_low.rolling(lf, min_periods=lf).min().shift(1).iloc[::-1]
        f_high = rev_high.rolling(lf, min_periods=lf).max().shift(1).iloc[::-1]

        # Backward window over the previous lb bars, current bar excluded.
        b_low = low.rolling(lb, min_periods=lb).min().shift(1)
        b_high = high.rolling(lb, min_periods=lb).max().shift(1)

        is_swing_low = (low < f_low) & (low <= b_low)
        is_swing_high = (high > f_high) & (high >= b_high)

        # Pivots are detectable only where the FORWARD window is complete, i.e.
        # k <= n-1-lf. (f_low/f_high are NaN past that, so comparisons are False.)
        low_pivot_bars = np.flatnonzero(is_swing_low.to_numpy())
        high_pivot_bars = np.flatnonzero(is_swing_high.to_numpy())

        low_vals = low.to_numpy()
        high_vals = high.to_numpy()

        # --- causal confirmation + latch --------------------------------------
        swing_low = np.full(n, np.nan, dtype=float)
        swing_high = np.full(n, np.nan, dtype=float)
        bars_since_low = np.full(n, np.nan, dtype=float)
        bars_since_high = np.full(n, np.nan, dtype=float)
        low_conf = np.zeros(n, dtype=float)
        high_conf = np.zeros(n, dtype=float)
        low_pivot_series = np.full(n, np.nan, dtype=float)
        high_pivot_series = np.full(n, np.nan, dtype=float)

        self._latch(
            n=n,
            lf=lf,
            pivot_bars=low_pivot_bars,
            pivot_price=low_vals,
            latched=swing_low,
            bars_since=bars_since_low,
            confirmed=low_conf,
            pivot_at_k=low_pivot_series,
        )
        self._latch(
            n=n,
            lf=lf,
            pivot_bars=high_pivot_bars,
            pivot_price=high_vals,
            latched=swing_high,
            bars_since=bars_since_high,
            confirmed=high_conf,
            pivot_at_k=high_pivot_series,
        )

        swing_high_s = pd.Series(swing_high, index=idx, name="swing_high")
        swing_low_s = pd.Series(swing_low, index=idx, name="swing_low")

        metadata = {
            "swing_high": swing_high_s,
            "swing_low": swing_low_s,
            "bars_since_swing_high": pd.Series(
                bars_since_high, index=idx, name="bars_since_swing_high"
            ),
            "bars_since_swing_low": pd.Series(
                bars_since_low, index=idx, name="bars_since_swing_low"
            ),
            "swing_high_confirmed": pd.Series(high_conf, index=idx, name="swing_high_confirmed"),
            "swing_low_confirmed": pd.Series(low_conf, index=idx, name="swing_low_confirmed"),
            "swing_high_pivot": pd.Series(high_pivot_series, index=idx, name="swing_high_pivot"),
            "swing_low_pivot": pd.Series(low_pivot_series, index=idx, name="swing_low_pivot"),
        }

        return IndicatorResult(
            name=self.name,
            values=swing_high_s,
            metadata=metadata,
            params={
                "look_forward": lf,
                "look_backward": lb,
                "causal_deviation": (
                    "pivot at bar k confirmed/latched at bar k+look_forward "
                    "(no look-ahead); original used [-lookForward] repaint"
                ),
            },
        )

    @staticmethod
    def _latch(
        *,
        n: int,
        lf: int,
        pivot_bars: np.ndarray,
        pivot_price: np.ndarray,
        latched: np.ndarray,
        bars_since: np.ndarray,
        confirmed: np.ndarray,
        pivot_at_k: np.ndarray,
    ) -> None:
        """Fill the causal latch arrays in place.

        A pivot at bar ``k`` becomes known at confirmation bar ``c = k + lf``.
        From ``c`` onward the latched level is ``pivot_price[k]`` until the next
        confirmation. ``bars_since`` counts bars since the latest confirmation
        bar ``c`` (0 at ``c``). Pivots whose confirmation bar would fall past the
        last index never become known (consistent with not having lf future
        bars yet — though by construction such pivots are not detected).
        """
        # Map each confirmation bar -> pivot price. If two pivots share a
        # confirmation bar (impossible: c is a bijection of k), the later wins.
        conf_price: dict[int, float] = {}
        conf_pivot_bar: dict[int, int] = {}
        for k in pivot_bars:
            c = int(k) + lf
            if c < n:
                conf_price[c] = pivot_price[k]
                conf_pivot_bar[c] = int(k)
            pivot_at_k[k] = pivot_price[k]

        cur_level = np.nan
        last_conf_bar: int | None = None
        for t in range(n):
            if t in conf_price:
                cur_level = conf_price[t]
                last_conf_bar = t
                confirmed[t] = 1.0
            latched[t] = cur_level
            if last_conf_bar is not None:
                bars_since[t] = float(t - last_conf_bar)
