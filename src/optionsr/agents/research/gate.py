"""Deterministic advancement-gate routing for the loop (LOCK-030 D3).

This is the BINDING pass/fail. It routes a ``CampaignResult`` into the single
canonical gate helper ``optionsr.lib.afml.gates`` and NOTHING ELSE -- no module
outside ``lib/afml/`` may hand-roll an advancement verdict, and no gate literal
(0.95 / 0.04 / 0.55 / 1.0) is ever written here (LOCK-027 §7). A survivor must
clear BOTH the four-metric Stage-B gate (ADVANCE) AND the mandatory disjoint-OOS
delta-1 confirmatory verdict (SURVIVE) -- the #113 lesson.
"""

from __future__ import annotations

from optionsr.agents.research.types import CampaignResult, GateOutcome
from optionsr.lib.afml.gates import (
    SHIP_AUC_MIN,
    SHIP_DSR_MIN,
    SHIP_PATH_IC_MIN,
    SHIP_SHARPE_MIN,
    delta1_oos_verdict,
    stage_b_gate,
)

__all__ = ["SHIP_THRESHOLDS", "evaluate_gate"]

# Named ship thresholds, imported from lib/afml (display/record only; never a
# hand-rolled comparison literal). Kept here so records and logs can cite them.
SHIP_THRESHOLDS = {
    "auc_min": SHIP_AUC_MIN,
    "path_ic_min": SHIP_PATH_IC_MIN,
    "dsr_min": SHIP_DSR_MIN,
    "sharpe_min": SHIP_SHARPE_MIN,
}


def evaluate_gate(campaign: CampaignResult) -> GateOutcome:
    """Route a campaign through the canonical four-metric + disjoint-OOS gates.

    Returns a ``GateOutcome`` whose ``advanced`` flag is the only thing that lets
    a survivor proceed to the Board. ``advanced`` is True iff the Stage-B gate
    ADVANCEs and the delta-1 OOS verdict SURVIVEs.
    """
    stage_b = stage_b_gate(
        net_pnls=campaign.net_pnls,
        edges=campaign.edges,
        event_times=campaign.event_times,
        n_study=campaign.n_study,
        # R9(a) STAGED, INACTIVE (LOCK-035 amendment 002 D4). PLUMBING ONLY: the
        # arrays AND their unit tags are carried verbatim off the campaign. This
        # router never synthesizes a tag -- a populator that supplies an array
        # without tagging it must fail CLOSED inside
        # ``lib.afml.dsr.assert_trial_sharpe_units``, not be blessed here. All
        # None today (nothing populates them) -> byte-identical to pre-R9(a).
        # No gate literal, comparison, or constant is introduced (LOCK-027 §7).
        trial_sharpes=campaign.trial_sharpes,
        trial_sharpes_units=campaign.trial_sharpes_units,
        trial_sharpes_periods_per_year=campaign.trial_sharpes_periods_per_year,
    )
    delta1 = delta1_oos_verdict(
        net_stopfill=campaign.oos_net_stopfill,
        binom_p=campaign.binom_p,
        event_times=campaign.oos_event_times,
        n_trials=campaign.n_study,
        # Leg-matched pool; the unit contract is identical for both legs.
        trial_sharpes=campaign.oos_trial_sharpes,
        trial_sharpes_units=campaign.trial_sharpes_units,
        trial_sharpes_periods_per_year=campaign.trial_sharpes_periods_per_year,
    )

    underpowered = stage_b.underpowered or delta1.underpowered
    advanced = stage_b.verdict == "ADVANCE" and delta1.verdict == "SURVIVE"

    if advanced:
        verdict = "ADVANCE"
        reason = "four-metric Stage-B ADVANCE + disjoint-OOS delta-1 SURVIVE"
    elif underpowered and stage_b.verdict != "FAIL" and delta1.verdict != "FAIL":
        verdict = "UNDERPOWERED"
        reason = "n_events < minBTL (no FAIL, no cemetery row) per LOCK-027"
    else:
        verdict = "FAIL"
        reason = f"stage_b={stage_b.verdict}, delta1={delta1.verdict}"

    metrics = {
        "auc": stage_b.auc,
        "path_ic": stage_b.path_ic,
        "dsr": stage_b.dsr,
        "net_sharpe": stage_b.net_sharpe,
        "n_events": float(stage_b.n_events),
        "min_btl_events": stage_b.min_btl_events,
        "oos_net_sharpe": delta1.net_sharpe,
        "oos_dsr": delta1.dsr,
        "oos_hit_rate": delta1.hit_rate,
    }

    return GateOutcome(
        verdict=verdict,
        advanced=advanced,
        underpowered=underpowered,
        stage_b_verdict=stage_b.verdict,
        delta1_verdict=delta1.verdict,
        metrics=metrics,
        reason=reason,
    )
