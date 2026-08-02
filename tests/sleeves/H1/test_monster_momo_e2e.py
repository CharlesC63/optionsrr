"""Hermetic end-to-end Monster-MOMO campaign on fixture bars (sibling convention).

The REAL pre-registered spec (sleeves/H1/monster_momo/spec.yaml — SCALAR
threshold 1, op ">="; the score is the deck scan's indicator function)
drives the REAL score function over deterministic two-episode fixture bars
through the campaign runner's ``system:`` dataset path: the SINGLE-threshold
path builds one structural cell (n_study = 1, cell id ``<edge>-primary``),
the LOCK-031 dedup collapses deliberately-duplicated score rows to one event
per (ticker, trade_date), a stub debit-vertical sim prices them, and the raw
series feed ``evaluate_gate`` — which disposes (the short fixture windows
are honestly UNDERPOWERED; the runner computes no advancement verdict).

Sibling deviation, documented (the true_momentum precedent): there is NO
edge_backlog entry for monster_momo yet (operator-pending item 8 in the
etching header — queuing a campaign is an operator act), so the Hypothesis
carries the spec's contract in its params and the runner exercises its
agent-proposed-edge path (``_resolve_spec`` params branch) instead of the
seed table. When the operator lands the backlog entry, this test should
adopt the sibling ``spec_for``-mirror assertions.

The fixture also pins the operative LEVEL-trigger semantics end-to-end
(originals §4:361/374 — the scan has NO edge gate, unlike the TM bubble):
each 8-session volume-spiked thrust fires on EVERY session, so the campaign
sees exactly EIGHT events per episode, one per (ticker, trade_date), with
the doubled score rows collapsed by dedup — not by any invented edge gate.
"""

from __future__ import annotations

import datetime as dt
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.edge_backlog import RUNNABLE, SYSTEM_PRIMARY, spec_for
from optionsr.agents.research.gate import evaluate_gate
from optionsr.agents.research.types import Hypothesis
from optionsr.sleeves._spec import load_system_spec
from optionsr.sleeves.H1.monster_momo.primary_model import score_frame

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H1/monster_momo/spec.yaml"

_EDGE_ID = "EDGE-MM-E2E-monster-momo-system"
_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))

# Pinned by the deterministic fixture below: the scan fires on every session
# of each 8-day thrust (LEVEL trigger, no edge gate in the source).
_EXPECTED_DISC = [dt.date(2023, 1, 23) + dt.timedelta(days=o) for o in (0, 1, 2, 3, 4, 7, 8, 9)]
_EXPECTED_OOS = [dt.date(2023, 9, 4) + dt.timedelta(days=o) for o in (0, 1, 2, 3, 4, 7, 8, 9)]


def _two_episode_bars(n: int = 620) -> pd.DataFrame:
    """Flat base -> 8-day thrust on 3x volume (episode 1, bars 370-377 =
    2023-01-23..2023-02-01) -> plateau -> second thrust (episode 2, bars
    530-537 = 2023-09-04..2023-09-13, inside the OOS window) -> drift."""
    closes: list[float] = []
    vols: list[float] = []

    def add(c: float, v: float) -> None:
        closes.append(c)
        vols.append(v)

    for i in range(370):  # flat base, baseline volume
        add(100.0 * (1 + 0.002 * np.sin(i / 7.0)), 1e6)
    for _ in range(8):  # thrust 1: +2%/day, 3x volume
        add(closes[-1] * 1.02, 3e6)
    level = closes[-1]
    for i in range(152):  # plateau at the new level
        add(level * (1 + 0.002 * np.sin(i / 7.0)), 1e6)
    for _ in range(8):  # thrust 2
        add(closes[-1] * 1.02, 3e6)
    while len(closes) < n:  # drift
        add(closes[-1] * 1.0005, 1e6)

    close = np.array(closes[:n])
    vol = np.array(vols[:n])
    idx = pd.date_range("2021-08-23", periods=n, freq="B")
    return pd.DataFrame(
        {
            "trade_date": [d.date() for d in idx],
            "open": np.r_[close[0], close[:-1]],
            "high": close * 1.003,
            "low": close * 0.997,
            "close": close,
            "volume": vol,
        }
    )


_BARS = _two_episode_bars()


def _fixture_bars_loader(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
    """SPY carries the fixture bars; every other ticker is a cache miss
    (empty frame) — the honest lake-only empty path."""
    if ticker != "SPY":
        return _BARS.iloc[0:0]
    mask = _BARS["trade_date"].map(lambda d: start <= d <= end)
    return _BARS[mask].reset_index(drop=True)


def _duplicating_system_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date):
    """The REAL score fn, with every row deliberately emitted TWICE.

    Score frames are one-row-per-day by construction; doubling them proves
    the runner's LOCK-031 dedup invariant holds on the system path too.
    """
    assert dataset == "system:monster_momo"
    frame = score_frame(ticker, start=start, end=end, bars_loader=_fixture_bars_loader)
    return pd.concat([frame, frame], ignore_index=True)


