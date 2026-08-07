"""Hermetic end-to-end Weekly-Wires campaign on fixture bars (PR-SYS-WIRES-046).

The REAL pre-registered spec (sleeves/H2/weekly_wires/spec.yaml — a
threshold GRID [50..70] from day one, PR-GATE-GRID-045) drives the REAL
score function over a deterministic trending fixture through the campaign
runner's ``system:`` dataset path: every grid cell builds its own trigger
series, the LOCK-031 dedup collapses deliberately-duplicated score rows to
one event per (ticker, trade_date) in every cell, a stub put-credit-vertical
sim prices them, BH-FDR runs across the family's discovery legs (the stub
binomial p of 0.5 yields NO survivor, so the family's BEST-SAMPLED cell —
thr 50, the loosest — is the gate-series representative with binom_p = 1.0),
and the raw series feed ``evaluate_gate`` — which disposes (the short
fixture windows are honestly UNDERPOWERED; the runner computes no
advancement verdict).

The fixture is a plain deterministic uptrend: weekly QuantPivots L1/L2 sit
at the average weekly dip BY CONSTRUCTION of the level statistics, so level
tests recur every week with a falling touch ordinal across the week — high
scores early in the week (first/second test), decaying credit after. The
monthly streams stay unpublished (24 fixture months < the 30-completed-
months warmup), exercising the weekly-only candidate path end to end.
"""

from __future__ import annotations

import datetime as dt
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.edge_backlog import spec_for
from optionsr.agents.research.gate import evaluate_gate
from optionsr.agents.research.types import Hypothesis
from optionsr.sleeves._spec import load_system_spec
from optionsr.sleeves.H2.weekly_wires.primary_model import score_frame

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/weekly_wires/spec.yaml"

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))

# Pinned by the deterministic fixture below: per-window event counts for the
# loosest (gate-representative) and tightest grid cells. Derived once from
# the fixture's real recursions; any drift here means the composition (or an
# input primitive) changed behavior.
# thr-50: every campaign day (the steady uptrend keeps each session's low
# within proximity of the weekly L1/L2 cluster, so even ordinal-exhausted
# days hold 30 trend + ~26 proximity). thr-70: exactly two days per ISO week
# — the week's first and second level tests (1.0/0.5 first_test credit).
_EXPECTED_N_THR50 = {"disc": 130, "oos": 130}
_EXPECTED_N_THR70 = {"disc": 52, "oos": 52}


def _trending_bars() -> pd.DataFrame:
    """Deterministic two-year uptrend (no RNG): 0.1/day, +/-0.5 daily range.

    Starts a full year before the discovery window so the weekly QuantPivots
    30-completed-weeks warmup finishes mid-2022 and every campaign day has
    published weekly levels.
    """
    idx = pd.date_range("2022-01-03", "2023-12-29", freq="B")
    n = len(idx)
    close = 100.0 + 0.1 * np.arange(n)
    return pd.DataFrame(
        {
            "trade_date": [d.date() for d in idx],
            "open": np.r_[close[0], close[:-1]],
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": 1e6,
        }
    )


_BARS = _trending_bars()


def _fixture_bars_loader(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
    """SPY carries the fixture bars; the other 21 universe tickers are a
    cache miss (empty frame) — the honest lake-only empty path."""
    if ticker != "SPY":
        return _BARS.iloc[0:0]
    mask = _BARS["trade_date"].map(lambda d: start <= d <= end)
    return _BARS[mask].reset_index(drop=True)


def _duplicating_system_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date):
    """The REAL score fn, with every row deliberately emitted TWICE.

    Score frames are one-row-per-day by construction; doubling them proves
    the runner's LOCK-031 dedup invariant holds on the system path too.
    """
    assert dataset == "system:weekly_wires"
    frame = score_frame(ticker, start=start, end=end, bars_loader=_fixture_bars_loader)
    return pd.concat([frame, frame], ignore_index=True)


