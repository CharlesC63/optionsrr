"""Hermetic end-to-end RAF-full campaign on fixture bars (PR-SYS-RAF-047).

The REAL pre-registered spec (sleeves/H2/raf_full/spec.yaml — a threshold
GRID [50..70] from day one, PR-GATE-GRID-045) drives the REAL score function
over deterministic capitulation->bounce-counted-exhaustion fixture bars
through the campaign runner's ``system:`` dataset path: every grid cell
builds its own trigger series, the LOCK-031 dedup collapses
deliberately-duplicated score rows to one event per (ticker, trade_date) in
every cell, a stub debit-vertical sim prices them, BH-FDR runs across the
family's discovery legs (the stub binomial p of 0.5 yields NO survivor, so
the family's BEST-SAMPLED cell — thr 50, the loosest — is the gate-series
representative with binom_p = 1.0), and the raw series feed
``evaluate_gate`` — which disposes (the short fixture windows are honestly
UNDERPOWERED; the runner computes no advancement verdict).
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
from optionsr.sleeves.H2.raf_full.primary_model import score_frame

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/raf_full/spec.yaml"

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))


def _two_exhaustion_bars() -> pd.DataFrame:
    """Deterministic bars with one exhaustion sequence per campaign window.

    Calm uptrend -> hard wide-range decline interrupted by two 2-bar bounces
    (the sc counter steps Ready then Aim; the second bounce prints the
    MajorBuy arrow deep below -1.2 -> the full ladder engages and the score
    crosses the grid) -> recovery -> a second identical sequence at the new
    level whose crossings land in the OOS window.
    """
    closes: list[float] = []
    highs: list[float] = []
    lows: list[float] = []

    def add(c: float, rng: float) -> None:
        closes.append(c)
        highs.append(c + rng)
        lows.append(c - rng)

    def sequence(c: float) -> float:
        for _ in range(18):  # capitulation (wide ranges keep the squeeze off)
            c -= 1.20
            add(c, 1.10)
        for _ in range(2):  # bounce A -> sc: 0 -> 1 (Ready) + Fisher turn
            c += 2.00
            add(c, 0.90)
        for _ in range(6):  # decline resumes (strict re-cross below zero)
            c -= 1.00
            add(c, 1.05)
        for _ in range(2):  # bounce B -> sc: 1 -> 2 (Aim) + arrow -> FIRE
            c += 2.00
            add(c, 0.90)
        for _ in range(5):  # final flush (f3 deepens again)
            c -= 1.30
            add(c, 1.15)
        for _ in range(3):  # recovery turn -> another MajorBuy arrow
            c += 1.00
            add(c, 0.95)
        for _ in range(10):  # drift out (the latch window plays out)
            c += 0.10
            add(c, 0.60)
        return c

    c = 100.0
    for _ in range(40):  # calm uptrend (indicator warmup)
        c += 0.30
        add(c, 0.25)
    c = sequence(c)  # crossings land in the discovery window
    for _ in range(50):  # calm recovery ramp between the two sequences
        c += 0.40
        add(c, 0.30)
    c = sequence(c)  # crossings land in the OOS window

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


_BARS = _two_exhaustion_bars()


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
    assert dataset == "system:raf_full"
    frame = score_frame(ticker, start=start, end=end, bars_loader=_fixture_bars_loader)
    return pd.concat([frame, frame], ignore_index=True)


def _stub_dv_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    # Length-agnostic (grid cells at low thresholds price more events than
    # the top cell): cycle a fixed pattern over however many events arrive.
    pattern = [30.0, -12.0, 18.0, -5.0]
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [pattern[i % len(pattern)] for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def test_real_spec_real_score_runner_dedup_and_gate(tmp_path: Path) -> None:
    spec = load_system_spec(_SLEEVE_SPEC)
    backlog = spec_for("EDGE-14-raf-full-system")
    assert backlog is not None
    # The backlog entry IS the spec's contract (one prereg, two mirrors).
    assert backlog.trigger_threshold is None and spec.trigger_threshold is None
    assert backlog.trigger_threshold_grid == spec.trigger_threshold_grid
    assert spec.trigger_threshold_grid == (50.0, 55.0, 60.0, 65.0, 70.0)
    assert backlog.dataset == spec.dataset
    assert backlog.structure == spec.primary_structure
    assert set(backlog.universe) == set(spec.universe)

    hypothesis = Hypothesis(
        hypothesis_id="H-RAF-E2E",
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
        f"EDGE-14-raf-full-system-thr{t:g}" for t in (50, 55, 60, 65, 70)
    ]
    assert [c.verdict for c in result.cells].count("FAIL") == 1

    # The stub binomial p (0.5) survives BH nowhere -> no selected cell; no
    # discovery significance is forwarded, and the gate representative is the
    # family's BEST-SAMPLED cell, ties broken toward the LARGEST threshold
    # (the pre-declared conservative rule). In this fixture no day scores in
    # (50, 55], so thr-50 and thr-55 tie on events and thr-55 represents.
    assert all(c.metrics["bh_fdr_pass"] == 0.0 for c in result.cells)
    assert all(c.metrics["selected"] == 0.0 for c in result.cells)
    assert result.binom_p == 1.0
    fail_cells = [c for c in result.cells if c.verdict == "FAIL"]
    assert len(fail_cells) == 1
    rep = fail_cells[0]
    best = max(
        result.cells, key=lambda c: (c.metrics["n_events_discovery"], c.metrics["threshold"])
    )
    assert rep.metrics["threshold"] == best.metrics["threshold"] == 55.0

    # Each window carries its own exhaustion sequence: every grid cell has
    # events in BOTH windows (the fixture's textbook anatomy crosses 70, so
    # even the top cell prices real events per window).
    thr70 = result.cells[-1]
    assert thr70.metrics["threshold"] == 70.0
    assert thr70.metrics["n_events_discovery"] >= 1.0
    assert thr70.metrics["n_events_oos"] >= 1.0

    # The gate series is the representative cell's: every fixture day whose
    # REAL score crosses its threshold, one event per (ticker, trade_date)
    # despite the doubled rows (LOCK-031 dedup on the system path).
    thr = rep.metrics["threshold"]
    disc_scores = score_frame("SPY", start=_DISC[0], end=_DISC[1], bars_loader=_fixture_bars_loader)
    oos_scores = score_frame("SPY", start=_OOS[0], end=_OOS[1], bars_loader=_fixture_bars_loader)
    exp_disc = disc_scores.loc[disc_scores["system_score"] > thr].sort_values("trade_date")
    exp_oos = oos_scores.loc[oos_scores["system_score"] > thr].sort_values("trade_date")
    assert len(exp_disc) >= 1 and len(exp_oos) >= 1
    assert len(result.net_pnls) == len(exp_disc)
    assert len(result.oos_net_stopfill) == len(exp_oos)
    assert [t.date() for t in result.event_times] == list(exp_disc["trade_date"])
    assert [t.date() for t in result.oos_event_times] == list(exp_oos["trade_date"])

    # Edge magnitudes are |score - thr| of the crossing days, in date order.
    expected_edges = exp_disc["system_score"].sub(thr).tolist()
    assert np.allclose(result.edges, expected_edges, atol=1e-12)

    # The deterministic gate disposes: the short fixture windows can never
    # span minBTL years, so the family is honestly UNDERPOWERED; the runner
    # computed no advancement verdict.
    gate = evaluate_gate(result)
    assert gate.verdict == "UNDERPOWERED"
    assert gate.advanced is False
    assert gate.metrics["n_events"] == float(len(exp_disc))
