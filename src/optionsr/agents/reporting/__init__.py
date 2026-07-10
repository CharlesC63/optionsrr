"""Reporting Agent (LOCK-029 amendment 001 §A9) — deterministic markdown writers.

Four artifact templates are chartered by §A9 (A1 pre-paper, A2 pre-live,
B1 daily ops, B2 weekly ops). A1 lands first per the §A11 build sequence —
it gates the first paper promotion. No LLM in any report generation path.

NOT under ``agents/broker/``: reporting spans research-side (A1) and
live-side (A2/B1/B2) evidence, so it is a sibling package.
"""

from __future__ import annotations

from optionsr.agents.reporting.a1_pre_paper import (
    HASH_LINE_PREFIX,
    HASH_UNAVAILABLE,
    a1_from_cycle,
    a1_report_path,
    write_a1_report,
)

__all__ = [
    "HASH_LINE_PREFIX",
    "HASH_UNAVAILABLE",
    "a1_from_cycle",
    "a1_report_path",
    "write_a1_report",
]
