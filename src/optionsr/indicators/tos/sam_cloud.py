"""Sam Cloud — clean-room port of the ThinkScript "Sam Cloud" study.

Ground truth (``docs/indicators/originals/ORIGINALS_thinkscript.md`` lines 473-483)::

    input FastType = AverageType.EXPONENTIAL;
    input FastLength = 20;
    input SlowType = AverageType.SIMPLE;
    input SlowLength = 50;
    def FastMA = MovingAverage(FastType, close, FastLength);
    def SlowMA = MovingAverage(SlowType, close, SlowLength);
    AddCloud(FastMA, SlowMA, CreateColor(0,191,0), Color.RED);

The study is a dual moving-average "cloud": a fast EMA(20) of close against a
slow SMA(50) of close. ``AddCloud(top, bottom, up_color, down_color)`` shades the
band between the two averages. In TOS ``AddCloud`` semantics, the band is painted
with the *up* colour (here ``CreateColor(0,191,0)`` — green) wherever the first
argument (``FastMA``) is above the second (``SlowMA``), and with the *down*
colour (``Color.RED``) wherever ``FastMA`` is below ``SlowMA``. So the cloud is
bullish (green) when the fast average leads the slow average.

This clean-room implementation translates that directly and exposes the cloud
state as numeric feature series. Everything is strictly causal: ``FastMA`` is a
recursive EMA seeded at bar 0 (defined from the first bar), ``SlowMA`` is a
trailing 50-bar SMA (NaN until 50 bars of history). The cloud / signal state is
only defined once *both* averages exist.

CANONICAL DAILY PARAMETERS: FastType=EXPONENTIAL, FastLength=20;
SlowType=SIMPLE, SlowLength=50.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos import _primitives as P


@dataclass(frozen=True)
class SamCloudParams:
    """Canonical DAILY parameters for the Sam Cloud study.

    Attributes:
        fast_length: Length of the fast EMA of close (TOS ``FastLength``).
        slow_length: Length of the slow SMA of close (TOS ``SlowLength``).

    The fast/slow average *types* are fixed by the original study
    (EXPONENTIAL fast, SIMPLE slow) and are therefore not tunable here — they
    are baked into :meth:`SamCloud.compute` via the corresponding primitives.
    """

    fast_length: int = 20
    slow_length: int = 50


class SamCloud(Indicator):
    """Dual-MA cloud: fast EMA(20) of close vs slow SMA(50) of close.

    Primary ``values`` is the discrete cloud signal in ``{-1, 0, +1}``:

    * ``+1`` — bullish cloud: ``FastMA > SlowMA`` (green band in TOS).
    * ``-1`` — bearish cloud: ``FastMA < SlowMA`` (red band in TOS).
    * ``0``  — flat: ``FastMA == SlowMA`` (degenerate / exact tie).

    The signal is ``NaN`` until both averages are defined (i.e. until the slow
    SMA has its full ``slow_length`` window), so warmup bars carry no state.
    """

    name = "Sam Cloud"

    def __init__(self, params: SamCloudParams | None = None) -> None:
        self.params = params or SamCloudParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)

        close = df["close"].astype("float64")

        # --- the two moving averages (translated directly from the original) ---
        # FastType=EXPONENTIAL -> recursive EMA, defined from bar 0.
        fast_ma = P.ema(close, self.params.fast_length)
        # SlowType=SIMPLE -> trailing SMA, NaN until `slow_length` bars.
        slow_ma = P.sma(close, self.params.slow_length)

        fast_ma = fast_ma.rename("fast_ma")
        slow_ma = slow_ma.rename("slow_ma")

        # --- cloud state ------------------------------------------------------
        # cloud_diff is the signed width of the band; positive => fast leads.
        cloud_diff = (fast_ma - slow_ma).rename("cloud_diff")

        # cloud_bull: 1 where the cloud is green (fast > slow), 0 otherwise.
        # Only defined where both averages exist (i.e. where cloud_diff is not
        # NaN); warmup bars stay NaN.
        both_defined = fast_ma.notna() & slow_ma.notna()
        cloud_bull = pd.Series(
            np.where(both_defined, (cloud_diff > 0.0).astype("float64"), np.nan),
            index=close.index,
            name="cloud_bull",
            dtype="float64",
        )

        # signal in {-1, 0, +1}: sign of the band width where defined, NaN on
        # warmup. np.sign gives exactly -1/0/+1 for negative/zero/positive.
        signal = pd.Series(
            np.where(both_defined, np.sign(cloud_diff.to_numpy()), np.nan),
            index=close.index,
            name="signal",
            dtype="float64",
        )

        metadata: dict[str, pd.Series] = {
            "fast_ma": fast_ma,
            "slow_ma": slow_ma,
            "cloud_bull": cloud_bull,
            "cloud_diff": cloud_diff,
            "signal": signal,
        }

        return IndicatorResult(
            name=self.name,
            values=signal,
            metadata=metadata,
            params={
                "fast_length": self.params.fast_length,
                "slow_length": self.params.slow_length,
                "fast_type": "EXPONENTIAL",
                "slow_type": "SIMPLE",
            },
        )
