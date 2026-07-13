"""P1.5 six-dimension institutional AFML data audit (GATE 4 prerequisite).

Hermetic dimension engines over injectable seams (:class:`~.types.AuditContext`);
the live wiring lives ONLY in ``scripts/audit_research_lake.py``. Import is
credential-free by construction.
"""

from optionsr.data.audit.types import (
    EXCEPTION_COLUMNS,
    AuditContext,
    AuditRun,
    CheckResult,
    DimensionResult,
    Threshold,
    empty_exceptions,
    exceptions_frame,
    render_markdown,
    to_json,
)

__all__ = [
    "EXCEPTION_COLUMNS",
    "AuditContext",
    "AuditRun",
    "CheckResult",
    "DimensionResult",
    "Threshold",
    "empty_exceptions",
    "exceptions_frame",
    "render_markdown",
    "to_json",
]
