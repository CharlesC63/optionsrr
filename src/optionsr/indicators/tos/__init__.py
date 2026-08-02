"""Clean-room thinkorswim-derived indicator layer (PR-Indicator-Fresh-Rebuild).

Canonical indicator layer going forward, built directly from the verbatim
ThinkScript originals in ``docs/indicators/originals/ORIGINALS_thinkscript.md``
(DAILY aggregation branches) on top of the audited primitives in
:mod:`optionsr.indicators.tos._primitives`. Every sub-part is causal — enforced
forever by ``tests/indicators/tos/test_truncation_invariance.py``.

The legacy ports under ``optionsr.indicators.<name>`` are superseded and frozen
for dead-campaign consumers only (Strategy 005/006); **nothing new imports
them**, and ``B3Ensemble`` is intentionally excluded from this layer (operator
directive — see the fresh-rebuild decision record).
"""

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos.ema_fib_stack import EmaFibStack, EmaFibStackParams
from optionsr.indicators.tos.fib_pocket import FibPocket, FibPocketParams
from optionsr.indicators.tos.hilo_elite import HiLoElite, HiLoEliteParams
from optionsr.indicators.tos.holb_lohb import HolbLohb, HolbLohbParams
from optionsr.indicators.tos.momentum_continuation import (
    MomentumContinuation,
    MomentumContinuationParams,
)
from optionsr.indicators.tos.momentum_reversal import (
    MomentumReversal,
    MomentumReversalParams,
)
from optionsr.indicators.tos.mov_avg_exponential import (
    MovAvgExponential,
    MovAvgExponentialParams,
)
from optionsr.indicators.tos.quant_pivots import QuantPivots, QuantPivotsParams
from optionsr.indicators.tos.ready_aim_fire import ReadyAimFire, ReadyAimFireParams
from optionsr.indicators.tos.sam_cloud import SamCloud, SamCloudParams
from optionsr.indicators.tos.squeeze_ultra import SqueezeUltra, SqueezeUltraParams
from optionsr.indicators.tos.swing_levels import SwingLevels, SwingLevelsParams
from optionsr.indicators.tos.ten_x_bars import TenXBars, TenXBarsParams
from optionsr.indicators.tos.true_momentum import TrueMomentum, TrueMomentumParams
from optionsr.indicators.tos.true_momentum_score import (
    TrueMomentumScore,
    TrueMomentumScoreParams,
)

# The 15 canonical clean-room indicator classes (B3Ensemble excluded by directive).
# MovAvgExponential added 2026-07-31 (operator-confirmed Monster-MOMO EMA8 chart
# component — see mov_avg_exponential.py provenance docstring). FibPocket added
# 2026-08-02 (Monster-MOMO 50-61.8% GBTS pocket, deck slides 83-85; anchor
# parameterization OPERATOR-PENDING — see fib_pocket.py provenance docstring).
ALL_INDICATORS: tuple[type[Indicator], ...] = (
    SqueezeUltra,
    ReadyAimFire,
    QuantPivots,
    MomentumContinuation,
    MomentumReversal,
    TenXBars,
    HolbLohb,
    SamCloud,
    TrueMomentum,
    SwingLevels,
    TrueMomentumScore,
    HiLoElite,
    EmaFibStack,
    MovAvgExponential,
    FibPocket,
)

__all__ = [
    "ALL_INDICATORS",
    "EmaFibStack",
    "EmaFibStackParams",
    "FibPocket",
    "FibPocketParams",
    "HiLoElite",
    "HiLoEliteParams",
    "HolbLohb",
    "HolbLohbParams",
    "Indicator",
    "IndicatorResult",
    "MomentumContinuation",
    "MomentumContinuationParams",
    "MomentumReversal",
    "MomentumReversalParams",
    "MovAvgExponential",
    "MovAvgExponentialParams",
    "QuantPivots",
    "QuantPivotsParams",
    "ReadyAimFire",
    "ReadyAimFireParams",
    "SamCloud",
    "SamCloudParams",
    "SqueezeUltra",
    "SqueezeUltraParams",
    "SwingLevels",
    "SwingLevelsParams",
    "TenXBars",
    "TenXBarsParams",
    "TrueMomentum",
    "TrueMomentumParams",
    "TrueMomentumScore",
    "TrueMomentumScoreParams",
]
