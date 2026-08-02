"""Momentum Continuation — clean-room from the ThinkScript original.

Source (verbatim, ``docs/indicators/originals/ORIGINALS_thinkscript.md`` §4
"Momentum Continuation"):

.. code-block:: thinkscript

    input signalWindow = 5;
    input useVolume = yes;
    def sDev      = StDev(data = close, length = 20);
    def ML        = MovingAverage(AverageType.SIMPLE, close, 20);
    def LowerBand = ML + -2.0 * sDev;
    def UpperBand = ML +  2.0 * sDev;
    def PH        = if high >= UpperBand then 1 else PH[1] + 1;
    def PL        = if low  <= LowerBand then 1 else PL[1] + 1;
    def VA        = Average(volume, 50);
    def Value     = EMA(close, 12) - EMA(close, 26);          // MACD value
    def Avg       = EMA(Value, 9);                            // MACD signal
    def Diff      = Value - Avg;                              // MACD histogram
    def buy  = PH <= signalWindow and (if useVolume then volume > VA else yes) and Diff >= 0;
    def sell = PL <= signalWindow and (if useVolume then volume > VA else yes) and Diff <= 0;

Mechanics
---------
The strategy looks for *continuation*, not reversal: price must have recently
pierced a Bollinger band (within ``signalWindow`` bars) AND the MACD histogram
must still confirm the same direction AND (optionally) volume must be above its
running average.

* ``PH`` is a recursive "bars since high last reached / exceeded the upper
  band" counter: it resets to ``1`` on the bar of the touch and increments by
  ``1`` every bar afterwards. ``PH <= signalWindow`` therefore means "the upper
  band was touched on this bar or within the previous ``signalWindow - 1``
  bars". ``PL`` is the mirror for the lower band.
* ``Diff >= 0`` (histogram non-negative) confirms an up-continuation; ``Diff <=
  0`` confirms a down-continuation. ``buy`` and ``sell`` are NOT mutually
  exclusive in the original (``Diff == 0`` exactly, with both bands pierced
  inside the window): the source plots them as two independent booleans and
  defines no precedence. That non-exclusivity is preserved — both raw booleans
  are exposed unmodified in ``metadata``. ENCODING DECISION (ours, not the
  source's): the collapsed ``{-1, 0, +1}`` primary emits ``0`` on a bar where
  both fire and flags it via the ``both_fired`` metadata series, because the
  source leaves the precedence undefined and we refuse to invent one.

Causality
---------
Every series is causal: ``StDev``/``SMA``/volume-average are trailing rolling
windows, the EMAs are recursive ``adjust=False`` exponential averages, and the
``PH``/``PL`` counters are forward recursions over bars ``0..t`` only. Value at
bar ``t`` never depends on any bar ``> t``.

Parameters
----------
Canonical DAILY defaults (per the original + the OptionsRR daily brief):
``signalWindow=5``, ``bb_length=20``, ``bb_mult=2.0``, ``macd_fast=12``,
``macd_slow=26``, ``macd_signal=9``, ``volume_length=50``, ``use_volume=True``.

Primary value
-------------
``signal`` in ``{-1, 0, +1}``:
    +1 = buy  (up-continuation: recent upper-band pierce + non-negative MACD
         histogram + volume confirmation when enabled)
    -1 = sell (down-continuation: recent lower-band pierce + non-positive MACD
         histogram + volume confirmation when enabled)
     0 = no signal, OR both booleans fired on the same bar (source precedence
         undefined — see ``both_fired`` in metadata and the Mechanics note).

Metadata (named numeric feature surface)
----------------------------------------
``macd_value``      — ``EMA(close,12) - EMA(close,26)`` (TOS ``Value``).
``macd_avg``        — ``EMA(macd_value, 9)`` (TOS ``Avg``).
``macd_diff``       — ``macd_value - macd_avg`` (TOS ``Diff``, the histogram).
``bb_mid``          — ``SMA(close, 20)`` (TOS ``ML``, the band midline).
``bb_upper``        — ``ML + 2.0 * StDev(close, 20)`` (TOS ``UpperBand``).
``bb_lower``        — ``ML - 2.0 * StDev(close, 20)`` (TOS ``LowerBand``).
``bb_std``          — ``StDev(close, 20)`` (population, ddof=0; TOS ``sDev``).
``percent_b``       — ``(close - bb_lower) / (bb_upper - bb_lower)`` (Bollinger %B).
``bb_upper_age``    — TOS ``PH`` counter (bars since upper-band touch; 1 on touch).
``bb_lower_age``    — TOS ``PL`` counter (bars since lower-band touch; 1 on touch).
``volume_avg``      — ``SMA(volume, 50)`` (TOS ``VA``).
``volume_surge``    — 1.0 when ``volume > volume_avg`` else 0.0 (the volume gate).
``buy``             — TOS ``buy`` boolean as 1.0/0.0.
``sell``            — TOS ``sell`` boolean as 1.0/0.0.
``both_fired``      — 1.0 when ``buy`` AND ``sell`` fired on the same bar (the
                      collapsed primary emits 0 there; encoding decision).
``grey``            — 1.0 on a NO-SIGNAL candle: the operative bar coloring
                      (``assignPriceColor``, originals §4 line 371, with the
                      default ``colorNoSignalCandles = yes`` §4:348) paints
                      GRAY exactly when NEITHER raw boolean fired — grey =
                      ``!buy and !sell``. This is the Monster-MOMO deck's
                      "grey bar" state (the GBTS pullback phase). NOT the
                      same as ``signal == 0``: a ``both_fired`` tie also
                      collapses the primary to 0, but the operative else-if
                      chain colors that bar via the FIRST (buy) branch, so a
                      tie bar is not grey. Added 2026-08-02 (monster_momo
                      encoding, grey-bar component).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos import _primitives as P


@dataclass(frozen=True)
class MomentumContinuationParams:
    """Parameters for Momentum Continuation (canonical DAILY defaults).

    Attributes:
        signal_window: Max age (in bars) of a band pierce that still counts as
            "recent". TOS ``PH <= signalWindow`` / ``PL <= signalWindow``.
            Default 5.
        bb_length: Bollinger lookback for ``StDev``/``SMA``. Default 20.
        bb_mult: Bollinger standard-deviation multiplier. Default 2.0.
        macd_fast: Fast EMA length for the MACD value. Default 12.
        macd_slow: Slow EMA length for the MACD value. Default 26.
        macd_signal: EMA length for the MACD signal line. Default 9.
        volume_length: Lookback for the volume average ``VA``. The original uses
            ``Average(volume, 50)``. Default 50.
        use_volume: When True, require ``volume > volume_avg`` (TOS
            ``useVolume = yes``). Default True.
    """

    signal_window: int = 5
    bb_length: int = 20
    bb_mult: float = 2.0
    macd_fast: int = 12
    macd_slow: int = 26
    macd_signal: int = 9
    volume_length: int = 50
    use_volume: bool = True


def _bars_since_touch(touch: pd.Series) -> pd.Series:
    """TOS recursive counter ``X = if touch then 1 else X[1] + 1``.

    ``touch`` is a boolean Series (with possible NaN during warmup, treated as
    ``False`` — no touch). Returns float ages: ``1`` on a touch bar, otherwise
    ``prev + 1``. Causal: depends only on bars ``0..t``.

    The first bar seeds to ``1`` if it is a touch, else ``1`` as well — matching
    TOS, where ``X[1]`` on bar 0 is its implicit initial value and the very
    first ``else`` branch evaluates ``NaN + 1``; we follow TOS's practical
    behaviour of treating the pre-history counter as ``0`` so a non-touch first
    bar yields ``1``. (During the 20-bar BB warmup the bands are NaN, so no
    touch fires and the counter simply ramps up; this never produces a signal
    because the band conditions cannot be satisfied while NaN.)
    """
    flags = touch.fillna(False).to_numpy(dtype=bool)
    out = np.empty(len(flags), dtype=float)
    prev = 0.0  # implicit pre-history value -> first non-touch bar becomes 1
    for i, is_touch in enumerate(flags):
        cur = 1.0 if is_touch else prev + 1.0
        out[i] = cur
        prev = cur
    return pd.Series(out, index=touch.index)


class MomentumContinuation(Indicator):
    """Momentum Continuation — Bollinger pierce + MACD-histogram continuation.

    See the module docstring for the full ThinkScript source and the per-series
    semantics. The primary ``values`` series is ``signal`` in ``{-1, 0, +1}``.
    """

    name = "Momentum Continuation"

    def __init__(self, params: MomentumContinuationParams | None = None) -> None:
        self.params = params or MomentumContinuationParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)
        volume = df["volume"].astype(float)

        # --- Bollinger bands (TOS StDev is population std -> ddof=0) ----------
        bb_std = close.rolling(p.bb_length, min_periods=p.bb_length).std(ddof=0)
        bb_mid = P.sma(close, p.bb_length)  # ML
        bb_upper = bb_mid + p.bb_mult * bb_std  # UpperBand
        bb_lower = bb_mid - p.bb_mult * bb_std  # LowerBand

        # Bollinger %B: position of close within the band (causal, no clipping).
        band_width = (bb_upper - bb_lower).replace(0.0, np.nan)
        percent_b = (close - bb_lower) / band_width

        # --- PH / PL recursive band-pierce age counters ----------------------
        # NaN bands during warmup -> comparison is False -> no touch.
        upper_touch = high >= bb_upper
        lower_touch = low <= bb_lower
        bb_upper_age = _bars_since_touch(upper_touch)  # PH
        bb_lower_age = _bars_since_touch(lower_touch)  # PL

        # --- MACD value / signal / histogram ---------------------------------
        macd_value = P.ema(close, p.macd_fast) - P.ema(close, p.macd_slow)  # Value
        macd_avg = P.ema(macd_value, p.macd_signal)  # Avg
        macd_diff = macd_value - macd_avg  # Diff (histogram)

        # --- Volume average + surge gate -------------------------------------
        volume_avg = P.sma(volume, p.volume_length)  # VA
        # TOS: volume > VA. NaN VA (warmup) -> False (gate not satisfied).
        volume_gate = (volume > volume_avg).fillna(False)
        volume_surge = volume_gate.astype(float)

        # When useVolume is off, the gate term is `yes` (always True) in TOS.
        if p.use_volume:
            vol_term = volume_gate
        else:
            vol_term = pd.Series(True, index=close.index)

        # --- buy / sell booleans ---------------------------------------------
        # A NaN band makes the touch False, so the age counter keeps ramping and
        # `age <= signal_window` is False during warmup -> no premature signal.
        recent_upper = bb_upper_age <= p.signal_window
        recent_lower = bb_lower_age <= p.signal_window

        # Diff must be non-NaN to confirm; NaN -> comparison False.
        diff_up = (macd_diff >= 0.0).fillna(False)
        diff_down = (macd_diff <= 0.0).fillna(False)

        buy = recent_upper & vol_term & diff_up
        sell = recent_lower & vol_term & diff_down

        # --- Primary signal in {-1, 0, +1} -----------------------------------
        # buy and sell are NOT mutually exclusive in the source (Diff exactly 0
        # with both bands pierced inside the window); the original plots them as
        # two independent booleans with NO defined precedence. ENCODING DECISION
        # (ours, not the source's): when both fire, emit 0 and flag the bar via
        # `both_fired`; the raw buy/sell booleans are preserved unmodified.
        both_fired = buy & sell

        # --- Grey (no-signal) candle state -----------------------------------
        # Operative bar coloring (originals §4:371, colorNoSignalCandles=yes
        # default §4:348): GRAY exactly when neither raw boolean fired. A
        # both_fired tie is colored by the FIRST (buy) branch of the else-if
        # chain, so it is NOT grey — grey is strictly !buy and !sell.
        grey = ~(buy | sell)

        signal = pd.Series(
            np.select(
                [buy & ~both_fired, sell & ~both_fired],
                [1, -1],
                default=0,
            ),
            index=close.index,
            dtype="int8",
        )

        return IndicatorResult(
            name=self.name,
            values=signal,
            metadata={
                "macd_value": macd_value,
                "macd_avg": macd_avg,
                "macd_diff": macd_diff,
                "bb_mid": bb_mid,
                "bb_upper": bb_upper,
                "bb_lower": bb_lower,
                "bb_std": bb_std,
                "percent_b": percent_b,
                "bb_upper_age": bb_upper_age,
                "bb_lower_age": bb_lower_age,
                "volume_avg": volume_avg,
                "volume_surge": volume_surge,
                "buy": buy.astype(float),
                "sell": sell.astype(float),
                "both_fired": both_fired.astype(float),
                "grey": grey.astype(float),
            },
            params={
                "signal_window": p.signal_window,
                "bb_length": p.bb_length,
                "bb_mult": p.bb_mult,
                "macd_fast": p.macd_fast,
                "macd_slow": p.macd_slow,
                "macd_signal": p.macd_signal,
                "volume_length": p.volume_length,
                "use_volume": p.use_volume,
            },
        )
