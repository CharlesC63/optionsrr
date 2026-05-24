"""Term-structure VRP indicator (memo §LOCK-013, repo LOCK-019).

Ratios:

1. ``ts_vrp_ratio`` = ``atmIv30d / atmIv60d`` (front/back IV term-structure).
2. ``vrp_adj_zscore`` = rolling z-score of ``iv30d / orFcst20d``
   (implied/realized forward).

Citation: Simon & Campasano (2014), "The VIX Futures Basis: Evidence and
Trading Strategies," J. Derivatives — term-structure VRP construction and
front/back ratio interpretation.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult


@dataclass(frozen=True)
class TSVRPRatios:
    """Term-structure VRP ratio outputs (memo §LOCK-013, repo LOCK-019)."""

    ts_vrp_ratio: pd.Series
    vrp_adj_zscore: pd.Series


class TSVRPIndicator(Indicator):
    """Term-structure VRP indicator (memo §LOCK-013, repo LOCK-019).

    Required inputs (column names match the memo nomenclature):
        - ``atmIv30d`` : 30-day ATM IV  (cores or interpolated)
        - ``atmIv60d`` : 60-day ATM IV  (cores or interpolated)
        - ``iv30d``    : 30-day IV (summaries or cores)
        - ``orFcst20d``: 20-day forecasted realized vol (summaries)

    Divide-by-zero or non-positive denominators are masked to NaN rather
    than raising. Z-score is unitless; ratios are unitless so unit
    conventions (percent vs decimal) on the inputs do not affect output
    interpretation.
    """

    name = "ts_vrp"

    def __init__(self, zscore_window: int = 60, min_periods: int = 20) -> None:
        self.zscore_window = zscore_window
        self.min_periods = min_periods

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        required = {"atmIv30d", "atmIv60d", "iv30d", "orFcst20d"}
        missing = required - set(df.columns)
        if missing:
            raise KeyError(f"TSVRPIndicator missing required columns: {sorted(missing)}")

        ts_vrp_ratio = self._compute_ts_vrp_ratio(df["atmIv30d"], df["atmIv60d"])
        vrp_adj_zscore = self._compute_vrp_adj_zscore(df["iv30d"], df["orFcst20d"])

        return IndicatorResult(
            name=self.name,
            values=ts_vrp_ratio,
            metadata={
                "ts_vrp_ratio": ts_vrp_ratio,
                "vrp_adj_zscore": vrp_adj_zscore,
            },
            params={
                "zscore_window": self.zscore_window,
                "min_periods": self.min_periods,
            },
        )

    @staticmethod
    def _compute_ts_vrp_ratio(atm_iv_30d: pd.Series, atm_iv_60d: pd.Series) -> pd.Series:
        """Front/back ATM-IV ratio. Mask non-positive denominators to NaN."""
        denom = atm_iv_60d.where(atm_iv_60d > 0)
        return (atm_iv_30d / denom).rename("ts_vrp_ratio")

    def _compute_vrp_adj_zscore(self, iv_30d: pd.Series, or_fcst_20d: pd.Series) -> pd.Series:
        """Rolling z-score of iv30d / orFcst20d.

        Window: ``self.zscore_window`` bars; ``min_periods``:
        ``self.min_periods``. Std uses ``ddof=0`` (population std) — matches
        sklearn StandardScaler convention.
        """
        denom = or_fcst_20d.where(or_fcst_20d > 0)
        ratio = iv_30d / denom
        rolling = ratio.rolling(window=self.zscore_window, min_periods=self.min_periods)
        z = (ratio - rolling.mean()) / rolling.std(ddof=0)
        return z.rename("vrp_adj_zscore")
