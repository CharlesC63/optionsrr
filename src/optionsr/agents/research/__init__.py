"""Autonomous research loop (LOCK-030).

Research -> prereg -> campaign -> deterministic four-metric advancement gate ->
unanimous three-Opus Board sign-off -> self-promote to ``current_paper`` (paper
ONLY; live capital is human-gated). The deterministic gate is the binding
pass/fail; the LLM Board agents are veto-only. The scheduler ships DISABLED.
"""

from __future__ import annotations

from optionsr.agents.research.auth import AnthropicAuthError, resolve_anthropic_key
from optionsr.agents.research.board import (
    ClaudeBoardReviewer,
    run_board,
    write_auto_promotion_record,
)
from optionsr.agents.research.controls import AnomalyMonitor, SafetyControls
from optionsr.agents.research.gate import evaluate_gate
from optionsr.agents.research.hypothesis import ClaudeHypothesisAgent
from optionsr.agents.research.loop import LoopConfig, run_cycle, run_loop
from optionsr.agents.research.protocols import BoardReviewer, CampaignRunner, HypothesisAgent
from optionsr.agents.research.types import (
    BoardOutcome,
    BoardVerdict,
    CampaignCell,
    CampaignResult,
    CycleOutcome,
    GateOutcome,
    Hypothesis,
)

__all__ = [
    "AnomalyMonitor",
    "AnthropicAuthError",
    "BoardOutcome",
    "BoardReviewer",
    "BoardVerdict",
    "CampaignCell",
    "CampaignResult",
    "CampaignRunner",
    "ClaudeBoardReviewer",
    "ClaudeHypothesisAgent",
    "CycleOutcome",
    "GateOutcome",
    "Hypothesis",
    "HypothesisAgent",
    "LoopConfig",
    "SafetyControls",
    "evaluate_gate",
    "resolve_anthropic_key",
    "run_board",
    "run_cycle",
    "run_loop",
    "write_auto_promotion_record",
]
