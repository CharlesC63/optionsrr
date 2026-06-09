"""Board-critique wrapper for the quant memo (PR-REPORT-UPGRADE-036).

The three-Opus Board is consulted on **every** cycle now (not only on a gate
ADVANCE), so the auditor / tester / risk lenses sharpen FAIL / UNDERPOWERED /
BLOCKED memos too. This module is a thin orienting wrapper: it computes a framing
hint from the outcome bucket, builds a context that carries the gate verdict +
empirics summary, and calls ``board.run_board`` **verbatim** -- it never
reimplements Board logic, and the Board stays veto-only (it can BLOCK but can
never overturn a deterministic gate FAIL, LOCK-030 D3).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from optionsr.agents.research.board import run_board
from optionsr.agents.research.memo.empirics import EmpiricalSummary
from optionsr.agents.research.protocols import BoardReviewer
from optionsr.agents.research.types import BoardOutcome, CampaignResult, GateOutcome, Hypothesis

__all__ = ["CritiqueBundle", "framing_for", "run_critique"]

_FRAMING_TEXT: dict[str, str] = {
    "gate-advance": (
        "This edge CLEARED the deterministic four-metric gate (an ADVANCE survivor). "
        "Review AFML methodology, the recompute, and risk before paper advancement."
    ),
    "gate-fail": (
        "This edge FAILED the deterministic gate. The gate verdict is BINDING and you "
        "cannot overturn a FAIL -- sharpen WHY it failed and whether the mechanism is salvageable."
    ),
    "underpowered": (
        "This edge was UNDERPOWERED (too few events for the gate to rule). Assess whether "
        "more data is warranted or the mechanism is too thin to ever power."
    ),
    "blocked": (
        "This edge was BLOCKED on data/engine: no historical test ran. Review the mechanism's "
        "soundness and whether the missing data/engine is the only obstacle."
    ),
}


@dataclass(frozen=True)
class CritiqueBundle:
    """The Board outcome for this cycle plus the framing that oriented it.

    ``board`` is None only when the Board genuinely cannot run (no reviewers).
    """

    board: BoardOutcome | None
    framing: str  # "gate-advance" | "gate-fail" | "underpowered" | "blocked"


def framing_for(campaign: CampaignResult | None, gate: GateOutcome | None) -> str:
    """Map the outcome bucket to a framing hint."""
    if campaign is None or campaign.status != "ok" or gate is None:
        return "blocked"
    verdict = gate.verdict.upper()
    if verdict == "ADVANCE":
        return "gate-advance"
    if verdict == "UNDERPOWERED":
        return "underpowered"
    return "gate-fail"  # FAIL (and any non-advance verdict) is framed as a fail


def _context(
    *,
    hypothesis: Hypothesis,
    campaign: CampaignResult | None,
    gate: GateOutcome | None,
    empirics: EmpiricalSummary | None,
    framing: str,
) -> str:
    parts = [
        f"Framing: {framing}",
        _FRAMING_TEXT[framing],
        "",
        f"Edge: {hypothesis.edge_id} (sleeve {hypothesis.sleeve_id}).",
        f"Mechanism:\n{hypothesis.mechanism}",
    ]
    if gate is not None:
        metrics = ", ".join(f"{k}={v:.4f}" for k, v in sorted(gate.metrics.items()))
        parts.append(
            f"\nDeterministic gate: {gate.verdict} (advanced={gate.advanced}); metrics: {metrics}"
        )
    if campaign is not None and campaign.status != "ok":
        parts.append(f"\nBlocked: {campaign.blocked_reason or campaign.status}")
    if empirics is not None:
        dist = empirics.pnl_distribution
        lo, point, hi = empirics.sharpe_bootstrap_ci
        parts.append(
            f"\nEmpirics: mean PnL {dist.get('mean', 0.0):.4f}, "
            f"Sharpe {point:.3f} (95% CI {lo:.3f}..{hi:.3f}), "
            f"max drawdown {empirics.drawdown.get('max_dd', 0.0):.4f}."
        )
    parts.append(
        "\nReturn VERDICT: PASS only if AFML methodology, the recompute, and risk all clear. "
        "You may BLOCK but cannot override the deterministic gate."
    )
    return "\n".join(parts)


def run_critique(
    *,
    hypothesis: Hypothesis,
    campaign: CampaignResult | None,
    gate: GateOutcome | None,
    empirics: EmpiricalSummary | None,
    reviewers: Mapping[str, BoardReviewer],
) -> CritiqueBundle:
    """Run the Board with an outcome-framed context. Reuses ``board.run_board``.

    Returns ``board=None`` only when no reviewers are supplied (the Board cannot
    run); otherwise the framing only orients the reviewers -- they still write
    independent verdicts and the deterministic gate stays binding.
    """
    framing = framing_for(campaign, gate)
    if not reviewers:
        return CritiqueBundle(board=None, framing=framing)
    context = _context(
        hypothesis=hypothesis,
        campaign=campaign,
        gate=gate,
        empirics=empirics,
        framing=framing,
    )
    board = run_board(reviewers, context=context)
    return CritiqueBundle(board=board, framing=framing)
