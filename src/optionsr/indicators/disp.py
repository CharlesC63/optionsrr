"""Sector-ETF dispersion indicator (memo §LOCK-009, repo LOCK-022).

Three outputs at each trade_date:

1. ``disp_raw``    = cross-sectional std-dev of ``atm_iv_30d`` across
   constituent tickers (decimal vol units).
2. ``disp_zscore`` = rolling z-score of ``disp_raw`` over ``zscore_window``.
3. ``disp_pctile`` = rolling 252d percentile rank of ``disp_raw`` (0..1).

**Scope (LOCK-022 §3 blocker 2):** sector-ETF dispersion only. SPX top-30
single-name dispersion (memo's Deep Dive 3C intent) is out of pilot
universe scope and is deferred to a follow-up LOCK pending Phase 9 v2
universe hydration (~143 tickers per PHASE9_reconciliation_memo §6.2).

**Input shape:** panel DataFrame indexed by ``(trade_date, ticker)``, OR
a flat DataFrame with both columns. First panel-shaped indicator in the
codebase — sets the convention for future cross-sectional indicators.

Anchor citation: Driessen, Maenhout, Vilkov (2009), "The Price of
Correlation Risk: Evidence from Equity Options," *Journal of Finance*
64(3): 1377–1406. Bawa Substack demoted to practitioner reference per
Board decision (LOCK-022.md §3 blocker 1).

Schema drift covered by the universal gate
``tests/test_orats_schema_drift.py`` (PR #73).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult


@dataclass(frozen=True)
class DISPValues:
    """DISP indicator outputs (memo §LOCK-009, repo LOCK-022)."""

    disp_raw: pd.Series
    disp_zscore: pd.Series
    disp_pctile: pd.Series


class DISPIndicator(Indicator):
    """Cross-sectional sector-ETF dispersion indicator.

    Required inputs (panel-shape, persisted snake_case per ORATS schema
    bible PR #73):
        - ``atm_iv_30d`` : 30-day ATM IV (cores, decimal)

    The DataFrame must either carry a ``(trade_date, ticker)`` MultiIndex
    or both names as columns; in the latter case the indicator promotes
    them to a MultiIndex internally.
    """

    name = "disp"

    REQUIRED_COLUMNS: frozenset[str] = frozenset({"atm_iv_30d"})

    def __init__(
        self,
        constituents: list[str] | None = None,
        zscore_window: int = 60,
        pctile_window: int = 252,
        min_constituents: int = 5,
        min_periods_z: int = 20,
        min_periods_p: int = 60,
    ) -> None:
        self.constituents = tuple(sorted(constituents)) if constituents else None
        self.zscore_window = zscore_window
        self.pctile_window = pctile_window
        self.min_constituents = min_constituents
        self.min_periods_z = min_periods_z
        self.min_periods_p = min_periods_p

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        missing = self.REQUIRED_COLUMNS - set(df.columns)
        if missing:
            raise KeyError(f"DISPIndicator missing required columns: {sorted(missing)}")

        panel = self._normalize_panel(df)

        if self.constituents:
            panel = panel[panel.index.get_level_values("ticker").isin(self.constituents)]

        disp_raw = self._cross_sectional_std(panel)
        disp_zscore = self._rolling_zscore(disp_raw)
        disp_pctile = self._rolling_pctile(disp_raw)

        return IndicatorResult(
            name=self.name,
            values=disp_raw,
            metadata={
                "disp_raw": disp_raw,
                "disp_zscore": disp_zscore,
                "disp_pctile": disp_pctile,
            },
            params={
                "constituents": self.constituents,
                "zscore_window": self.zscore_window,
                "pctile_window": self.pctile_window,
                "min_constituents": self.min_constituents,
                "min_periods_z": self.min_periods_z,
                "min_periods_p": self.min_periods_p,
            },
        )

    @staticmethod
    def _normalize_panel(df: pd.DataFrame) -> pd.DataFrame:
        if isinstance(df.index, pd.MultiIndex) and set(df.index.names) >= {
            "trade_date",
            "ticker",
        }:
            return df.sort_index()
        if {"trade_date", "ticker"}.issubset(df.columns):
            return df.set_index(["trade_date", "ticker"]).sort_index()
        raise ValueError(
            "DISPIndicator requires either a (trade_date, ticker) MultiIndex "
            "or both 'trade_date' and 'ticker' as columns."
        )

    def _cross_sectional_std(self, panel: pd.DataFrame) -> pd.Series:
        """At each trade_date, std-dev of ``atm_iv_30d`` across tickers.

        Dates with fewer than ``min_constituents`` non-NaN tickers are
        masked to NaN.
        """
        grouped = panel["atm_iv_30d"].groupby(level="trade_date")
        counts = grouped.count()
        std = grouped.std(ddof=0)
        std = std.where(counts >= self.min_constituents)
        return std.rename("disp_raw")

    def _rolling_zscore(self, s: pd.Series) -> pd.Series:
        rolling = s.rolling(window=self.zscore_window, min_periods=self.min_periods_z)
        z = (s - rolling.mean()) / rolling.std(ddof=0)
        return z.rename("disp_zscore")

    def _rolling_pctile(self, s: pd.Series) -> pd.Series:
        rolling = s.rolling(window=self.pctile_window, min_periods=self.min_periods_p)
        pct = rolling.apply(
            lambda w: (w.rank(pct=True).iloc[-1]) if len(w) > 0 else np.nan,
            raw=False,
        )
        return pct.rename("disp_pctile")
