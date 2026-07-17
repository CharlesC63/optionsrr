"""P-1 per-trial evidence persistence: round-trip the campaign artifact.

Every adjudicated campaign (and every grid configuration) must durably record
its raw per-event net-PnL array, its per-event event/exit timestamps (ISO
strings), and its UNROUNDED per-trial Sharpe — the ledger stores metrics
rounded to 4dp, so the artifact is the only durable full-precision record
(effective-N / empirical Var[SR] / sigma_trial are unrecoverable without it).

Persistence-only: the CampaignResult fields the gate consumes are untouched
(the byte-identical CampaignResult pin lives in test_campaign_runner_grid.py).
"""

from __future__ import annotations

import datetime as dt
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.agents.research.campaign_runner import (
    EdgeCampaignRunner,
    _entry_shift_days,
    _next_weekday,
    _per_event_sharpe,
)
from optionsr.agents.research.edge_backlog import spec_for
from optionsr.agents.research.types import Hypothesis

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_NOW = datetime(2023, 1, 1, tzinfo=UTC)

# Deliberately non-representable per-event PnLs: any 4dp rounding at
# serialization (the ledger's behaviour) would break exact round-trip equality.
_PNL_CYCLE = [1.0 / 3.0, -2.0 / 7.0, 5.0 / 11.0, -3.0 / 13.0, 7.0 / 17.0]


def _hyp(edge_id: str = "EDGE-02-ivpctile-extreme-short") -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-P1",
        sleeve_id=edge_id,
        edge_id=edge_id,
        mechanism="per-trial persistence round-trip fixture",
        as_of=_NOW,
    )


def _iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    if ticker != "SPY":
        return pd.DataFrame(columns=["trade_date", "iv_pctile_1y"])
    rows = [
        ("2023-02-01", 96.0),
        ("2023-03-01", 97.0),
        ("2023-04-03", 98.0),  # discovery (3)
        ("2023-08-01", 99.0),
        ("2023-09-01", 96.5),  # oos (2)
    ]
    return pd.DataFrame({"trade_date": [r[0] for r in rows], "iv_pctile_1y": [r[1] for r in rows]})


