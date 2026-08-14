"""Pre-registered threshold-grid campaigns (PR-GATE-GRID-045).

Hermetic coverage of the grid path's chartered mechanics — LOCK-030 D3
("BH-FDR across the campaign's cells"), LOCK-031 D2 (every cell counted:
``n_study = len(grid)``), operator decision #2 (RESTRUCTURE_PLAN 2026-06-09:
"threshold gridded under BH-FDR") — plus the regression pin that proves the
single-threshold path is BYTE-IDENTICAL to pre-PR main.

The binomial stub is a FIFO queue consumed in the runner's deterministic
per-cell order (cell 0 discovery, cell 0 OOS, cell 1 discovery, ...), so each
test declares the exact per-cell p-values BH sees — including the mutation
guard: a cell whose raw p clears the per-cell 0.05 level but NOT the BH
step-up must not be selected (dropping/naive-replacing the BH step fails it).
"""

from __future__ import annotations

import datetime as dt
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner, _grid_pbo
from optionsr.agents.research.cemetery import write_failed_cells
from optionsr.agents.research.edge_backlog import EdgeSpec
from optionsr.agents.research.gate import evaluate_gate
from optionsr.agents.research.types import CampaignResult, Hypothesis
from optionsr.lib.afml.gates import delta1_oos_verdict, stage_b_gate

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_GRID = (10.0, 20.0, 30.0, 40.0, 50.0)


# --- fixtures -----------------------------------------------------------------
def _grid_iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    """Discovery counts above _GRID thresholds: 8/7/6/5/4; OOS: 9/7/6/5/4.

    Values are stepped so each higher threshold sheds exactly one trigger —
    the per-cell families differ, which is what the BH accounting is about.
    """
    disc_dates = [dt.date(2023, 1, 9) + dt.timedelta(days=7 * i) for i in range(8)]
    disc_vals = [15.0, 25.0, 35.0, 45.0, 55.0, 56.0, 57.0, 58.0]
    oos_dates = [dt.date(2023, 7, 3) + dt.timedelta(days=7 * i) for i in range(9)]
    oos_vals = [15.0, 16.0, 25.0, 35.0, 45.0, 55.0, 56.0, 57.0, 58.0]
    return pd.DataFrame(
        {
            "trade_date": disc_dates + oos_dates,
            "grid_signal": disc_vals + oos_vals,
        }
    )


def _fake_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [10.0 * (i + 1) if i % 2 == 0 else -5.0 for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def _queue_binom(values: list[float]):
    """FIFO binomial stub: the runner consumes (disc, oos) per cell in order."""
    queue = list(values)

    def _stub(_wins: int, _n: int, _p: float) -> float:
        return queue.pop(0)

    return _stub


def _grid_hyp(
    grid: tuple[float, ...] = _GRID,
    *,
    edge_id: str = "EDGE-GRID-TEST",
    cid: str = "CAMP-GRIDTEST000001",
) -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-GRID-TEST",
        sleeve_id="SIM-grid",
        edge_id=edge_id,
        mechanism="hermetic threshold-grid fixture (PR-GATE-GRID-045)",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "correlation_id": cid,
            "family": "vol_pricing",
            "readiness": "runnable",
            "dataset": "cores",
            "trigger_column": "grid_signal",
            "trigger_op": ">",
            "trigger_threshold": None,
            "trigger_threshold_grid": list(grid),
            "structure": "iron_condor",
            "universe": ("SPY",),
        },
    )


def _make_runner(tmp_path: Path, **overrides: object) -> EdgeCampaignRunner:
    defaults: dict[str, object] = {
        "discovery_window": _DISC,
        "oos_window": _OOS,
        "iv_loader": _grid_iv_loader,
        "chain_loader": lambda _t, _d: None,
        "underlying_loader": lambda _t, _d: None,
        "ic_sim": _fake_sim,
        "binom_test": _queue_binom([0.9] * 10),
        "artifact_dir": tmp_path / "art",
    }
    defaults.update(overrides)
    return EdgeCampaignRunner(**defaults)  # type: ignore[arg-type]


