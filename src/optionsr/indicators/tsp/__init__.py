"""Clean-room TrendSpider-derived indicator layer (PR-TrendSpider-Indicators).

The instrument substrate for the discretionary SPX 0DTE track, built directly
from the staged ground truth in
``docs/indicators/originals/ORIGINALS_trendspider.md`` (operator upload
2026-06-04, READ-ONLY) on top of the shared causal primitives in
:mod:`optionsr.indicators.tsp._common` (and reusing
:mod:`optionsr.indicators.tos._primitives` for ATR/EMA/SMA). Every OHLCV bar
indicator is causal — enforced forever by
``tests/indicators/tsp/test_truncation_invariance.py``.

Two component families live here:

* **OHLCV bar indicators** (``compute(df) -> IndicatorResult`` over an OHLCV
  frame): MAEC, Turtle, KDE Support & Resistance, Gann Swing, Harmonic Patterns,
  Chande Adaptive Donchian, MA Lines, Daily Pivots. These are the members of
  :data:`ALL_TSP_INDICATORS` and run through the OHLCV truncation suite.
* **Data-display components** (:class:`FlowPanel`, :class:`DarkPoolLevels`): they
  consume a normalised flow / dark-pool-print frame plus an ``as_of`` cutoff
  rather than an OHLCV bar frame, so they are intentionally *not* in
  ``ALL_TSP_INDICATORS``. Their causality guarantee is an **as-of-invariance**
  test (output at ``as_of`` ``T`` uses only rows timestamped ``<= T``) rather than
  OHLCV truncation. This split is a documented design decision (see the catalog +
  the decision record ``optionsr_logs/decisions/TRENDSPIDER_INDICATORS_2026-06-04.md``),
  not a silent omission.

Group C TrendPulse / DAFE black boxes (ExtremeEdge Pro, AdaptiveTrend,
PullbackPro, ZoneCast-Base, GRM, SGE-A2C, TOF) are **EXCLUDED** — no formula,
not testable, not portable; see the decision record. No pseudo-rebuilds.
"""

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tsp.chande_adaptive_donchian import (
    ChandeAdaptiveDonchian,
    ChandeDonchianParams,
)
from optionsr.indicators.tsp.daily_pivots import DailyPivots, DailyPivotsParams
from optionsr.indicators.tsp.dark_pool_levels import DarkPoolLevels, DarkPoolParams
from optionsr.indicators.tsp.flow_panel import FlowPanel, FlowPanelParams
from optionsr.indicators.tsp.gann_swing import GannSwing, GannSwingParams
from optionsr.indicators.tsp.harmonic_patterns import HarmonicParams, HarmonicPatterns
from optionsr.indicators.tsp.kde_support_resistance import KdeSrParams, KdeSupportResistance
from optionsr.indicators.tsp.ma_lines import MaLines, MaLinesParams
from optionsr.indicators.tsp.maec import Maec, MaecParams
from optionsr.indicators.tsp.turtle import Turtle, TurtleParams

# The 8 clean-room OHLCV bar indicators (causal; truncation-suite members).
# FlowPanel / DarkPoolLevels are data-display components (normalised flow / print
# frame + as_of) and are deliberately NOT here — they carry an as-of-invariance
# guarantee instead of OHLCV truncation. See the module docstring + decision record.
ALL_TSP_INDICATORS: tuple[type[Indicator], ...] = (
    Maec,
    Turtle,
    KdeSupportResistance,
    GannSwing,
    HarmonicPatterns,
    ChandeAdaptiveDonchian,
    MaLines,
    DailyPivots,
)

__all__ = [
    "ALL_TSP_INDICATORS",
    "ChandeAdaptiveDonchian",
    "ChandeDonchianParams",
    "DailyPivots",
    "DailyPivotsParams",
    "DarkPoolLevels",
    "DarkPoolParams",
    "FlowPanel",
    "FlowPanelParams",
    "GannSwing",
    "GannSwingParams",
    "HarmonicParams",
    "HarmonicPatterns",
    "Indicator",
    "IndicatorResult",
    "KdeSrParams",
    "KdeSupportResistance",
    "MaLines",
    "MaLinesParams",
    "Maec",
    "MaecParams",
    "Turtle",
    "TurtleParams",
]
