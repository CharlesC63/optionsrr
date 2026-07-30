"""Tests that the loop's gate routing goes through lib/afml/gates.py (LOCK-030 D3).

The loop never recomputes metrics; evaluate_gate routes a CampaignResult into the
canonical four-metric Stage-B gate AND the disjoint-OOS delta-1 confirmatory
verdict, and ADVANCEs only when BOTH clear.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

import pytest

from optionsr.agents.research.gate import SHIP_THRESHOLDS, evaluate_gate
from optionsr.agents.research.types import CampaignResult
from optionsr.lib.afml.gates import (
    DEFAULT_H_MAX_TRADING_DAYS,
    SHIP_AUC_MIN,
    SHIP_DSR_MIN,
)

_START = datetime(2023, 1, 2, tzinfo=UTC)


def _times(n: int) -> list[datetime]:
    return [_START + timedelta(days=i) for i in range(n)]


def _strong_edge(n: int = 240) -> CampaignResult:
    # A clean monotone edge: edges in [0.05, 0.95]; net pnl tracks (edge-0.2),
    # so positive mean, low variance, edges predict sign -> high AUC/IC/Sharpe.
    #
    # RE-CUT under STAGED LOCK-027 amendment 003 (was ``edge - 0.4``). The
    # correctly sized DSR leg prices one year of a HAC-Sharpe-1.23 ramp at
    # ~Phi(1.0) = 0.84 < SHIP_DSR_MIN — the one-year window's information
    # floor, not a defect — so a fixture that must represent a PROMOTABLE edge
    # needs a true mean above that floor. Raising the offset raises the true
    # per-event mean (HAC net Sharpe 1.2347 -> 3.7040, stage-B DSR 0.8404 ->
    # 0.9986) while leaving the dependence structure, the edge ordering
    # (AUC/path-IC 1.0) and every minBTL input byte-identical. The old offset's
    # numbers survive as the amendment-003 record's §5 fixture-finding.
    edges = [0.05 + 0.9 * (i / (n - 1)) for i in range(n)]
    net = [0.04 * (e - 0.2) for e in edges]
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


# --- D1.3 / D1.5 plumbing (STAGED LOCK-027 amendment 001) --------------------


def test_h_max_is_forwarded_to_both_legs_and_never_invented_here() -> None:
    """The router carries the campaign's PRE-REGISTERED horizon verbatim.

    ``h_max=None`` means the campaign declared none, and the gate — not this
    router — supplies the published default. Declaring a value must reach BOTH
    legs, because one hypothesis has one hold.
    """
    undeclared = evaluate_gate(_strong_edge())
    assert undeclared.metrics["h_max"] == float(DEFAULT_H_MAX_TRADING_DAYS)
    assert undeclared.metrics["hac_lag"] == 2.0 * DEFAULT_H_MAX_TRADING_DAYS
    assert undeclared.metrics["h_max_declared"] == 0.0

    camp = _strong_edge()
    declared = evaluate_gate(CampaignResult(**{**camp.__dict__, "h_max": 5}))
    assert declared.metrics["h_max"] == 5.0
    assert declared.metrics["hac_lag"] == 10.0
    assert declared.metrics["h_max_declared"] == 1.0
    # Both legs moved, not just Stage-B.
    assert declared.metrics["net_sharpe"] != undeclared.metrics["net_sharpe"]
    assert declared.metrics["oos_net_sharpe"] != undeclared.metrics["oos_net_sharpe"]


def test_the_size_diagnostics_reach_the_record_for_both_legs() -> None:
    """D1.5 publication duty: the record must let a reader see how much of the
    reported edge was concurrency, on the discovery leg AND the OOS leg."""
    out = evaluate_gate(_strong_edge())
    for key in (
        "h_max",
        "hac_lag",
        "h_max_declared",
        "n_trade_dates",
        "calendar_aggregated",
        "sharpe_naive_events",
        "concurrency_ratio",
        "oos_n_trade_dates",
        "oos_calendar_aggregated",
        "oos_sharpe_naive_events",
        "oos_concurrency_ratio",
    ):
        assert key in out.metrics, key
        assert isinstance(out.metrics[key], float), key
    assert out.metrics["n_trade_dates"] == 240.0
    assert out.metrics["calendar_aggregated"] == 1.0
    assert out.metrics["concurrency_ratio"] == pytest.approx(
        out.metrics["sharpe_naive_events"] / out.metrics["net_sharpe"], rel=1e-9
    )


def test_concurrency_is_priced_end_to_end_through_the_router() -> None:
    """The same 240 sessions, split into 20 correlated legs each, no longer
    reads as a sqrt(20)-times-better campaign once it reaches ``evaluate_gate``."""
    base = _strong_edge()
    one = evaluate_gate(base)

    n = 240
    split = CampaignResult(
        **{
            **base.__dict__,
            "net_pnls": [v / 20.0 for v in base.net_pnls for _ in range(20)],
            "edges": [e for e in base.edges for _ in range(20)],
            "event_times": [t for t in base.event_times for _ in range(20)],
            "oos_net_stopfill": [v / 20.0 for v in base.oos_net_stopfill for _ in range(20)],
            "oos_event_times": [t for t in base.oos_event_times for _ in range(20)],
        }
    )
    many = evaluate_gate(split)

    assert many.metrics["n_events"] == float(n * 20)
    assert many.metrics["n_trade_dates"] == float(n)
    # D1: the honest Sharpe is unmoved by how the day's P&L was sliced.
    assert many.metrics["net_sharpe"] == pytest.approx(one.metrics["net_sharpe"], rel=1e-9)
    assert many.metrics["oos_net_sharpe"] == pytest.approx(one.metrics["oos_net_sharpe"], rel=1e-9)
    # The pre-D1 reading is the thing that moved, by sqrt(20).
    assert many.metrics["sharpe_naive_events"] / one.metrics["sharpe_naive_events"] == (
        pytest.approx(math.sqrt(20.0), rel=3e-3)
    )