# --- regression: the single-threshold path is byte-identical to pre-PR main ---
# Captured on this branch's merge base (main 7cad5a6 + #155) BEFORE the grid
# path landed: the same fixture campaign must keep producing these bytes.
_BARE_THRESHOLD_PIN = (
    '{"binom_p": 0.04, "cells": [{"cell_id": "EDGE-GOLDEN-PIN-bare-threshold-primary", '
    '"metrics": {"n_events_discovery": 4.0, "n_events_oos": 4.0}, "p_value": 0.04, '
    '"signal_id": "EDGE-GOLDEN-PIN-bare-threshold", "verdict": "FAIL"}], '
    '"edges": [6.0, 1.0, 9.5, 3.0], "event_times": ["2023-02-01T00:00:00+00:00", '
    '"2023-03-01T00:00:00+00:00", "2023-04-03T00:00:00+00:00", "2023-06-01T00:00:00+00:00"], '
    '"n_study": 1, "net_pnls": [-5.0, -5.0, 10.0, 30.0], '
    '"oos_event_times": ["2023-08-01T00:00:00+00:00", "2023-09-01T00:00:00+00:00", '
    '"2023-10-02T00:00:00+00:00", "2023-11-01T00:00:00+00:00"], '
    '"oos_net_stopfill": [-5.0, 30.0, 10.0, -5.0], "status": "ok"}'
)