def _sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [_PNL_CYCLE[i % len(_PNL_CYCLE)] for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def _sim_with_exit(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl, skips = _sim(triggers, **_kwargs)
    pnl["exit_date"] = [
        pd.Timestamp(d) + pd.Timedelta(days=5) for d in pd.to_datetime(pnl["trade_date"])
    ]
    return pnl, skips


def _make_runner(tmp_path: Path, **overrides: object) -> EdgeCampaignRunner:
    defaults: dict[str, object] = {
        "discovery_window": _DISC,
        "oos_window": _OOS,
        "iv_loader": _iv_loader,
        "chain_loader": lambda _t, _d: None,
        "underlying_loader": lambda _t, _d: None,
        "ic_sim": _sim,
        "binom_test": lambda _k, _n, _p: 0.04,
        "artifact_dir": tmp_path / "art",
    }
    defaults.update(overrides)
    return EdgeCampaignRunner(**defaults)  # type: ignore[arg-type]


def _load_artifact(result_uri: str) -> dict:
    return json.loads(Path(result_uri.removeprefix("file://")).read_text(encoding="utf-8"))


def _expected_sharpe(net_pnls: list[float]) -> float:
    arr = np.asarray(net_pnls, dtype=np.float64)
    return float(arr.mean()) / float(arr.std(ddof=1))


# --- single-threshold path ------------------------------------------------------


def test_single_artifact_round_trips_per_trial_evidence(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path)
    result = runner.run(_hyp(), regime_conditioning=False)
    assert result.status == "ok"
    assert len(result.net_pnls) == 3 and len(result.oos_net_stopfill) == 2

    per_trial = _load_artifact(result.artifact_uri)["per_trial"]

    # (a) per-event net-PnL arrays reload EXACTLY (full float precision).
    assert per_trial["discovery"]["net_pnls"] == result.net_pnls
    assert per_trial["oos"]["net_pnls"] == result.oos_net_stopfill
    # The fixture PnLs are non-representable fractions: a 4dp-rounding
    # serialization (the ledger's) could not have round-tripped them.
    assert result.net_pnls != [round(x, 4) for x in result.net_pnls]

    # (b) per-event event-time arrays as ISO strings, aligned per event.
    assert per_trial["discovery"]["event_times"] == [t.isoformat() for t in result.event_times]
    assert per_trial["oos"]["event_times"] == [t.isoformat() for t in result.oos_event_times]
    # The hermetic iron-condor sim reports no exit_date -> aligned nulls.
    assert per_trial["discovery"]["exit_times"] == [None] * len(result.net_pnls)
    assert per_trial["oos"]["exit_times"] == [None] * len(result.oos_net_stopfill)

    # (c) the UNROUNDED per-trial Sharpe reloads exactly and matches an
    # independent mean/std(ddof=1) recompute at full precision.
    for leg, series in (("discovery", result.net_pnls), ("oos", result.oos_net_stopfill)):
        got = per_trial[leg]["sharpe_per_event"]
        assert got == _expected_sharpe(series)
        assert got == _per_event_sharpe(series)
        assert got != round(got, 4)  # 4dp (the ledger's rounding) would be lossy


def test_exit_times_persist_when_the_sim_reports_exit_date(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path, ic_sim=_sim_with_exit)
    result = runner.run(_hyp(), regime_conditioning=False)
    assert result.status == "ok"

    # The persisted event_times stay signal-keyed (the gate's annualization
    # input) while the sim's exit_date rides on the R9-shifted ENTRY date
    # (EOD trigger observed at t enters at the next weekday) — so the
    # expected exit is next_weekday(signal) + the fixture's 5-day hold.
    shift = _entry_shift_days(spec_for("EDGE-02-ivpctile-extreme-short").dataset)

    def _iso_exit(t: datetime) -> str:
        entry = _next_weekday(t.date(), shift) if shift else t.date()
        e = entry + dt.timedelta(days=5)
        return datetime(e.year, e.month, e.day, tzinfo=UTC).isoformat()

    per_trial = _load_artifact(result.artifact_uri)["per_trial"]
    assert per_trial["discovery"]["exit_times"] == [_iso_exit(t) for t in result.event_times]
    assert per_trial["oos"]["exit_times"] == [_iso_exit(t) for t in result.oos_event_times]


def test_zero_event_campaign_persists_empty_arrays_and_null_sharpe(tmp_path: Path) -> None:
    def _below(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        if ticker != "SPY":
            return pd.DataFrame(columns=["trade_date", "iv_pctile_1y"])
        return pd.DataFrame(
            {"trade_date": ["2023-02-01", "2023-08-01"], "iv_pctile_1y": [50.0, 40.0]}
        )

    runner = _make_runner(tmp_path, iv_loader=_below)
    result = runner.run(_hyp(), regime_conditioning=False)
    assert result.status == "ok" and result.net_pnls == []

    per_trial = _load_artifact(result.artifact_uri)["per_trial"]
    for leg in ("discovery", "oos"):
        assert per_trial[leg]["net_pnls"] == []
        assert per_trial[leg]["event_times"] == []
        assert per_trial[leg]["exit_times"] == []
        assert per_trial[leg]["sharpe_per_event"] is None  # undefined below 2 events


# --- grid path: EVERY configuration persists its own evidence --------------------

_GRID = (10.0, 20.0, 30.0, 40.0, 50.0)


def _grid_iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    disc_dates = [dt.date(2023, 1, 9) + dt.timedelta(days=7 * i) for i in range(8)]
    disc_vals = [15.0, 25.0, 35.0, 45.0, 55.0, 56.0, 57.0, 58.0]
    oos_dates = [dt.date(2023, 7, 3) + dt.timedelta(days=7 * i) for i in range(9)]
    oos_vals = [15.0, 16.0, 25.0, 35.0, 45.0, 55.0, 56.0, 57.0, 58.0]
    return pd.DataFrame({"trade_date": disc_dates + oos_dates, "grid_signal": disc_vals + oos_vals})


def _grid_hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-P1-GRID",
        sleeve_id="SIM-grid",
        edge_id="EDGE-P1-GRID-TEST",
        mechanism="per-trial persistence grid fixture",
        as_of=_NOW,
        params={
            "correlation_id": "CAMP-P1GRIDTEST00001",
            "family": "vol_pricing",
            "readiness": "runnable",
            "dataset": "cores",
            "trigger_column": "grid_signal",
            "trigger_op": ">",
            "trigger_threshold": None,
            "trigger_threshold_grid": list(_GRID),
            "structure": "iron_condor",
            "universe": ("SPY",),
        },
    )


def test_grid_artifact_round_trips_per_trial_evidence_per_configuration(
    tmp_path: Path,
) -> None:
    runner = _make_runner(tmp_path, iv_loader=_grid_iv_loader)
    result = runner.run(_grid_hyp(), regime_conditioning=False)
    assert result.status == "ok"

    artifact = _load_artifact(result.artifact_uri)
    cells = artifact["grid"]["cells"]
    assert len(cells) == len(_GRID)

    for cell in cells:
        per_trial = cell["per_trial"]
        # Arrays align with the cell's own event counts, per configuration.
        assert len(per_trial["discovery"]["net_pnls"]) == cell["n_events_discovery"]
        assert len(per_trial["discovery"]["event_times"]) == cell["n_events_discovery"]
        assert len(per_trial["discovery"]["exit_times"]) == cell["n_events_discovery"]
        assert len(per_trial["oos"]["net_pnls"]) == cell["n_events_oos"]
        assert len(per_trial["oos"]["event_times"]) == cell["n_events_oos"]
        assert len(per_trial["oos"]["exit_times"]) == cell["n_events_oos"]
        # Unrounded per-trial Sharpe per configuration, exact recompute.
        for leg in ("discovery", "oos"):
            series = per_trial[leg]["net_pnls"]
            assert per_trial[leg]["sharpe_per_event"] == _per_event_sharpe(series)

    # Stepped thresholds shed one trigger each: the per-config evidence differs.
    assert [c["n_events_discovery"] for c in cells] == [8, 7, 6, 5, 4]
    # The gate-representative cell's persisted series IS the in-memory gate
    # series (exact float equality — nothing was rounded on the way to disk).
    gate_threshold = artifact["grid"]["gate_threshold"]
    gate_cell = next(c for c in cells if c["threshold"] == gate_threshold)
    assert gate_cell["per_trial"]["discovery"]["net_pnls"] == result.net_pnls
    assert gate_cell["per_trial"]["oos"]["net_pnls"] == result.oos_net_stopfill
    assert gate_cell["per_trial"]["discovery"]["event_times"] == [
        t.isoformat() for t in result.event_times
    ]
    assert gate_cell["per_trial"]["oos"]["event_times"] == [
        t.isoformat() for t in result.oos_event_times
    ]
