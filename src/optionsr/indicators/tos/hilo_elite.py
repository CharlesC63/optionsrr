"""HiLo Elite — clean-room port of the ThinkScript "HiLo Elite" lower study.

Clean-room reimplementation strictly from the ThinkScript original at
``docs/indicators/originals/ORIGINALS_thinkscript.md`` lines 1419-2142. No legacy
port was consulted.

Core engine
-----------
The study is a long-period StochasticFull oscillator (EXPONENTIAL slowing) whose
``FullD`` line (``SlowD``) is monitored against a dense, hand-tuned table of 15
over-bought / over-sold crossover levels plus a set of "rate-of-change at the
extremes" rules. Every crossover/RoC rule fires a discrete buy or sell *event*;
those events drive a sticky **thrust** state (the colored line), a **strong**
state (>= 2 simultaneous arrows), a **slingshot** state (a fresh opposite event
inside 2 bars of the last opposite event while ``SlowD`` is in a valid zone), a
**confirmed** state (thrust agrees with a faster reference stochastic
``SlowD_X``), and an **extreme** state (the reference stochastic itself in OB/OS).

DAILY branch is canonical (``preset == AggregationPeriod.DAY``): P1=99, P2=3,
P3=3, EXPONENTIAL, with the DAY OB/OS table. The intraday (``< DAY``) and
weekly/higher (``> DAY``) branches only change the numeric table and P1, and the
display / arrow-plot / label code is cosmetic — both are intentionally skipped
here (the engine and exposed feature surface are identical across branches; only
the table differs). The reference faster stochastic ``SlowD_X`` uses the fixed
DAY parameters ``over_bought_XD=80, over_sold_XD=20, KPeriod_XD=20,
DPeriod_XD=50`` with slowing 3, EXPONENTIAL.

Causality
---------
Every series is causal: value at bar ``t`` depends only on bars ``0..t``.
``StochasticFull`` rolling windows are trailing; ``crosses_*`` use the prior bar;
all four recursive states (``thrust``, ``strongDirection``, ``bullSlingshotSticky``,
``bearSlingshotSticky``) are forward state machines computed in a single causal
python loop. ``BarNumber()`` is reproduced as the integer position ``0..n-1``.

Exposed feature surface (metadata)
----------------------------------
* ``slow_d``        — StochasticFull FullD (the primary oscillator line)
* ``slow_k``        — StochasticFull FullK
* ``slow_d_x``      — reference faster-stochastic FullD (``SlowD_X``)
* ``slow_k_x``      — reference faster-stochastic FullK
* ``thrust``        — sticky line-color state in {-1, 0, +1}
* ``strong``        — ``isStrong`` in {0, 1} (>= 2 arrows / strong direction)
* ``strong_direction`` — the underlying strong-direction state in {-1, 0, +1}
* ``slingshot``     — combined slingshot state in {-1, 0, +1} (bull=+1, bear=-1)
* ``confirmed``     — confirmed-thrust label state in {-1, 0, +1}
* ``extreme``       — reference-stochastic extreme state in {-1, 0, +1}
* ``ob_os_band``    — discrete band 0..15 = number of OB levels ``SlowD`` is
                      above (top) minus below (bottom); a compact summary of
                      where ``SlowD`` sits inside the 15-level OB/OS ladder
* ``buy_count``     — number of fresh buy arrows this bar
* ``sell_count``    — number of fresh sell arrows this bar
* ``any_buy``       — any buy event this bar in {0, 1}
* ``any_sell``      — any sell event this bar in {0, 1}

``values`` (primary) is ``thrust`` — the colored directional line state, the
single most load-bearing output of the study.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos import _primitives as P


def _day_ob_table() -> tuple[list[float], list[float]]:
    """The canonical DAILY OB/OS ladders (OB1..OB15, OS1..OS15).

    Returned 0-indexed: ``ob[i]`` is TOS ``OB{i+1}``. Values verbatim from the
    ``preset == AggregationPeriod.DAY`` branch of the original.
    """
    ob = [
        29.5,  # OB1
        33.0,  # OB2
        34.94,  # OB3
        38.2,  # OB4
        41.9,  # OB5
        43.9,  # OB6
        49.2,  # OB7
        52.5,  # OB8
        55.0,  # OB9
        59.7,  # OB10
        62.67,  # OB11
        65.75,  # OB12
        68.24,  # OB13
        71.9,  # OB14
        73.6,  # OB15
    ]
    os = [
        77.95,  # OS1
        74.0,  # OS2
        72.36,  # OS3
        70.0,  # OS4
        67.07,  # OS5
        66.22,  # OS6
        65.5,  # OS7
        64.5,  # OS8
        63.0,  # OS9
        60.3,  # OS10
        57.0,  # OS11
        51.67,  # OS12
        44.25,  # OS13
        41.95,  # OS14
        40.0,  # OS15
    ]
    return ob, os


@dataclass(frozen=True)
class HiLoEliteParams:
    """Parameters for HiLo Elite — DAILY branch canonical defaults.

    Attributes:
        a1: ``A1`` over-bought reference (80) — passed to StochasticFull as the
            ``overBought`` arg (cosmetic for the math; bands are the OB/OS table).
        a2: ``A2`` over-sold reference (20).
        p1: ``P1`` = StochasticFull KPeriod (99 on DAILY).
        p2: ``P2`` = StochasticFull DPeriod (3).
        p3: ``P3`` = StochasticFull slowing period (3).
        ob: OB1..OB15 ladder (DAILY table), 0-indexed.
        os: OS1..OS15 ladder (DAILY table), 0-indexed.
        x_kperiod: reference stochastic KPeriod (``KPeriod_XD`` = 20).
        x_dperiod: reference stochastic DPeriod (``DPeriod_XD`` = 50).
        x_slowing: reference stochastic slowing (3, per the ``... , 3, EXP`` call).
        slingshot_window: max ``BarNumber`` gap for a slingshot (<= 2).
        slingshot_low_zone: ``SlowD <= 40`` lower valid zone.
        slingshot_high_zone: ``SlowD >= 60`` upper valid zone.
        extreme_high: reference-stochastic extreme bull threshold (> 80).
        extreme_low: reference-stochastic extreme bear threshold (< 20).
    """

    a1: float = 80.0
    a2: float = 20.0
    p1: int = 99
    p2: int = 3
    p3: int = 3
    ob: tuple[float, ...] = field(default_factory=lambda: tuple(_day_ob_table()[0]))
    os: tuple[float, ...] = field(default_factory=lambda: tuple(_day_ob_table()[1]))
    x_kperiod: int = 20
    x_dperiod: int = 50
    x_slowing: int = 3
    slingshot_window: int = 2
    slingshot_low_zone: float = 40.0
    slingshot_high_zone: float = 60.0
    extreme_high: float = 80.0
    extreme_low: float = 20.0


class HiLoElite(Indicator):
    """HiLo Elite — DAILY-canonical clean-room port."""

    name = "HiLo Elite"

    def __init__(self, params: HiLoEliteParams | None = None) -> None:
        self.params = params or HiLoEliteParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)
        idx = df.index

        # --- Core oscillator: StochasticFull(KPeriod=P1, DPeriod=P2, slowing=P3, EMA) ---
        slow_k, slow_d = P.stochastic_full(
            high,
            low,
            close,
            k_period=p.p1,
            d_period=p.p2,
            slowing=p.p3,
            average_type="ema",
        )

        # --- Reference faster stochastic SlowD_X / SlowK_X (DAY X-params) ---
        slow_k_x, slow_d_x = P.stochastic_full(
            high,
            low,
            close,
            k_period=p.x_kperiod,
            d_period=p.x_dperiod,
            slowing=p.x_slowing,
            average_type="ema",
        )

        ob = list(p.ob)
        os = list(p.os)
        d_prev = slow_d.shift(1)
        d_roc = slow_d - d_prev  # SlowD - SlowD[1]

        # --- 15 OB/OS crossover events (upD{i} / downD{i}) ---
        # upD{i}  = SlowD crosses above OS{i}    (a buy at level i)
        # downD{i}= SlowD crosses below OB{i}    (a sell at level i)
        up_d = [P.crosses_above(slow_d, pd.Series(os[i], index=idx)) for i in range(15)]
        down_d = [P.crosses_below(slow_d, pd.Series(ob[i], index=idx)) for i in range(15)]

        # --- OB/OS + rate-of-change rules (verbatim thresholds) ---
        def between(lo: float, hi: float) -> pd.Series:
            return (slow_d >= lo) & (slow_d <= hi)

        ob_sell = between(85.71, 87.38) & (d_roc <= -1.88)
        ob_sell2 = between(92.11, 94.329) & (d_roc <= -2.11)
        ob_sell3 = between(80.6, 100.0) & (d_roc <= -2.73)
        ob_sell4 = between(87.39, 91.08) & (d_roc <= -2.11)
        ob_buy = between(90.68, 93.16) & (d_roc >= 2.08)
        ob_buy2 = between(87.0, 96.0) & (d_roc >= 2.5)
        ob_buy3 = between(93.48, 95.43) & (d_roc >= 1.405)
        ob_buy4 = between(81.0, 100.0) & (d_roc >= 3.14)
        os_sell = (slow_d <= 24.6) & (slow_d >= 12.75) & (d_roc <= -3.3)
        os_sell2 = (slow_d <= 76.0) & (slow_d >= 1.0) & (d_roc <= -4.6)
        os_sell3 = (slow_d <= 100.0) & (slow_d >= 1.0) & (d_roc <= -6.0)
        os_buy = (slow_d <= 100.0) & (slow_d >= 37.6) & (d_roc >= 4.0)
        os_buy2 = (slow_d <= 100.0) & (slow_d >= 20.5) & (d_roc >= 5.05)
        double_buy = (slow_d >= d_prev * 1.42) & (slow_d >= 10.0)
        double_buy2 = (slow_d >= d_prev * 1.57) & (slow_d >= 7.5) & (slow_d < 10.0)
        double_sell = (slow_d <= d_prev * 0.86) & (slow_d >= 10.0)

        # NaN comparisons in pandas yield False (matching TOS, where an undefined
        # SlowD cannot satisfy a band rule). Fill bool to be explicit so the
        # event matrices are pure 0/1.
        buy_events = [
            e.fillna(False)
            for e in [
                *up_d,
                ob_buy,
                ob_buy2,
                ob_buy3,
                ob_buy4,
                os_buy,
                os_buy2,
                double_buy,
                double_buy2,
            ]
        ]
        sell_events = [
            e.fillna(False)
            for e in [
                *down_d,
                os_sell,
                os_sell2,
                os_sell3,
                ob_sell,
                ob_sell2,
                ob_sell3,
                ob_sell4,
                double_sell,
            ]
        ]

        any_buy = np.logical_or.reduce([e.to_numpy() for e in buy_events])
        any_sell = np.logical_or.reduce([e.to_numpy() for e in sell_events])

        # --- buyCount / sellCount: arrows fresh THIS bar (gated on isNew*Thrust) ---
        # buyCount counts buy events but only when isNewBuyThrust (thrust[1] != 1);
        # sellCount counts sell events only when isNewSellThrust (thrust[1] != -1).
        # These gates depend on thrust[t-1], so they are resolved inside the loop.
        buy_event_mat = np.vstack([e.to_numpy() for e in buy_events])  # (n_rules, n_bars)
        sell_event_mat = np.vstack([e.to_numpy() for e in sell_events])
        buy_event_count_raw = buy_event_mat.sum(axis=0).astype(int)  # arrows ignoring gate
        sell_event_count_raw = sell_event_mat.sum(axis=0).astype(int)

        # --- ob_os_band: position of SlowD within the 15-level OB/OS ladder ---
        # The OB ladder (29.5..73.6) and OS ladder (40..77.95) are the discrete
        # bands. We summarise position as (#OB levels below SlowD) which is a
        # monotone 0..15 staircase — a compact causal feature for how high SlowD
        # sits in the ladder. NaN SlowD → NaN band.
        ob_arr = np.array(ob)
        sd = slow_d.to_numpy()
        band = np.full(len(sd), np.nan)
        finite = np.isfinite(sd)
        # count of OB thresholds strictly below SlowD (0..15)
        band[finite] = (sd[finite][:, None] > ob_arr[None, :]).sum(axis=1)
        ob_os_band = pd.Series(band, index=idx)

        # --- Recursive state machines (single causal loop) ---
        n = len(sd)
        any_buy_arr = any_buy
        any_sell_arr = any_sell

        thrust = np.zeros(n, dtype=float)
        strong_dir = np.zeros(n, dtype=float)
        bull_sticky = np.zeros(n, dtype=float)
        bear_sticky = np.zeros(n, dtype=float)
        buy_count = np.zeros(n, dtype=int)
        sell_count = np.zeros(n, dtype=int)

        sd_arr = slow_d.to_numpy()
        valid_zone = (sd_arr <= p.slingshot_low_zone) | (sd_arr >= p.slingshot_high_zone)
        last_buy_bar = -(10**9)  # CompoundValue init 0, but no event => stays "old"
        last_sell_bar = -(10**9)
        have_buy = False
        have_sell = False

        prev_thrust = 0.0
        prev_strong = 0.0
        prev_bull = 0.0
        prev_bear = 0.0

        for t in range(n):
            is_new_buy = prev_thrust != 1.0  # thrust[1] != 1
            is_new_sell = prev_thrust != -1.0  # thrust[1] != -1

            # arrows this bar (gated)
            bc = int(buy_event_count_raw[t]) if is_new_buy else 0
            sc = int(sell_event_count_raw[t]) if is_new_sell else 0
            buy_count[t] = bc
            sell_count[t] = sc

            ab = bool(any_buy_arr[t])
            as_ = bool(any_sell_arr[t])

            # thrust = sticky direction from any buy/sell event
            if ab:
                cur_thrust = 1.0
            elif as_:
                cur_thrust = -1.0
            else:
                cur_thrust = prev_thrust
            thrust[t] = cur_thrust

            # strongDirection state machine
            up_arrows = bc
            down_arrows = sc
            strong_up = up_arrows >= 2
            strong_down = down_arrows >= 2
            if strong_up:
                cur_strong = 1.0
            elif strong_down:
                cur_strong = -1.0
            elif prev_strong == 1.0 and down_arrows >= 1:
                cur_strong = 0.0
            elif prev_strong == -1.0 and up_arrows >= 1:
                cur_strong = 0.0
            else:
                cur_strong = prev_strong
            strong_dir[t] = cur_strong

            # slingshot bookkeeping. lastBuyBar/lastSellBar updated AFTER the
            # event test using the *prior* values (TOS: lastBuyBar uses [1]).
            vz = bool(valid_zone[t]) if np.isfinite(sd_arr[t]) else False
            bull_event = ab and have_sell and ((t - last_sell_bar) <= p.slingshot_window) and vz
            bear_event = as_ and have_buy and ((t - last_buy_bar) <= p.slingshot_window) and vz

            if bull_event:
                cur_bull = 1.0
            elif as_:
                cur_bull = 0.0
            else:
                cur_bull = prev_bull
            if bear_event:
                cur_bear = 1.0
            elif ab:
                cur_bear = 0.0
            else:
                cur_bear = prev_bear
            bull_sticky[t] = cur_bull
            bear_sticky[t] = cur_bear

            # update last*Bar AFTER consuming the prior value
            if ab:
                last_buy_bar = t
                have_buy = True
            if as_:
                last_sell_bar = t
                have_sell = True

            prev_thrust = cur_thrust
            prev_strong = cur_strong
            prev_bull = cur_bull
            prev_bear = cur_bear

        thrust_s = pd.Series(thrust, index=idx)
        strong_dir_s = pd.Series(strong_dir, index=idx)
        is_strong = (strong_dir_s != 0).astype(float)
        # combined slingshot: bull=+1, bear=-1, none=0 (bull takes precedence
        # only when bear not also set; they are mutually exclusive by the
        # ``anyBuy``/``anySell`` reset rules in practice).
        slingshot = pd.Series(
            np.where(bull_sticky == 1.0, 1.0, np.where(bear_sticky == 1.0, -1.0, 0.0)),
            index=idx,
        )

        # --- Confirmed: thrust agrees with the reference-cycle direction ---
        bull_cycle = slow_d > slow_d_x
        bear_cycle = slow_d < slow_d_x
        confirmed = pd.Series(
            np.where(
                (thrust_s == 1) & bull_cycle,
                1.0,
                np.where((thrust_s == -1) & bear_cycle, -1.0, 0.0),
            ),
            index=idx,
        )

        # --- Extreme: reference stochastic itself in OB/OS ---
        bull_cycle2 = slow_d_x > p.extreme_high
        bear_cycle2 = slow_d_x < p.extreme_low
        extreme = pd.Series(
            np.where(bull_cycle2, 1.0, np.where(bear_cycle2, -1.0, 0.0)),
            index=idx,
        )

        any_buy_s = pd.Series(any_buy_arr.astype(float), index=idx)
        any_sell_s = pd.Series(any_sell_arr.astype(float), index=idx)
        buy_count_s = pd.Series(buy_count.astype(float), index=idx)
        sell_count_s = pd.Series(sell_count.astype(float), index=idx)

        metadata = {
            "slow_d": slow_d,
            "slow_k": slow_k,
            "slow_d_x": slow_d_x,
            "slow_k_x": slow_k_x,
            "thrust": thrust_s,
            "strong": is_strong,
            "strong_direction": strong_dir_s,
            "slingshot": slingshot,
            "confirmed": confirmed,
            "extreme": extreme,
            "ob_os_band": ob_os_band,
            "buy_count": buy_count_s,
            "sell_count": sell_count_s,
            "any_buy": any_buy_s,
            "any_sell": any_sell_s,
        }

        return IndicatorResult(
            name=self.name,
            values=thrust_s,
            metadata=metadata,
            params={
                "a1": p.a1,
                "a2": p.a2,
                "p1": p.p1,
                "p2": p.p2,
                "p3": p.p3,
                "ob": ob,
                "os": os,
                "x_kperiod": p.x_kperiod,
                "x_dperiod": p.x_dperiod,
                "x_slowing": p.x_slowing,
                "slingshot_window": p.slingshot_window,
                "extreme_high": p.extreme_high,
                "extreme_low": p.extreme_low,
                "average_type": "EXPONENTIAL",
            },
        )