# Amended twice. PR-DATA-TRUST-048: the artifact gained the deterministic
# "coverage" block (registry absent + no runtime tripwire attrs -> status
# "unknown", covered=true — the fail-safe that keeps burial behaviour
# identical). PR-P1-PER-TRIAL: the artifact gained the additive "per_trial"
# evidence block (raw per-event net-PnL + event/exit times + unrounded
# per-trial Sharpe; no gate/ledger consumer — the CampaignResult pin above
# proves the gate inputs are byte-identical). Amended again by R-8
# (delisting-mid-hold convention): the artifact gained the "sim_skips"
# per-window skip-reason counts (empty here — the fake sim skips nothing).
# Amended again by #57 (cleaning-attrition accounting): the artifact gained
# the additive ordered "attrition" waterfall (loaded 9 -> missing_column 9
# -> threshold_filter drops the one sub-90 row -> dedup 8 (all distinct
# dates) -> window_partition 8 (both windows cover the sample); no
# gate/ledger consumer — the CampaignResult pin above proves the gate inputs
# are byte-identical). Amended again by B3 (SESSION-27
# add.18 B-queue; EDGE-15 audit findings 3/9): per_trial legs gained the
# additive aligned "edges" / "tickers" / "exit_reasons" arrays (AUC /
# path-IC now recomputable from the artifact alone; concentration
# auditable), and the artifact gained the campaign-level
# "feature_snapshot" block (the at-trigger feature values; lake datasets
# carry the trigger column only). Delta verified additive-only at re-pin:
# every pre-existing key byte-identical, gate-input result pin untouched.
# Amended once more in the B3 review round: feature_snapshot gained the
# additive "population" honesty note (delta additive-only, re-verified).
# Amended by B5 STAGE 1 (SESSION-29 add.9): the artifact gained the
# additive top-level "binom_null" CORE block ({null_version: "v0-half",
# p0_discovery: 0.5, p0_oos: 0.5} — the null the runner ACTUALLY used;
# ZERO gate change; no reported_drift on unmanaged campaigns — the bars
# pass runs on managed campaigns only). Delta verified additive-only at
# re-pin: every pre-existing key-path byte-identical; the gate-input
# result pin is untouched.
# Every other byte is the pre-grid pin, unchanged.
_BARE_THRESHOLD_ARTIFACT_PIN = """{
  "attrition": [
    {
      "n_dropped": 0,
      "n_in": 9,
      "reason": "rows loaded from the ORATS lake across the resolved universe (pre-cleaning intake)",
      "step": "loaded"
    },
    {
      "n_dropped": 0,
      "n_in": 9,
      "reason": "ticker dataset lacked the trigger column cores.iv_pctile_1y",
      "step": "missing_trigger_column"
    },
    {
      "n_dropped": 1,
      "n_in": 9,
      "reason": "signal did not cross the trigger predicate cores.iv_pctile_1y > 90.0",
      "step": "threshold_filter"
    },
    {
      "n_dropped": 0,
      "n_in": 8,
      "reason": "multiple same-day threshold crossings collapsed to one entry per (ticker, trade_date) (LOCK-031)",
      "step": "dedup_per_trade_date"
    },
    {
      "n_dropped": 0,
      "n_in": 8,
      "reason": "signal date fell outside both the discovery and OOS windows",
      "step": "window_partition"
    }
  ],
  "binom_null": {
    "null_version": "v0-half",
    "p0_discovery": 0.5,
    "p0_oos": 0.5
  },
  "correlation_id": "CAMP-GOLDENPIN045",
  "coverage": {
    "blind_trading_days": {
      "discovery": 0,
      "oos": 0
    },
    "covered": true,
    "dataset": "cores",
    "discovery_window": [
      "2023-01-01",
      "2023-06-30"
    ],
    "gaps": [],
    "oos_window": [
      "2023-07-01",
      "2023-12-31"
    ],
    "status": "unknown",
    "universe": [
      "SPY"
    ]
  },
  "discovery_window": [
    "2023-01-01",
    "2023-06-30"
  ],
  "edge_id": "EDGE-GOLDEN-PIN-bare-threshold",
  "feature_snapshot": {
    "columns": [
      "iv_pctile_1y"
    ],
    "population": "deduped (ticker, trade_date) union of the campaign's trigger frames (all grid cells); a superset of any single cell's priced events",
    "ticker": [
      "SPY",
      "SPY",
      "SPY",
      "SPY",
      "SPY",
      "SPY",
      "SPY",
      "SPY"
    ],
    "trade_date": [
      "2023-02-01",
      "2023-03-01",
      "2023-04-03",
      "2023-06-01",
      "2023-08-01",
      "2023-09-01",
      "2023-10-02",
      "2023-11-01"
    ],
    "values": {
      "iv_pctile_1y": [
        96.0,
        91.0,
        99.5,
        93.0,
        97.0,
        92.5,
        98.25,
        90.5
      ]
    }
  },
  "hypothesis_id": "H-GOLDEN-PIN",
  "n_events_discovery": 4,
  "n_events_oos": 4,
  "oos_window": [
    "2023-07-01",
    "2023-12-31"
  ],
  "per_trial": {
    "discovery": {
      "edges": [
        6.0,
        1.0,
        9.5,
        3.0
      ],
      "event_times": [
        "2023-02-01T00:00:00+00:00",
        "2023-03-01T00:00:00+00:00",
        "2023-04-03T00:00:00+00:00",
        "2023-06-01T00:00:00+00:00"
      ],
      "exit_reasons": [
        null,
        null,
        null,
        null
      ],
      "exit_times": [
        null,
        null,
        null,
        null
      ],
      "net_pnls": [
        -5.0,
        -5.0,
        10.0,
        30.0
      ],
      "sharpe_per_event": 0.4522670168666454,
      "tickers": [
        "SPY",
        "SPY",
        "SPY",
        "SPY"
      ]
    },
    "oos": {
      "edges": [
        7.0,
        2.5,
        8.25,
        0.5
      ],
      "event_times": [
        "2023-08-01T00:00:00+00:00",
        "2023-09-01T00:00:00+00:00",
        "2023-10-02T00:00:00+00:00",
        "2023-11-01T00:00:00+00:00"
      ],
      "exit_reasons": [
        null,
        null,
        null,
        null
      ],
      "exit_times": [
        null,
        null,
        null,
        null
      ],
      "net_pnls": [
        -5.0,
        30.0,
        10.0,
        -5.0
      ],
      "sharpe_per_event": 0.4522670168666454,
      "tickers": [
        "SPY",
        "SPY",
        "SPY",
        "SPY"
      ]
    }
  },
  "regime_conditioning": false,
  "sim_skips": {
    "discovery": {},
    "oos": {}
  },
  "sleeve_id": "SIM-golden",
  "structure": "iron_condor",
  "structure_params": {
    "long_delta": null,
    "short_delta": null,
    "target_dte": null,
    "target_dte_high": null,
    "target_dte_low": null
  },
  "trigger": "cores.iv_pctile_1y > 90.0"
}"""


