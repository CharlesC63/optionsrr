"""Quant-grade research memo layers (PR-REPORT-UPGRADE-036).

Literature (Claude Sonnet) + empirics (numpy/pandas) + charts (matplotlib, Agg) +
critique (the three-Opus Board, framed) -> composed markdown memo. Each layer is
optional: the composer renders an honest "not requested / not computed" line when
a layer's input is absent (never a fabricated value).
"""

from __future__ import annotations

from optionsr.agents.research.memo.charts import CHART_NAMES, write_charts
from optionsr.agents.research.memo.composer import compose_memo
from optionsr.agents.research.memo.critique import CritiqueBundle, framing_for, run_critique
from optionsr.agents.research.memo.empirics import EmpiricalSummary, compute_empirics
from optionsr.agents.research.memo.literature import (
    LiteratureAgent,
    LiteratureNote,
    parse_literature_note,
    weak_empty_note,
)

__all__ = [
    "CHART_NAMES",
    "CritiqueBundle",
    "EmpiricalSummary",
    "LiteratureAgent",
    "LiteratureNote",
    "compose_memo",
    "compute_empirics",
    "framing_for",
    "parse_literature_note",
    "run_critique",
    "weak_empty_note",
    "write_charts",
]
