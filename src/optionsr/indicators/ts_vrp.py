"""Term-structure VRP indicator (memo §LOCK-013, repo LOCK-019).

Ratios:

1. ``ts_vrp_ratio`` = ``atm_iv_30d / atm_iv_60d`` (front/back IV term-structure).
2. ``vrp_adj_zscore`` = rolling z-score of ``iv_30d_smv / hv_30d``
   (forward implied / realized HV, ratio form).

Memo §LOCK-013 spec correction (logged in LOCK-019.md §3, RESOLVED
2026-05-24): the memo wrote the denominator as ``orFcst20d``, but that
field does not exist in any ORATS endpoint this repo touches. The
canonical VRP construction in this repo (``src/optionsr/signals/S_IV/
f5c.py``, ratified under §12 row f5c with Appendix E citation) pairs
forward implied with realized HV: ``iv30d - orHv30d``. We use the ratio
form (``iv_30d_smv / hv_30d``) consistent with the memo's z-score intent.
Sign convention preserved (positive ratio = vol-seller's regime).

Raw ORATS names → persisted parquet names (per ``src/optionsr/ingest/
orats/schemas.py``):

  raw ``iv30d``   (cores, percent)     -> ``atm_iv_30d`` (decimal, snake_case)
  raw ``iv60d``   (cores, percent)     -> ``atm_iv_60d`` (decimal, snake_case)
  raw ``iv30d``   (summaries, decimal) -> ``iv_30d_smv`` (decimal, smoothed)
  raw ``orHv30d`` (hvs, percent)       -> ``hv_30d``    (decimal, snake_case)

Citation: Simon & Campasano (2014), "The VIX Futures Basis: Evidence and
Trading Strategies," J. Derivatives — term-structure VRP construction and
front/back ratio interpretation. Bollerslev / AFML §18 + repo f5c.py for
the realized-HV denominator.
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

    Required inputs (persisted parquet column names — snake_case):
        - ``atm_iv_30d``  : 30-day ATM IV   (cores, decimal)
        - ``atm_iv_60d``  : 60-day ATM IV   (cores, decimal)
        - ``iv_30d_smv``  : 30-day smoothed IV (summaries, decimal)
        - ``hv_30d``      : 30-day realized HV (hvs, decimal)

    Divide-by-zero or non-positive denominators are masked to NaN rather
    than raising. Z-score is unitless; ratios are unitless so unit
    conventions (percent vs decimal) on the inputs do not affect output
    interpretation.
    """

    name = "ts_vrp"

    REQUIRED_COLUMNS: frozenset[str] = frozenset(
        {"atm_iv_30d", "atm_iv_60d", "iv_30d_smv", "hv_30d"}
    )

    def __init__(self, zscore_window: int = 60, min_periods: int = 20) -> None:
        self.zscore_window = zscore_window
        self.min_periods = min_periods

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        missing = self.REQUIRED_COLUMNS - set(df.columns)
        if missing:
            raise KeyError(f"TSVRPIndicator missing required columns: {sorted(missing)}")

        ts_vrp_ratio = self._compute_ts_vrp_ratio(df["atm_iv_30d"], df["atm_iv_60d"])
        vrp_adj_zscore = self._compute_vrp_adj_zscore(df["iv_30d_smv"], df["hv_30d"])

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

    def _compute_vrp_adj_zscore(self, iv_30d_smv: pd.Series, hv_30d: pd.Series) -> pd.Series:
        """Rolling z-score of iv_30d_smv / hv_30d.

        Window: ``self.zscore_window`` bars; ``min_periods``:
        ``self.min_periods``. Std uses ``ddof=0`` (population std) — matches
        sklearn StandardScaler convention.
        """
        denom = hv_30d.where(hv_30d > 0)
        ratio = iv_30d_smv / denom
        rolling = ratio.rolling(window=self.zscore_window, min_periods=self.min_periods)
        z = (ratio - rolling.mean()) / rolling.std(ddof=0)
        return z.rename("vrp_adj_zscore")
