"""Monitor Agent — drift detection and runtime-health emission.

This scaffold lands the canonical class shape and per-bar hook signature
so consumers (LOCK-006 §3 soft-fail emission in PR-P.2.6) can attach
emission logic without re-litigating the surface.

Drift-detection logic (CUSUM / Page-Hinkley / SPRT per manual §390) is
NOT implemented in this PR; the ``on_paper_trade_bar`` hook is currently
a no-op placeholder.

Cross-group references:
    - LOCK-001: three-group invariants (Lead-Runtime allow-list).
    - LOCK-002: registry read-only; Monitor Agent does not read the registry
                in this scaffold PR — that wiring lands in PR-P.2.6.
    - LOCK-007: one-way import chain. This module imports from ``lib/`` only;
                no lateral imports from ``sleeves/``, ``signals/``,
                ``indicators/``, or ``validation/``.

``BarEvent`` is defined locally as a Protocol. If a sibling agent needs the
same shape, promote it to ``optionsr.contracts.BarEvent`` (LOCK-003) in a
Lead-Platform PR.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable

logger = logging.getLogger(__name__)


@runtime_checkable
class BarEvent(Protocol):
    """Per-bar event from the paper-trade runtime.

    Defined locally as a ``@runtime_checkable`` Protocol so consumers in
    ``agents/`` can use ``isinstance`` checks without cross-guild contract
    churn. If a sibling agent needs the same shape, promote to
    ``optionsr.contracts.BarEvent`` (LOCK-003) in a Lead-Platform PR.
    """

    @property
    def timestamp(self) -> datetime: ...


@dataclass(frozen=True)
class _MinimalBar:
    """Minimal BarEvent implementation for tests and early consumers.

    Production runtime should construct a richer event from the broker /
    LangGraph layer; this stub gives the Monitor Agent a concrete callable
    target for offline testing.
    """

    timestamp: datetime


class MonitorAgent:
    """Runtime monitor for drift detection and structured-event emission.

    Per-bar entry point: ``on_paper_trade_bar(bar)``. The default implementation
    is a no-op placeholder; PR-P.2.6 extends this with LOCK-006 §3 soft-fail
    emission logic.

    Subclasses may override ``on_paper_trade_bar`` to inject additional
    monitoring behaviour without modifying this base class.
    """

    def __init__(self) -> None:
        self._logger = logger  # subclasses may override for testing

    def on_paper_trade_bar(self, bar: BarEvent) -> None:
        """Default no-op. PR-P.2.6 extends this with LOCK-006 §3 emission."""
        return None
