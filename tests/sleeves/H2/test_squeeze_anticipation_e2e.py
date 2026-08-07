"""Hermetic end-to-end squeeze_anticipation campaign on fixture bars.

The REAL pre-registered spec (sleeves/H2/squeeze_anticipation/spec.yaml —
SCALAR threshold 1, op ">="; the score is the taught conjunction's signed
indicator function) drives the REAL score function over deterministic
two-episode fixture bars through the campaign runner's ``system:`` dataset
path: the SINGLE-threshold path builds one structural cell (n_study = 1,
cell id ``<edge>-primary``), the LOCK-031 dedup collapses deliberately-
duplicated score rows to one event per (ticker, trade_date), a stub
long-call sim prices them, and the raw series feed ``evaluate_gate`` —
which disposes (the short fixture windows are honestly UNDERPOWERED; the
runner computes no advancement verdict).

Sibling deviation, documented (the tenx/monster_momo precedent): there is
NO edge_backlog entry for squeeze_anticipation (queuing a campaign is an
operator act — spec header), so the Hypothesis carries the spec's contract
in its params and the runner exercises its agent-proposed-edge path
(``_resolve_spec`` params branch) instead of the seed table.

The fixture also pins the operative LEVEL-trigger semantics end-to-end
(state-based: the anticipation score holds while every taught condition
holds — the monster_momo scan convention; the one-shot-per-episode
alternative is a flagged spec-header question): each bull coil fires a
short RUN of anticipation days INSIDE compression, the breakout (squeeze
fire) closes the window, and the OOS window also contains -1 bearish-mirror
days (the bear coil) that the ">= 1" long-side threshold must NOT select
(the signed-score semantics; the bearish campaign is a separate operator
prereg).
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
from optionsr.sleeves.H2.squeeze_anticipation.primary_model import score_frame

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/squeeze_anticipation/spec.yaml"

_EDGE_ID = "EDGE-SA-E2E-squeeze-anticipation-system"
_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))

# Pinned by the deterministic fixture below (frozen empirically at encoding
# time — the tenx convention): the discovery bull coil's anticipation run,
# the OOS bull coil's anticipation run, and the OOS bear coil's -1 mirror
# days that ">= 1" must not select.
_EXPECTED_DISC = [dt.date(2023, 1, 25), dt.date(2023, 1, 26)]
_EXPECTED_OOS = [dt.date(2023, 11, 15), dt.date(2023, 11, 16)]
_EXPECTED_OOS_SHORT = [dt.date(2023, 7, 26), dt.date(2023, 7, 27)]


def _two_episode_bars(n: int = 620) -> pd.DataFrame:
    """Chop -> uptrend -> bull coil (discovery anticipation run 2023-01-25/
    26) -> breakout -> decline -> bear coil (OOS -1 mirror 2023-07-26/27)
    -> rally -> bull coil 2 (OOS anticipation run 2023-11-15/16) ->
    breakout 2 (the window closes; no tail triggers). Same coil physics as
    the truncation fixture: tight consolidations with real bar ranges form
    the squeeze while the histogram decays against a still-aligned stack
    and the RAF machinery arms on the wobble turns."""
    closes: list[float] = []
    vols: list[float] = []

    def add(c: float, v: float) -> None:
        closes.append(c)
        vols.append(v)

    add(100.0, 1e6)
    for i in range(249):  # 1..249 tight flat chop (warmup)
        add(100.0 * (1 + 0.0005 * np.sin(i / 1.5)), 1e6)
    for _ in range(100):  # 250..349 uptrend (bull stack forms)
        add(closes[-1] * 1.004, 1e6)
    level = closes[-1]
    for i in range(40):  # 350..389 bull coil 1 -> discovery anticipation run
        add(level * (1 + 0.0005 * i / 40) * (1 + 0.003 * np.sin(i / 4.0)), 1e6)
    for _ in range(30):  # 390..419 breakout (squeeze fires; window closes)
        add(closes[-1] * 1.012, 3e6)
    for _ in range(60):  # 420..479 decline (bear stack forms)
        add(closes[-1] * 0.995, 1e6)
    level = closes[-1]
    for i in range(40):  # 480..519 bear coil -> OOS -1 mirror run
        add(level * (1 - 0.0005 * i / 40) * (1 - 0.003 * np.sin(i / 4.0)), 1e6)
    for _ in range(40):  # 520..559 rally (bull stack re-forms)
        add(closes[-1] * 1.006, 1e6)
    level = closes[-1]
    for i in range(40):  # 560..599 bull coil 2 -> OOS anticipation run
        add(level * (1 + 0.0005 * i / 40) * (1 + 0.003 * np.sin(i / 4.0)), 1e6)
    while len(closes) < n:  # 600.. breakout 2 (squeeze fires; window closes)
        add(closes[-1] * 1.012, 3e6)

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
    assert dataset == "system:squeeze_anticipation"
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
    # No backlog entry (spec header: queuing a campaign is an operator act):
    # the synthetic e2e edge id resolves to nothing and the runner builds
    # its EdgeSpec from the prereg params below — the agent-proposed-edge
    # path.
    assert spec_for(_EDGE_ID) is None
    assert spec.trigger_threshold == 1.0
    assert spec.trigger_threshold_grid is None
    assert spec.trigger_op == ">="
    assert spec.primary_structure == "long_call"
    assert spec.dataset == "system:squeeze_anticipation"
    assert spec.universe_policy == "liquid_chain"

    hypothesis = Hypothesis(
        hypothesis_id="H-SA-E2E",
        sleeve_id=spec.system_id,
        edge_id=_EDGE_ID,
        mechanism="hermetic e2e fixture (spec.yaml mechanism drives the real prereg)",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "title": "squeeze_anticipation system primary (hermetic e2e)",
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
    assert result.cells[0].metrics["n_events_discovery"] == float(len(_EXPECTED_DISC))
    assert result.cells[0].metrics["n_events_oos"] == float(len(_EXPECTED_OOS))
    # The stub binomial p rides through as the OOS input statistic.
    assert result.binom_p == 0.5

    # OPERATIVE LEVEL-TRIGGER SEMANTICS, end-to-end: each bull coil fires a
    # short anticipation RUN inside compression (state-based — the score
    # holds while the taught conditions hold), one row per (ticker,
    # trade_date) despite the DOUBLED score rows (LOCK-031 dedup on the
    # system path); the breakout closes each window.
    assert len(result.net_pnls) == len(_EXPECTED_DISC)
    assert len(result.oos_net_stopfill) == len(_EXPECTED_OOS)
    assert [t.date() for t in result.event_times] == _EXPECTED_DISC
    assert [t.date() for t in result.oos_event_times] == _EXPECTED_OOS
    assert result.net_pnls == [30.0, -12.0][: len(_EXPECTED_DISC)]

    # The signed indicator-function score sits exactly ON the pre-registered
    # scalar threshold: every event's edge magnitude |score - threshold| is 0.
    assert np.allclose(result.edges, [0.0] * len(_EXPECTED_DISC), atol=1e-12)

    # Cross-check the score frames directly (the REAL production fn) — incl.
    # the OOS bearish-mirror days the long-side threshold must NOT select.
    disc_scores = score_frame("SPY", start=_DISC[0], end=_DISC[1], bars_loader=_fixture_bars_loader)
    oos_scores = score_frame("SPY", start=_OOS[0], end=_OOS[1], bars_loader=_fixture_bars_loader)
    assert list(disc_scores.loc[disc_scores["system_score"] >= 1.0, "trade_date"]) == _EXPECTED_DISC
    assert list(oos_scores.loc[oos_scores["system_score"] >= 1.0, "trade_date"]) == _EXPECTED_OOS
    assert (
        list(oos_scores.loc[oos_scores["system_score"] <= -1.0, "trade_date"])
        == _EXPECTED_OOS_SHORT
    )
    assert set(np.unique(disc_scores["system_score"])) == {0.0, 1.0}
    assert set(np.unique(oos_scores["system_score"])) == {-1.0, 0.0, 1.0}

    # The deterministic gate disposes: the short fixture windows can never
    # span minBTL years, so the family is honestly UNDERPOWERED; the runner
    # computed no advancement verdict.
    gate = evaluate_gate(result)
    assert gate.verdict == "UNDERPOWERED"
    assert gate.advanced is False
    assert gate.metrics["n_events"] == float(len(_EXPECTED_DISC))
