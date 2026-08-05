"""Clean-room Simpler Trading-derived indicator layer (PR-Rotation-Instruments).

Built directly from the staged ground truth in
``docs/indicators/originals/ORIGINALS_simplertrading.md`` (operator uploads
2026-06-04, READ-ONLY, batch declared FINAL) on top of the shared causal
primitives (:mod:`optionsr.indicators.tos._primitives`,
:mod:`optionsr.indicators.tsp._common`), mirroring the ``tsp`` package pattern.
Every OHLCV bar indicator is causal — enforced forever by
``tests/indicators/st/test_truncation_invariance.py`` (BLOCKING, with a
planted-look-ahead self-test).

Currently landed: :class:`RvolByTime` (§7, the unnamed RVOL-by-time upload).
The remaining Lead-prompt components (SqueezeRotation, TrendRotation,
TrendSpark, ProfitZones, LayupChannels, HtfKeltner) are QUEUED, not built —
:data:`ALL_ST_INDICATORS` grows as each lands.

Binding scope guard (PR-Rotation-Instruments Lead prompt, verbatim)
-------------------------------------------------------------------
Study 2 (``ZERO_DTE_CONFLUENCE_STUDY_RESULTS_2026-06-05.md``) FAILED the
MTF-vote hypothesis family 0/320. Therefore:

- These components are **NOT entry signals** and **MUST NOT** be added to any
  study grid, sweep, or trigger table without a fresh operator-approved
  pre-registration.
- Their sanctioned uses are exactly two: (a) **candidate meta-label FEATURES**
  for the upcoming LOCK-017 two-tier study (entry stream fixed elsewhere;
  features declared in that study's own prereg), and (b) **display instruments**
  (dashboard/TOS context).
"""

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.st.rvol_by_time import RvolByTime, RvolByTimeParams

# The clean-room `st` OHLCV bar indicators (causal; truncation-suite members).
ALL_ST_INDICATORS: tuple[type[Indicator], ...] = (RvolByTime,)

__all__ = [
    "ALL_ST_INDICATORS",
    "Indicator",
    "IndicatorResult",
    "RvolByTime",
    "RvolByTimeParams",
]
