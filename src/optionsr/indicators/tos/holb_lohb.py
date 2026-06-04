"""HOLB / LOHB V2 — High-Of-Low-Bar / Low-Of-High-Bar swing-failure breakout.

Clean-room re-implementation translated strictly from the ThinkScript original
"HOLB LOHB V2" (``docs/indicators/originals/ORIGINALS_thinkscript.md`` §7).

Semantics (DAILY aggregation is canonical)
------------------------------------------
The indicator tracks two recursive swing references:

* **HOLB** — the *High Of (the most recent) Low Bar*. A "low bar" is any bar
  whose ``low`` equals the lowest ``low`` of the trailing ``lookback`` bars
  (a new 21-bar low). On such a bar HOLB latches that bar's ``high``; otherwise
  HOLB carries forward unchanged. A **buy** fires the first time price *closes
  above* the latched HOLB after the swing low — i.e. the swing-low extreme has
  failed to the upside.

* **LOHB** — the *Low Of (the most recent) High Bar*. A "high bar" makes a new
  trailing 21-bar high; on it LOHB latches that bar's ``low``. A **sell** fires
  the first time price *closes below* the latched LOHB after the swing high.

The ThinkScript counters are::

    closedAboveHOLB = if lowBar  then 0
                      else if close > HOLB then closedAboveHOLB[1]+1
                      else closedAboveHOLB[1];
    buy  = closedAboveHOLB == 1 and closedAboveHOLB[1] == 0;

    closedBelowLOHB = if highBar then 0
                      else if close < LOHB then closedBelowLOHB[1]+1
                      else closedBelowLOHB[1];
    sell = closedBelowLOHB == 1 and closedBelowLOHB[1] == 0;

The price-channel plots are::

    channelHigh = Highest(high, lookback)
    channelLow  = Lowest(low,  lookback)
    channelMid  = ExpAverage(close, lookback)

These counters and the latched HOLB/LOHB levels are genuinely recursive
(``rec``-style) state, so they are computed in a single forward per-bar loop.
The channel extremes and EMA are vectorized.

CAUSAL: value at bar ``t`` depends only on bars ``0..t``. No centered windows,
no full-sample normalization, no forward indexing.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos import _primitives as P


@dataclass(frozen=True)
class HolbLohbParams:
    """Canonical DAILY parameters for HOLB/LOHB V2.

    Attributes:
        lookback: Window for the trailing high/low extremes and the channel
            EMA (TOS ``input lookback = 21``).
        show_price_channel: TOS ``input showPriceChannel = YES``. When False the
            three channel plots are emitted as all-NaN (matching the original's
            ``if showPriceChannel then ... else double.nan``).
    """

    lookback: int = 21
    show_price_channel: bool = True


class HolbLohb(Indicator):
    """HOLB / LOHB V2 swing-failure breakout indicator (DAILY canonical)."""

    name = "HOLB LOHB V2"

    def __init__(self, params: HolbLohbParams | None = None) -> None:
        self.params = params or HolbLohbParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)

        lookback = int(self.params.lookback)
        if lookback < 1:
            raise ValueError(f"lookback must be >= 1, got {lookback}")

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)
        index = df.index

        # --- Vectorized trailing extremes (TOS Lowest/Highest over `lookback`)
        # TOS Lowest(low, n) / Highest(high, n) include the current bar and use
        # whatever bars are available before `n` bars have accumulated.
        highest_21 = high.rolling(lookback, min_periods=1).max()
        lowest_21 = low.rolling(lookback, min_periods=1).min()

        # A bar that makes a new trailing low / high.
        # Use exact equality against the rolling extreme — this mirrors TOS's
        # `low == Lowest(low, lookback)` / `high == Highest(high, lookback)`.
        low_bar = low.to_numpy() == lowest_21.to_numpy()
        high_bar = high.to_numpy() == highest_21.to_numpy()

        h = high.to_numpy()
        l = low.to_numpy()
        c = close.to_numpy()
        n = len(df)

        holb = np.full(n, np.nan, dtype=float)
        lohb = np.full(n, np.nan, dtype=float)
        closed_above = np.zeros(n, dtype=float)
        closed_below = np.zeros(n, dtype=float)
        buy = np.zeros(n, dtype=bool)
        sell = np.zeros(n, dtype=bool)

        # --- Recursive forward pass (genuinely recursive rec/CompoundValue state)
        prev_holb = np.nan
        prev_lohb = np.nan
        prev_closed_above = 0.0
        prev_closed_below = 0.0

        for t in range(n):
            # HOLB: latch high on a new low bar, else carry the prior HOLB.
            cur_holb = h[t] if low_bar[t] else prev_holb
            cur_lohb = l[t] if high_bar[t] else prev_lohb
            holb[t] = cur_holb
            lohb[t] = cur_lohb

            # closedAboveHOLB counter.
            # On a low bar the counter resets to 0. Otherwise: if the close is
            # above the latched HOLB, increment; else carry the prior count.
            # A NaN HOLB (no swing low latched yet) is never > by a real close,
            # so `close > NaN` is False → carry — matching TOS NaN comparisons.
            if low_bar[t]:
                cur_above = 0.0
            elif c[t] > cur_holb:  # NaN-safe: False when cur_holb is NaN
                cur_above = prev_closed_above + 1.0
            else:
                cur_above = prev_closed_above
            closed_above[t] = cur_above

            if high_bar[t]:
                cur_below = 0.0
            elif c[t] < cur_lohb:  # NaN-safe: False when cur_lohb is NaN
                cur_below = prev_closed_below + 1.0
            else:
                cur_below = prev_closed_below
            closed_below[t] = cur_below

            # buy/sell: first bar the counter steps 0 -> 1.
            buy[t] = (cur_above == 1.0) and (prev_closed_above == 0.0)
            sell[t] = (cur_below == 1.0) and (prev_closed_below == 0.0)

            prev_holb = cur_holb
            prev_lohb = cur_lohb
            prev_closed_above = cur_above
            prev_closed_below = cur_below

        buy_signal = pd.Series(buy, index=index, name="buy_signal")
        sell_signal = pd.Series(sell, index=index, name="sell_signal")

        # Primary signal series: +1 on buy, -1 on sell, 0 otherwise.
        # If both fired on the same bar (rare; opposite swing failures) the buy
        # takes precedence to keep a single discrete state.
        signal = pd.Series(0, index=index, dtype="int64", name="signal")
        signal[sell] = -1
        signal[buy] = 1

        holb_s = pd.Series(holb, index=index, name="holb")
        lohb_s = pd.Series(lohb, index=index, name="lohb")
        closed_above_s = pd.Series(closed_above, index=index, name="closed_above_holb")
        closed_below_s = pd.Series(closed_below, index=index, name="closed_below_lohb")
        low_bar_s = pd.Series(low_bar.astype("int64"), index=index, name="low_bar")
        high_bar_s = pd.Series(high_bar.astype("int64"), index=index, name="high_bar")

        # --- Price channel (vectorized). channelMid = ExpAverage(close, lookback).
        if self.params.show_price_channel:
            channel_high = highest_21.rename("channel_high")
            channel_low = lowest_21.rename("channel_low")
            channel_mid = P.ema(close, lookback).rename("channel_mid")
        else:
            nan_series = pd.Series(np.nan, index=index)
            channel_high = nan_series.rename("channel_high")
            channel_low = nan_series.rename("channel_low")
            channel_mid = nan_series.rename("channel_mid")

        metadata = {
            "highest_21": highest_21.rename("highest_21"),
            "lowest_21": lowest_21.rename("lowest_21"),
            "holb": holb_s,
            "lohb": lohb_s,
            "low_bar": low_bar_s,
            "high_bar": high_bar_s,
            "closed_above_holb": closed_above_s,
            "closed_below_lohb": closed_below_s,
            "buy_signal": buy_signal,
            "sell_signal": sell_signal,
            "signal": signal,
            "channel_high": channel_high,
            "channel_low": channel_low,
            "channel_mid": channel_mid,
        }

        return IndicatorResult(
            name=self.name,
            values=signal,
            metadata=metadata,
            params={
                "lookback": lookback,
                "show_price_channel": self.params.show_price_channel,
            },
        )