def _pin_payload(result: CampaignResult) -> str:
    return json.dumps(
        {
            "status": result.status,
            "n_study": result.n_study,
            "binom_p": result.binom_p,
            "net_pnls": result.net_pnls,
            "edges": result.edges,
            "event_times": [t.isoformat() for t in result.event_times],
            "oos_net_stopfill": result.oos_net_stopfill,
            "oos_event_times": [t.isoformat() for t in result.oos_event_times],
            "cells": [
                {
                    "cell_id": c.cell_id,
                    "signal_id": c.signal_id,
                    "verdict": c.verdict,
                    "p_value": c.p_value,
                    "metrics": c.metrics,
                }
                for c in result.cells
            ],
        },
        sort_keys=True,
    )


def _golden_iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    dates = [
        dt.date(2023, 2, 1),
        dt.date(2023, 3, 1),
        dt.date(2023, 4, 3),
        dt.date(2023, 5, 1),
        dt.date(2023, 6, 1),
        dt.date(2023, 8, 1),
        dt.date(2023, 9, 1),
        dt.date(2023, 10, 2),
        dt.date(2023, 11, 1),
    ]
    vals = [96.0, 91.0, 99.5, 89.0, 93.0, 97.0, 92.5, 98.25, 90.5]
    return pd.DataFrame({"trade_date": dates, "iv_pctile_1y": vals})


def test_bare_threshold_campaign_is_byte_identical_to_pre_grid_main(tmp_path: Path) -> None:
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_golden_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_sim,
        binom_test=lambda _k, _n, _p: 0.04,
        artifact_dir=tmp_path / "art",
        # Hermetic: pin the coverage block to the registry-absent UNKNOWN case
        # (PR-DATA-TRUST-048) so the golden never reads the repo registry.
        coverage_registry_path=tmp_path / "absent_registry.yaml",
    )
    hyp = Hypothesis(
        hypothesis_id="H-GOLDEN-PIN",
        sleeve_id="SIM-golden",
        edge_id="EDGE-GOLDEN-PIN-bare-threshold",
        mechanism="golden-pin fixture: bare-threshold lake campaign must stay byte-identical",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "correlation_id": "CAMP-GOLDENPIN045",
            "family": "vol_pricing",
            "readiness": "runnable",
            "dataset": "cores",
            "trigger_column": "iv_pctile_1y",
            "trigger_op": ">",
            "trigger_threshold": 90.0,
            "structure": "iron_condor",
            "universe": ("SPY",),
        },
    )
    result = runner.run(hyp, regime_conditioning=False)
    assert _pin_payload(result) == _BARE_THRESHOLD_PIN
    artifact = Path(result.artifact_uri.removeprefix("file://")).read_text(encoding="utf-8")
    assert artifact == _BARE_THRESHOLD_ARTIFACT_PIN


# --- n_study: every cell counted, and it deflates BOTH gate helpers -----------
def test_n_study_equals_grid_size_and_deflates_dsr(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path)
    result = runner.run(_grid_hyp(), regime_conditioning=False)
    assert result.status == "ok"
    assert result.n_study == len(_GRID)

    # The deflation is real, not notation: the SAME series scores a strictly
    # lower DSR under the grid's n_study=5 than under n_study=1, in both the
    # Stage-B gate and the delta-1 OOS verdict (n >= 30 so DSR is finite).
    # Probe amplitude re-cut 1.5 -> 0.6 under STAGED LOCK-027 amendment 003:
    # this anti-persistent oscillator's HAC observed_sr is LARGER than its iid
    # reading (its long-run variance is below its marginal variance), so at
    # the old amplitude both DSRs saturate to 1.0 at float precision and the
    # strict inequality cannot be observed. At 0.6 the probe sits mid-scale
    # (DSR 0.9692 vs 0.7508) and the deflation is measurable again.
    times = [datetime(2021, 1, 1, tzinfo=UTC) + dt.timedelta(days=18 * i) for i in range(40)]
    series = [0.6 if i % 3 else -1.0 for i in range(40)]
    edges = [float(i % 7) for i in range(40)]
    b1 = stage_b_gate(net_pnls=series, edges=edges, event_times=times, n_study=1)
    b5 = stage_b_gate(net_pnls=series, edges=edges, event_times=times, n_study=5)
    assert b5.dsr < b1.dsr
    assert b5.min_btl_events > b1.min_btl_events
    d1 = delta1_oos_verdict(net_stopfill=series, binom_p=0.01, event_times=times, n_trials=1)
    d5 = delta1_oos_verdict(net_stopfill=series, binom_p=0.01, event_times=times, n_trials=5)
    assert d5.dsr < d1.dsr
    assert d5.min_btl_events > d1.min_btl_events


