"""MAEC — Market Absorption & Efficiency Classifier (clean-room causal rebuild).

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` —
"Verbatim script 2 — Market Absorption & Efficiency Classifier (MAEC)"
(lines ~478-923). This module ports the verbatim TrendSpider JS exactly and
*causally*. The JS already reads only bars ``0..i`` in every per-bar calculation
(``calculateEfficiency``, ``calculateAverageVolume``, ``calculateAverageRange``,
``detectAbsorption``, ``volumePriceAnalysis``, ``determineMarketState`` and the
purple-sequence counter), so those are mirrored 1:1. The ONLY look-ahead in the
original is the absorption support/resistance level layer, which sorts ALL zones
across the whole series and keeps "the 5 most recent" before drawing lines —
which-5-are-recent is a forward dependency. That layer is rebuilt causally (see
the "Absorption S/R levels" section below).

Per-bar primitives (verbatim, all causal)
-----------------------------------------
* ``calculateEfficiency(i, period)`` — ``0`` if ``i < period``; else
  ``|close[i] - close[i-period]| / sum_{j=1..period} |close[i-j+1] - close[i-j]|``
  (``0`` if the denominator is ``0``). Sub-part ``efficiency_ratio``.
* ``calculateAverageVolume(i, window)`` — ``volume[i]`` if ``i < window``; else
  the mean of the PRIOR ``window`` volumes ``volume[i-window .. i-1]`` (the
  current bar is EXCLUDED).
* ``calculateAverageRange(i, period)`` — ``high[i]-low[i]`` if ``i < period``;
  else the mean of the PRIOR ``period`` ranges ``range[i-period .. i-1]``.
  Note the original calls this with two different periods per bar: inside
  ``detectAbsorption`` it uses ``min(14, i)`` (so at ``i=0`` it is ``0/0 = NaN``,
  but absorption is forced ``none`` until ``i >= window`` so that NaN is inert),
  and in the main loop it uses the fixed period ``14`` for the value handed to
  ``determineMarketState``. Both are reproduced exactly.

Absorption detection (``detectAbsorption(i, window)``)
------------------------------------------------------
``none`` while ``i < window``. Otherwise let
``avgVolume = calculateAverageVolume(i, window)``,
``isHighVolume = volume[i] > avgVolume * volume_multiple``,
``range = high[i]-low[i]``, ``body = |close[i]-open[i]|``,
``upperWick = high[i] - max(close[i], open[i])``,
``lowerWick = min(close[i], open[i]) - low[i]``,
``avgRange = calculateAverageRange(i, min(14, i))``.

If ``isHighVolume``:

* small-range branch — ``range < avgRange * 0.7``:
  ``closePosition = (close[i]-low[i])/range`` (``0.5`` if ``range == 0``);
  ``> 0.7`` → ``bullish_absorption``; ``< 0.3`` → ``bearish_absorption``;
  else ``churning``. ``strength = volume[i]/avgVolume`` in every case.
* rejection-wick branch (only if the small-range branch did not fire):
  ``lowerWick > body*2 and lowerWick > upperWick*2`` → ``bullish_absorption``;
  ``upperWick > body*2 and upperWick > lowerWick*2`` → ``bearish_absorption``;
  ``strength = volume[i]/avgVolume``.

Else ``none`` (strength ``0``).

Volume/price divergence (``volumePriceAnalysis(i, period)``)
------------------------------------------------------------
``none`` while ``i < period``. With ``lag = floor(period/2)``:
``recentPriceMove = close[i]-close[i-lag]``,
``recentVolTrend = volume[i]-volume[i-lag]``. Bullish divergence when price
down & volume up; bearish when price up & volume down; else no divergence.

Market state (``determineMarketState``, priority order verbatim)
----------------------------------------------------------------
1. absorption: ``bullish_absorption`` → ``DEMAND_ABSORPTION``;
   ``bearish_absorption`` → ``SUPPLY_ABSORPTION``; ``churning`` → ``CONSOLIDATION``.
2. ``efficiency > 0.7`` → ``EFFICIENT_UP`` if ``close[i] > open[i]`` else
   ``EFFICIENT_DOWN`` (``priceDirection = close>open ? +1 : -1``).
3. highly-selective ``EXHAUSTION``: ``efficiency < 0.2`` AND
   ``volume[i] > avgVolume * exhaustion_volume_multiple`` AND
   ``body < avgRange * 0.3`` AND ``range > avgRange * 1.5`` AND divergence.
   (Here ``avgVolume`` / ``avgRange`` are the main-loop values:
   ``calculateAverageVolume(i, absorption_window)`` and
   ``calculateAverageRange(i, 14)``.)
4. else ``NEUTRAL``.

State integer codes (``market_state_code``)::

    NEUTRAL=0, DEMAND_ABSORPTION=1, SUPPLY_ABSORPTION=2,
    EFFICIENT_UP=3, EFFICIENT_DOWN=4, CONSOLIDATION=5, EXHAUSTION=6

Purple sequence (``purpleSequence``)
------------------------------------
A counter over consecutive ``EFFICIENT_DOWN`` ("purple") bars. On each
``EFFICIENT_DOWN`` bar ``purpleCount`` increments and ``purpleSequence[i] =
purpleCount``. When a NON-EFFICIENT_DOWN bar ends a run whose length reached
``purple_sequence_min``, that ending bar is stamped with the NEGATIVE streak
length ``purpleSequence[i] = -purpleCount`` (end-of-streak reversal marker); then
the counter resets. Bars outside a run (and short runs that end) keep ``0``.

Transition / signal sub-parts (verbatim)
----------------------------------------
The original starts its signal loop at ``i = 1`` (so ``i = 0`` signals stay
``False``); this is preserved. State booleans: ``demand_absorption``,
``supply_absorption``, ``efficient_up``, ``efficient_down``, ``consolidation``,
``exhaustion`` (each ``1.0`` iff the bar's state matches). Purple signals:
``purple_warning`` (``purpleSequence[i] == purple_sequence_min``),
``purple_reversal`` (``purpleSequence[i] >= purple_sequence_min + 1`` OR a
negative end-of-streak with ``|purpleSequence[i]| >= purple_sequence_min``),
``purple_extreme`` (``purpleSequence[i] >= 4``). Transition signals:
``efficiency_breakout`` (state in {EFFICIENT_UP, EFFICIENT_DOWN} AND
``efficiency[i] > 0.8`` AND ``efficiency[i-1] < 0.5``),
``absorption_breakdown`` (state == EXHAUSTION AND prev state in
{DEMAND_ABSORPTION, SUPPLY_ABSORPTION}), ``volume_divergence`` (the per-bar
divergence flag; the original sets it inside the i=0..end loop and gates on the
``showDivergences`` display flag — that flag is always-on here).

Absorption S/R levels — CAUSALITY FIX (handoff)
-----------------------------------------------
The original collects every "strong" zone (``absorption.type != none AND
absorption.strength > 2``), sorts ALL of them by bar descending, keeps the 5 most
recent, then draws each kept zone's price as a flat line FROM its bar forward.
"Which 5 are most recent" is decided after seeing the whole series → look-ahead.

A strong zone is, however, fully *detectable at bar ``i``* (``detectAbsorption``
reads only bars ``0..i``), so its confirmation bar is ``i`` itself. The causal
rebuild therefore tracks, in a single forward pass, the last two SUPPORT zone
prices (``price = low[i]`` for ``bullish_absorption``) and the last two
RESISTANCE zone prices (``price = high[i]`` for ``bearish_absorption``):

* ``support_level_1[t]`` = price of the most recent support zone with bar ``<= t``
  (NaN before the first); ``support_level_2[t]`` = the second most recent.
* ``resistance_level_1[t]`` / ``resistance_level_2[t]`` mirror with resistance
  zones. churning zones are not "support"/"resistance" and never set a level.

Each level "exists from its detection bar forward" and never repaints — appending
future bars never changes ``*_level_*[t]``. This reproduces the original's
geometry (the price drawn is identical; lines start at the same bar) without the
forward "keep-5-most-recent" selection.

Sub-parts (all numeric ``pd.Series`` in ``metadata``)
-----------------------------------------------------
``efficiency_ratio`` (PRIMARY ``values`` — the single continuous core measure the
whole classifier keys off, hence the natural primary), ``market_state_code``,
``absorption_strength``, ``purple_sequence``, ``demand_absorption``,
``supply_absorption``, ``efficient_up``, ``efficient_down``, ``consolidation``,
``exhaustion``, ``purple_warning``, ``purple_reversal``, ``purple_extreme``,
``efficiency_breakout``, ``absorption_breakdown``, ``volume_divergence``,
``support_level_1``, ``support_level_2``, ``resistance_level_1``,
``resistance_level_2``. Booleans are exposed as ``0.0/1.0`` floats.

GOLDEN VECTOR NOTE
------------------
The original was authored against TrendSpider's vendor feed (e.g. NVDA / TSLA /
$SPX). Those tickers and intraday-index series are NOT in the local data lake
(only SPY daily/intraday). There is therefore NO numeric golden vector to import.
The tests are CONSTRUCTIVE: small synthetic OHLCV fixtures with hand-computed
absorption branches, efficiency ratios, purple sequences, divergence and
exhaustion cases, plus a self-contained truncation-invariance gate. No test
touches the network or any vendor token.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult

# Market-state integer codes (documented in the module docstring).
_STATE_NEUTRAL = 0
_STATE_DEMAND_ABSORPTION = 1
_STATE_SUPPLY_ABSORPTION = 2
_STATE_EFFICIENT_UP = 3
_STATE_EFFICIENT_DOWN = 4
_STATE_CONSOLIDATION = 5
_STATE_EXHAUSTION = 6


@dataclass(frozen=True)
class MaecParams:
    """Ground-truth MAEC inputs (daily defaults from the verbatim script).

    Attributes:
        absorption_window: lookback for ``calculateAverageVolume`` / the
            absorption gate (``input.number('Absorption Window', 20)``).
        efficiency_period: lookback for ``calculateEfficiency`` and the
            divergence lag (``input.number('Efficiency Period', 14)``).
        volume_multiple: high-volume threshold multiple
            (``input.number('High Volume Multiple', 1.5)``).
        exhaustion_volume_multiple: extreme-volume threshold for exhaustion
            (``input.number('Exhaustion Volume Multiple', 2.5)``).
        purple_sequence_min: minimum EFFICIENT_DOWN run length that arms the
            purple warning / reversal signals
            (``input.number('Purple Sequence Minimum', 2)``).
    """

    absorption_window: int = 20
    efficiency_period: int = 14
    volume_multiple: float = 1.5
    exhaustion_volume_multiple: float = 2.5
    purple_sequence_min: int = 2


class Maec(Indicator):
    """Market Absorption & Efficiency Classifier (causal clean-room rebuild).

    Classifies each bar into one of seven market states by combining
    volume-absorption geometry with a price-efficiency ratio, tracks runs of
    "purple" (EFFICIENT_DOWN) bars, flags volume/price divergences and
    exhaustion, and publishes the two most recent strong-absorption support and
    resistance levels causally (each appears at its detection bar and holds
    forward, never repainting). See the module docstring for the verbatim
    formula mapping and the absorption-level causality fix.
    """

    name = "Market Absorption & Efficiency Classifier"

    def __init__(self, params: MaecParams | None = None) -> None:
        self.params = params or MaecParams()

    # ------------------------------------------------------------------ #
    # Verbatim per-bar primitives (all read only bars 0..i)              #
    # ------------------------------------------------------------------ #
    @staticmethod
    def _efficiency(close: np.ndarray, i: int, period: int) -> float:
        if i < period:
            return 0.0
        net_move = abs(close[i] - close[i - period])
        total_move = 0.0
        for j in range(1, period + 1):
            total_move += abs(close[i - j + 1] - close[i - j])
        return net_move / total_move if total_move > 0 else 0.0

    @staticmethod
    def _avg_volume(volume: np.ndarray, i: int, window: int) -> float:
        if i < window:
            return float(volume[i])
        total = 0.0
        for j in range(1, window + 1):
            total += float(volume[i - j])
        return total / window

    @staticmethod
    def _avg_range(high: np.ndarray, low: np.ndarray, i: int, period: int) -> float:
        if i < period:
            return float(high[i] - low[i])
        total = 0.0
        for j in range(1, period + 1):
            total += float(high[i - j] - low[i - j])
        return total / period

    def _detect_absorption(
        self,
        open_: np.ndarray,
        high: np.ndarray,
        low: np.ndarray,
        close: np.ndarray,
        volume: np.ndarray,
        i: int,
        window: int,
    ) -> tuple[str, float]:
        """Port of ``detectAbsorption`` — returns ``(type, strength)``."""
        if i < window:
            return ("none", 0.0)

        avg_volume = self._avg_volume(volume, i, window)
        current_vol = float(volume[i])
        is_high_volume = current_vol > avg_volume * self.params.volume_multiple

        rng = float(high[i] - low[i])
        body = abs(float(close[i] - open_[i]))
        upper_wick = float(high[i]) - max(float(close[i]), float(open_[i]))
        lower_wick = min(float(close[i]), float(open_[i])) - float(low[i])

        # The original uses min(14, i) here (a different period than the main
        # loop's avg_range that determineMarketState receives).
        avg_range = self._avg_range(high, low, i, min(14, i))

        if is_high_volume:
            strength = current_vol / avg_volume if avg_volume > 0 else 0.0
            # High volume with small range = absorption.
            if rng < avg_range * 0.7:
                close_position = (float(close[i]) - float(low[i])) / rng if rng > 0 else 0.5
                if close_position > 0.7:
                    return ("bullish_absorption", strength)
                if close_position < 0.3:
                    return ("bearish_absorption", strength)
                return ("churning", strength)

            # High volume with rejection wicks (only if small-range did not fire).
            if lower_wick > body * 2 and lower_wick > upper_wick * 2:
                return ("bullish_absorption", strength)
            if upper_wick > body * 2 and upper_wick > lower_wick * 2:
                return ("bearish_absorption", strength)

        return ("none", 0.0)

    @staticmethod
    def _volume_price_divergence(
        close: np.ndarray, volume: np.ndarray, i: int, period: int
    ) -> bool:
        """Port of ``volumePriceAnalysis`` — returns the divergence flag."""
        if i < period:
            return False
        lag = period // 2
        recent_price_move = float(close[i]) - float(close[i - lag])
        recent_vol_trend = float(volume[i]) - float(volume[i - lag])
        # Bullish divergence: price down, volume up.
        if recent_price_move < 0 and recent_vol_trend > 0:
            return True
        # Bearish divergence: price up, volume down.
        if recent_price_move > 0 and recent_vol_trend < 0:
            return True
        return False

    def _determine_state(
        self,
        open_: np.ndarray,
        high: np.ndarray,
        low: np.ndarray,
        close: np.ndarray,
        volume: np.ndarray,
        i: int,
        absorption_type: str,
        efficiency: float,
        divergence: bool,
        avg_volume: float,
        avg_range: float,
    ) -> int:
        """Port of ``determineMarketState`` — returns a state integer code."""
        # First priority: absorption patterns.
        if absorption_type == "bullish_absorption":
            return _STATE_DEMAND_ABSORPTION
        if absorption_type == "bearish_absorption":
            return _STATE_SUPPLY_ABSORPTION
        if absorption_type == "churning":
            return _STATE_CONSOLIDATION

        # Second priority: efficiency patterns.
        if efficiency > 0.7:
            price_direction = 1 if float(close[i]) > float(open_[i]) else -1
            return _STATE_EFFICIENT_UP if price_direction > 0 else _STATE_EFFICIENT_DOWN

        # Third priority: highly selective exhaustion.
        current_vol = float(volume[i])
        current_range = float(high[i] - low[i])
        body_size = abs(float(close[i] - open_[i]))
        if (
            efficiency < 0.2
            and current_vol > avg_volume * self.params.exhaustion_volume_multiple
            and body_size < avg_range * 0.3
            and current_range > avg_range * 1.5
            and divergence
        ):
            return _STATE_EXHAUSTION

        return _STATE_NEUTRAL

    # ------------------------------------------------------------------ #
    # Main compute                                                        #
    # ------------------------------------------------------------------ #
    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)

        p = self.params
        window = int(p.absorption_window)
        eff_period = int(p.efficiency_period)
        purple_min = int(p.purple_sequence_min)
        if window < 1 or eff_period < 1 or purple_min < 1:
            raise ValueError(
                "absorption_window, efficiency_period, purple_sequence_min must be >= 1"
            )

        idx = df.index
        n = len(df)
        open_ = df["open"].to_numpy(dtype=float)
        high = df["high"].to_numpy(dtype=float)
        low = df["low"].to_numpy(dtype=float)
        close = df["close"].to_numpy(dtype=float)
        volume = df["volume"].to_numpy(dtype=float)

        efficiency_ratio = np.zeros(n, dtype=float)
        state_code = np.full(n, _STATE_NEUTRAL, dtype=float)
        absorption_strength = np.zeros(n, dtype=float)
        purple_sequence = np.zeros(n, dtype=float)
        divergence_flag = np.zeros(n, dtype=float)

        # Causal absorption S/R level tracking: last two support/resistance prices.
        support_level_1 = np.full(n, np.nan, dtype=float)
        support_level_2 = np.full(n, np.nan, dtype=float)
        resistance_level_1 = np.full(n, np.nan, dtype=float)
        resistance_level_2 = np.full(n, np.nan, dtype=float)

        sup1 = sup2 = res1 = res2 = np.nan
        purple_count = 0

        # ---- main analysis loop (verbatim, i = 0..n-1) -------------------
        for i in range(n):
            efficiency = self._efficiency(close, i, eff_period)
            efficiency_ratio[i] = efficiency

            absorption_type, strength = self._detect_absorption(
                open_, high, low, close, volume, i, window
            )
            absorption_strength[i] = strength

            divergence = self._volume_price_divergence(close, volume, i, eff_period)

            avg_volume = self._avg_volume(volume, i, window)
            avg_range = self._avg_range(high, low, i, 14)

            state = self._determine_state(
                open_,
                high,
                low,
                close,
                volume,
                i,
                absorption_type,
                efficiency,
                divergence,
                avg_volume,
                avg_range,
            )
            state_code[i] = float(state)

            # Purple-sequence counter (EFFICIENT_DOWN runs).
            if state == _STATE_EFFICIENT_DOWN:
                purple_count += 1
                purple_sequence[i] = float(purple_count)
            else:
                if purple_count >= purple_min:
                    # Negative end-of-streak reversal marker on the ending bar.
                    purple_sequence[i] = float(-purple_count)
                purple_count = 0

            # Volume divergence flag (showDivergences is always-on here).
            if divergence:
                divergence_flag[i] = 1.0

            # Strong absorption zones -> causal S/R levels.
            if absorption_type != "none" and strength > 2:
                if absorption_type == "bullish_absorption":
                    sup2 = sup1
                    sup1 = float(low[i])
                elif absorption_type == "bearish_absorption":
                    res2 = res1
                    res1 = float(high[i])
                # churning zones are neither support nor resistance: no level set.
            support_level_1[i] = sup1
            support_level_2[i] = sup2
            resistance_level_1[i] = res1
            resistance_level_2[i] = res2

        # ---- signal loop (verbatim, starts at i = 1) ---------------------
        demand_absorption = np.zeros(n, dtype=float)
        supply_absorption = np.zeros(n, dtype=float)
        efficient_up = np.zeros(n, dtype=float)
        efficient_down = np.zeros(n, dtype=float)
        consolidation = np.zeros(n, dtype=float)
        exhaustion = np.zeros(n, dtype=float)
        purple_warning = np.zeros(n, dtype=float)
        purple_reversal = np.zeros(n, dtype=float)
        purple_extreme = np.zeros(n, dtype=float)
        efficiency_breakout = np.zeros(n, dtype=float)
        absorption_breakdown = np.zeros(n, dtype=float)

        for i in range(1, n):
            current = int(state_code[i])
            prev = int(state_code[i - 1])

            demand_absorption[i] = 1.0 if current == _STATE_DEMAND_ABSORPTION else 0.0
            supply_absorption[i] = 1.0 if current == _STATE_SUPPLY_ABSORPTION else 0.0
            efficient_up[i] = 1.0 if current == _STATE_EFFICIENT_UP else 0.0
            efficient_down[i] = 1.0 if current == _STATE_EFFICIENT_DOWN else 0.0
            consolidation[i] = 1.0 if current == _STATE_CONSOLIDATION else 0.0
            exhaustion[i] = 1.0 if current == _STATE_EXHAUSTION else 0.0

            ps = purple_sequence[i]
            if ps == purple_min:
                purple_warning[i] = 1.0
            if ps >= purple_min + 1:
                purple_reversal[i] = 1.0
            if ps >= 4:
                purple_extreme[i] = 1.0
            # Negative end-of-streak reversal.
            if ps < 0 and abs(ps) >= purple_min:
                purple_reversal[i] = 1.0

            # Efficiency breakout (transition).
            if (
                current in (_STATE_EFFICIENT_UP, _STATE_EFFICIENT_DOWN)
                and efficiency_ratio[i] > 0.8
                and efficiency_ratio[i - 1] < 0.5
            ):
                efficiency_breakout[i] = 1.0

            # Absorption breakdown (transition).
            if current == _STATE_EXHAUSTION and prev in (
                _STATE_DEMAND_ABSORPTION,
                _STATE_SUPPLY_ABSORPTION,
            ):
                absorption_breakdown[i] = 1.0

        def s(arr: np.ndarray, name: str) -> pd.Series:
            return pd.Series(arr, index=idx, name=name)

        efficiency_ratio_s = s(efficiency_ratio, "efficiency_ratio")
        metadata = {
            "efficiency_ratio": efficiency_ratio_s,
            "market_state_code": s(state_code, "market_state_code"),
            "absorption_strength": s(absorption_strength, "absorption_strength"),
            "purple_sequence": s(purple_sequence, "purple_sequence"),
            "demand_absorption": s(demand_absorption, "demand_absorption"),
            "supply_absorption": s(supply_absorption, "supply_absorption"),
            "efficient_up": s(efficient_up, "efficient_up"),
            "efficient_down": s(efficient_down, "efficient_down"),
            "consolidation": s(consolidation, "consolidation"),
            "exhaustion": s(exhaustion, "exhaustion"),
            "purple_warning": s(purple_warning, "purple_warning"),
            "purple_reversal": s(purple_reversal, "purple_reversal"),
            "purple_extreme": s(purple_extreme, "purple_extreme"),
            "efficiency_breakout": s(efficiency_breakout, "efficiency_breakout"),
            "absorption_breakdown": s(absorption_breakdown, "absorption_breakdown"),
            "volume_divergence": s(divergence_flag, "volume_divergence"),
            "support_level_1": s(support_level_1, "support_level_1"),
            "support_level_2": s(support_level_2, "support_level_2"),
            "resistance_level_1": s(resistance_level_1, "resistance_level_1"),
            "resistance_level_2": s(resistance_level_2, "resistance_level_2"),
        }

        return IndicatorResult(
            name=self.name,
            values=efficiency_ratio_s,
            metadata=metadata,
            params={
                "absorption_window": window,
                "efficiency_period": eff_period,
                "volume_multiple": float(p.volume_multiple),
                "exhaustion_volume_multiple": float(p.exhaustion_volume_multiple),
                "purple_sequence_min": purple_min,
                "state_code_map": {
                    "NEUTRAL": _STATE_NEUTRAL,
                    "DEMAND_ABSORPTION": _STATE_DEMAND_ABSORPTION,
                    "SUPPLY_ABSORPTION": _STATE_SUPPLY_ABSORPTION,
                    "EFFICIENT_UP": _STATE_EFFICIENT_UP,
                    "EFFICIENT_DOWN": _STATE_EFFICIENT_DOWN,
                    "CONSOLIDATION": _STATE_CONSOLIDATION,
                    "EXHAUSTION": _STATE_EXHAUSTION,
                },
                "causal_deviation": (
                    "absorption S/R levels rebuilt causally: a strong zone "
                    "(type!=none and strength>2) is KNOWN at its detection bar i "
                    "(confirm=i); support/resistance levels track the last two "
                    "support (price=low[i]) / resistance (price=high[i]) zone "
                    "prices in a single forward pass. Original kept the 5 "
                    "most-recent zones by sorting the WHOLE series (look-ahead)."
                ),
            },
        )
