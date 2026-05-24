"""25-delta IV-skew indicator (memo §LOCK-010, repo LOCK-020).

Two outputs:

1. ``skew_25d_spread`` = ``dlt25Iv30d - dlt75Iv30d`` (summaries, decimal).
   Sign convention follows PR-Q.4-fix
   (``src/optionsr/ingest/orats/pullers.py:393-411``) for bit-parity with
   the live volspread formula.
2. ``skew_zscore`` = rolling z-score of ``skew_25d_spread`` over
   ``zscore_window`` bars (``ddof=0`` to match sklearn StandardScaler).

Memo §LOCK-010 specifies ``exErnDlt25Iv30d`` / ``exErnDlt75Iv30d``
(ex-earnings overlay). These are PHANTOM per ORATS_AUDIT_2026-05-24
§4 (PR #73) — zero hits across ``src/``, ``scripts/``, ``config/``.
LOCK-020 adopts the non-overlay ``dlt25Iv30d`` / ``dlt75Iv30d``
columns; earnings-window masking is deferred to a follow-up LOCK if
Strategy 001 / Strategy 004 CPCV backtests show contamination.

Live-probe parity (SPY 2024-07-15, PR-Q.4-fix probe 2026-05-24):
    dlt25Iv30d = 0.10485
    dlt75Iv30d = 0.12285
    skew_25d_spread = -0.018  (≈)

Schema drift is covered by the universal gate
``tests/test_orats_schema_drift.py`` (PR #73); no per-LOCK drift test
needed.

Citation: Research_Memo_v2.0 Part 5 §LOCK-010 (S-SKEW, confidence 4/5);
ORATS_AUDIT_2026-05-24 §4 for spec reconciliation; PR-Q.4-fix for the
ingest-layer column persistence + sign convention.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult


@dataclass(frozen=True)
class SSkewValues:
    """S-SKEW outputs (memo §LOCK-010, repo LOCK-020)."""

    skew_25d_spread: pd.Series
    skew_zscore: pd.Series


class SSkewIndicator(Indicator):
    """25-delta IV-skew indicator (memo §LOCK-010, repo LOCK-020).

    Required inputs (persisted parquet column names per ORATS schema
    bible — camelCase preserved from PR-Q.4-fix):
        - ``dlt25Iv30d`` : 25-delta 30-day IV (summaries, decimal)
        - ``dlt75Iv30d`` : 75-delta 30-day IV (summaries, decimal)

    Both columns live in ``hist/summaries`` parquets only — single-endpoint
    mandate per memo §LOCK-010.
    """

    name = "s_skew"

    REQUIRED_COLUMNS: frozenset[str] = frozenset({"dlt25Iv30d", "dlt75Iv30d"})

    def __init__(self, zscore_window: int = 60, min_periods: int = 20) -> None:
        self.zscore_window = zscore_window
        self.min_periods = min_periods

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        missing = self.REQUIRED_COLUMNS - set(df.columns)
        if missing:
            raise KeyError(f"SSkewIndicator missing required columns: {sorted(missing)}")

        skew_25d_spread = self._compute_skew_spread(df["dlt25Iv30d"], df["dlt75Iv30d"])
        skew_zscore = self._compute_zscore(skew_25d_spread)

        return IndicatorResult(
            name=self.name,
            values=skew_25d_spread,
            metadata={
                "skew_25d_spread": skew_25d_spread,
                "skew_zscore": skew_zscore,
            },
            params={
                "zscore_window": self.zscore_window,
                "min_periods": self.min_periods,
            },
        )

    @staticmethod
    def _compute_skew_spread(dlt25: pd.Series, dlt75: pd.Series) -> pd.Series:
        """25Δ minus 75Δ IV at 30d tenor. NaN propagates from either input."""
        return (dlt25 - dlt75).rename("skew_25d_spread")

    def _compute_zscore(self, spread: pd.Series) -> pd.Series:
        rolling = spread.rolling(window=self.zscore_window, min_periods=self.min_periods)
        z = (spread - rolling.mean()) / rolling.std(ddof=0)
        return z.rename("skew_zscore")
