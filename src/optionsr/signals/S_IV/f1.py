"""f1 — ``dCVOL_z`` — z-score over 60d of daily call-side volume.

Manual references:
    * §12 row f1: ``ORATS /cores cVolu — z-score over 60d``.
    * Appendix E, ``/cores`` field ``cVolu`` (call volume).
    * Card: ``feature_registry/cards/f1.yaml`` (lint-enforced contract).

Pitfall mapping (§13):
    * #1 (never IV alone)   APPLIES — caller must combine with S-FLOW/S-GEX.
    * #7 (never mix horizons) APPLIES — 60d window is daily-tradeDate aligned.

Inputs:
    history: A pandas Series of daily ``cVolu`` values, chronologically
        ordered, terminating at the current trade date (i.e., the most
        recent value is ``history.iloc[-1]``).  Length should be ≥ 60 for
        a meaningful z-score; shorter inputs return NaN.

Output:
    A single ``float`` — the z-score of today's ``cVolu`` against the
    trailing 60-day window.  NaN if window is too short or std is zero.

Why a Series and not a payload dict:
    ``/cores`` returns one row per ticker per tradeDate; computing a
    60-day z-score requires the *history* of those rows.  Phase 5 seeds
    the per-ticker history; this function is the pure z-score primitive
    and is unaware of where the history came from.
"""

from __future__ import annotations

import pandas as pd

from optionsr.signals.S_IV._common import zscore_last

__all__ = ["compute"]

WINDOW_DAYS = 60  # §12 + Appendix E


def compute(history: pd.Series) -> float:
    """Return ``zscore(history[-1] vs history[-60:])``.

    See module docstring for the manual citations and the input contract.
    """
    if not isinstance(history, pd.Series):
        raise TypeError(f"history must be a pandas Series, got {type(history).__name__}")
    return zscore_last(history, window=WINDOW_DAYS)
