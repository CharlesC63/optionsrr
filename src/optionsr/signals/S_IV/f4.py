"""f4 — ``volspread_chg`` — change in ``volspread`` over a 5-day lookback.

Manual references:
    * §12 row f4: ``Daily change in volspread``.
    * Appendix E mapping: ``Δ(dlt25Iv30d - dlt75Iv30d) over 5d``.
    * Card: ``feature_registry/cards/f4.yaml``.

Pitfall mapping (§13):
    * #1 (never IV alone)   APPLIES.
    * #7 (never mix horizons) APPLIES — strictly 30d tenor, 5-day lookback.

Input:
    volspread_history: A chronologically ordered pandas Series of daily
        ``volspread`` (= f3) values.  ``history.iloc[-1]`` is today.

Output:
    ``float`` — ``history.iloc[-1] - history.iloc[-1 - LOOKBACK_DAYS]``.
    NaN when the history is shorter than ``LOOKBACK_DAYS + 1``.

Design note (why not Δ(today, yesterday)):
    The manual says "daily change" but Appendix E pins the lookback to 5d.
    Appendix E is authoritative — daily 25Δ IV is noisy enough that a
    single-bar diff is dominated by intraday noise.  A 5-day diff smooths
    out the bar-to-bar jitter while preserving the directional signal.
"""

from __future__ import annotations

import math

import pandas as pd

__all__ = ["compute"]

LOOKBACK_DAYS = 5  # Appendix E mapping for f4


def compute(volspread_history: pd.Series) -> float:
    """Return Δ(volspread) over a 5-day lookback."""
    if not isinstance(volspread_history, pd.Series):
        raise TypeError(
            f"volspread_history must be a pandas Series, got "
            f"{type(volspread_history).__name__}"
        )
    if len(volspread_history) < LOOKBACK_DAYS + 1:
        return math.nan
    return float(volspread_history.iloc[-1] - volspread_history.iloc[-1 - LOOKBACK_DAYS])