def _stub_pcv_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    # Length-agnostic (grid cells at low thresholds price many more events
    # than the tight ones): cycle a fixed credit-spread-shaped pattern.
    pattern = [25.0, -10.0, 15.0, -5.0]
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [pattern[i % len(pattern)] for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def test_real_spec_real_score_runner_dedup_and_gate(tmp_path: Path) -> None:
    spec = load_system_spec(_SLEEVE_SPEC)
    backlog = spec_for("EDGE-15-weekly-wires-system")
    assert backlog is not None
    # The backlog entry IS the spec's contract (one prereg, two mirrors).
    assert backlog.trigger_threshold is None and spec.trigger_threshold is None
    assert backlog.trigger_threshold_grid == spec.trigger_threshold_grid
    assert spec.trigger_threshold_grid == (50.0, 55.0, 60.0, 65.0, 70.0)
    assert backlog.dataset == spec.dataset
    assert backlog.structure == spec.primary_structure
    assert set(backlog.universe) == set(spec.universe)
    # The etched delta/DTE policy rides the seed entry (SystemSpec carries no
    # DTE field) — the runner forwards it on the put_credit_vertical branch.
    # OPERATOR-RULED 2026-08-02 (PROGRESS SESSION-26 addenda 10/11): deck s71
    # template SELL D50 / BUY D30 in the 15-30 band, target 21 confirmed. The
    # prior 0.15/0.30 @ 10 [7, 14] pin encoded the falsified "deck intent".
    assert backlog.long_delta == 0.30
    assert backlog.short_delta == 0.50
    assert (backlog.target_dte, backlog.target_dte_low, backlog.target_dte_high) == (21, 15, 30)

    hypothesis = Hypothesis(
        hypothesis_id="H-WIRES-E2E",
        sleeve_id=spec.system_id,
        edge_id=backlog.edge_id,
        mechanism=backlog.mechanism,
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "title": backlog.title,
            "family": backlog.family,
            "readiness": backlog.readiness,
            "dataset": spec.dataset,
            "trigger_column": spec.trigger_column,
            "trigger_op": spec.trigger_op,
            "trigger_threshold": spec.trigger_threshold,
            "trigger_threshold_grid": spec.trigger_threshold_grid,
            "structure": spec.primary_structure,
            "universe": spec.universe,
        },
    )

    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: the seed entry is
        # policy-declared; inject a hermetic resolver (fixture bars exist
        # for SPY only, so {'SPY'} keeps the event surface identical).
        universe_resolver=lambda _d: {"SPY"},
        system_loader=_duplicating_system_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        pcv_sim=_stub_pcv_sim,
        binom_test=lambda _k, _n, _p: 0.5,
        artifact_dir=tmp_path / "artifacts",
    )
    result = runner.run(hypothesis, regime_conditioning=False)

    assert result.status == "ok"
    # Every grid cell counted (LOCK-031 D2): n_study = 5, the whole family
    # reported, exactly ONE bury-on-fail target (the gate-series cell).
    assert result.n_study == 5
    assert [c.cell_id for c in result.cells] == [
        f"EDGE-15-weekly-wires-system-thr{t:g}" for t in (50, 55, 60, 65, 70)
    ]
    assert [c.verdict for c in result.cells].count("FAIL") == 1

    # The stub binomial p (0.5) survives BH nowhere -> no selected cell; no
    # discovery significance is forwarded, and the gate representative is the
    # family's BEST-SAMPLED cell. The fixture's score floor (~55.9) makes the
    # thr-50 and thr-55 trigger sets IDENTICAL (130 events each), so this
    # also pins the tie-break: equal power resolves to the LARGER threshold —
    # thr 55, not thr 50.
    assert all(c.metrics["bh_fdr_pass"] == 0.0 for c in result.cells)
    assert all(c.metrics["selected"] == 0.0 for c in result.cells)
    assert result.binom_p == 1.0
    assert result.cells[1].verdict == "FAIL"
    assert result.cells[1].metrics["threshold"] == 55.0
    assert result.cells[0].verdict == "REPORTED"

    # The fixture's weekly level-test cadence pins the cell anatomy: the
    # loosest and tightest cells carry the derived event counts, dedup'd
    # (LOCK-031) from the doubled score rows.
    thr50, thr70 = result.cells[0], result.cells[-1]
    assert thr70.metrics["threshold"] == 70.0
    assert thr50.metrics["n_events_discovery"] == float(_EXPECTED_N_THR50["disc"])
    assert thr50.metrics["n_events_oos"] == float(_EXPECTED_N_THR50["oos"])
    assert thr70.metrics["n_events_discovery"] == float(_EXPECTED_N_THR70["disc"])
    assert thr70.metrics["n_events_oos"] == float(_EXPECTED_N_THR70["oos"])
    # Nesting under ">": every tighter cell prices a subset.
    assert thr70.metrics["n_events_discovery"] < thr50.metrics["n_events_discovery"]

    # The gate series is the thr-55 cell's: every fixture day whose REAL score
    # crosses 55, one event per (ticker, trade_date) despite the doubled rows.
    disc_scores = score_frame("SPY", start=_DISC[0], end=_DISC[1], bars_loader=_fixture_bars_loader)
    oos_scores = score_frame("SPY", start=_OOS[0], end=_OOS[1], bars_loader=_fixture_bars_loader)
    exp_disc = disc_scores.loc[disc_scores["system_score"] > 55.0].sort_values("trade_date")
    exp_oos = oos_scores.loc[oos_scores["system_score"] > 55.0].sort_values("trade_date")
    assert len(result.net_pnls) == len(exp_disc)
    assert len(result.oos_net_stopfill) == len(exp_oos)
    assert [t.date() for t in result.event_times] == list(exp_disc["trade_date"])
    assert [t.date() for t in result.oos_event_times] == list(exp_oos["trade_date"])

    # Edge magnitudes are |score - 55| of the crossing days, in date order.
    expected_edges = exp_disc["system_score"].sub(55.0).tolist()
    assert np.allclose(result.edges, expected_edges, atol=1e-12)

    # The deterministic gate disposes: the short fixture windows can never
    # span minBTL years, so the family is honestly UNDERPOWERED; the runner
    # computed no advancement verdict.
    gate = evaluate_gate(result)
    assert gate.verdict == "UNDERPOWERED"
    assert gate.advanced is False
    assert gate.metrics["n_events"] == float(len(exp_disc))
