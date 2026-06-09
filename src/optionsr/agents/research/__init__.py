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
    parse_board_verdict,
    run_board,
    write_auto_promotion_record,
)
from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.controls import AnomalyMonitor, SafetyControls
from optionsr.agents.research.edge_backlog import (
    EDGE_SPECS,
    EdgeSpec,
    load_edge_ids,
    seed_edge_ids,
    spec_for,
)
from optionsr.agents.research.gate import evaluate_gate
from optionsr.agents.research.hypothesis import (
    ClaudeHypothesisAgent,
    next_candidate_edge,
    spec_to_params,
)
from optionsr.agents.research.loop import LoopConfig, run_cycle, run_loop
from optionsr.agents.research.memo import (
    CritiqueBundle,
    EmpiricalSummary,
    LiteratureAgent,
    LiteratureNote,
    compose_memo,
    compute_empirics,
    run_critique,
    write_charts,
)
from optionsr.agents.research.protocols import BoardReviewer, CampaignRunner, HypothesisAgent
from optionsr.agents.research.reports import edge_report_path, write_edge_report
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
    "EDGE_SPECS",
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
    "CritiqueBundle",
    "CycleOutcome",
    "EdgeCampaignRunner",
    "EdgeSpec",
    "EmpiricalSummary",
    "GateOutcome",
    "Hypothesis",
    "HypothesisAgent",
    "LiteratureAgent",
    "LiteratureNote",
    "LoopConfig",
    "SafetyControls",
    "compose_memo",
    "compute_empirics",
    "edge_report_path",
    "evaluate_gate",
    "load_edge_ids",
    "next_candidate_edge",
    "parse_board_verdict",
    "resolve_anthropic_key",
    "run_board",
    "run_critique",
    "run_cycle",
    "run_loop",
    "seed_edge_ids",
    "spec_for",
    "spec_to_params",
    "write_auto_promotion_record",
    "write_charts",
    "write_edge_report",
]
