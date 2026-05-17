"""OptionsR indicator implementations.

The 7 ThinkOrSwim indicators reimplemented in vectorized pandas, plus the
new B3-Ensemble (capitulation) and EMA Fibonacci Stack indicators added
in Phase 1.1. Source-of-truth math lives in ``charles_tos_indicators_source.md``
for the original 7 and in ``optionsr_logs/research/sleeve_B3_ensemble_design.md``
for the B3-Ensemble.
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
