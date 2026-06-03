"""Momentum Reversal — clean-room from the ThinkScript original.

Ported strictly from ``docs/indicators/originals/ORIGINALS_thinkscript.md``
section 5 ("Momentum Reversal"). The DAILY aggregation branch is canonical.

Pattern (verbatim translation of the original)
----------------------------------------------
A swing-failure / mean-reversion signal gated by the *recency* of the most
recent Bollinger-band touch::

    input signalWindow = 5;
    def sDev      = StDev(close, 20);                 # population stdev (TOS)
    def MidLine   = Average(close, 20);               # SMA(close, 20)
    def LowerBand = MidLine - 2.0 * sDev;
    def UpperBand = MidLine + 2.0 * sDev;

    # band-touch age counters (recursive)
    def PH = if high >= UpperBand then 1 else PH[1] + 1;
    def PL = if low  <= LowerBand then 1 else PL[1] + 1;

    # long branch: latch the HIGH of the most recent 21-bar low bar, then
    # count cumulative closes back above it; the FIRST such close = buy.
    def lowBar          = low == Lowest(low, 21);
    def HOLB            = if lowBar then high else HOLB[1];
    def closedAboveHOLB = if lowBar then 0
                          else if close > HOLB then closedAboveHOLB[1] + 1
                          else closedAboveHOLB[1];
    def buy             = closedAboveHOLB == 1 and closedAboveHOLB[1] == 0;

    # short branch: mirror image at the 21-bar high.
    def highBar         = high == Highest(high, 21);
    def LOHB            = if highBar then low else LOHB[1];
    def closedBelowLOHB = if highBar then 0
                          else if close < LOHB then closedBelowLOHB[1] + 1
                          else closedBelowLOHB[1];
    def sell            = closedBelowLOHB == 1 and closedBelowLOHB[1] == 0;

    plot ReversalBuySignal  = buy  and PL <= signalWindow;
    plot ReversalSellSignal = sell and PH <= signalWindow;

Output values
    +1 = ReversalBuySignal (a fresh close back above the swing-low's high,
         while a lower-band touch is still recent: ``PL <= signalWindow``)
    -1 = ReversalSellSignal (mirror image: ``PH <= signalWindow``)
     0 = no signal

Sub-parts exposed in ``metadata`` (the new feature surface)
    midline, upper_band, lower_band, sdev   — the Bollinger structure
    prior_high_age (PH), prior_low_age (PL) — band-touch recency counters
    holb, lohb                              — latched swing-bar extremes
    closed_above_holb, closed_below_lohb    — cumulative-close counters
    bull_reversal (buy), bear_reversal (sell) — raw pattern booleans (0/1)
    signal                                  — final {-1, 0, 1} (mirrors values)

Implementation notes
    * CAUSAL. Every series at bar ``t`` depends only on bars ``0..t``.
    * ``StDev``/``Average``/``Lowest``/``Highest`` (length 20 / 21) are
      windowed and *inclusive of the current bar* — standard TOS semantics.
      Those are vectorized via ``rolling``.
    * ``StDev`` in TOS is the POPULATION standard deviation (divisor N), so we
      use ``ddof=0``.
    * ``PH``, ``PL``, ``HOLB``, ``LOHB``, ``closedAboveHOLB``,
      ``closedBelowLOHB`` are genuinely recursive (``x[1]`` self-reference);
      they are computed in a single causal forward loop — the only place a
      Python loop is permitted by the task brief.
    * TOS back-references (``PH[1]`` etc.) before any bar exists evaluate from
      an implicit 0 / Double.NaN seed. We follow the original literally: the
      counters seed so that the first bar's ``PH``/``PL`` is ``1`` if that bar
      touches its band, else ``1`` (``0 + 1``); ``HOLB``/``LOHB`` start
      undefined (NaN) until the first ``lowBar``/``highBar`` latches them, and
      the ``close > HOLB`` comparison against NaN is False (no increment) —
      matching TOS, where a comparison with NaN yields false.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult


@dataclass(frozen=True)
class MomentumReversalParams:
    """Parameters for Momentum Reversal (canonical DAILY defaults).

    Attributes:
        signal_window: ``signalWindow`` — max band-touch age (``PL``/``PH``)
            for a pattern to qualify as a reversal signal. Default 5.
        band_length: Bollinger length for ``MidLine``/``StDev``. Default 20.
        band_mult: Bollinger band multiplier. Default 2.0.
        extreme_lookback: Window for the swing high/low (``Lowest``/``Highest``
            of low/high). Default 21.
    """

    signal_window: int = 5
    band_length: int = 20
    band_mult: float = 2.0
    extreme_lookback: int = 21


class MomentumReversal(Indicator):
    """Momentum Reversal — Bollinger swing-failure gated by band-touch recency.

    Output values (primary series):
        +1 = ReversalBuySignal
        -1 = ReversalSellSignal
         0 = no signal

    Metadata (all named numeric ``pd.Series``):
        ``midline``, ``upper_band``, ``lower_band``, ``sdev``,
        ``prior_high_age``, ``prior_low_age``, ``holb``, ``lohb``,
        ``closed_above_holb``, ``closed_below_lohb``,
        ``bull_reversal``, ``bear_reversal``, ``signal``.
    """

    name = "Momentum Reversal"

    def __init__(self, params: MomentumReversalParams | None = None) -> None:
        self.params = params or MomentumReversalParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params
        idx = df.index

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        # --- Bollinger structure (vectorized, windowed, inclusive of bar t) ---
        # TOS StDev is the population standard deviation (ddof=0).
        sdev = close.rolling(p.band_length, min_periods=p.band_length).std(ddof=0)
        midline = close.rolling(p.band_length, min_periods=p.band_length).mean()
        upper_band = midline + p.band_mult * sdev
        lower_band = midline - p.band_mult * sdev

        # --- swing extremes (vectorized, inclusive of the current bar) -------
        lowest_low = low.rolling(p.extreme_lookback, min_periods=p.extreme_lookback).min()
        highest_high = high.rolling(p.extreme_lookback, min_periods=p.extreme_lookback).max()

        # Before the rolling window fills, TOS's Lowest/Highest still return the
        # extreme over the *available* bars. Match that so HOLB/LOHB can latch
        # early (the original never waits 21 bars before latching).
        lowest_low_eff = low.expanding(min_periods=1).min().where(lowest_low.isna(), lowest_low)
        highest_high_eff = (
            high.expanding(min_periods=1).max().where(highest_high.isna(), highest_high)
        )

        low_bar = (low <= lowest_low_eff).to_numpy()
        high_bar = (high >= highest_high_eff).to_numpy()

        # --- numpy views for the recursive loop ------------------------------
        h = high.to_numpy(dtype=float)
        lo = low.to_numpy(dtype=float)
        c = close.to_numpy(dtype=float)
        ub = upper_band.to_numpy(dtype=float)
        lb = lower_band.to_numpy(dtype=float)
        n = len(c)

        ph = np.empty(n, dtype=float)  # prior_high_age (bars since upper touch)
        pl = np.empty(n, dtype=float)  # prior_low_age  (bars since lower touch)
        holb = np.full(n, np.nan, dtype=float)
        lohb = np.full(n, np.nan, dtype=float)
        cah = np.empty(n, dtype=float)  # closedAboveHOLB
        cbl = np.empty(n, dtype=float)  # closedBelowLOHB

        for i in range(n):
            # PH = if high >= UpperBand then 1 else PH[1] + 1
            # PL = if low  <= LowerBand then 1 else PL[1] + 1
            # Until the band is defined (NaN during warmup) the >= / <=
            # comparison is False, so the counter simply increments from its
            # seed (0 on the first bar) — i.e. PH/PL = i+1.
            prev_ph = 0.0 if i == 0 else ph[i - 1]
            prev_pl = 0.0 if i == 0 else pl[i - 1]
            ph[i] = 1.0 if (np.isfinite(ub[i]) and h[i] >= ub[i]) else prev_ph + 1.0
            pl[i] = 1.0 if (np.isfinite(lb[i]) and lo[i] <= lb[i]) else prev_pl + 1.0

            # HOLB = if lowBar then high else HOLB[1]
            prev_holb = np.nan if i == 0 else holb[i - 1]
            holb[i] = h[i] if low_bar[i] else prev_holb

            # closedAboveHOLB = if lowBar then 0
            #                   else if close > HOLB then prev + 1 else prev
            prev_cah = 0.0 if i == 0 else cah[i - 1]
            if low_bar[i]:
                cah[i] = 0.0
            elif np.isfinite(holb[i]) and c[i] > holb[i]:
                cah[i] = prev_cah + 1.0
            else:
                cah[i] = prev_cah

            # LOHB = if highBar then low else LOHB[1]
            prev_lohb = np.nan if i == 0 else lohb[i - 1]
            lohb[i] = lo[i] if high_bar[i] else prev_lohb

            # closedBelowLOHB = if highBar then 0
            #                   else if close < LOHB then prev + 1 else prev
            prev_cbl = 0.0 if i == 0 else cbl[i - 1]
            if high_bar[i]:
                cbl[i] = 0.0
            elif np.isfinite(lohb[i]) and c[i] < lohb[i]:
                cbl[i] = prev_cbl + 1.0
            else:
                cbl[i] = prev_cbl

        # --- pattern booleans -------------------------------------------------
        # buy  = closedAboveHOLB == 1 and closedAboveHOLB[1] == 0
        # sell = closedBelowLOHB == 1 and closedBelowLOHB[1] == 0
        cah_prev = np.concatenate(([np.nan], cah[:-1]))
        cbl_prev = np.concatenate(([np.nan], cbl[:-1]))
        buy = (cah == 1.0) & (cah_prev == 0.0)
        sell = (cbl == 1.0) & (cbl_prev == 0.0)

        # --- gated signals ----------------------------------------------------
        # ReversalBuySignal  = buy  and PL <= signalWindow
        # ReversalSellSignal = sell and PH <= signalWindow
        buy_sig = buy & (pl <= p.signal_window)
        sell_sig = sell & (ph <= p.signal_window)

        # Mutual exclusivity: the two branches are driven by independent
        # counters and can, in degenerate flat-range bars, both fire. The
        # original plots them as two separate booleans; for the {-1,0,1}
        # collapse we treat a simultaneous fire as neutral (0) so the encoding
        # stays single-valued. This never changes either raw boolean.
        both = buy_sig & sell_sig
        signal_arr = np.where(buy_sig & ~both, 1, np.where(sell_sig & ~both, -1, 0)).astype(np.int8)

        # --- assemble series --------------------------------------------------
        sdev.name = "sdev"
        midline.name = "midline"
        upper_band.name = "upper_band"
        lower_band.name = "lower_band"

        prior_high_age = pd.Series(ph, index=idx, name="prior_high_age")
        prior_low_age = pd.Series(pl, index=idx, name="prior_low_age")
        holb_s = pd.Series(holb, index=idx, name="holb")
        lohb_s = pd.Series(lohb, index=idx, name="lohb")
        closed_above_holb = pd.Series(cah, index=idx, name="closed_above_holb")
        closed_below_lohb = pd.Series(cbl, index=idx, name="closed_below_lohb")
        bull_reversal = pd.Series(buy.astype(np.int8), index=idx, name="bull_reversal")
        bear_reversal = pd.Series(sell.astype(np.int8), index=idx, name="bear_reversal")
        signal = pd.Series(signal_arr, index=idx, name="signal")

        values = pd.Series(signal_arr, index=idx, dtype="int8", name="momentum_reversal")

        return IndicatorResult(
            name=self.name,
            values=values,
            metadata={
                "sdev": sdev,
                "midline": midline,
                "upper_band": upper_band,
                "lower_band": lower_band,
                "prior_high_age": prior_high_age,
                "prior_low_age": prior_low_age,
                "holb": holb_s,
                "lohb": lohb_s,
                "closed_above_holb": closed_above_holb,
                "closed_below_lohb": closed_below_lohb,
                "bull_reversal": bull_reversal,
                "bear_reversal": bear_reversal,
                "signal": signal,
            },
            params={
                "signal_window": p.signal_window,
                "band_length": p.band_length,
                "band_mult": p.band_mult,
                "extreme_lookback": p.extreme_lookback,
            },
        )
