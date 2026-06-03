"""True Momentum Score — clean-room port of the thinkorswim "True Momentum Score" study.

Clean-room reconstruction from the ThinkScript original
(``docs/indicators/originals/ORIGINALS_thinkscript.md`` §11, lines 816-1418).
The **DAILY** aggregation branch is canonical and is the only branch implemented
here; intraday/weekly presets are out of scope for this surface.

The study aggregates five momentum/trend "parts" into a single ``totalScore`` in
roughly [-100, +100]:

* ``tm_part``           — True Momentum composite (``TO_X``), a leak-free
  higher-timeframe (WEEK) momentum oscillator scored into discrete buckets.
* ``hilo_thrust_part``  — HiLo thrust (``HLP_X``), a stochastic %D thrust state
  machine scored against a 15-level over-bought/over-sold ladder.
* ``ma_grid_part``      — moving-average grid (``Bull_MA + Bear_MA``) over a
  weighted EMA10/EMA20/SMA50/SMA200 alignment count.
* ``atr_trail_part``    — ATR trailing-stop side (±5).
* ``macd_part``         — sign of a MACD(55, 75, 55) histogram (±5).

``totalScore = tm_part + hilo_thrust_part + ma_grid_part + atr_trail_part +
macd_part`` (the intraday SMA200 penalty is inert on the DAILY branch).

Causality
---------
Every series is causal: value at bar ``t`` depends only on bars ``0..t``. The
WEEK higher-timeframe close used by ``TO_X`` is built leak-free — for each daily
bar it is the close of the **most recent completed daily bar within that bar's
ISO week** (the running weekly close as it stands at ``t``), never a future
week's close. The two genuinely recursive states (the ATR trailing stop and the
HiLo ``thrust`` state machine) use explicit single-pass loops.

Primitives are reused from :mod:`optionsr.indicators.tos._primitives`; nothing
here re-implements a listed primitive.

Ambiguities resolved (see module docstring of the test for the golden vectors):

* ``ATRTrailingStop("average type"=EXPONENTIAL)`` — the repo primitive
  ``P.atr_trailing_stop`` smooths True Range with Wilder's average (TOS ``ATR``
  default), not an EMA. We use the primitive as mandated; the trailing-stop
  *level* therefore differs slightly from a literal EXPONENTIAL TOS stop, but
  the binary ``close > stop`` side it feeds (``atr_trail_part``) is robust to
  that smoothing choice. Noted, not silently swapped.
* ``StochasticFull`` argument order — TOS is
  ``StochasticFull(overBought, overSold, KPeriod, DPeriod, h, l, c, slowing,
  avgType)``. So the main ladder %D uses ``KPeriod=P1=99, DPeriod=P2=3,
  slowing=P3=3`` and the cycle %D (``SlowD_X``) uses ``KPeriod=20, DPeriod=50,
  slowing=3``. Mapped onto the repo primitive
  ``stochastic_full(h, l, c, k_period, d_period, slowing, average_type)``.
* ``close(period=WEEK) - close(period=WEEK)[1]`` in ``TO_X`` (``A1/A2``): on a
  daily chart TOS evaluates ``close(period=WEEK)`` at bar ``t`` as the *running*
  weekly close (= the latest known daily close, ``close[t]``), and
  ``close(period=WEEK)[1]`` as the **prior completed week's** final close. So the
  differenced series is ``close[t] − prevWeekClose`` — it moves intra-week as
  ``close[t]`` moves, and steps to a new ``prevWeekClose`` baseline at each week
  boundary. Both legs are causal (no future week is referenced).
* DAILY ⇒ ``isIntraday = false`` ⇒ the SMA200 ``penaltyCondition`` is always
  false; ``totalScore == baseScore``. Implemented faithfully but inert.
* Pure display code (``AddLabel``/``AssignPriceColor``/``AddChartBubble`` and the
  pullback/reversal bubble booleans) is intentionally not ported — it produces
  no numeric feature. The label *thresholds* are preserved as the
  ``*_label`` string metadata so the discrete regime is still inspectable.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos import _primitives as P


@dataclass(frozen=True)
class TrueMomentumScoreParams:
    """Canonical DAILY parameters for the True Momentum Score study."""

    # --- MA grid (TREND LOGIC) ---
    ema_fast: int = 10
    ema_slow: int = 20
    sma_mid: int = 50
    sma_long: int = 200

    # --- ATR trailing stop ---
    atr_stop_period: int = 10
    atr_stop_factor: float = 3.1

    # --- MACD ---
    macd_fast: int = 55
    macd_slow: int = 75
    macd_signal: int = 55

    # --- True Momentum (TO_X), DAILY preset ---
    tm_l1: int = 21
    tm_l2: int = 21

    # --- HiLo (HLP_X) main ladder stochastic: StochasticFull(80, 20, 99, 3, ..., 3) ---
    hilo_k_period: int = 99
    hilo_d_period: int = 3
    hilo_slowing: int = 3

    # --- HiLo cycle stochastic (SlowD_X): StochasticFull(80, 20, 20, 50, ..., 3) ---
    hilo_cycle_k_period: int = 20
    hilo_cycle_d_period: int = 50
    hilo_cycle_slowing: int = 3


# DAILY OB/OS ladder (preset == AggregationPeriod.DAY), from the ThinkScript.
# OB1..OB15 and OS1..OS15.
_OB_DAY: tuple[float, ...] = (
    29.5,
    33.0,
    34.94,
    38.2,
    41.9,
    43.9,
    49.2,
    52.5,
    55.0,
    59.7,
    62.67,
    65.75,
    68.24,
    71.9,
    73.6,
)  # OB1 .. OB15
_OS_DAY: tuple[float, ...] = (
    77.95,
    74.0,
    72.36,
    70.0,
    67.07,
    66.22,
    65.5,
    64.5,
    63.0,
    60.3,
    57.0,
    51.67,
    44.25,
    41.95,
    40.0,
)  # OS1 .. OS15


class TrueMomentumScore(Indicator):
    """thinkorswim "True Momentum Score" (DAILY branch), clean-room.

    Primary ``values`` series is ``totalScore`` (≈ [-100, +100]). Every internal
    part and sub-score is exposed in ``metadata`` as a named numeric series.
    """

    name = "True Momentum Score"

    def __init__(self, params: TrueMomentumScoreParams | None = None) -> None:
        self.params = params or TrueMomentumScoreParams()

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _weekly_running_close(close: pd.Series) -> tuple[pd.Series, np.ndarray]:
        """Leak-free WEEK ``close(period=WEEK)`` sampled at every daily bar.

        For each daily bar ``t`` returns the close of the most recent bar within
        ``t``'s ISO (year, week): i.e. the running weekly close as known at ``t``.
        Strictly causal — never references a later bar in the same or a future
        week. Requires a ``DatetimeIndex``; for a non-datetime index every bar is
        treated as its own week (the weekly close collapses to ``close`` and the
        weekly difference reduces to the daily difference).
        """
        if isinstance(close.index, pd.DatetimeIndex):
            iso = close.index.isocalendar()
            week_key = iso["year"].to_numpy() * 100 + iso["week"].to_numpy()
        else:
            # No calendar — degenerate to per-bar weeks (running close == close).
            week_key = np.arange(len(close))
        # Running close is just `close` itself (the latest known close at t);
        # what makes it "weekly" is the prior-week lookup in `_weekly_prev_close`.
        return pd.Series(close.to_numpy(dtype=float), index=close.index), week_key

    @staticmethod
    def _weekly_prev_close(close: pd.Series, week_key: np.ndarray) -> pd.Series:
        """``close(period=WEEK)[1]`` — the close of the *prior* completed week.

        For each bar ``t`` this is the last close of the most recent week strictly
        before ``t``'s week. Causal.
        """
        c = close.to_numpy(dtype=float)
        n = len(c)
        out = np.full(n, np.nan, dtype=float)
        prev_week_last_close = np.nan
        cur_week = None
        running_week_close = np.nan
        for i in range(n):
            wk = week_key[i]
            if cur_week is None:
                cur_week = wk
            elif wk != cur_week:
                # The week just ended; its last seen close becomes the prior-week close.
                prev_week_last_close = running_week_close
                cur_week = wk
            out[i] = prev_week_last_close
            running_week_close = c[i]
        return pd.Series(out, index=close.index)

    @staticmethod
    def _thrust_state(any_buy: pd.Series, any_sell: pd.Series) -> pd.Series:
        """TOS ``thrust = CompoundValue(1, if anyBuy 1 else if anySell -1 else thrust[1], 0)``.

        Recursive latch: +1 on a buy event, -1 on a sell event, else hold prior
        (seed 0). Single causal pass.
        """
        buy = any_buy.to_numpy()
        sell = any_sell.to_numpy()
        n = len(buy)
        out = np.zeros(n, dtype=float)
        prev = 0.0
        for i in range(n):
            if buy[i]:
                cur = 1.0
            elif sell[i]:
                cur = -1.0
            else:
                cur = prev
            out[i] = cur
            prev = cur
        return pd.Series(out, index=any_buy.index)

    # ------------------------------------------------------------------- TO_X
    def _true_momentum(self, df: pd.DataFrame) -> dict[str, pd.Series]:
        """True Momentum composite ``TO_X`` (DAILY: HTF=WEEK, L1=L2=21)."""
        p = self.params
        close = df["close"].astype(float)

        wk_close, week_key = self._weekly_running_close(close)
        prev_wk_close = self._weekly_prev_close(close, week_key)
        # close(period=WEEK) - close(period=WEEK)[1]
        wk_diff = wk_close - prev_wk_close

        a1 = P.ema(wk_diff.fillna(0.0), p.tm_l1)
        a2 = P.ema(wk_diff.abs().fillna(0.0), p.tm_l1)
        a3 = pd.Series(
            np.where(a2.to_numpy() != 0.0, a1.to_numpy() / a2.replace(0.0, np.nan).to_numpy(), 0.0),
            index=close.index,
        )
        true_momentum = 50.0 * (a3 + 1.0)
        ema_tm = P.ema(true_momentum, p.tm_l2)

        delta = (true_momentum - ema_tm).abs()
        tm_gt = true_momentum > ema_tm
        tm_lt = true_momentum < ema_tm

        bullish_override = (true_momentum - ema_tm) >= 10.0
        bearish_override = (true_momentum - ema_tm) <= -10.0
        extreme_bull = (true_momentum >= 65.0) & (ema_tm >= 65.0)
        extreme_bear = (true_momentum <= 35.0) & (ema_tm <= 35.0)
        delta_bull = (true_momentum >= 60.0) & (ema_tm >= 60.0)
        delta_bear = (true_momentum <= 40.0) & (ema_tm <= 40.0)

        # TO_A
        to_a = np.where(
            delta >= 1.4,
            np.where(tm_gt, 15.0, -15.0),
            np.where(
                extreme_bull & tm_gt & (delta >= 0.1),
                15.0,
                np.where(
                    extreme_bear & tm_lt & (delta >= 0.1),
                    -15.0,
                    np.where(
                        delta_bull & tm_gt & (delta >= 0.8),
                        15.0,
                        np.where(delta_bear & tm_lt & (delta >= 0.8), -15.0, 0.0),
                    ),
                ),
            ),
        )
        to_a = pd.Series(to_a, index=close.index)

        # PosBias (ordered if/else chain)
        pos = np.where(
            extreme_bull & (delta >= 0.1) & tm_gt,
            20.0,
            np.where(
                extreme_bear & (delta >= 0.1) & tm_lt,
                -20.0,
                np.where(
                    delta_bull & (delta >= 2.5) & tm_gt,
                    20.0,
                    np.where(
                        delta_bear & (delta >= 2.5) & tm_lt,
                        -20.0,
                        np.where(
                            (true_momentum >= 55.0) & (ema_tm >= 55.0) & (delta >= 3.0) & tm_gt,
                            20.0,
                            np.where(
                                (true_momentum >= 51.0) & (ema_tm >= 51.0) & (delta >= 3.5) & tm_gt,
                                20.0,
                                np.where(
                                    (true_momentum <= 50.0)
                                    & (ema_tm <= 49.9)
                                    & (delta >= 1.4)
                                    & tm_lt,
                                    -20.0,
                                    np.where(
                                        (true_momentum >= 50.0)
                                        & (ema_tm >= 50.0)
                                        & (delta >= 3.0)
                                        & tm_gt,
                                        10.0,
                                        np.where(
                                            (true_momentum <= 50.0)
                                            & (ema_tm <= 49.9)
                                            & (delta >= 1.0)
                                            & tm_lt,
                                            -10.0,
                                            0.0,
                                        ),
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            ),
        )
        pos_bias = pd.Series(pos, index=close.index)

        override_bias = pd.Series(
            np.where(bullish_override, 10.0, np.where(bearish_override, -10.0, 0.0)),
            index=close.index,
        )
        # TO_B = if OverrideBias != 0 and (PosBias == 0 or sign differs) then Override else Pos
        sign_diff = np.sign(override_bias.to_numpy()) != np.sign(pos_bias.to_numpy())
        use_override = (override_bias.to_numpy() != 0.0) & (
            (pos_bias.to_numpy() == 0.0) | sign_diff
        )
        to_b = pd.Series(
            np.where(use_override, override_bias.to_numpy(), pos_bias.to_numpy()),
            index=close.index,
        )

        # TO_C
        to_c = np.where(
            delta >= 3.4,
            np.where(
                (true_momentum >= 50.5) & (ema_tm <= 50.0),
                10.0,
                np.where((true_momentum <= 49.5) & (ema_tm >= 50.0), -10.0, 0.0),
            ),
            0.0,
        )
        to_c = pd.Series(to_c, index=close.index)

        composite = to_a + to_b + to_c
        return {
            "tm_true_momentum": true_momentum,
            "tm_ema": ema_tm,
            "tm_a3": a3,
            "tm_TO_A": to_a,
            "tm_TO_B": to_b,
            "tm_TO_C": to_c,
            "tm_part": composite,
        }

    # ------------------------------------------------------------------- HLP_X
    def _hilo_thrust(self, df: pd.DataFrame) -> dict[str, pd.Series]:
        """HiLo thrust ``HLP_X`` (DAILY OB/OS ladder)."""
        p = self.params
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        # Main ladder %D: StochasticFull(80, 20, KPeriod=99, DPeriod=3, ..., slowing=3, EXP)
        _slow_k, slow_d = P.stochastic_full(
            high,
            low,
            close,
            k_period=p.hilo_k_period,
            d_period=p.hilo_d_period,
            slowing=p.hilo_slowing,
            average_type="ema",
        )
        # Cycle %D: StochasticFull(80, 20, KPeriod=20, DPeriod=50, ..., slowing=3, EXP)
        _slow_k_x, slow_d_x = P.stochastic_full(
            high,
            low,
            close,
            k_period=p.hilo_cycle_k_period,
            d_period=p.hilo_cycle_d_period,
            slowing=p.hilo_cycle_slowing,
            average_type="ema",
        )

        # 15-level crosses ladder (SlowD crosses above OverSold-i => buy-i,
        # SlowD crosses below OverBought-i => sell-i).
        any_buy = pd.Series(False, index=close.index)
        any_sell = pd.Series(False, index=close.index)
        for i in range(15):
            ob = _OB_DAY[i]
            os = _OS_DAY[i]
            up_di = P.crosses_above(slow_d, pd.Series(os, index=close.index))
            down_di = P.crosses_below(slow_d, pd.Series(ob, index=close.index))
            any_buy = any_buy | up_di.fillna(False)
            any_sell = any_sell | down_di.fillna(False)

        d = slow_d
        d_prev = slow_d.shift(1)
        d_chg = d - d_prev

        ob_sell = (d >= 85.71) & (d <= 87.38) & (d_chg <= -1.88)
        ob_sell2 = (d >= 92.11) & (d <= 94.329) & (d_chg <= -2.11)
        ob_sell3 = (d >= 80.6) & (d <= 100.0) & (d_chg <= -2.73)
        ob_sell4 = (d >= 87.39) & (d <= 91.08) & (d_chg <= -2.11)
        ob_buy = (d >= 90.68) & (d <= 93.16) & (d_chg >= 2.08)
        ob_buy2 = (d >= 87.0) & (d <= 96.0) & (d_chg >= 2.5)
        ob_buy3 = (d >= 93.48) & (d <= 95.43) & (d_chg >= 1.405)
        ob_buy4 = (d >= 81.0) & (d <= 100.0) & (d_chg >= 3.14)
        os_sell = (d <= 24.6) & (d >= 12.75) & (d_chg <= -3.3)
        os_sell2 = (d <= 76.0) & (d >= 1.0) & (d_chg <= -4.6)
        os_sell3 = (d <= 100.0) & (d >= 1.0) & (d_chg <= -6.0)
        os_buy = (d <= 100.0) & (d >= 37.6) & (d_chg >= 4.0)
        os_buy2 = (d <= 100.0) & (d >= 20.5) & (d_chg >= 5.05)
        double_buy = (d >= d_prev * 1.42) & (d >= 10.0)
        double_buy2 = (d >= d_prev * 1.57) & (d >= 7.5) & (d < 10.0)
        double_sell = (d <= d_prev * 0.86) & (d >= 10.0)

        any_buy = (
            any_buy
            | ob_buy.fillna(False)
            | ob_buy2.fillna(False)
            | ob_buy3.fillna(False)
            | ob_buy4.fillna(False)
            | os_buy.fillna(False)
            | os_buy2.fillna(False)
            | double_buy.fillna(False)
            | double_buy2.fillna(False)
        )
        any_sell = (
            any_sell
            | os_sell.fillna(False)
            | os_sell2.fillna(False)
            | os_sell3.fillna(False)
            | ob_sell.fillna(False)
            | ob_sell2.fillna(False)
            | ob_sell3.fillna(False)
            | ob_sell4.fillna(False)
            | double_sell.fillna(False)
        )

        thrust = self._thrust_state(any_buy, any_sell)
        bull_cycle = slow_d > slow_d_x
        bear_cycle = slow_d < slow_d_x

        hlp_a = pd.Series(
            np.where(thrust.to_numpy() == 1.0, 5.0, np.where(thrust.to_numpy() == -1.0, -5.0, 0.0)),
            index=close.index,
        )
        hlp_b = pd.Series(
            np.where(
                (thrust.to_numpy() == 1.0) & bull_cycle.to_numpy(),
                15.0,
                np.where((thrust.to_numpy() == -1.0) & bear_cycle.to_numpy(), -15.0, 0.0),
            ),
            index=close.index,
        )
        hlp_output = hlp_a + hlp_b
        return {
            "hilo_slow_d": slow_d,
            "hilo_slow_d_cycle": slow_d_x,
            "hilo_thrust_state": thrust,
            "hilo_HLP_A": hlp_a,
            "hilo_HLP_B": hlp_b,
            "hilo_any_buy": any_buy.astype(float),
            "hilo_any_sell": any_sell.astype(float),
            "hilo_thrust_part": hlp_output,
        }

    # ------------------------------------------------------------- MA / ATR / MACD
    def _ma_grid(self, df: pd.DataFrame) -> dict[str, pd.Series]:
        p = self.params
        close = df["close"].astype(float)
        ema10 = P.ema(close, p.ema_fast)
        ema20 = P.ema(close, p.ema_slow)
        sma50 = P.sma(close, p.sma_mid)
        sma200 = P.sma(close, p.sma_long)
        has200 = sma200.notna()

        bull1 = ema10 > ema20
        bull2 = ema10 > sma50
        bull3 = ema20 > sma50
        bull4 = has200 & (sma50 > sma200)
        bull_count = (
            bull1.astype(int) * 2
            + bull2.astype(int) * 3
            + bull3.astype(int) * 3
            + bull4.astype(int) * 2
        )
        bear1 = ema20 > ema10
        bear2 = sma50 > ema10
        bear3 = sma50 > ema20
        bear4 = has200 & (sma200 > sma50)
        bear_count = (
            bear1.astype(int) * 2
            + bear2.astype(int) * 3
            + bear3.astype(int) * 3
            + bear4.astype(int) * 2
        )

        bc = bull_count.to_numpy()
        rc = bear_count.to_numpy()
        h2 = has200.to_numpy()

        # Bull_MA scoring table (two variants).
        bull_ma_no200 = np.where(
            bc >= 7,
            35.0,
            np.where(bc >= 5, 25.0, np.where(bc >= 3, 10.0, 0.0)),
        )
        bull_ma_200 = np.where(
            bc == 10,
            35.0,
            np.where(
                bc >= 7,
                30.0,
                np.where(bc >= 5, 20.0, np.where(bc >= 3, 10.0, np.where(bc >= 1, 5.0, 0.0))),
            ),
        )
        bull_ma = pd.Series(np.where(h2, bull_ma_200, bull_ma_no200), index=close.index)

        bear_ma_no200 = np.where(
            rc >= 7,
            -35.0,
            np.where(rc >= 5, -25.0, np.where(rc >= 3, -10.0, 0.0)),
        )
        bear_ma_200 = np.where(
            rc == 10,
            -35.0,
            np.where(
                rc >= 7,
                -30.0,
                np.where(rc >= 5, -20.0, np.where(rc >= 3, -10.0, np.where(rc >= 1, -5.0, 0.0))),
            ),
        )
        bear_ma = pd.Series(np.where(h2, bear_ma_200, bear_ma_no200), index=close.index)

        ma_grid_part = bull_ma + bear_ma
        return {
            "ma_ema10": ema10,
            "ma_ema20": ema20,
            "ma_sma50": sma50,
            "ma_sma200": sma200,
            "ma_bull_count": bull_count.astype(float),
            "ma_bear_count": bear_count.astype(float),
            "ma_bull_part": bull_ma,
            "ma_bear_part": bear_ma,
            "ma_grid_part": ma_grid_part,
        }

    def _atr_trail(self, df: pd.DataFrame) -> dict[str, pd.Series]:
        p = self.params
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)
        atr_stop = P.atr_trailing_stop(
            high,
            close,
            low,
            atr_period=p.atr_stop_period,
            atr_factor=p.atr_stop_factor,
        )
        atr_value = pd.Series(
            np.where(close.to_numpy() > atr_stop.to_numpy(), 5.0, -5.0),
            index=close.index,
        )
        return {"atr_trail_stop": atr_stop, "atr_trail_part": atr_value}

    def _macd(self, df: pd.DataFrame) -> dict[str, pd.Series]:
        p = self.params
        close = df["close"].astype(float)
        macd_line = P.ema(close, p.macd_fast) - P.ema(close, p.macd_slow)
        signal_line = P.ema(macd_line, p.macd_signal)
        hist = macd_line - signal_line
        macd_part = pd.Series(
            np.where(hist.to_numpy() > 0.0, 5.0, np.where(hist.to_numpy() < 0.0, -5.0, 0.0)),
            index=close.index,
        )
        return {
            "macd_line": macd_line,
            "macd_signal": signal_line,
            "macd_histogram": hist,
            "macd_part": macd_part,
        }

    # --------------------------------------------------------------------- main
    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)

        tm = self._true_momentum(df)
        hilo = self._hilo_thrust(df)
        ma = self._ma_grid(df)
        atrp = self._atr_trail(df)
        macd = self._macd(df)

        tm_part = tm["tm_part"]
        hilo_part = hilo["hilo_thrust_part"]
        ma_part = ma["ma_grid_part"]
        atr_part = atrp["atr_trail_part"]
        macd_part = macd["macd_part"]

        base_score = tm_part + hilo_part + ma_part + atr_part + macd_part
        # DAILY ⇒ isIntraday=false ⇒ penalty never applies; totalScore == baseScore.
        total_score = base_score.copy()

        # Derived sub-scores (label normalizations).
        true_trend = (ma["ma_bull_part"] + ma["ma_bear_part"] + atr_part) * 100.0 / 40.0
        trend = true_trend.copy()  # penaltyCondition inert on DAILY
        momo = (tm_part + hilo_part + macd_part) * 100.0 / 60.0

        def _score_label(s: pd.Series) -> pd.Series:
            v = s.to_numpy()
            out = np.full(len(v), "Neutral", dtype=object)
            out = np.where(v >= 100.0, "Max Bull", out)
            out = np.where((v >= 75.0) & (v < 100.0), "Bull", out)
            out = np.where((v >= 45.0) & (v < 75.0), "Neutral_Up", out)
            out = np.where(v <= -100.0, "Max Bear", out)
            out = np.where((v <= -75.0) & (v > -100.0), "Bear", out)
            out = np.where((v <= -45.0) & (v > -75.0), "Neutral_Dn", out)
            return pd.Series(out, index=s.index)

        metadata: dict[str, pd.Series] = {
            # primary numeric parts
            "score": base_score,
            "base_score": base_score,
            "total_score": total_score,
            "tm_part": tm_part,
            "hilo_thrust_part": hilo_part,
            "ma_grid_part": ma_part,
            "atr_trail_part": atr_part,
            "macd_part": macd_part,
            # derived normalized sub-scores
            "true_trend": true_trend,
            "trend": trend,
            "momo": momo,
            # discrete regime label (display thresholds preserved)
            "total_score_label": _score_label(total_score),
        }
        # fold in every internal sub-state from each part
        metadata.update(tm)
        metadata.update(hilo)
        metadata.update(ma)
        metadata.update(atrp)
        metadata.update(macd)

        return IndicatorResult(
            name=self.name,
            values=total_score,
            metadata=metadata,
            params={
                "ema_fast": self.params.ema_fast,
                "ema_slow": self.params.ema_slow,
                "sma_mid": self.params.sma_mid,
                "sma_long": self.params.sma_long,
                "atr_stop_period": self.params.atr_stop_period,
                "atr_stop_factor": self.params.atr_stop_factor,
                "macd_fast": self.params.macd_fast,
                "macd_slow": self.params.macd_slow,
                "macd_signal": self.params.macd_signal,
                "tm_l1": self.params.tm_l1,
                "tm_l2": self.params.tm_l2,
                "hilo_k_period": self.params.hilo_k_period,
                "hilo_d_period": self.params.hilo_d_period,
                "hilo_slowing": self.params.hilo_slowing,
                "hilo_cycle_k_period": self.params.hilo_cycle_k_period,
                "hilo_cycle_d_period": self.params.hilo_cycle_d_period,
                "hilo_cycle_slowing": self.params.hilo_cycle_slowing,
                "aggregation": "DAY",
            },
        )
