"""Tests that the loop's gate routing goes through lib/afml/gates.py (LOCK-030 D3).

The loop never recomputes metrics; evaluate_gate routes a CampaignResult into the
canonical four-metric Stage-B gate AND the disjoint-OOS delta-1 confirmatory
verdict, and ADVANCEs only when BOTH clear.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

from optionsr.agents.research.gate import SHIP_THRESHOLDS, evaluate_gate
from optionsr.agents.research.types import CampaignResult
from optionsr.lib.afml.gates import SHIP_AUC_MIN, SHIP_DSR_MIN

_START = datetime(2023, 1, 2, tzinfo=UTC)


def _times(n: int) -> list[datetime]:
    return [_START + timedelta(days=i) for i in range(n)]


def _strong_edge(n: int = 240) -> CampaignResult:
    # A clean monotone edge: edges in [0.05, 0.95]; net pnl tracks (edge-0.4),
    # so positive mean, low variance, edges predict sign -> high AUC/IC/Sharpe.
    edges = [0.05 + 0.9 * (i / (n - 1)) for i in range(n)]
    net = [0.04 * (e - 0.4) for e in edges]
    oos = [0.012 + 0.001 * math.sin(i) for i in range(n)]  # positive, low-variance OOS
    return CampaignResult(
        hypothesis_id="H",
        sleeve_id="A",
        correlation_id="C",
        artifact_uri="s3://a",
        n_study=1,
        net_pnls=net,
        edges=edges,
        event_times=_times(n),
        oos_net_stopfill=oos,
        oos_event_times=_times(n),
        binom_p=0.0001,
    )


def _no_edge(n: int = 240) -> CampaignResult:
    edges = [0.5 + 0.4 * math.sin(i) for i in range(n)]
    net = [0.01 * math.cos(i * 1.7) for i in range(n)]  # ~zero mean, uncorrelated
    return CampaignResult(
        hypothesis_id="H",
        sleeve_id="A",
        correlation_id="C",
        artifact_uri="s3://a",
        n_study=1,
        net_pnls=net,
        edges=edges,
        event_times=_times(n),
        oos_net_stopfill=net,
        oos_event_times=_times(n),
        binom_p=0.9,
    )


def test_strong_edge_advances() -> None:
    out = evaluate_gate(_strong_edge())
    assert out.verdict == "ADVANCE"
    assert out.advanced is True
    assert out.stage_b_verdict == "ADVANCE"
    assert out.delta1_verdict == "SURVIVE"
    # metrics actually cleared the named thresholds (sanity on the routing)
    assert out.metrics["auc"] >= SHIP_AUC_MIN
    assert out.metrics["dsr"] > SHIP_DSR_MIN


def test_no_edge_does_not_advance() -> None:
    out = evaluate_gate(_no_edge())
    assert out.advanced is False
    assert out.verdict in ("FAIL", "UNDERPOWERED")


def test_advance_requires_both_gates() -> None:
    # Strong in-sample edge but a failing OOS (binom not significant, flat OOS)
    # must NOT advance: the disjoint-OOS confirmation is mandatory (#113).
    camp = _strong_edge()
    # zero-mean OOS with real variance + an insignificant binomial -> delta-1
    # cannot SURVIVE even though the in-sample Stage-B gate is strong.
    flat_oos = [0.002 * math.cos(i * 1.3) for i in range(240)]
    broken_oos = CampaignResult(**{**camp.__dict__, "oos_net_stopfill": flat_oos, "binom_p": 0.9})
    out = evaluate_gate(broken_oos)
    assert out.advanced is False
    assert out.delta1_verdict != "SURVIVE"


def test_thresholds_come_from_lib_afml() -> None:
    # The ship thresholds are imported from lib/afml, never hand-rolled here.
    assert SHIP_THRESHOLDS["auc_min"] == SHIP_AUC_MIN
    assert SHIP_THRESHOLDS["dsr_min"] == SHIP_DSR_MIN
