"""Squeeze Ultra — clean-room port of the ThinkScript "Squeeze Ultra" lower study.

Implemented strictly from the ThinkScript original
(``docs/indicators/originals/ORIGINALS_thinkscript.md`` lines 27-110). The DAILY
aggregation branch is canonical: every ``GetAggregationPeriod()``-gated length
collapses to its ``>= DAY`` value (``Length = 21``).

Original (DAILY branch), verbatim semantics
-------------------------------------------
::

    nBB = 2.0 ; Length = 21 ; nK_High = 1.0 ; nK_Mid = 1.5 ; nK_Low = 2.0
    price = close

    # --- Squeeze() script (the BolKelDelta L/M/H ladder) ---
    UpperBand   = EMA(close, 21) + nBB * StDev(close, 21)           # Bollinger upper
    shift       = EMA(TrueRange(high, close, low), 21)
    Upper_BandL = SMA(close, 21) + shift * 2.0
    Upper_BandM = SMA(close, 21) + shift * 1.5
    Upper_BandH = SMA(close, 21) + shift * 1.0
    BolKelDeltaL = UpperBand - Upper_BandL
    BolKelDeltaM = UpperBand - Upper_BandM
    BolKelDeltaH = UpperBand - Upper_BandH
    squeezeType  = if BolKelDeltaH <= 0 then 3
                   else if BolKelDeltaM <= 0 then 2
                   else if BolKelDeltaL <= 0 then 1
                   else 0

    # --- momentum oscillator (the plotted histogram) ---
    histogram = TTM_Squeeze(price=close, length=21, nk=1.5, nbb=2.0)."Histogram"

    # --- EMA trend stack ---
    EMA8 = ExpAverage(close, 8) ; EMA13 = ExpAverage(close, 13) ; EMA21 = ExpAverage(close, 21)
    isBullish   = EMA8 > EMA13 and EMA13 > EMA21
    isslopingUp = EMA13 > EMA13[1] and EMA21 > EMA21[1]

    idealSqueeze = if isBullish and isslopingUp and squeezeType == 2 then 0 else NaN

squeezeType ladder semantics
----------------------------
The "Keltner-style" upper bands ``Upper_BandH/M/L`` are ``SMA(close) + shift*mult``
with ``shift = EMA(TrueRange)`` and multipliers 1.0 / 1.5 / 2.0 (H is the
*tightest* band because it adds the smallest multiple of ``shift``). The
Bollinger upper (``UpperBand``) crossing *below* a band means the Bollinger
bands have contracted *inside* that Keltner-style envelope — i.e. a squeeze:

* ``squeezeType == 3`` (High)   — Bollinger inside the tightest (H) band.
* ``squeezeType == 2`` (Mid)    — inside the mid (M) band but not H.
* ``squeezeType == 1`` (Low)    — inside the widest (L) band but not M.
* ``squeezeType == 0``          — no squeeze (Bollinger outside all three).

Causality
---------
Every quantity at bar ``t`` depends only on bars ``0..t``: EMA/SMA/StDev are
trailing windows, ``shift`` is a trailing EMA of TrueRange, the ``[1]`` slope
references are one-bar LAGs (``shift(1)``), and ``histogram`` comes from the
already-causal :func:`optionsr.indicators.tos._primitives.ttm_squeeze_histogram`.
No centered windows, no full-sample statistics, no forward indexing.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos import _primitives as P


@dataclass(frozen=True)
class SqueezeUltraParams:
    """Canonical DAILY parameters for Squeeze Ultra.

    Attributes:
        length: ``Length`` — Bollinger/Keltner/StDev/SMA window. DAILY = 21.
        n_bb: ``nBB`` — Bollinger standard-deviation multiplier. Default 2.0.
        nk_high: ``nK_High`` — multiplier of ``shift`` for the tightest (High)
            Keltner-style band. Default 1.0.
        nk_mid: ``nK_Mid`` — multiplier for the Mid band. Default 1.5.
        nk_low: ``nK_Low`` — multiplier for the widest (Low) band. Default 2.0.
        ema_fast / ema_mid / ema_slow: the 8 / 13 / 21 EMA trend stack.
    """

    length: int = 21
    n_bb: float = 2.0
    nk_high: float = 1.0
    nk_mid: float = 1.5
    nk_low: float = 2.0
    ema_fast: int = 8
    ema_mid: int = 13
    ema_slow: int = 21

    @classmethod
    def intraday(cls) -> SqueezeUltraParams:
        """Intraday preset (``< DAY`` aggregation) — ``Length = 13``.

        The original branches ``Length = if GetAggregationPeriod() <
        AggregationPeriod.DAY then 13 else 21`` (``ORIGINALS_thinkscript.md``
        Squeeze Ultra, ~line 35). Only the window changes; the formula and every
        other parameter are identical to the canonical DAILY set. Use on 5-min /
        15-min bars. Additive — the DAILY defaults remain the no-arg behaviour.
        """
        return cls(length=13)


def _stdev(series: pd.Series, length: int) -> pd.Series:
    """TOS ``StDev(data, length)`` — trailing POPULATION std (``ddof=0``).

    ThinkScript's ``StDev`` (and the ``BollingerBands`` study built on it)
    divides by ``N`` (population), not ``N-1``. Causal trailing window; NaN
    until ``length`` bars are available.

    Implemented locally because no equivalent exists in ``_primitives``.
    """
    return series.rolling(length, min_periods=length).std(ddof=0)


class SqueezeUltra(Indicator):
    """Squeeze Ultra — TTM momentum histogram + Bollinger/Keltner squeeze ladder.

    Primary ``values`` is the momentum ``histogram`` (the plotted oscillator).

    Metadata (the feature surface — every meaningful internal state):
        ``histogram``      — TTM_Squeeze Inertia momentum (price units).
        ``squeeze_type``   — {0,1,2,3} ladder (0 none → 3 high/tightest).
        ``bb_upper``       — Bollinger upper = EMA(close)+nBB·StDev(close).
        ``bb_mid``         — Bollinger basis = EMA(close, length).
        ``bb_stdev``       — trailing population StDev(close, length).
        ``shift``          — EMA(TrueRange, length) (the Keltner band step).
        ``sma_basis``      — SMA(close, length) (Keltner-style band basis).
        ``kc_upper_high``  — Upper_BandH = SMA(close)+shift·nK_High (tightest).
        ``kc_upper_mid``   — Upper_BandM = SMA(close)+shift·nK_Mid.
        ``kc_upper_low``   — Upper_BandL = SMA(close)+shift·nK_Low (widest).
        ``bolkel_delta_high/mid/low`` — UpperBand − Upper_Band{H,M,L}.
        ``ema8`` / ``ema13`` / ``ema21`` — the EMA trend stack.
        ``is_bullish``     — EMA8>EMA13>EMA21 (1.0/0.0).
        ``is_sloping_up``  — EMA13>EMA13[1] and EMA21>EMA21[1] (1.0/0.0).
        ``ideal_squeeze``  — 0.0 where (is_bullish & is_sloping_up &
                             squeeze_type==2) else NaN (the ARROW_UP plot).
        ``is_ideal``       — boolean form of ideal_squeeze (1.0/0.0).
    """

    name = "Squeeze Ultra"

    def __init__(self, params: SqueezeUltraParams | None = None) -> None:
        self.params = params or SqueezeUltraParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params
        n = p.length

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        # --- Bollinger upper (UpperBand) -------------------------------------
        bb_mid = P.ema(close, n)
        bb_stdev = _stdev(close, n)
        bb_upper = bb_mid + p.n_bb * bb_stdev

        # --- Keltner-style ladder (shift = EMA(TrueRange, length)) ------------
        tr = P.true_range(high, close, low)
        shift = P.ema(tr, n)
        sma_basis = P.sma(close, n)
        kc_upper_high = sma_basis + shift * p.nk_high  # tightest band
        kc_upper_mid = sma_basis + shift * p.nk_mid
        kc_upper_low = sma_basis + shift * p.nk_low  # widest band

        bolkel_delta_high = bb_upper - kc_upper_high
        bolkel_delta_mid = bb_upper - kc_upper_mid
        bolkel_delta_low = bb_upper - kc_upper_low

        # squeezeType ladder. NaN deltas (warmup) must NOT register a squeeze:
        # only flag a level when its delta is genuinely defined and <= 0.
        sq3 = (bolkel_delta_high <= 0) & bolkel_delta_high.notna()
        sq2 = (bolkel_delta_mid <= 0) & bolkel_delta_mid.notna()
        sq1 = (bolkel_delta_low <= 0) & bolkel_delta_low.notna()
        squeeze_type = pd.Series(
            np.select([sq3, sq2, sq1], [3, 2, 1], default=0),
            index=df.index,
            dtype="int8",
            name="squeeze_type",
        )
        # Before the ladder is defined at all, force 0 (no squeeze) — TOS would
        # have NaN bands here and the comparisons would be false anyway.
        warmup = bolkel_delta_low.isna()
        squeeze_type = squeeze_type.where(~warmup, other=0).astype("int8")

        # --- TTM_Squeeze momentum histogram ----------------------------------
        histogram = P.ttm_squeeze_histogram(high, close, low, n)
        histogram.name = "histogram"

        # --- EMA trend stack -------------------------------------------------
        ema8 = P.ema(close, p.ema_fast)
        ema13 = P.ema(close, p.ema_mid)
        ema21 = P.ema(close, p.ema_slow)

        is_bullish_bool = (ema8 > ema13) & (ema13 > ema21)
        is_sloping_up_bool = (ema13 > ema13.shift(1)) & (ema21 > ema21.shift(1))

        is_bullish = is_bullish_bool.astype(float)
        is_bullish.name = "is_bullish"
        is_sloping_up = is_sloping_up_bool.astype(float)
        is_sloping_up.name = "is_sloping_up"

        # --- ideal squeeze (the ARROW_UP plot) -------------------------------
        is_ideal_bool = is_bullish_bool & is_sloping_up_bool & (squeeze_type == 2)
        is_ideal = is_ideal_bool.astype(float)
        is_ideal.name = "is_ideal"
        # idealSqueeze plots 0 where ideal, else Double.NaN.
        ideal_squeeze = pd.Series(
            np.where(is_ideal_bool.to_numpy(), 0.0, np.nan),
            index=df.index,
            name="ideal_squeeze",
        )

        # Name the remaining metadata series for self-documenting output.
        bb_upper.name = "bb_upper"
        bb_mid.name = "bb_mid"
        bb_stdev.name = "bb_stdev"
        shift.name = "shift"
        sma_basis.name = "sma_basis"
        kc_upper_high.name = "kc_upper_high"
        kc_upper_mid.name = "kc_upper_mid"
        kc_upper_low.name = "kc_upper_low"
        bolkel_delta_high.name = "bolkel_delta_high"
        bolkel_delta_mid.name = "bolkel_delta_mid"
        bolkel_delta_low.name = "bolkel_delta_low"
        ema8.name = "ema8"
        ema13.name = "ema13"
        ema21.name = "ema21"

        return IndicatorResult(
            name=self.name,
            values=histogram,
            metadata={
                "histogram": histogram,
                "squeeze_type": squeeze_type,
                "bb_upper": bb_upper,
                "bb_mid": bb_mid,
                "bb_stdev": bb_stdev,
                "shift": shift,
                "sma_basis": sma_basis,
                "kc_upper_high": kc_upper_high,
                "kc_upper_mid": kc_upper_mid,
                "kc_upper_low": kc_upper_low,
                "bolkel_delta_high": bolkel_delta_high,
                "bolkel_delta_mid": bolkel_delta_mid,
                "bolkel_delta_low": bolkel_delta_low,
                "ema8": ema8,
                "ema13": ema13,
                "ema21": ema21,
                "is_bullish": is_bullish,
                "is_sloping_up": is_sloping_up,
                "ideal_squeeze": ideal_squeeze,
                "is_ideal": is_ideal,
            },
            params={
                "length": p.length,
                "n_bb": p.n_bb,
                "nk_high": p.nk_high,
                "nk_mid": p.nk_mid,
                "nk_low": p.nk_low,
                "ema_fast": p.ema_fast,
                "ema_mid": p.ema_mid,
                "ema_slow": p.ema_slow,
            },
        )