# --- BH selection: largest SURVIVING threshold, OOS leg untouched -------------
def test_bh_selection_picks_largest_surviving_threshold(tmp_path: Path) -> None:
    # Discovery p per cell: [0.001, 0.002, 0.2, 0.9, 0.9] -> BH(q=0.10, m=5)
    # rejects the first two nulls only. Survivors = thr 10 and thr 20; the
    # pre-declared rule selects thr 20 (largest surviving) — NOT thr 10 (the
    # smallest p / "best" cell) and NOT thr 50 (largest overall).
    queue = [0.001, 0.5, 0.002, 0.03, 0.2, 0.6, 0.9, 0.7, 0.9, 0.8]
    runner = _make_runner(tmp_path, binom_test=_queue_binom(queue))
    result = runner.run(_grid_hyp(), regime_conditioning=False)

    selected = [c for c in result.cells if c.metrics["selected"] == 1.0]
    assert len(selected) == 1
    assert selected[0].metrics["threshold"] == 20.0
    # Selection forwarded the SELECTED cell's OOS binomial p to the gate —
    # not its discovery p (0.002), not the best cell's OOS p (0.5).
    assert result.binom_p == 0.03
    # BH outcomes recorded per cell.
    assert [c.metrics["bh_fdr_pass"] for c in result.cells] == [1.0, 1.0, 0.0, 0.0, 0.0]
    # The gate series is the selected cell's (7 discovery events at thr 20).
    assert len(result.net_pnls) == 7
    assert selected[0].verdict == "FAIL"  # the single bury-on-fail target
    artifact = json.loads(Path(result.artifact_uri.removeprefix("file://")).read_text())
    assert artifact["grid"]["gate_threshold"] == 20.0
    assert artifact["grid"]["gate_basis"] == "bh_selected"


def test_dropping_bh_for_naive_alpha_would_fail(tmp_path: Path) -> None:
    # Mutation guard: cell thr-10's discovery p = 0.049 clears a naive
    # per-cell 0.05 level but NOT the BH step-up (0.049 > q*1/m = 0.02 with
    # every other cell at 0.9). BH must yield NO survivor: nothing SELECTED,
    # no discovery significance forwarded (binom_p = 1.0), and the gate
    # representative is the best-sampled cell (thr 10, 8 events) chosen on
    # POWER, never on its p-value. Replacing the benjamini_hochberg step with
    # a raw alpha comparison selects thr 10 as a SURVIVOR and forwards its
    # OOS p (0.123) — this test fails.
    queue = [0.049, 0.123, 0.9, 0.5, 0.9, 0.6, 0.9, 0.7, 0.9, 0.8]
    runner = _make_runner(tmp_path, binom_test=_queue_binom(queue))
    result = runner.run(_grid_hyp(), regime_conditioning=False)

    assert all(c.metrics["selected"] == 0.0 for c in result.cells)
    assert all(c.metrics["bh_fdr_pass"] == 0.0 for c in result.cells)
    assert result.binom_p == 1.0
    fails = [c for c in result.cells if c.verdict == "FAIL"]
    assert [c.metrics["threshold"] for c in fails] == [10.0]
    # Gate series = the best-sampled thr-10 cell (8 discovery / 9 OOS events).
    assert len(result.net_pnls) == 8
    assert len(result.oos_net_stopfill) == 9


# --- no-survivor routing through the existing gate semantics ------------------
def test_no_survivor_starved_family_routes_underpowered(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path)  # all p = 0.9 -> no survivor
    result = runner.run(_grid_hyp(), regime_conditioning=False)
    gate = evaluate_gate(result)
    assert gate.verdict == "UNDERPOWERED"  # 4 events < 30: no FAIL, no cemetery
    assert gate.advanced is False


