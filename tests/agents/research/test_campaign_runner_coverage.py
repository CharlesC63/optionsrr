"""Runner-side coverage surfacing (PR-DATA-TRUST-048): the 039 tripwire attrs
flow from the loaded frames into CampaignResult.coverage and the artifact —
single-threshold and grid paths alike. Hermetic: fake loaders/sims only."""

from __future__ import annotations

import datetime as dt
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.types import Hypothesis

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))


def _frame(*, coverage_end: str | None) -> pd.DataFrame:
    df = pd.DataFrame(
        {
            "trade_date": [dt.date(2023, 2, 1), dt.date(2023, 8, 1)],
            "iv_pctile_1y": [96.0, 97.0],
        }
    )
    if coverage_end is not None:
        df.attrs["iv_fcst_ratio_coverage_end"] = coverage_end
    return df


def _fake_sim(triggers: pd.DataFrame, **_kw: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl = triggers.copy()
    pnl["net_pnl"] = 1.0
    return pnl, pd.DataFrame()


def _runner(tmp_path: Path, *, coverage_end: str | None) -> EdgeCampaignRunner:
    return EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=lambda _t, _ds, *, start, end: _frame(coverage_end=coverage_end),
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_sim,
        binom_test=lambda _k, _n, _p: 0.04,
        artifact_dir=tmp_path / "art",
        coverage_registry_path=tmp_path / "absent_registry.yaml",
    )


def _hyp(**extra: object) -> Hypothesis:
    params: dict[str, object] = {
        "family": "vol_pricing",
        "readiness": "runnable",
        "dataset": "cores",
        "trigger_column": "iv_pctile_1y",
        "trigger_op": ">",
        "trigger_threshold": 90.0,
        "structure": "iron_condor",
        "universe": ("SPY",),
    }
    params.update(extra)
    return Hypothesis(
        hypothesis_id="H-cov",
        sleeve_id="SIM-cov",
        edge_id="EDGE-COV-runner",
        mechanism="coverage surfacing fixture",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params=params,
    )


def _artifact(result: object) -> dict[str, object]:
    path = Path(str(getattr(result, "artifact_uri", "")).removeprefix("file://"))
    return json.loads(path.read_text(encoding="utf-8"))


def test_runtime_attr_blind_tail_surfaces_gapped_coverage(tmp_path: Path) -> None:
    result = _runner(tmp_path, coverage_end="2023-09-30").run(_hyp(), regime_conditioning=False)
    cov = result.coverage
    assert cov is not None
    assert cov["covered"] is False and cov["status"] == "gapped"
    assert cov["gaps"][0]["id"] == "runtime:iv_fcst_ratio_coverage_end"
    # blind tail 2023-10-01..2023-12-31 inside the OOS window: 65 weekdays
    assert cov["blind_trading_days"] == {"discovery": 0, "oos": 65}
    assert _artifact(result)["coverage"] == cov  # rides on the artifact too


def test_no_attrs_and_no_registry_is_unknown_covered(tmp_path: Path) -> None:
    result = _runner(tmp_path, coverage_end=None).run(_hyp(), regime_conditioning=False)
    cov = result.coverage
    assert cov is not None
    assert cov["covered"] is True and cov["status"] == "unknown"
    assert _artifact(result)["coverage"] == cov


def test_grid_path_surfaces_the_same_runtime_coverage(tmp_path: Path) -> None:
    hyp = _hyp(trigger_threshold=None, trigger_threshold_grid=[90.0, 95.0])
    result = _runner(tmp_path, coverage_end="2023-09-30").run(hyp, regime_conditioning=False)
    cov = result.coverage
    assert cov is not None
    assert cov["covered"] is False and cov["status"] == "gapped"
    assert cov["gaps"][0]["id"] == "runtime:iv_fcst_ratio_coverage_end"
    art = _artifact(result)
    assert art["coverage"] == cov
    assert art["grid"]["n_study"] == 2  # the grid payload is intact alongside


def test_earliest_coverage_end_across_tickers_is_binding(tmp_path: Path) -> None:
    ends = {"SPY": "2023-12-31", "QQQ": "2023-09-30"}

    def loader(ticker: str, _ds: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        return _frame(coverage_end=ends[ticker])

    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_sim,
        binom_test=lambda _k, _n, _p: 0.04,
        artifact_dir=tmp_path / "art",
        coverage_registry_path=tmp_path / "absent_registry.yaml",
    )
    result = runner.run(_hyp(universe=("SPY", "QQQ")), regime_conditioning=False)
    cov = result.coverage
    assert cov is not None and cov["covered"] is False
    assert cov["gaps"][0]["gap_start"] == "2023-10-01"  # QQQ's earlier end binds


def test_blocked_campaign_carries_no_coverage(tmp_path: Path) -> None:
    hyp = _hyp(structure="calendar")  # no engine wired -> blocked_on_engine
    result = _runner(tmp_path, coverage_end="2023-09-30").run(hyp, regime_conditioning=False)
    assert result.status == "blocked_on_engine"
    assert result.coverage is None  # nothing loaded; UNKNOWN by construction
