"""10x Bar — clean-room port of the Simpler Trading "10x" ThinkScript study.

Ground truth: ``docs/indicators/originals/ORIGINALS_thinkscript.md`` §6 (the
ThinkScript original). Implemented strictly from that text; no legacy port was
read.

Original logic (DAILY canonical branch)::

    def ADX = DMI(length = DMIlength)."ADX";
    def DIm = DMI(length = DMIlength)."DI-";
    def DIp = DMI(length = DMIlength)."DI+";
    def long  = DIp > DIm and ADX > ADXThreshold;
    def short = DIm > DIp and ADX > ADXThreshold;
    AssignPriceColor(if long  then GREEN
                     else if short then RED
                     else YELLOW);
    def aVol = Average(volume, volumeAveragingLength);
    def pVol = 100 * ((volume - aVol[1]) / aVol[1]);
    def pDot = pVol >= volumePercentThreshold;
    plot volumeStrength = if pDot and (long or short or showVolumeStrengthOnYellow)
                          then hl2 else Double.NaN;
    plot scan = if long then 1 else if short then -1 else 0;

The bar paint (GREEN / YELLOW / RED) is the primary signal; ``scan`` is the
machine-readable +1/0/-1 version of it. ``volumeStrength`` flags bars where the
current volume is at least ``volumePercentThreshold`` percent above the *prior*
bar's 20-bar average volume AND the bar is directional (long or short).

Causality
---------
* ``DMI``/``ADX`` come from the Wilder-smoothed primitives (causal).
* ``aVol[1]`` is the prior bar's SMA (``P.get_value(aVol, 1)``), a lag — never a
  look-ahead.
* No centered windows, no full-sample normalization, no forward indexing.

Sub-parts exposed in ``metadata`` (all numeric ``pd.Series`` aligned to ``df``):

==================  ============================================================
``adx``             Wilder ADX(DMIlength).
``plus_di``         Wilder DI+(DMIlength).
``minus_di``        Wilder DI-(DMIlength).
``volume_avg``      ``Average(volume, volumeAveragingLength)`` = ``aVol``.
``volume_pct``      ``pVol`` = 100·(volume − aVol[1]) / aVol[1] (percent).
``volume_strength`` ``hl2`` on volume-strength bars, NaN elsewhere (the plot).
``color``           Bar paint: +1 green (long), 0 yellow (neutral), -1 red.
``signal``          ``scan`` = +1 long / 0 neutral / -1 short (== ``color``).
``long``            1.0 where ``long`` is true, else 0.0.
``short``           1.0 where ``short`` is true, else 0.0.
``pdot``            1.0 where ``pVol >= threshold`` (the volume gate), else 0.0.
==================  ============================================================

The primary ``values`` series is ``color`` (== ``scan`` / ``signal``).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos import _primitives as P


@dataclass(frozen=True)
class TenXBarsParams:
    """Canonical DAILY parameters for the 10x Bar study.

    Defaults are the ThinkScript ``input`` defaults (§6):
    ``DMIlength=14``, ``ADXThreshold=20``, ``volumeAveragingLength=20``,
    ``volumePercentThreshold=50``, ``showVolumeStrengthOnYellow=No``.
    """

    dmi_length: int = 14
    adx_threshold: float = 20.0
    volume_averaging_length: int = 20
    volume_percent_threshold: float = 50.0
    show_volume_strength_on_yellow: bool = False


class TenXBars(Indicator):
    """Simpler Trading 10x Bar — DMI/ADX bar paint + volume-strength dots."""

    name = "10x Bar"

    def __init__(self, params: TenXBarsParams | None = None) -> None:
        self.params = params or TenXBarsParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)
        volume = df["volume"].astype(float)
        idx = df.index

        # --- DMI / ADX (Wilder) -------------------------------------------
        adx = P.adx(high, close, low, p.dmi_length)
        plus_di = P.plus_di(high, close, low, p.dmi_length)
        minus_di = P.minus_di(high, close, low, p.dmi_length)

        # --- directional bar conditions -----------------------------------
        # long  = DIp > DIm and ADX > ADXThreshold
        # short = DIm > DIp and ADX > ADXThreshold
        long_cond = (plus_di > minus_di) & (adx > p.adx_threshold)
        short_cond = (minus_di > plus_di) & (adx > p.adx_threshold)
        # Comparisons against NaN DMI (warmup) yield False -> neutral, matching
        # TOS where an undefined DMI cannot satisfy the inequality.
        long_cond = long_cond.fillna(False).astype(bool)
        short_cond = short_cond.fillna(False).astype(bool)

        # --- bar color / scan signal --------------------------------------
        # AssignPriceColor(if long GREEN else if short RED else YELLOW)
        # scan = if long then 1 else if short then -1 else 0
        color = pd.Series(0.0, index=idx)
        color[long_cond] = 1.0
        color[short_cond] = -1.0

        # --- volume strength ----------------------------------------------
        # aVol = Average(volume, volumeAveragingLength)
        volume_avg = P.sma(volume, p.volume_averaging_length)
        # pVol = 100 * ((volume - aVol[1]) / aVol[1])  -- aVol[1] is the LAG
        avol_prev = P.get_value(volume_avg, 1)
        volume_pct = 100.0 * (volume - avol_prev) / avol_prev.replace(0.0, np.nan)
        # pDot = pVol >= volumePercentThreshold
        pdot = volume_pct >= p.volume_percent_threshold
        pdot = pdot.fillna(False).astype(bool)

        # volumeStrength = if pDot and (long or short or showOnYellow) then hl2
        #                  else Double.NaN
        # When showVolumeStrengthOnYellow is set, the (long or short or True)
        # gate is always true, so paint reduces to pDot alone (yellow bars
        # included).
        directional = long_cond | short_cond
        if p.show_volume_strength_on_yellow:
            paint = pdot
        else:
            paint = pdot & directional
        hl2 = (high + low) / 2.0
        volume_strength = pd.Series(np.nan, index=idx, dtype=float)
        volume_strength[paint] = hl2[paint]

        # signal == scan == color (machine-readable +1/0/-1)
        signal = color.copy()

        metadata: dict[str, pd.Series] = {
            "adx": adx,
            "plus_di": plus_di,
            "minus_di": minus_di,
            "volume_avg": volume_avg,
            "volume_pct": volume_pct,
            "volume_strength": volume_strength,
            "color": color,
            "signal": signal,
            "long": long_cond.astype(float),
            "short": short_cond.astype(float),
            "pdot": pdot.astype(float),
        }

        return IndicatorResult(
            name=self.name,
            values=color,
            metadata=metadata,
            params={
                "dmi_length": p.dmi_length,
                "adx_threshold": p.adx_threshold,
                "volume_averaging_length": p.volume_averaging_length,
                "volume_percent_threshold": p.volume_percent_threshold,
                "show_volume_strength_on_yellow": p.show_volume_strength_on_yellow,
            },
        )