def test_no_survivor_powered_family_routes_fail(tmp_path: Path) -> None:
    # A well-sampled family with no BH survivor is an ANSWER, not a power
    # problem: every cell fires on all 40 dates (so the best-sampled rule
    # tie-breaks to the LARGEST threshold, 50), the representative carries
    # n >= max(30, minBTL) events spanning multiple years, binom_p = 1.0
    # forces the delta-1 confirmatory leg to FAIL, and the loop buries the
    # edge once.
    disc = (dt.date(2020, 1, 1), dt.date(2022, 12, 31))
    oos = (dt.date(2023, 1, 1), dt.date(2025, 12, 31))

    def _dense_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        disc_dates = [dt.date(2020, 1, 6) + dt.timedelta(days=27 * i) for i in range(40)]
        oos_dates = [dt.date(2023, 1, 2) + dt.timedelta(days=27 * i) for i in range(40)]
        dates = disc_dates + oos_dates
        vals = [60.0 + (i % 13) for i in range(len(dates))]  # all cells fire daily
        return pd.DataFrame({"trade_date": dates, "grid_signal": vals})

    runner = _make_runner(
        tmp_path,
        discovery_window=disc,
        oos_window=oos,
        iv_loader=_dense_loader,
        binom_test=_queue_binom([0.9] * 10),
    )
    result = runner.run(_grid_hyp(cid="CAMP-GRIDTEST000002"), regime_conditioning=False)
    assert result.binom_p == 1.0
    assert len(result.net_pnls) == 40
    gate = evaluate_gate(result)
    assert gate.verdict == "FAIL"
    assert gate.advanced is False


# --- the family is fully reported; burial is the edge, once -------------------
def test_cells_carry_every_threshold_with_metrics(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path)
    result = runner.run(_grid_hyp(), regime_conditioning=False)

    assert [c.cell_id for c in result.cells] == [f"EDGE-GRID-TEST-thr{t:g}" for t in _GRID]
    assert [c.metrics["threshold"] for c in result.cells] == list(_GRID)
    assert [c.metrics["n_events_discovery"] for c in result.cells] == [8.0, 7.0, 6.0, 5.0, 4.0]
    assert [c.metrics["n_events_oos"] for c in result.cells] == [9.0, 7.0, 6.0, 5.0, 4.0]
    for cell in result.cells:
        assert cell.signal_id == "EDGE-GRID-TEST"
        for key in (
            "n_triggers_discovery",
            "n_triggers_oos",
            "binom_p_discovery",
            "binom_p_oos",
            "bh_fdr_pass",
            "selected",
        ):
            assert key in cell.metrics

    # The artifact records the whole family for the Board.
    artifact = json.loads(Path(result.artifact_uri.removeprefix("file://")).read_text())
    assert artifact["grid"]["thresholds"] == list(_GRID)
    assert artifact["grid"]["n_study"] == 5
    assert len(artifact["grid"]["cells"]) == 5
    assert artifact["grid"]["selected_threshold"] is None
    # The gate representative is auditable from the artifact alone: with no
    # survivor it is the best-sampled cell (thr 10, 8 discovery events).
    assert artifact["grid"]["gate_threshold"] == 10.0
    assert artifact["grid"]["gate_basis"] == "best_sampled"


def test_gate_fail_buries_the_edge_once_with_the_grid_in_the_reason(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path)
    result = runner.run(_grid_hyp(), regime_conditioning=False)

    # Exactly one bury-on-fail target across the family (a threshold value is
    # not a signal): the loop's cemetery write on an overall gate FAIL must
    # produce ONE row for the edge id, with the grid in the retirement reason.
    cemetery = tmp_path / "cemetery.parquet"
    buried = write_failed_cells(cemetery, result.cells, now=datetime(2026, 6, 12, tzinfo=UTC))
    assert buried == 1
    df = pd.read_parquet(cemetery)
    assert df["signal_id"].tolist() == ["EDGE-GRID-TEST"]
    reason = df["retirement_reason"].iloc[0]
    for threshold in _GRID:
        assert f"grid_thr_{threshold:g}" in reason


