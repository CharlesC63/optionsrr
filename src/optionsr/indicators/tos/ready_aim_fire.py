"""Ready Aim Fire — clean-room TOS lower study (PR-Indicator-Fresh-Rebuild).

Implemented strictly from the ThinkScript original
``docs/indicators/originals/ORIGINALS_thinkscript.md`` lines 112-186. The DAILY
aggregation branch is canonical; every value is causal (value at bar ``t`` uses
only bars ``0..t``).

The study combines three EXPONENTIAL ``StochasticFull`` oscillators (fast / mid /
slow), a TEMA "savg" trend rail with an ATR band, an ADX "higher-high" momentum
flag, a recursive Ready/Aim state counter (``sc``), and a recursive Fisher
transform (``f3`` / "Major") whose turning points define BUY/SELL "FIRE"
triggers.

Reused primitives (already built + tested) from
``optionsr.indicators.tos._primitives``:
``stochastic_full`` (EXPONENTIAL), ``tema``, ``get_value``, ``atr``, ``adx``,
``fisher_transform``.

Ambiguities resolved (standard TOS semantics)
--------------------------------------------
* ``k?v = Max(-100, Min(100, StochasticFull(...))) - 50) / 50.01``. FullK is
  already in ``[0, 100]`` so the ``Max(-100, Min(100, .))`` clamp is a no-op; we
  apply it literally anyway. Result range ≈ ``[-0.99980, +0.99980]``. The bare
  ``StochasticFull(...)`` scalar in TOS is FullK (the slowed %K), not FullD.
* ``StochasticFull(KPeriod=K, slowing_period=S)`` uses TOS defaults otherwise:
  the smoothing length for FullK is ``slowing`` and ``averageType=EXPONENTIAL``
  is supplied explicitly. ``DPeriod`` is irrelevant here (FullD unused) so it is
  left at the primitive default.
* ``savg = GetValue(tavg, Floor(ProLength/2))`` is a LAG of ``Floor(28/2)=14``
  bars (``shift(14)``), not look-ahead.
* ``hh = ADX(Floor(ProLength/2)) = ADX(14)``.
* ``hhsig`` in TOS plots ``NaN`` unless ``hh <= hh[1] or hh[1] > hh[2]`` is
  FALSE, i.e. it marks an ADX higher-high: ``hh > hh[1] and hh[1] <= hh[2]``.
  We expose this as the int flag ``adx_hh`` (1 on a higher-high bar, else 0).
* ``sc`` machine, ``f3`` Fisher recursion, ``major_buy`` / ``major_sell`` and
  ``fire`` follow the porting brief exactly (see code).
* ``Sign`` is the 3-valued sign (``-1 / 0 / +1``); a flat-then-rising ``f3``
  (sign 0 -> +1) counts as a buy turn, matching TOS ``Sign``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos import _primitives as P


@dataclass(frozen=True)
class ReadyAimFireParams:
    """Canonical DAILY parameters for Ready Aim Fire."""

    pro_length: int = 28
    overbought_oversold: float = 1.2
    # StochasticFull (EXPONENTIAL) K-period / slowing for the three oscillators.
    k1_period: int = 5
    k1_slowing: int = 3
    k2_period: int = 8
    k2_slowing: int = 5
    k3_period: int = 17
    k3_slowing: int = 5
    atr_period: int = 10
    # ADX length and savg lag both derive from Floor(pro_length / 2) in TOS.


def _clamp_stoch(full_k: pd.Series) -> pd.Series:
    """``Max(-100, Min(100, FullK)) - 50) / 50.01`` — TOS k?v transform.

    FullK is in ``[0, 100]`` so the clamp is a literal no-op, but we apply it to
    stay faithful. NaN warmup bars propagate through unchanged.
    """
    clamped = full_k.clip(lower=-100.0, upper=100.0)
    return (clamped - 50.0) / 50.01


def _sc_machine(k1v: np.ndarray, k2v: np.ndarray) -> np.ndarray:
    """Recursive Ready/Aim counter ``sc`` (CompoundValue seed 0).

    if k2v > 0:
        CountChg = -1 if (k1v<=k2v and k1v[1]>k2v[1] and k2v[1]>0) else 0
        sc = Min(0, sc[1]) + CountChg
    else:
        CountChg = +1 if (k1v>=k2v and k1v[1]<k2v[1] and k2v[1]<=0) else 0
        sc = Max(0, sc[1]) + CountChg
    """
    n = len(k1v)
    sc = np.zeros(n, dtype=float)
    prev = 0.0
    for i in range(n):
        k1 = k1v[i]
        k2 = k2v[i]
        # NaN warmup: TOS treats NaN comparisons as false; carry the seed/prev
        # forward via the Min(0,.)/Max(0,.) branch with CountChg = 0.
        if not (np.isfinite(k1) and np.isfinite(k2)):
            # Undefined oscillator: no change, but state still clamps toward 0
            # via whichever branch. Choose the k2<=0 (else) branch when k2 is
            # NaN is arbitrary; to avoid guessing we leave sc unchanged at prev.
            sc[i] = prev
            prev = sc[i]
            continue
        if i == 0:
            k1p = np.nan
            k2p = np.nan
        else:
            k1p = k1v[i - 1]
            k2p = k2v[i - 1]
        if k2 > 0.0:
            count_chg = -1.0 if (k1 <= k2 and (k1p > k2p) and (k2p > 0.0)) else 0.0
            cur = min(0.0, prev) + count_chg
        else:
            count_chg = 1.0 if (k1 >= k2 and (k1p < k2p) and (k2p <= 0.0)) else 0.0
            cur = max(0.0, prev) + count_chg
        sc[i] = cur
        prev = cur
    return sc


def _sign(x: float) -> float:
    if not np.isfinite(x):
        return np.nan
    if x > 0.0:
        return 1.0
    if x < 0.0:
        return -1.0
    return 0.0


class ReadyAimFire(Indicator):
    """Clean-room Ready Aim Fire lower study (DAILY canonical)."""

    name = "Ready Aim Fire"

    def __init__(self, params: ReadyAimFireParams | None = None) -> None:
        self.params = params or ReadyAimFireParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        half = int(math.floor(p.pro_length / 2))  # Floor(ProLength/2) = 14

        # --- three EXPONENTIAL StochasticFull oscillators -> k1v/k2v/k3v ------
        fk1, _ = P.stochastic_full(
            high, low, close, k_period=p.k1_period, slowing=p.k1_slowing, average_type="ema"
        )
        fk2, _ = P.stochastic_full(
            high, low, close, k_period=p.k2_period, slowing=p.k2_slowing, average_type="ema"
        )
        fk3, _ = P.stochastic_full(
            high, low, close, k_period=p.k3_period, slowing=p.k3_slowing, average_type="ema"
        )
        k1v = _clamp_stoch(fk1)
        k2v = _clamp_stoch(fk2)
        k3v = _clamp_stoch(fk3)

        # --- TEMA trend rail + lagged savg + ATR band -------------------------
        tavg = P.tema(close, p.pro_length)
        savg = P.get_value(tavg, half)  # GetValue(tavg, 14) == shift(14)
        matr = 0.5 * P.atr(high, close, low, p.atr_period)

        savgstate = pd.Series(0, index=df.index, dtype="float64")
        savgstate = savgstate.where(~(low > savg + matr), 1.0)
        savgstate = savgstate.where(~(high < savg - matr), -1.0)
        # bars where savg is NaN (warmup) -> conditions are False -> state 0,
        # but propagate NaN so the warmup is explicit.
        savgstate = savgstate.where(savg.notna() & matr.notna())

        # --- ADX higher-high flag --------------------------------------------
        adx_hh_val = P.adx(high, close, low, half)  # ADX(14)
        # hhsig is plotted (==0) only when NOT (hh <= hh[1] or hh[1] > hh[2]),
        # i.e. on an ADX higher-high: hh > hh[1] AND hh[1] <= hh[2].
        hh_prev = adx_hh_val.shift(1)
        hh_prev2 = adx_hh_val.shift(2)
        adx_hh = ((adx_hh_val > hh_prev) & (hh_prev <= hh_prev2)).astype("int64")

        # --- recursive Ready/Aim counter sc ----------------------------------
        sc = pd.Series(
            _sc_machine(k1v.to_numpy(dtype=float), k2v.to_numpy(dtype=float)),
            index=df.index,
        )

        # --- Fisher recursion f3 / Major + turn flags ------------------------
        f3 = P.fisher_transform(k3v)  # rec f3 (Major)
        major = f3.copy()
        f3_arr = f3.to_numpy(dtype=float)
        n = len(f3_arr)
        major_buy = np.zeros(n, dtype="int64")
        major_sell = np.zeros(n, dtype="int64")
        for i in range(2, n):
            s_now = _sign(f3_arr[i] - f3_arr[i - 1])
            s_prev = _sign(f3_arr[i - 1] - f3_arr[i - 2])
            if np.isnan(s_now) or np.isnan(s_prev):
                continue
            if s_now > s_prev:
                major_buy[i] = 1
            elif s_now < s_prev:
                major_sell[i] = 1
        major_buy = pd.Series(major_buy, index=df.index)
        major_sell = pd.Series(major_sell, index=df.index)

        # --- FIRE state {-3, 0, +3} ------------------------------------------
        # MajorBuy plots f3[1]; the BUY alert needs MajorBuy <= -OB and (aim) sc>1.
        # MajorSell plots f3[1]; the SELL alert needs MajorSell >= OB and sc<-1.
        ob = p.overbought_oversold
        f3_prev = f3.shift(1)
        buy_fire = (major_buy == 1) & (f3_prev <= -ob) & (sc > 1)
        sell_fire = (major_sell == 1) & (f3_prev >= ob) & (sc < -1)
        fire = pd.Series(0, index=df.index, dtype="int64")
        fire = fire.mask(buy_fire, 3)
        fire = fire.mask(sell_fire, -3)

        metadata: dict[str, pd.Series] = {
            "k1v": k1v,
            "k2v": k2v,
            "k3v": k3v,
            "tavg": tavg,
            "savg": savg,
            "matr": matr,
            "savgstate": savgstate,
            "adx_hh_value": adx_hh_val,
            "adx_hh": adx_hh,
            "sc": sc,
            "f3": f3,
            "major": major,
            "major_buy": major_buy,
            "major_sell": major_sell,
            "fire": fire,
            "overbought": pd.Series(ob, index=df.index, dtype="float64"),
            "oversold": pd.Series(-ob, index=df.index, dtype="float64"),
        }

        return IndicatorResult(
            name=self.name,
            values=fire,
            metadata=metadata,
            params={
                "pro_length": p.pro_length,
                "overbought_oversold": p.overbought_oversold,
                "k1_period": p.k1_period,
                "k1_slowing": p.k1_slowing,
                "k2_period": p.k2_period,
                "k2_slowing": p.k2_slowing,
                "k3_period": p.k3_period,
                "k3_slowing": p.k3_slowing,
                "atr_period": p.atr_period,
                "adx_length": half,
                "savg_lag": half,
            },
        )
