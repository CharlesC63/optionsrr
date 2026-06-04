"""True Momentum — clean-room port of the ThinkScript "True Momentum" lower study.

Implemented strictly from the ThinkScript original
(``docs/indicators/originals/ORIGINALS_thinkscript.md`` lines 485-791), DAILY
aggregation branch canonical. No legacy port was read or copied.

Core idea
---------
A Chande-Momentum-style oscillator computed on a HIGHER timeframe close. On the
canonical DAILY branch the higher timeframe is WEEK and both EMA lengths are 21::

    higherClose = close(period = WEEK)
    A1 = EMA(higherClose - higherClose[1], L1)
    A2 = EMA(|higherClose - higherClose[1]|, L1)
    A3 = A1 / A2          (0 when A2 <= 0)
    TrueMomentum = 50 * (A3 + 1)        # primary line, bounded ~[0, 100]
    tm_signal    = EMA(TrueMomentum, L2)

Around that oscillator the original layers several stateful regime machines:
trend direction (cross + spread + confirmation latch), a momentum-spread
classifier (``TrendActive`` family), a swing-pivot momentum divergence machine,
and a bull/bear swing-failure ("trap") state machine. All recursive state is
exposed as named numeric metadata Series (the new feature surface).

Causality / leak-free HTF (CRITICAL)
------------------------------------
``close(period = WEEK)`` on daily bars is implemented as an **expanding-within-
week causal** series: on every daily bar inside ISO week W the weekly close is
the *running last daily close so far this week* (i.e. that day's own close,
since the running last is just the current day). This is exactly what a live
TOS chart shows intrabar — the current weekly bar's "close" updates to the
latest print and is never the completed Friday close peeked from mid-week.
Concretely, on a daily bar the "current weekly close" is that bar's close, and
``higherClose[1]`` (the prior weekly close) is the **last daily close of the
prior completed ISO week** (frozen across the whole current week). No future
information is ever used. See :func:`_weekly_close_causal`.

All other state is strictly bar-0..t recursive. Per-bar Python loops are used
only for genuinely recursive ``CompoundValue`` chains.

Display-only elements of the original (colors, line weights, label text/colors,
reference lines OverSold/OverBought/MidLine, arrow painting strategies) are not
reproduced; the underlying boolean/numeric state that drives them IS exposed.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos import _primitives as P


@dataclass(frozen=True)
class TrueMomentumParams:
    """Canonical DAILY parameters (ThinkScript ``preset >= AggregationPeriod.DAY``).

    DAILY branch: ``higherTimeFrame = WEEK``, ``L1 = 21``, ``L2 = 21``.
    """

    # --- core oscillator ---
    l1: int = 21  # EMA length for the momentum numerator/denominator
    l2: int = 21  # EMA length for the signal line
    htf: str = "WEEK"  # higher timeframe for the close aggregation

    # --- trend-direction machine ---
    strong_spread: float = 9.0  # |TM - EMA| threshold for a "strong" cross
    start_bar_pad: int = 25  # startBar = max(L1, L2) + 25

    # --- momentum divergence (swing-pivot) machine ---
    pivot_strength: int = 5
    min_bars_between: int = 10
    max_bars_between: int = 100
    osc_diff_threshold: float = 0.5
    label_visible_bars: int = 20

    # --- trap (swing-failure) machine; daily-or-higher defaults ---
    trap_lookback: int = 21
    max_trap_age: int = 8
    min_confirm: int = 3
    label_bars: int = 5
    buffer_ticks: int = 1
    tick_size: float = 0.01  # daily-equity tick; ATRTrailingStop uses ATR below

    # --- ATR trailing stop label ---
    atr_period: int = 10
    atr_factor: float = 3.1


# --- leak-free higher-timeframe close + weekly-cadence recursion -------------


def _weekly_close_causal(close: pd.Series, index: pd.DatetimeIndex) -> tuple[pd.Series, pd.Series]:
    """Causal ``close(period = WEEK)`` and its one-week lag ``higherClose[1]``.

    Returns ``(higher_close, higher_close_prev)`` where:

    * ``higher_close[t]`` = the running last daily close of the ISO week that
      contains bar ``t``, up to and including bar ``t``. Because we walk bars in
      time order, the running-last *is* bar ``t``'s own close — so this equals
      ``close[t]`` (the intrabar weekly close a live chart shows). No future
      bar in the week is consulted.
    * ``higher_close_prev[t]`` = the **completed** prior ISO week's last daily
      close, held constant across every day of the current week. Until a full
      prior week exists it is NaN (TOS would back-reference the seed; we keep it
      NaN so warmup is explicit, which the EMA seeding then absorbs).

    This is the canonical leak-free reading of ``close(period = WEEK)`` and is
    the ONLY place HTF information enters the indicator.
    """
    # ISO (year, week) key per bar — groups daily bars into calendar weeks.
    week_id = P.iso_week_id(index)

    c = close.to_numpy(dtype=float)
    n = len(c)
    hc = np.empty(n, dtype=float)
    hc_prev = np.empty(n, dtype=float)

    # running close of the current week (== current bar's close), and the last
    # close of the most recently COMPLETED week.
    prev_week_last = np.nan
    cur_week_id = None
    cur_week_running = np.nan
    for i in range(n):
        wid = week_id[i]
        if cur_week_id is None:
            cur_week_id = wid
        elif wid != cur_week_id:
            # a new week started -> the running close of the week we just left
            # is now the completed prior-week close.
            prev_week_last = cur_week_running
            cur_week_id = wid
        cur_week_running = c[i]  # running last close this week == this bar
        hc[i] = cur_week_running
        hc_prev[i] = prev_week_last

    return (
        pd.Series(hc, index=close.index),
        pd.Series(hc_prev, index=close.index),
    )


class TrueMomentum(Indicator):
    """ThinkScript "True Momentum" lower study (DAILY branch canonical)."""

    name = "True Momentum"

    def __init__(self, params: TrueMomentumParams | None = None) -> None:
        self.params = params or TrueMomentumParams()

    # ------------------------------------------------------------------
    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params
        idx = df.index
        n = len(df)

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        # --- HTF weekly close (leak-free). Requires a DatetimeIndex; if the
        #     frame is positionally indexed we fall back to treating each daily
        #     bar as its own week (degenerate but causal). ---
        if isinstance(idx, pd.DatetimeIndex):
            higher_close, _ = _weekly_close_causal(close, idx)
            week_id = P.iso_week_id(idx)
        else:
            # positional index: degenerate one-bar-per-week fallback (causal).
            higher_close = close.copy()
            week_id = np.arange(n)

        # ── Core oscillator (ThinkScript lines 568-577) — WEEKLY cadence ──
        # A1/A2 and the tm_signal EMA step once per completed ISO week, with TOS
        # developing-bar publishing inside the current week (see
        # P.tm_weekly_cadence). Stepping them per daily bar (the earlier port)
        # over-smoothed by ~5x — the cadence bug fixed here.
        a1_a, a2_a, a3_a, tm_a, sig_a = P.tm_weekly_cadence(
            close.to_numpy(dtype=float), week_id, p.l1, p.l2
        )
        a1 = pd.Series(a1_a, index=idx)
        a2 = pd.Series(a2_a, index=idx)
        a3 = pd.Series(a3_a, index=idx)
        tm = pd.Series(tm_a, index=idx)
        tm_signal = pd.Series(sig_a, index=idx)
        spread = tm - tm_signal  # TrueMomentum - EMA

        # ── Trend-direction machine (lines 578-595) ──────────────────────
        cross_up = P.crosses_above(tm, tm_signal)
        cross_down = P.crosses_below(tm, tm_signal)
        strong_bull = cross_up & (spread >= p.strong_spread)
        strong_bear = cross_down & ((-spread) >= p.strong_spread)
        confirmed_bull = cross_up.shift(1, fill_value=False) & (tm > tm_signal)
        confirmed_bear = cross_down.shift(1, fill_value=False) & (tm < tm_signal)
        final_bull = (strong_bull | confirmed_bull).to_numpy()
        final_bear = (strong_bear | confirmed_bear).to_numpy()

        start_bar = max(p.l1, p.l2) + p.start_bar_pad  # 1-based bar number gate
        tm_arr = tm.to_numpy(dtype=float)
        sig_arr = tm_signal.to_numpy(dtype=float)

        trend_dir = np.zeros(n, dtype=float)
        new_bull = np.zeros(n, dtype=bool)
        new_bear = np.zeros(n, dtype=bool)
        prev_td = 0.0
        for i in range(n):
            bn = i + 1  # TOS BarNumber() is 1-based
            if bn < start_bar:
                td = 0.0
            elif final_bull[i]:
                td = 1.0
            elif final_bear[i]:
                td = -1.0
            elif prev_td != 0.0:
                td = prev_td
            elif tm_arr[i] > sig_arr[i]:
                td = 1.0
            else:
                td = -1.0
            # new-signal flags use trendDirection[1] (the prior bar's value)
            if final_bull[i] and prev_td != 1.0 and bn >= start_bar:
                new_bull[i] = True
            if final_bear[i] and prev_td != -1.0 and bn >= start_bar:
                new_bear[i] = True
            trend_dir[i] = td
            prev_td = td
        trend_direction = pd.Series(trend_dir, index=idx)

        # ── Momentum-spread classifier "TrendActive" family (lines 627-648) ──
        osc_high = tm >= 69
        ema_high = tm_signal >= 69
        osc_low = tm <= 31
        ema_low = tm_signal <= 31
        bull_double = osc_high & ema_high & (tm > tm_signal)
        bull_ema_only = (~osc_high) & ema_high
        bull_osc_only = osc_high & (~ema_high)
        bear_double = osc_low & ema_low & (tm < tm_signal)
        bear_ema_only = (~osc_low) & ema_low
        bear_osc_only = osc_low & (~ema_low)

        pos_override1 = (tm >= 65) & (tm_signal >= 65) & (spread >= 0.1)
        neg_override1 = (tm <= 35) & (tm_signal <= 35) & (spread <= -0.1)
        pos_override2 = (tm >= 60) & (tm_signal >= 60) & (spread >= 0.8)
        neg_override2 = (tm <= 40) & (tm_signal <= 40) & (spread <= -0.8)
        bull_trend = (tm >= 55) & (tm_signal >= 55) & (spread >= 3)
        bull_trend2 = (tm >= 51) & (tm_signal >= 51) & (spread >= 3.5)
        bear_trend = (tm <= 50) & (tm_signal <= 49.9) & (spread <= -1.5)
        bear_trend2 = (tm <= 45) & (tm_signal <= 45) & (spread <= -1)
        bullish_override = spread >= 10
        bearish_override = spread <= -10
        trend_active = (
            pos_override1
            | pos_override2
            | neg_override1
            | neg_override2
            | bullish_override
            | bearish_override
            | bull_trend
            | bull_trend2
            | bear_trend
            | bear_trend2
            | bull_double
            | bear_double
        )
        caution = bull_ema_only | bear_ema_only

        # ── ATR trailing-stop label state (lines 665-669) ────────────────
        atr_trail = P.atr_trailing_stop(high, close, low, p.atr_period, p.atr_factor)
        atr_up = close > atr_trail
        atr_down = close < atr_trail

        # ── Momentum divergence machine (lines 670-726) ──────────────────
        divergence, bull_div, bear_div = self._divergence_machine(high, low, tm, idx)

        # ── Trap (swing-failure) machine (lines 727-783) ─────────────────
        trap, bull_trap, bear_trap = self._trap_machine(high, low, close, idx)

        # ── Extreme label state (lines 784-789) ──────────────────────────
        both_bull_extreme = (tm > 69) & (tm_signal > 69)
        both_bear_extreme = (tm < 31) & (tm_signal < 31)
        extreme = pd.Series(
            np.where(
                both_bull_extreme.to_numpy(), 1.0, np.where(both_bear_extreme.to_numpy(), -1.0, 0.0)
            ),
            index=idx,
        )

        def _f(s: pd.Series) -> pd.Series:
            return s.astype(float)

        metadata = {
            # primary line + signal (also echoed; values=tm)
            "tm": tm,
            "tm_signal": tm_signal,
            "spread": spread,
            # core oscillator internals
            "higher_close": higher_close,
            "a1": a1,
            "a2": a2,
            "a3": a3,
            # trend direction machine
            "trend_direction": trend_direction,
            "new_bull_signal": _f(pd.Series(new_bull, index=idx)),
            "new_bear_signal": _f(pd.Series(new_bear, index=idx)),
            "cross_up": _f(cross_up),
            "cross_down": _f(cross_down),
            # spread classifier
            "trend_active": _f(trend_active),
            "caution": _f(caution),
            "bull_double": _f(bull_double),
            "bear_double": _f(bear_double),
            "bull_osc_only": _f(bull_osc_only),
            "bear_osc_only": _f(bear_osc_only),
            "bullish_override": _f(bullish_override),
            "bearish_override": _f(bearish_override),
            # divergence
            "divergence": divergence,
            "bull_div": _f(bull_div),
            "bear_div": _f(bear_div),
            # trap
            "trap": trap,
            "bull_trap": _f(bull_trap),
            "bear_trap": _f(bear_trap),
            # extreme + ATR
            "extreme": extreme,
            "atr_trail": atr_trail,
            "atr_up": _f(atr_up),
            "atr_down": _f(atr_down),
        }

        return IndicatorResult(
            name=self.name,
            values=tm,
            metadata=metadata,
            params={
                "l1": p.l1,
                "l2": p.l2,
                "htf": p.htf,
                "strong_spread": p.strong_spread,
                "start_bar": start_bar,
                "pivot_strength": p.pivot_strength,
                "min_bars_between": p.min_bars_between,
                "max_bars_between": p.max_bars_between,
                "osc_diff_threshold": p.osc_diff_threshold,
                "label_visible_bars": p.label_visible_bars,
                "trap_lookback": p.trap_lookback,
                "max_trap_age": p.max_trap_age,
                "min_confirm": p.min_confirm,
                "label_bars": p.label_bars,
                "buffer_ticks": p.buffer_ticks,
                "tick_size": p.tick_size,
                "atr_period": p.atr_period,
                "atr_factor": p.atr_factor,
            },
        )

    # ------------------------------------------------------------------
    def _divergence_machine(
        self,
        high: pd.Series,
        low: pd.Series,
        tm: pd.Series,
        idx: pd.Index,
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        """Swing-pivot momentum divergence (ThinkScript lines 670-726).

        Pivots are confirmed ``pivot_strength`` bars after the fact:
        ``isLow[t]`` is true when ``low[t-strength]`` is the lowest low over the
        window ``[t-2*strength .. t]`` — i.e. a confirmed swing low located
        ``strength`` bars back. Causal: depends only on bars 0..t.

        Returns ``(divergence, bull_div, bear_div)`` where ``divergence`` is the
        signed ``divMachine`` countdown (>0 active bull div, <0 active bear div).
        """
        p = self.params
        s = p.pivot_strength
        w = 2 * s + 1  # window length for Highest/Lowest

        h = high.to_numpy(dtype=float)
        lo = low.to_numpy(dtype=float)
        osc = tm.to_numpy(dtype=float)
        n = len(h)

        # Lowest(low[s], w) / Highest(high[s], w) — rolling extremes of the
        # strength-lagged series. low[pivotStrength] == low shifted by s.
        low_lag = low.shift(s)
        high_lag = high.shift(s)
        pivot_low = low_lag.rolling(w, min_periods=w).min().to_numpy()
        pivot_high = high_lag.rolling(w, min_periods=w).max().to_numpy()
        low_lag_arr = low_lag.to_numpy()
        high_lag_arr = high_lag.to_numpy()

        bull_div = np.zeros(n, dtype=bool)
        bear_div = np.zeros(n, dtype=bool)
        div_machine = np.zeros(n, dtype=float)

        # CompoundValue latches (seed per the ThinkScript defaults).
        last_low_bn = prev_low_bn = 0.0
        last_low_price = prev_low_price = np.nan
        last_low_osc = prev_low_osc = np.nan
        last_high_bn = prev_high_bn = 0.0
        last_high_price = prev_high_price = np.nan
        last_high_osc = prev_high_osc = np.nan
        div_ref_low_price = div_ref_low_osc = np.nan
        div_ref_high_price = div_ref_high_osc = np.nan
        prev_div = 0.0

        for i in range(n):
            bn = i + 1  # 1-based
            is_low = (not np.isnan(pivot_low[i])) and (low_lag_arr[i] == pivot_low[i])
            is_high = (not np.isnan(pivot_high[i])) and (high_lag_arr[i] == pivot_high[i])

            # default seeds for the very first bar where the latch is NaN
            seed_low_price = lo[i]
            seed_low_osc = osc[i]
            seed_high_price = h[i]
            seed_high_osc = osc[i]

            # snapshot prior-bar values (the "[1]" references) before updating
            p_last_low_bn = last_low_bn
            p_last_low_price = last_low_price if not np.isnan(last_low_price) else seed_low_price
            p_last_low_osc = last_low_osc if not np.isnan(last_low_osc) else seed_low_osc
            p_last_high_bn = last_high_bn
            p_last_high_price = (
                last_high_price if not np.isnan(last_high_price) else seed_high_price
            )
            p_last_high_osc = last_high_osc if not np.isnan(last_high_osc) else seed_high_osc

            # --- low-pivot latches ---
            if is_low:
                new_last_low_bn = bn - s
                new_prev_low_bn = p_last_low_bn
                new_last_low_price = lo[i - s] if i - s >= 0 else seed_low_price
                new_prev_low_price = p_last_low_price
                new_last_low_osc = osc[i - s] if i - s >= 0 else seed_low_osc
                new_prev_low_osc = p_last_low_osc
            else:
                new_last_low_bn = p_last_low_bn
                new_prev_low_bn = prev_low_bn
                new_last_low_price = p_last_low_price
                new_prev_low_price = (
                    prev_low_price if not np.isnan(prev_low_price) else seed_low_price
                )
                new_last_low_osc = p_last_low_osc
                new_prev_low_osc = prev_low_osc if not np.isnan(prev_low_osc) else seed_low_osc

            # --- high-pivot latches ---
            if is_high:
                new_last_high_bn = bn - s
                new_prev_high_bn = p_last_high_bn
                new_last_high_price = h[i - s] if i - s >= 0 else seed_high_price
                new_prev_high_price = p_last_high_price
                new_last_high_osc = osc[i - s] if i - s >= 0 else seed_high_osc
                new_prev_high_osc = p_last_high_osc
            else:
                new_last_high_bn = p_last_high_bn
                new_prev_high_bn = prev_high_bn
                new_last_high_price = p_last_high_price
                new_prev_high_price = (
                    prev_high_price if not np.isnan(prev_high_price) else seed_high_price
                )
                new_last_high_osc = p_last_high_osc
                new_prev_high_osc = prev_high_osc if not np.isnan(prev_high_osc) else seed_high_osc

            # bars-between (uses the freshly updated latch values)
            bars_lows = (
                new_last_low_bn - new_prev_low_bn
                if (new_prev_low_bn > 0 and new_last_low_bn > 0)
                else np.nan
            )
            bars_highs = (
                new_last_high_bn - new_prev_high_bn
                if (new_prev_high_bn > 0 and new_last_high_bn > 0)
                else np.nan
            )

            bd = (
                new_prev_low_bn > 0
                and new_last_low_bn > 0
                and not np.isnan(bars_lows)
                and bars_lows >= p.min_bars_between
                and bars_lows <= p.max_bars_between
                and new_last_low_price < new_prev_low_price
                and new_last_low_osc > new_prev_low_osc
                and (new_last_low_osc - new_prev_low_osc) >= p.osc_diff_threshold
                and bn == new_last_low_bn + s
            )
            xd = (
                new_prev_high_bn > 0
                and new_last_high_bn > 0
                and not np.isnan(bars_highs)
                and bars_highs >= p.min_bars_between
                and bars_highs <= p.max_bars_between
                and new_last_high_price > new_prev_high_price
                and new_last_high_osc < new_prev_high_osc
                and (new_last_high_osc - new_prev_high_osc) <= -p.osc_diff_threshold
                and bn == new_last_high_bn + s
            )
            bull_div[i] = bool(bd)
            bear_div[i] = bool(xd)

            # divergence reference levels (latched on the firing bar)
            if bd:
                div_ref_low_price = new_last_low_price
                div_ref_low_osc = new_prev_low_osc
            if xd:
                div_ref_high_price = new_last_high_price
                div_ref_high_osc = new_prev_high_osc

            # divMachine countdown (signed)
            if bd:
                dm = 100.0
            elif xd:
                dm = -100.0
            elif prev_div > 0:
                if (lo[i] < div_ref_low_price) or (osc[i] < div_ref_low_osc):
                    dm = 0.0
                elif (prev_div - 100.0 + 1.0) >= p.label_visible_bars:
                    dm = 0.0
                else:
                    dm = prev_div + 1.0
            elif prev_div < 0:
                if (h[i] > div_ref_high_price) or (osc[i] > div_ref_high_osc):
                    dm = 0.0
                elif ((-prev_div) - 100.0 + 1.0) >= p.label_visible_bars:
                    dm = 0.0
                else:
                    dm = prev_div - 1.0
            else:
                dm = 0.0
            div_machine[i] = dm
            prev_div = dm

            # commit latch state for next bar
            last_low_bn, prev_low_bn = new_last_low_bn, new_prev_low_bn
            last_low_price, prev_low_price = new_last_low_price, new_prev_low_price
            last_low_osc, prev_low_osc = new_last_low_osc, new_prev_low_osc
            last_high_bn, prev_high_bn = new_last_high_bn, new_prev_high_bn
            last_high_price, prev_high_price = new_last_high_price, new_prev_high_price
            last_high_osc, prev_high_osc = new_last_high_osc, new_prev_high_osc

        return (
            pd.Series(div_machine, index=idx),
            pd.Series(bull_div, index=idx).astype(float),
            pd.Series(bear_div, index=idx).astype(float),
        )

    # ------------------------------------------------------------------
    def _trap_machine(
        self,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        idx: pd.Index,
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        """Bull/bear swing-failure "trap" state machine (lines 727-783).

        A new swing high/low arms a level; if price later closes back through it
        within an age window (and was never decisively reclaimed) a trap fires.
        ``finalActive`` is the signed active-trap state gated by a label
        countdown. Causal recursion over bars 0..t.

        Returns ``(trap, bull_trap, bear_trap)`` where ``trap`` is the signed
        ``finalActive`` series (+1 bull trap active & visible, -1 bear).
        """
        p = self.params
        lb = p.trap_lookback
        tick_buf = p.tick_size * p.buffer_ticks

        # swingHigh = Highest(high[1], lookback); swingLow = Lowest(low[1], lookback)
        swing_high = high.shift(1).rolling(lb, min_periods=lb).max()
        swing_low = low.shift(1).rolling(lb, min_periods=lb).min()
        # newHigh/newLow use swingHigh[1]/swingLow[1] (prior-bar swing).
        sh_prev = swing_high.shift(1).to_numpy()
        sl_prev = swing_low.shift(1).to_numpy()

        h = high.to_numpy(dtype=float)
        lo = low.to_numpy(dtype=float)
        c = close.to_numpy(dtype=float)
        h_prev = high.shift(1).to_numpy()
        lo_prev = low.shift(1).to_numpy()
        n = len(h)

        final_active = np.zeros(n, dtype=float)
        bull_trap_lbl = np.zeros(n, dtype=bool)
        bear_trap_lbl = np.zeros(n, dtype=bool)

        bull_level = np.nan
        bull_bn = 0.0
        bull_invalid = 0.0
        bear_level = np.nan
        bear_bn = 0.0
        bear_invalid = 0.0
        active_dir = 0.0
        clearance_level = np.nan
        trap_start_bn = np.nan
        label_countdown = 0.0
        prev_active_dir = 0.0
        prev_final_active = 0.0

        for i in range(n):
            bn = i + 1  # 1-based
            new_high = (
                (not np.isnan(sh_prev[i]))
                and h[i] > sh_prev[i]
                and (not np.isnan(h_prev[i]))
                and h_prev[i] <= sh_prev[i]
            )
            new_low = (
                (not np.isnan(sl_prev[i]))
                and lo[i] < sl_prev[i]
                and (not np.isnan(lo_prev[i]))
                and lo_prev[i] >= sl_prev[i]
            )

            prev_bull_invalid = bull_invalid
            prev_bear_invalid = bear_invalid

            # --- bull level / bn / invalid ---
            if new_high:
                bull_level = h[i]
                bull_bn = float(bn)
            # else keep prior values
            if new_high:
                bull_age = 0.0
            elif bull_bn > 0:
                bull_age = float(bn) - bull_bn
            else:
                bull_age = np.nan

            if new_high:
                bull_invalid = 0.0
            elif (not np.isnan(bull_level)) and c[i] > bull_level + tick_buf:
                bull_invalid = 1.0
            # else keep

            # --- bear level / bn / invalid ---
            if new_low:
                bear_level = lo[i]
                bear_bn = float(bn)
            if new_low:
                bear_age = 0.0
            elif bear_bn > 0:
                bear_age = float(bn) - bear_bn
            else:
                bear_age = np.nan

            if new_low:
                bear_invalid = 0.0
            elif (not np.isnan(bear_level)) and c[i] < bear_level - tick_buf:
                bear_invalid = 1.0

            # triggers use bullInvalid[1] / bearInvalid[1] (prior-bar values)
            bull_trigger = (
                (not np.isnan(bull_level))
                and (not np.isnan(bull_age))
                and bull_age >= p.min_confirm
                and bull_age <= p.max_trap_age
                and c[i] < bull_level
                and prev_bull_invalid == 0
            )
            bear_trigger = (
                (not np.isnan(bear_level))
                and (not np.isnan(bear_age))
                and bear_age >= p.min_confirm
                and bear_age <= p.max_trap_age
                and c[i] > bear_level
                and prev_bear_invalid == 0
            )

            # activeDir
            if bn == 1:
                active_dir = 0.0
            elif bull_trigger:
                active_dir = 1.0
            elif bear_trigger:
                active_dir = -1.0
            # else keep prior active_dir

            dir_changed = active_dir != prev_active_dir

            # clearanceLevel
            if bull_trigger:
                clearance_level = bull_level
            elif bear_trigger:
                clearance_level = bear_level
            elif dir_changed:
                clearance_level = np.nan
            # else keep

            # trapStartBN
            if bull_trigger or bear_trigger:
                trap_start_bn = float(bn)
            elif dir_changed:
                trap_start_bn = np.nan
            # else keep

            # labelCountdown
            if bull_trigger or bear_trigger:
                label_countdown = float(p.label_bars)
            elif label_countdown > 0:
                label_countdown = label_countdown - 1.0
            else:
                label_countdown = 0.0

            cleared = (
                active_dir == 1 and not np.isnan(clearance_level) and c[i] > clearance_level
            ) or (active_dir == -1 and not np.isnan(clearance_level) and c[i] < clearance_level)

            if active_dir == 0 or label_countdown == 0:
                fa = 0.0
            elif cleared:
                fa = 0.0
            else:
                fa = active_dir

            final_active[i] = fa
            bull_trap_lbl[i] = (fa == 1.0) and (label_countdown > 0)
            bear_trap_lbl[i] = (fa == -1.0) and (label_countdown > 0)

            prev_active_dir = active_dir
            prev_final_active = fa  # noqa: F841 (kept for clarity/parity)

        return (
            pd.Series(final_active, index=idx),
            pd.Series(bull_trap_lbl, index=idx).astype(float),
            pd.Series(bear_trap_lbl, index=idx).astype(float),
        )