def test_lock031_dedup_holds_per_cell(tmp_path: Path) -> None:
    def _dup_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        base = _grid_iv_loader(ticker, dataset, start=start, end=end)
        return pd.concat([base, base, base], ignore_index=True)  # 3 rows per day

    runner = _make_runner(tmp_path, iv_loader=_dup_loader)
    result = runner.run(_grid_hyp(cid="CAMP-GRIDTEST000003"), regime_conditioning=False)
    # Triggers collapse to one event per (ticker, trade_date) in EVERY cell.
    assert [c.metrics["n_triggers_discovery"] for c in result.cells] == [8.0, 7.0, 6.0, 5.0, 4.0]
    assert [c.metrics["n_triggers_oos"] for c in result.cells] == [9.0, 7.0, 6.0, 5.0, 4.0]


# --- P-2: report-only CSCV PBO diagnostic on grid campaigns -------------------
def _pbo_cell(days: list[dt.datetime], net_pnls: list[float]) -> dict[str, object]:
    """A minimal cell_rows entry carrying only what _grid_pbo reads."""
    return {"event_times": days, "net_pnls": net_pnls}


def _pbo_days(n: int) -> list[dt.datetime]:
    return [datetime(2023, 1, 2, tzinfo=UTC) + dt.timedelta(days=i) for i in range(n)]


def test_grid_pbo_flip_case_is_one(tmp_path: Path) -> None:
    # Hand-computable CSCV: 2 cells over T=4 days -> S=2 slices of size 2, half=1,
    # so 2 combinatorial splits. Cell A wins slice-0 in-sample but loses it out-of-
    # sample (and vice-versa for cell B): the in-sample winner is at/below the OOS
    # median in BOTH splits -> PBO = 1.0.
    del tmp_path
    days = _pbo_days(4)
    a = _pbo_cell(days, [2.0, 1.0, -2.0, -1.0])
    b = _pbo_cell(days, [-2.0, -1.0, 2.0, 1.0])
    block = _grid_pbo([a, b])
    assert block == {
        "value": 1.0,
        "n_configs": 2,
        "n_days": 4,
        "method": "cscv",
        "reason": None,
    }


def test_grid_pbo_dominance_case_is_zero(tmp_path: Path) -> None:
    # Cell A is above cell B in every slice, in-sample AND out-of-sample: the
    # in-sample winner is always top OOS -> PBO = 0.0.
    del tmp_path
    days = _pbo_days(4)
    a = _pbo_cell(days, [2.0, 1.0, 2.0, 1.0])
    b = _pbo_cell(days, [-2.0, -1.0, -2.0, -1.0])
    assert _grid_pbo([a, b])["value"] == 0.0


def test_grid_pbo_null_reason_under_two_cells() -> None:
    block = _grid_pbo([_pbo_cell(_pbo_days(8), [1.0] * 8)])
    assert block["value"] is None
    assert block["n_configs"] == 1
    assert block["method"] == "cscv"
    assert "needs >=2 grid cells" in str(block["reason"])


def test_grid_pbo_null_reason_too_few_days() -> None:
    days = _pbo_days(3)
    block = _grid_pbo([_pbo_cell(days, [1.0, 2.0, 3.0]), _pbo_cell(days, [3.0, 2.0, 1.0])])
    assert block["value"] is None
    assert block["n_days"] == 3
    assert "needs >=4 aligned discovery event-days" in str(block["reason"])


def test_grid_campaign_reports_pbo_on_result_and_artifact(tmp_path: Path) -> None:
    # The default 5-cell fixture: discovery union = 8 days across 5 cells ->
    # CSCV runs and the value rides BOTH the result and the artifact. Report-
    # only: it changes no verdict (the gate never reads .pbo).
    runner = _make_runner(tmp_path)
    result = runner.run(_grid_hyp(cid="CAMP-GRIDTEST000004"), regime_conditioning=False)
    assert result.pbo == {
        "value": 0.5,
        "n_configs": 5,
        "n_days": 8,
        "method": "cscv",
        "reason": None,
    }
    artifact = json.loads(Path(result.artifact_uri.removeprefix("file://")).read_text())
    assert artifact["pbo"] == result.pbo


