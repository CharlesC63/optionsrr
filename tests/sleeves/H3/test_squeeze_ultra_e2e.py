"""Hermetic end-to-end Squeeze-Ultra campaign on fixture bars (PR-SYS-SQUEEZE-043).

The REAL pre-registered spec (sleeves/H3/squeeze_ultra/spec.yaml — since
SQUEEZE_ULTRA_GRID_AMENDMENT_2026-06-12 a threshold GRID [50..70],
PR-GATE-GRID-045) drives the REAL score function over deterministic
compression->release fixture bars through the campaign runner's ``system:``
dataset path: every grid cell builds its own trigger series, the LOCK-031
dedup collapses deliberately-duplicated score rows to one event per
(ticker, trade_date) in every cell, a stub debit-vertical sim prices them,
BH-FDR runs across the family's discovery legs (the stub binomial p of 0.5
yields NO survivor, so the family's BEST-SAMPLED cell — thr 50, the loosest
— is the gate-series representative with binom_p = 1.0), and the raw series
feed ``evaluate_gate`` — which disposes (the short fixture windows are
honestly UNDERPOWERED; the runner computes no advancement verdict).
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
from optionsr.sleeves.H3.squeeze_ultra.primary_model import score_frame

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H3/squeeze_ultra/spec.yaml"

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))

# Pinned by the deterministic fixture below (see test_squeeze_ultra_components
# for the single-release anatomy): four ride-the-zone crossings per release.
_EXPECTED_DISC = [
    dt.date(2023, 5, 23),
    dt.date(2023, 5, 24),
    dt.date(2023, 5, 25),
    dt.date(2023, 5, 26),
]
_EXPECTED_OOS = [
    dt.date(2023, 8, 8),
    dt.date(2023, 8, 9),
    dt.date(2023, 8, 10),
    dt.date(2023, 8, 11),
]


def _two_release_bars() -> pd.DataFrame:
    """Deterministic bars with one release per campaign window.

    uptrend -> tight compression -> +3.5 release -> 14 ride-the-zone bars,
    then the same compression/release/ride sequence again at the new level —
    the second release's crossings land in the OOS window.
    """
    closes: list[float] = []
    highs: list[float] = []
    lows: list[float] = []
    alpha8 = 2.0 / 9.0

    def add(c: float, hi: float, lo: float) -> None:
        closes.append(c)
        highs.append(hi)
        lows.append(lo)

    def ema8() -> float:
        e = closes[0]
        for c in closes[1:]:
            e = e + alpha8 * (c - e)
        return e

    for i in range(60):
        c = 100 + 0.3 * i
        add(c, c + 0.15, c - 0.15)
    for i in range(40):
        c = 118 + (0.04 if i % 2 else -0.04)
        add(c, c + 0.08, c - 0.08)
    add(121.5, 121.7, 117.9)  # release 1
    e8 = ema8()
    for _ in range(14):
        nxt = round(e8 + 0.30, 4)
        add(nxt, nxt + 0.6, nxt - 0.6)
        e8 = e8 + alpha8 * (nxt - e8)
    level = round(closes[-1], 2)
    for i in range(40):
        c = level + (0.04 if i % 2 else -0.04)
        add(c, c + 0.08, c - 0.08)
    add(level + 3.5, level + 3.7, level - 0.1)  # release 2
    e8 = ema8()
    for _ in range(14):
        nxt = round(e8 + 0.30, 4)
        add(nxt, nxt + 0.6, nxt - 0.6)
        e8 = e8 + alpha8 * (nxt - e8)

    close = np.array(closes)
    idx = pd.date_range("2023-01-02", periods=len(closes), freq="B")
    return pd.DataFrame(
        {
            "trade_date": [d.date() for d in idx],
            "open": np.r_[close[0], close[:-1]],
            "high": np.array(highs),
            "low": np.array(lows),
            "close": close,
            "volume": 1e6,
        }
    )


_BARS = _two_release_bars()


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
    assert dataset == "system:squeeze_ultra"
    frame = score_frame(ticker, start=start, end=end, bars_loader=_fixture_bars_loader)
    return pd.concat([frame, frame], ignore_index=True)


def _stub_dv_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    # Length-agnostic (grid cells at low thresholds price many more events
    # than the original four 70-crossings): cycle a fixed pattern so the
    # thr-70 cell still prices exactly [30, -12, 18, -5].
    pattern = [30.0, -12.0, 18.0, -5.0]
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [pattern[i % len(pattern)] for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def test_real_spec_real_score_runner_dedup_and_gate(tmp_path: Path) -> None:
    spec = load_system_spec(_SLEEVE_SPEC)
    backlog = spec_for("EDGE-13-squeeze-ultra-system")
    assert backlog is not None
    # The backlog entry IS the spec's contract (one prereg, two mirrors).
    assert backlog.trigger_threshold is None and spec.trigger_threshold is None
    assert backlog.trigger_threshold_grid == spec.trigger_threshold_grid
    assert spec.trigger_threshold_grid == (50.0, 55.0, 60.0, 65.0, 70.0)
    assert backlog.dataset == spec.dataset
    assert backlog.structure == spec.primary_structure
    assert set(backlog.universe) == set(spec.universe)

    hypothesis = Hypothesis(
        hypothesis_id="H-SQUEEZE-E2E",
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
        dv_sim=_stub_dv_sim,
        binom_test=lambda _k, _n, _p: 0.5,
        artifact_dir=tmp_path / "artifacts",
    )
    result = runner.run(hypothesis, regime_conditioning=False)

    assert result.status == "ok"
    # Every grid cell counted (LOCK-031 D2): n_study = 5, the whole family
    # reported, exactly ONE bury-on-fail target (the gate-series cell).
    assert result.n_study == 5
    assert [c.cell_id for c in result.cells] == [
        f"EDGE-13-squeeze-ultra-system-thr{t:g}" for t in (50, 55, 60, 65, 70)
    ]
    assert [c.verdict for c in result.cells].count("FAIL") == 1

    # The stub binomial p (0.5) survives BH nowhere -> no selected cell; no
    # discovery significance is forwarded, and the gate representative is the
    # family's BEST-SAMPLED cell — thr 50 (trigger sets are nested under ">",
    # so the loosest threshold carries the most events).
    assert all(c.metrics["bh_fdr_pass"] == 0.0 for c in result.cells)
    assert all(c.metrics["selected"] == 0.0 for c in result.cells)
    assert result.binom_p == 1.0
    assert result.cells[0].verdict == "FAIL"
    assert result.cells[0].metrics["threshold"] == 50.0

    # The thr-70 cell still pins the original release anatomy: exactly the
    # four ride-the-zone crossings per window, dedup'd (LOCK-031) from the
    # doubled score rows.
    thr70 = result.cells[-1]
    assert thr70.metrics["threshold"] == 70.0
    assert thr70.metrics["n_events_discovery"] == float(len(_EXPECTED_DISC))
    assert thr70.metrics["n_events_oos"] == float(len(_EXPECTED_OOS))

    # The gate series is the thr-50 cell's: every fixture day whose REAL score
    # crosses 50, one event per (ticker, trade_date) despite the doubled rows.
    disc_scores = score_frame("SPY", start=_DISC[0], end=_DISC[1], bars_loader=_fixture_bars_loader)
    oos_scores = score_frame("SPY", start=_OOS[0], end=_OOS[1], bars_loader=_fixture_bars_loader)
    exp_disc = disc_scores.loc[disc_scores["system_score"] > 50.0].sort_values("trade_date")
    exp_oos = oos_scores.loc[oos_scores["system_score"] > 50.0].sort_values("trade_date")
    assert len(result.net_pnls) == len(exp_disc)
    assert len(result.oos_net_stopfill) == len(exp_oos)
    assert [t.date() for t in result.event_times] == list(exp_disc["trade_date"])
    assert [t.date() for t in result.oos_event_times] == list(exp_oos["trade_date"])
    # ...and the pinned 70-crossings are a subset of the gate series dates.
    assert set(_EXPECTED_DISC) <= {t.date() for t in result.event_times}
    assert set(_EXPECTED_OOS) <= {t.date() for t in result.oos_event_times}

    # Edge magnitudes are |score - 50| of the crossing days, in date order.
    expected_edges = exp_disc["system_score"].sub(50.0).tolist()
    assert np.allclose(result.edges, expected_edges, atol=1e-12)

    # The deterministic gate disposes: the short fixture windows can never
    # span minBTL years, so the family is honestly UNDERPOWERED; the runner
    # computed no advancement verdict.
    gate = evaluate_gate(result)
    assert gate.verdict == "UNDERPOWERED"
    assert gate.advanced is False
    assert gate.metrics["n_events"] == float(len(exp_disc))
