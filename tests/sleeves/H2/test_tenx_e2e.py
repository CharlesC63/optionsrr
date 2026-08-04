"""Hermetic end-to-end tenx campaign on fixture bars (sibling convention).

The REAL pre-registered spec (sleeves/H2/tenx/spec.yaml — SCALAR threshold
1, op ">="; the score is the ruling conjunction's signed indicator function)
drives the REAL score function over deterministic two-episode fixture bars
through the campaign runner's ``system:`` dataset path: the SINGLE-threshold
path builds one structural cell (n_study = 1, cell id ``<edge>-primary``),
the LOCK-031 dedup collapses deliberately-duplicated score rows to one event
per (ticker, trade_date), a stub long-call sim prices them, and the raw
series feed ``evaluate_gate`` — which disposes (the short fixture windows
are honestly UNDERPOWERED; the runner computes no advancement verdict).

Sibling deviation, documented (the true_momentum/monster_momo precedent):
there is NO edge_backlog entry for tenx yet (operator-pending item 9 in the
etching header — queuing a campaign is an operator act), so the Hypothesis
carries the spec's contract in its params and the runner exercises its
agent-proposed-edge path (``_resolve_spec`` params branch) instead of the
seed table. When the operator lands the backlog entry, this test should
adopt the sibling ``spec_for``-mirror assertions.

The fixture also pins the operative EDGE-trigger semantics end-to-end
(third-bar semantics, transition = streak bar #1 — the 2026-08-04 ruling
amendment; standing colors never re-fire, s.79/82; contrast the monster_momo
LEVEL scan): each V-rally fires the composite ONCE (the THIRD consecutive
green bar after its buy arrow — the streak-#1 bar, the FIRST encoding's
trigger, must score 0), so the campaign sees exactly ONE event per window
despite weeks of standing green bars — and the OOS window also contains a
-1 SHORT-composite day (the third red bar of the rollover, whose sell arrow
fired ON streak bar #1) that the ">= 1" long-side threshold must NOT select
(the signed-score semantics, spec header item 4).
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
from optionsr.sleeves.H2.tenx.primary_model import score_frame

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/tenx/spec.yaml"

_EDGE_ID = "EDGE-TX-E2E-tenx-system"
_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))

# Pinned by the deterministic fixture below: ONE composite long trigger per
# episode (third-bar EDGE semantics — the THIRD consecutive green bar after
# the episode's buy arrow, 2026-08-04 amendment), plus a -1 short-composite
# day in the OOS window that ">= 1" must not select.
_EXPECTED_DISC = [dt.date(2023, 2, 1)]
_EXPECTED_OOS = [dt.date(2023, 9, 18)]
_OOS_SHORT_DAY = dt.date(2023, 7, 12)
# The FIRST encoding's first-transition trigger dates (streak bar #1): they
# must score 0 under the amended third-bar semantics.
_FIRST_BAR_DISC = dt.date(2023, 1, 30)
_FIRST_BAR_OOS = dt.date(2023, 9, 14)
_FIRST_BAR_OOS_SHORT = dt.date(2023, 7, 10)


def _two_episode_bars(n: int = 620) -> pd.DataFrame:
    """Tight chop -> decline -> V-rally 1 (buy arrow 2023-01-23, into-green
    streak #1 2023-01-30, third green bar 2023-02-01 = the discovery event)
    -> plateau -> rollover (sell arrow ON streak bar #1 2023-07-10, third
    red bar 2023-07-12, score -1) -> V-rally 2 (buy arrow 2023-09-04,
    into-green 2023-09-14, third green 2023-09-18 = the OOS event) ->
    drift."""
    closes: list[float] = []
    vols: list[float] = []

    def add(c: float, v: float) -> None:
        closes.append(c)
        vols.append(v)

    for i in range(290):  # 0..289 tight flat chop
        add(100.0 * (1 + 0.0005 * np.sin(i / 1.5)), 1e6)
    for _ in range(80):  # 290..369 decline into the V-bottom
        add(closes[-1] * 0.994, 1e6)
    for i in range(60):  # 370..429 rally 1 (+1.2%/day; 3x volume first 10)
        add(closes[-1] * 1.012, 3e6 if i < 10 else 1e6)
    level = closes[-1]
    for i in range(60):  # 430..489 plateau
        add(level * (1 + 0.002 * np.sin(i / 7.0)), 1e6)
    for _ in range(40):  # 490..529 rollover decline
        add(closes[-1] * 0.990, 1e6)
    for i in range(60):  # 530..589 rally 2 (+1.2%/day; 3x volume first 10)
        add(closes[-1] * 1.012, 3e6 if i < 10 else 1e6)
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
    assert dataset == "system:tenx"
    frame = score_frame(ticker, start=start, end=end, bars_loader=_fixture_bars_loader)
    return pd.concat([frame, frame], ignore_index=True)


def _stub_lc_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pattern = [30.0, -12.0, 18.0, -5.0]
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [pattern[i % len(pattern)] for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def test_real_spec_real_score_runner_dedup_and_gate(tmp_path: Path) -> None:
    spec = load_system_spec(_SLEEVE_SPEC)
    # No backlog entry yet (operator-pending item 9): the synthetic e2e edge
    # id resolves to nothing and the runner builds its EdgeSpec from the
    # prereg params below — the agent-proposed-edge path.
    assert spec_for(_EDGE_ID) is None
    assert spec.trigger_threshold == 1.0
    assert spec.trigger_threshold_grid is None
    assert spec.trigger_op == ">="
    assert spec.primary_structure == "long_call"
    assert spec.dataset == "system:tenx"
    assert spec.universe_policy == "liquid_chain"

    hypothesis = Hypothesis(
        hypothesis_id="H-TX-E2E",
        sleeve_id=spec.system_id,
        edge_id=_EDGE_ID,
        mechanism="hermetic e2e fixture (spec.yaml mechanism drives the real prereg)",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "title": "tenx system primary (hermetic e2e)",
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
        lc_sim=_stub_lc_sim,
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
    assert result.cells[0].metrics["n_events_discovery"] == 1.0
    assert result.cells[0].metrics["n_events_oos"] == 1.0
    # The stub binomial p rides through as the OOS input statistic.
    assert result.binom_p == 0.5

    # OPERATIVE EDGE-TRIGGER SEMANTICS, end-to-end: each V-rally fires ONCE
    # (the THIRD consecutive green bar after its buy arrow — the 2026-08-04
    # amendment; streak bars #1/#2 and standing green bars never fire,
    # s.79/82), one per (ticker, trade_date) despite the DOUBLED score rows
    # (LOCK-031 dedup on the system path).
    assert len(result.net_pnls) == 1
    assert len(result.oos_net_stopfill) == 1
    assert [t.date() for t in result.event_times] == _EXPECTED_DISC
    assert [t.date() for t in result.oos_event_times] == _EXPECTED_OOS
    assert result.net_pnls == [30.0]
    assert result.oos_net_stopfill == [30.0]

    # The signed indicator-function score sits exactly ON the pre-registered
    # scalar threshold: the event's edge magnitude |score - threshold| is 0.
    assert np.allclose(result.edges, [0.0], atol=1e-12)

    # Cross-check the score frames directly (the REAL production fn) — incl.
    # the OOS short-composite day the long-side threshold must NOT select.
    disc_scores = score_frame("SPY", start=_DISC[0], end=_DISC[1], bars_loader=_fixture_bars_loader)
    oos_scores = score_frame("SPY", start=_OOS[0], end=_OOS[1], bars_loader=_fixture_bars_loader)
    assert list(disc_scores.loc[disc_scores["system_score"] >= 1.0, "trade_date"]) == _EXPECTED_DISC
    assert list(oos_scores.loc[oos_scores["system_score"] >= 1.0, "trade_date"]) == _EXPECTED_OOS
    assert list(oos_scores.loc[oos_scores["system_score"] <= -1.0, "trade_date"]) == [
        _OOS_SHORT_DAY
    ]
    assert set(np.unique(disc_scores["system_score"])) == {0.0, 1.0}
    assert set(np.unique(oos_scores["system_score"])) == {-1.0, 0.0, 1.0}
    # FIRST-BAR vs THIRD-BAR discrimination (2026-08-04 amendment): the OLD
    # first-transition trigger dates are streak bar #1 and must score 0.
    for frame, day in (
        (disc_scores, _FIRST_BAR_DISC),
        (oos_scores, _FIRST_BAR_OOS),
        (oos_scores, _FIRST_BAR_OOS_SHORT),
    ):
        assert frame.loc[frame["trade_date"] == day, "system_score"].tolist() == [0.0]

    # The deterministic gate disposes: the short fixture windows can never
    # span minBTL years, so the family is honestly UNDERPOWERED; the runner
    # computed no advancement verdict.
    gate = evaluate_gate(result)
    assert gate.verdict == "UNDERPOWERED"
    assert gate.advanced is False
    assert gate.metrics["n_events"] == 1.0