def test_grid_campaign_pbo_null_reason_for_short_family(tmp_path: Path) -> None:
    # A well-formed grid whose discovery union has < 4 event-days records an
    # honest null-reason on the artifact — never a fabricated number.
    def _short_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        disc = [dt.date(2023, 1, 9), dt.date(2023, 1, 16), dt.date(2023, 1, 23)]
        oos = [dt.date(2023, 7, 3), dt.date(2023, 7, 10), dt.date(2023, 7, 17)]
        vals = [55.0, 56.0, 57.0]  # every cell fires on every day (above thr 50)
        return pd.DataFrame({"trade_date": disc + oos, "grid_signal": vals + vals})

    runner = _make_runner(tmp_path, iv_loader=_short_loader)
    result = runner.run(_grid_hyp(cid="CAMP-GRIDTEST000005"), regime_conditioning=False)
    assert result.pbo is not None
    assert result.pbo["value"] is None
    assert "needs >=4 aligned discovery event-days" in str(result.pbo["reason"])
    artifact = json.loads(Path(result.artifact_uri.removeprefix("file://")).read_text())
    assert artifact["pbo"]["value"] is None


# --- EdgeSpec pre-registration shape ------------------------------------------
def _edge_spec(**overrides: object) -> EdgeSpec:
    fields: dict[str, object] = {
        "edge_id": "EDGE-SHAPE-TEST",
        "title": "shape test",
        "family": "vol_pricing",
        "readiness": "runnable",
        "mechanism": "shape",
        "dataset": "cores",
        "trigger_column": "iv_pctile_1y",
        "trigger_op": ">",
        "trigger_threshold": 90.0,
        "structure": "iron_condor",
        "confirmation": "",
        "stops": "",
    }
    fields.update(overrides)
    return EdgeSpec(**fields)  # type: ignore[arg-type]


def test_edge_spec_grid_xor_scalar() -> None:
    with pytest.raises(ValueError, match="exactly one of"):
        _edge_spec(trigger_threshold_grid=(50.0, 70.0))  # both set
    with pytest.raises(ValueError, match="exactly one of"):
        _edge_spec(trigger_threshold=None)  # neither set
    spec = _edge_spec(trigger_threshold=None, trigger_threshold_grid=(50.0, 70.0))
    assert spec.trigger_threshold_grid == (50.0, 70.0)


@pytest.mark.parametrize(
    ("grid", "match"),
    [
        ((), "non-empty"),
        ((70.0, 50.0), "strictly ascending"),
        ((50.0, 50.0), "strictly ascending"),
        ((50.0, float("nan")), "finite"),
        ((50.0, float("inf")), "finite"),
    ],
)
def test_edge_spec_bad_grids_rejected(grid: tuple[float, ...], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        _edge_spec(trigger_threshold=None, trigger_threshold_grid=grid)


def test_params_declaring_both_scalar_and_grid_fail_loudly(tmp_path: Path) -> None:
    # A prereg that declares two incompatible trigger contracts must never be
    # silently reinterpreted (the prereg document is written from params
    # verbatim) -- the runner raises before building a spec.
    hyp = _grid_hyp()
    params = dict(hyp.params)
    params["trigger_threshold"] = 60.0  # conflict: grid also declared
    bad = Hypothesis(
        hypothesis_id=hyp.hypothesis_id,
        sleeve_id=hyp.sleeve_id,
        edge_id=hyp.edge_id,
        mechanism=hyp.mechanism,
        as_of=hyp.as_of,
        params=params,
    )
    runner = _make_runner(tmp_path)
    with pytest.raises(ValueError, match="both trigger_threshold and"):
        runner.run(bad, regime_conditioning=False)


def test_edge_spec_grid_requires_greater_than_op() -> None:
    # The pre-declared largest-survivor rule is conservative only for
    # greater-than triggers; a '<' grid would silently invert it.
    with pytest.raises(ValueError, match="requires trigger_op"):
        _edge_spec(
            trigger_threshold=None,
            trigger_threshold_grid=(10.0, 20.0),
            trigger_op="<",
        )
    spec = _edge_spec(
        trigger_threshold=None,
        trigger_threshold_grid=(10.0, 20.0),
        trigger_op=">=",
    )
    assert spec.trigger_op == ">="
