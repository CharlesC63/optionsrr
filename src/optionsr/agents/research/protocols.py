"""Injectable seams for the autonomous research loop (LOCK-030).

The loop depends on these Protocols, never on concrete LLM/engine classes, so:
- production injects Claude-backed agents + the real campaign engine;
- hermetic CI injects deterministic stubs (no network, no SDK, no key).

This is what lets the binding safety properties be tested without ever calling
Claude or placing an order.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from optionsr.agents.research.types import (
    BoardVerdict,
    CampaignResult,
    Hypothesis,
)


class HypothesisAgent(Protocol):
    """Drafts the next hypothesis from the charter backlog.

    Returns ``None`` when no admissible hypothesis exists (e.g. the proposal has
    no mechanism statement -> skip; the charter rule). Zero trading authority.
    """

    def propose(
        self,
        *,
        backlog: Sequence[str],
        cemetery_signal_ids: Sequence[str],
    ) -> Hypothesis | None: ...


class CampaignRunner(Protocol):
    """Runs a campaign for a hypothesis on the existing sims/strategy engines.

    ``regime_conditioning`` is False unless the regime verdict is GREEN
    (LOCK-030 D5): the loop stays regime-agnostic until then.
    """

    def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult: ...


class BoardReviewer(Protocol):
    """One Group C Opus reviewer (role in {auditor, tester, risk}).

    Produces a verdict from an independent, read-only review. May BLOCK (veto)
    but can never turn a deterministic gate FAIL into a pass (LOCK-030 D3).
    """

    def review(self, *, role: str, context: str) -> BoardVerdict: ...