def _stub_dv_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pattern = [30.0, -12.0, 18.0, -5.0]
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [pattern[i % len(pattern)] for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def test_real_spec_real_score_runner_dedup_and_gate(tmp_path: Path) -> None:
    spec = load_system_spec(_SLEEVE_SPEC)
    # No backlog entry yet (operator-pending item 8): the synthetic e2e edge
    # id resolves to nothing and the runner builds its EdgeSpec from the
    # prereg params below — the agent-proposed-edge path.
    assert spec_for(_EDGE_ID) is None
    assert spec.trigger_threshold == 1.0
    assert spec.trigger_threshold_grid is None
    assert spec.trigger_op == ">="
    assert spec.primary_structure == "debit_vertical"
    assert spec.dataset == "system:monster_momo"
    assert spec.universe_policy == "liquid_chain"

    hypothesis = Hypothesis(
        hypothesis_id="H-MM-E2E",
        sleeve_id=spec.system_id,
        edge_id=_EDGE_ID,
        mechanism="hermetic e2e fixture (spec.yaml mechanism drives the real prereg)",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "title": "Monster-MOMO system primary (hermetic e2e)",
            "family": SYSTEM_PRIMARY,
            "readiness": RUNNABLE,
            "dataset": spec.dataset,
            "trigger_column": spec.trigger_column,
            "trigger_op": spec.trigger_op,
            "trigger_threshold": spec.trigger_threshold,
            "trigger_threshold_grid": spec.trigger_threshold_grid,
            "structure": spec.primary_structure,
            "universe_policy": spec.universe_policy,
        },
    )

    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: the spec is
        # policy-declared; inject a hermetic resolver (fixture bars exist
        # for SPY only, so {'SPY'} keeps the event surface identical).
        universe_resolver=lambda _d: {"SPY"},
        system_loader=_duplicating_system_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        dv_sim=_stub_dv_sim,
        binom_test=lambda _k, _n, _p: 0.5,
        artifact_dir=tmp_path / "artifacts",
    )
    result = runner.run(hypothesis, regime_conditioning=False)

    assert result.status == "ok"
    # SCALAR-threshold path: ONE structural cell (the cemetery bury-on-fail
    # target), n_study = 1 — no grid, no BH-FDR family.
    assert result.n_study == 1
    assert [c.cell_id for c in result.cells] == [f"{_EDGE_ID}-primary"]
    assert result.cells[0].verdict == "FAIL"  # bury-target label; no advancement verdict
    assert result.cells[0].metrics["n_events_discovery"] == 8.0
    assert result.cells[0].metrics["n_events_oos"] == 8.0
    # The stub binomial p rides through as the OOS input statistic.
    assert result.binom_p == 0.5

    # OPERATIVE LEVEL-TRIGGER SEMANTICS, end-to-end: every session of each
    # 8-day thrust fires (§4 has NO edge gate — contrast the TM bubble), so
    # each window carries exactly 8 events, one per (ticker, trade_date)
    # despite the DOUBLED score rows (LOCK-031 dedup on the system path).
    assert len(result.net_pnls) == 8
    assert len(result.oos_net_stopfill) == 8
    assert [t.date() for t in result.event_times] == _EXPECTED_DISC
    assert [t.date() for t in result.oos_event_times] == _EXPECTED_OOS
    assert result.net_pnls == [30.0, -12.0, 18.0, -5.0, 30.0, -12.0, 18.0, -5.0]
    assert result.oos_net_stopfill == [30.0, -12.0, 18.0, -5.0, 30.0, -12.0, 18.0, -5.0]

    # The indicator-function score sits exactly ON the pre-registered scalar
    # threshold: every event's edge magnitude |score - threshold| is 0.
    assert np.allclose(result.edges, [0.0] * 8, atol=1e-12)

    # Cross-check the score frames directly (the REAL production fn).
    disc_scores = score_frame("SPY", start=_DISC[0], end=_DISC[1], bars_loader=_fixture_bars_loader)
    oos_scores = score_frame("SPY", start=_OOS[0], end=_OOS[1], bars_loader=_fixture_bars_loader)
    assert list(disc_scores.loc[disc_scores["system_score"] >= 1.0, "trade_date"]) == _EXPECTED_DISC
    assert list(oos_scores.loc[oos_scores["system_score"] >= 1.0, "trade_date"]) == _EXPECTED_OOS
    assert set(np.unique(disc_scores["system_score"])) == {0.0, 1.0}

    # The deterministic gate disposes: the short fixture windows can never
    # span minBTL years, so the family is honestly UNDERPOWERED; the runner
    # computed no advancement verdict.
    gate = evaluate_gate(result)
    assert gate.verdict == "UNDERPOWERED"
    assert gate.advanced is False
    assert gate.metrics["n_events"] == 8.0
