"""f2 — ``dPVOL_z`` — z-score over 60d of daily put-side volume.

Manual references:
    * §12 row f2: ``ORATS /cores pVolu — z-score over 60d``.
    * Appendix E, ``/cores`` field ``pVolu`` (put volume).
    * Card: ``feature_registry/cards/f2.yaml``.

Pitfall mapping (§13):
    * #1 (never IV alone)   APPLIES — caller combines with S-FLOW/S-GEX.
    * #7 (never mix horizons) APPLIES — 60d daily-tradeDate window.

See ``f1.py`` for the call-side analogue; the contract is identical.
"""

from __future__ import annotations

import pandas as pd

from optionsr.signals.S_IV._common import zscore_last

__all__ = ["compute"]

WINDOW_DAYS = 60  # §12 + Appendix E


def compute(history: pd.Series) -> float:
    """Return ``zscore(history[-1] vs history[-60:])`` for ``pVolu``."""
    if not isinstance(history, pd.Series):
        raise TypeError(f"history must be a pandas Series, got {type(history).__name__}")
    return zscore_last(history, window=WINDOW_DAYS)
