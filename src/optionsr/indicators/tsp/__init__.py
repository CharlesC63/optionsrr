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
* **Data-display components** (``FlowPanel``, ``DarkPoolLevels``): they consume a
  normalised flow / dark-pool-print frame plus an ``as_of`` cutoff rather than an
  OHLCV bar frame, so they are intentionally *not* in ``ALL_TSP_INDICATORS``.
  Their causality guarantee is an **as-of-invariance** test (output at ``as_of``
  ``T`` uses only rows timestamped ``<= T``) rather than OHLCV truncation. This
  split is a documented design decision (see the catalog + decision record), not
  a silent omission.

Group C TrendPulse / DAFE black boxes (ExtremeEdge Pro, AdaptiveTrend,
PullbackPro, ZoneCast-Base, GRM, SGE-A2C, TOF) are **EXCLUDED** — no formula,
not testable, not portable; see the decision record. No pseudo-rebuilds.
"""

from optionsr.indicators._base import Indicator, IndicatorResult

# NOTE: indicator classes and ``ALL_TSP_INDICATORS`` are wired up at the
# integration step once every module has landed; kept minimal during the build
# so concurrent module work can import submodules directly without a
# half-populated package.

__all__ = [
    "Indicator",
    "IndicatorResult",
]
