"""OptionsR indicator implementations — LEGACY (superseded; frozen).

.. deprecated:: PR-Indicator-Fresh-Rebuild (2026-06-03)
    These modules are the OptionsR-carried ports whose math was documented FROM
    the port (circular). They are **superseded** by the clean-room layer in
    :mod:`optionsr.indicators.tos`, which is built directly from the verbatim
    ThinkScript originals (``docs/indicators/originals/ORIGINALS_thinkscript.md``)
    and is provably look-ahead-free. **Do not import these modules in new code.**
    They are retained ONLY so the dead-campaign consumers (Strategy 005/006,
    ``sleeves/A/*``) keep computing byte-identically; nothing new may depend on
    them, and ``B3Ensemble`` is excluded from the new layer entirely (operator
    directive — see ``INDICATOR_FRESH_REBUILD_2026-06-03.md``). The ORATS-based
    indicators ``disp``/``s_skew``/``ts_vrp`` are NOT ThinkScript ports and
    remain canonical.

The 7 ThinkOrSwim indicators reimplemented in vectorized pandas, plus the
B3-Ensemble (capitulation) and EMA Fibonacci Stack indicators added in
Phase 1.1.
"""

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.b3_ensemble import (
    DEFAULT_ENSEMBLE_THRESHOLD,
    DEFAULT_IV_RANK_CEILING,
    DEFAULT_SECTOR_BREADTH_FLOOR,
    B3Ensemble,
    B3Score,
)
from optionsr.indicators.b3_ensemble import (
    DEFAULT_LOOKBACKS as B3_DEFAULT_LOOKBACKS,
)
from optionsr.indicators.ema_fib_stack import (
    FIB_LOOKBACKS,
    EmaFibStack,
    FibStack,
)
from optionsr.indicators.hi_lo_pro import HiLoPro
from optionsr.indicators.momentum_continuation import MomentumContinuation
from optionsr.indicators.quant_pivots import QuantPivots
from optionsr.indicators.ready_aim_fire import ReadyAimFire
from optionsr.indicators.reversal_signals import ReversalSignals
from optionsr.indicators.squeeze_ultra import SqueezeUltra
from optionsr.indicators.ten_x_bars import TenXBars

__all__ = [
    "B3_DEFAULT_LOOKBACKS",
    "DEFAULT_ENSEMBLE_THRESHOLD",
    "DEFAULT_IV_RANK_CEILING",
    "DEFAULT_SECTOR_BREADTH_FLOOR",
    "FIB_LOOKBACKS",
    "B3Ensemble",
    "B3Score",
    "EmaFibStack",
    "FibStack",
    "HiLoPro",
    "Indicator",
    "IndicatorResult",
    "MomentumContinuation",
    "QuantPivots",
    "ReadyAimFire",
    "ReversalSignals",
    "SqueezeUltra",
    "TenXBars",
]
