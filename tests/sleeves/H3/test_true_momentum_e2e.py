"""Hermetic end-to-end TrueMomentum campaign on fixture bars (sibling convention).

The REAL pre-registered spec (sleeves/H3/true_momentum/spec.yaml — threshold
GRID [75, 95], op ">=", PR-GATE-GRID-045) drives the REAL score function over
deterministic two-episode fixture bars through the campaign runner's
``system:`` dataset path: every grid cell builds its own trigger series, the
LOCK-031 dedup collapses deliberately-duplicated score rows to one event per
(ticker, trade_date) in every cell, a stub long-call sim prices them, BH-FDR
runs across the family's discovery legs (the stub binomial p of 0.5 yields NO
survivor, so the family's BEST-SAMPLED cell — max discovery n_events, larger
threshold on ties, here thr 95 — is the gate-series representative with
binom_p = 1.0), and the raw series feed ``evaluate_gate`` — which disposes
(the short fixture windows are honestly UNDERPOWERED; the runner computes no
advancement verdict).

Sibling deviation, documented: unlike EDGE-13/14/15 there is NO edge_backlog
entry for true_momentum yet (operator-pending item 4 in the etching header —
queuing a campaign is an operator act), so the Hypothesis carries the spec's
contract in its params and the runner exercises its agent-proposed-edge path
(``_resolve_spec`` params branch) instead of the seed table. When the
operator lands the backlog entry, this test should adopt the sibling
``spec_for``-mirror assertions.

The fixture also pins the operative EDGE-trigger semantics end-to-end
(ORIGINALS_thinkscript.md:1355-1356): the episodes hold the MaxBullPullback
condition for 10 (discovery) and 7 (OOS) consecutive sessions, and the
campaign sees exactly ONE event per episode — LOCK-031 dedup is per
(ticker, trade_date) and would NOT collapse consecutive condition days; the
edge gate is what prevents that inflation (the adversarial-review finding).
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
from optionsr.sleeves.H3.true_momentum.primary_model import score_frame

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H3/true_momentum/spec.yaml"

_EDGE_ID = "EDGE-TM-E2E-true-momentum-system"
_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))

# Pinned by the deterministic fixture below: ONE new-bubble day per episode
# (the FIRST bar of each multi-session MaxBullPullback run), scoring the
# full Max Bull 100 — >= both grid cells.
_EXPECTED_DISC = [dt.date(2023, 2, 15)]
_EXPECTED_OOS = [dt.date(2023, 10, 5)]


def _two_episode_bars(n: int = 620) -> pd.DataFrame:
    """Deterministic bars with one Trend-Buy episode per campaign window.

    Decline -> base -> strong uptrend (the composite reaches Max Bull) ->
    16 flat bars (the low converges into the 0.33-ATR EMA10 zone: episode 1,
    bubble on bar 387 = 2023-02-15), then a second uptrend and flat
    consolidation at the new level (episode 2, bubble on bar 553 =
    2023-10-05, inside the OOS window), then drift.
    """
    closes: list[float] = []
    highs: list[float] = []
    lows: list[float] = []

    def add(c: float, hi: float, lo: float) -> None:
        closes.append(c)
        highs.append(hi)
        lows.append(lo)

    for i in range(120):
        c = 130 * (0.999**i)
        add(c, c * 1.003, c * 0.997)
    base = closes[-1]
    for i in range(60):
        c = base * (1 + 0.002 * np.sin(i / 3))
        add(c, c * 1.003, c * 0.997)
    start = closes[-1]
    for i in range(200):
        c = start * (1.004**i)
        add(c, c * 1.002, c * 0.998)
    level = closes[-1]
    for _ in range(16):
        add(level, level * 1.002, level * 0.998)
    start = closes[-1]
    for i in range(150):
        c = start * (1.004**i)
        add(c, c * 1.002, c * 0.998)
    level = closes[-1]
    for _ in range(16):
        add(level, level * 1.002, level * 0.998)
    while len(closes) < n:
        c = closes[-1]
        add(c, c * 1.001, c * 0.999)

    close = np.array(closes[:n])
    idx = pd.date_range("2021-08-23", periods=n, freq="B")
    return pd.DataFrame(
        {
            "trade_date": [d.date() for d in idx],
            "open": np.r_[close[0], close[:-1]],
            "high": np.array(highs[:n]),
            "low": np.array(lows[:n]),
            "close": close,
            "volume": 1e6,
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
    assert dataset == "system:true_momentum"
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
    # No backlog entry yet (operator-pending item 4): the synthetic e2e edge
    # id resolves to nothing and the runner builds its EdgeSpec from the
    # prereg params below — the agent-proposed-edge path.
    assert spec_for(_EDGE_ID) is None
    assert spec.trigger_threshold is None
    assert spec.trigger_threshold_grid == (75.0, 95.0)
    assert spec.trigger_op == ">="
    assert spec.primary_structure == "long_call"
    assert spec.dataset == "system:true_momentum"
    assert spec.universe_policy == "liquid_chain"

    hypothesis = Hypothesis(
        hypothesis_id="H-TM-E2E",
        sleeve_id=spec.system_id,
        edge_id=_EDGE_ID,
        mechanism="hermetic e2e fixture (spec.yaml mechanism drives the real prereg)",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "title": "TrueMomentum system primary (hermetic e2e)",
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
    # Every grid cell counted (LOCK-031 D2): n_study = 2, the whole family
    # reported, exactly ONE bury-on-fail target (the gate-series cell).
    assert result.n_study == 2
    assert [c.cell_id for c in result.cells] == [f"{_EDGE_ID}-thr{t:g}" for t in (75, 95)]
    assert [c.verdict for c in result.cells].count("FAIL") == 1

    # The stub binomial p (0.5) survives BH nowhere -> no selected cell; no
    # discovery significance is forwarded, and the gate representative is the
    # family's BEST-SAMPLED cell. Both cells carry the SAME single event per
    # window (both fixture bubbles score 100 >= 95), so the tie-break — the
    # larger threshold — makes thr 95 the representative.
    assert all(c.metrics["bh_fdr_pass"] == 0.0 for c in result.cells)
    assert all(c.metrics["selected"] == 0.0 for c in result.cells)
    assert result.binom_p == 1.0
    assert result.cells[1].verdict == "FAIL"
    assert result.cells[1].metrics["threshold"] == 95.0
    assert result.cells[0].verdict == "REPORTED"

    # OPERATIVE EDGE-TRIGGER SEMANTICS, end-to-end: the episodes hold their
    # pullback condition for 10 (disc) / 7 (OOS) consecutive sessions, but
    # the campaign sees exactly ONE event per window in EVERY cell — the
    # :1355-1356 edge gate, not dedup, prevents consecutive-day inflation
    # (LOCK-031 dedup is per (ticker, trade_date) and could never collapse
    # distinct days).
    for cell in result.cells:
        assert cell.metrics["n_events_discovery"] == 1.0
        assert cell.metrics["n_events_oos"] == 1.0
    disc_scores = score_frame("SPY", start=_DISC[0], end=_DISC[1], bars_loader=_fixture_bars_loader)
    oos_scores = score_frame("SPY", start=_OOS[0], end=_OOS[1], bars_loader=_fixture_bars_loader)
    assert int(disc_scores["max_bull_pullback"].sum()) == 10
    assert int(oos_scores["max_bull_pullback"].sum()) == 7
    assert list(disc_scores.loc[disc_scores["system_score"] > 0.0, "trade_date"]) == _EXPECTED_DISC
    assert list(oos_scores.loc[oos_scores["system_score"] > 0.0, "trade_date"]) == _EXPECTED_OOS

    # The gate series is one event per (ticker, trade_date) despite the
    # doubled score rows (LOCK-031 dedup on the system path).
    assert len(result.net_pnls) == 1
    assert len(result.oos_net_stopfill) == 1
    assert [t.date() for t in result.event_times] == _EXPECTED_DISC
    assert [t.date() for t in result.oos_event_times] == _EXPECTED_OOS
    assert result.net_pnls == [30.0]
    assert result.oos_net_stopfill == [30.0]

    # Edge magnitudes are |score - threshold| of the representative (thr 95)
    # cell's crossing days: 100 - 95 = 5.
    assert np.allclose(result.edges, [5.0], atol=1e-12)

    # The deterministic gate disposes: the short fixture windows can never
    # span minBTL years, so the family is honestly UNDERPOWERED; the runner
    # computed no advancement verdict.
    gate = evaluate_gate(result)
    assert gate.verdict == "UNDERPOWERED"
    assert gate.advanced is False
    assert gate.metrics["n_events"] == 1.0
