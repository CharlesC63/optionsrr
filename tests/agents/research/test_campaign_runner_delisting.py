"""R-8 delisting-mid-hold convention — runner-level ledger visibility.

Pre-R-8 the runner discarded the sims' structured skips frames
(``pnl_df, _skips = sim(...)``): a position held past the end of a name's
data (delisting / merger / acquisition mid-hold) vanished from the campaign
series with NO trace in the artifact. These tests pin the fix: ``_price``
returns the skips, and the campaign artifact records per-window
``sim_skips`` reason counts — on the single-threshold path, the grid path,
and end-to-end through the REAL iron-condor sim.
"""

from __future__ import annotations

import datetime as dt
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.types import Hypothesis
from optionsr.sleeves.A.iron_condor_sim import simulate_iron_condor_pnl

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))

# Last date with an underlying print (see tests/sleeves/A/test_delisting_convention.py).
_DELIST_DATE = dt.date(2023, 2, 19)

# R9 shifts each signal date t to a t+1 entry; the sim sees ENTRY dates.
# Signal 2023-01-05 -> entry 2023-01-06 -> expiry 2023-02-05 (survives);
# signal 2023-02-01 -> entry 2023-02-02 -> expiry 2023-03-04 (past the delist).
_SKIP_ENTRY_DATE = dt.date(2023, 2, 2)


def _iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    if ticker != "SPY":
        return pd.DataFrame(columns=["trade_date", "iv_pctile_1y"])
    return pd.DataFrame({"trade_date": ["2023-01-05", "2023-02-01"], "iv_pctile_1y": [96.0, 97.0]})


def _chain_loader(_ticker: str, on_date: dt.date) -> pd.DataFrame | None:
    if on_date > _DELIST_DATE:
        return None
    expiry = on_date + dt.timedelta(days=30)
    rows = [
        (80.0, 0.84, 20.0, 21.0, 0.50, 0.60),
        (90.0, 0.70, 12.0, 12.5, 1.50, 1.60),
        (110.0, 0.30, 1.40, 1.50, 10.0, 10.5),
        (120.0, 0.16, 0.40, 0.50, 19.0, 19.5),
    ]
    return pd.DataFrame(
        {
            "strike": [r[0] for r in rows],
            "delta": [r[1] for r in rows],
            "callBidPrice": [r[2] for r in rows],
            "callAskPrice": [r[3] for r in rows],
            "putBidPrice": [r[4] for r in rows],
            "putAskPrice": [r[5] for r in rows],
            "expirDate": [expiry] * len(rows),
            "dte": [30] * len(rows),
            "callOpenInterest": [100.0] * len(rows),
            "callVolume": [100.0] * len(rows),
            "putOpenInterest": [100.0] * len(rows),
            "putVolume": [100.0] * len(rows),
        }
    )


def _underlying_loader(_ticker: str, on_date: dt.date) -> float | None:
    return 100.0 if on_date <= _DELIST_DATE else None


def _artifact(result) -> dict:
    return json.loads(Path(result.artifact_uri.removeprefix("file://")).read_text())


def test_delisted_mid_hold_event_is_ledger_visible_in_artifact(tmp_path: Path) -> None:
    """End-to-end with the REAL iron-condor sim: the excluded event's
    disposition lands in the artifact — not a silent drop."""
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_iv_loader,
        chain_loader=_chain_loader,
        underlying_loader=_underlying_loader,
        ic_sim=simulate_iron_condor_pnl,
        artifact_dir=tmp_path / "art",
        coverage_registry_path=tmp_path / "absent_registry.yaml",
    )
    hyp = Hypothesis(
        hypothesis_id="H-DELIST",
        sleeve_id="EDGE-02-ivpctile-extreme-short",
        edge_id="EDGE-02-ivpctile-extreme-short",
        mechanism="delisting-mid-hold regression fixture (R-8)",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
    )
    result = runner.run(hyp, regime_conditioning=False)

    assert result.status == "ok"
    # Only the surviving event is in the sample (the pinned exclusion)...
    assert len(result.net_pnls) == 1
    assert [e.date() for e in result.event_times] == [dt.date(2023, 1, 5)]
    # ...and the excluded one is ledger-visible with its structured reason.
    artifact = _artifact(result)
    assert artifact["sim_skips"]["discovery"] == {"missing_underlying_close": 1}
    assert artifact["sim_skips"]["oos"] == {}


def _fake_skipping_sim(
    triggers: pd.DataFrame, **_kwargs: object
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Price every event except the delist-shaped entry date (structured skip)."""
    flat = triggers[["ticker", "trade_date"]].copy()
    is_skip = flat["trade_date"].map(lambda d: pd.Timestamp(d).date() == _SKIP_ENTRY_DATE)
    pnl = flat[~is_skip].copy()
    pnl["net_pnl"] = [10.0 * (i + 1) for i in range(len(pnl))]
    skips = flat[is_skip].copy()
    skips["reason"] = "missing_underlying_close"
    skips["detail"] = "fixture: bars end mid-hold"
    return pnl, skips[["ticker", "trade_date", "reason", "detail"]]


def test_single_threshold_artifact_counts_skip_reasons(tmp_path: Path) -> None:
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_skipping_sim,
        binom_test=lambda _k, _n, _p: 0.5,
        artifact_dir=tmp_path / "art",
        coverage_registry_path=tmp_path / "absent_registry.yaml",
    )
    hyp = Hypothesis(
        hypothesis_id="H-DELIST-FAKE",
        sleeve_id="EDGE-02-ivpctile-extreme-short",
        edge_id="EDGE-02-ivpctile-extreme-short",
        mechanism="hermetic skip-surfacing fixture (R-8)",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
    )
    result = runner.run(hyp, regime_conditioning=False)
    artifact = _artifact(result)
    assert artifact["sim_skips"] == {
        "discovery": {"missing_underlying_close": 1},
        "oos": {},
    }
    assert len(result.net_pnls) == 1  # the skipped event stays out of the series


def test_grid_artifact_counts_skip_reasons_per_cell_and_for_gate_cell(tmp_path: Path) -> None:
    def _grid_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        # thr 10 fires on all three discovery dates; thr 20 sheds the first.
        # 2023-02-01 (entry 2023-02-02) is the delist-shaped event in BOTH cells.
        return pd.DataFrame(
            {
                "trade_date": ["2023-01-05", "2023-02-01", "2023-03-01"],
                "grid_signal": [15.0, 25.0, 26.0],
            }
        )

    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_grid_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_skipping_sim,
        binom_test=lambda _k, _n, _p: 0.9,  # no BH survivor -> best-sampled gate cell
        artifact_dir=tmp_path / "art",
        coverage_registry_path=tmp_path / "absent_registry.yaml",
    )
    hyp = Hypothesis(
        hypothesis_id="H-DELIST-GRID",
        sleeve_id="SIM-delist-grid",
        edge_id="EDGE-DELIST-GRID",
        mechanism="hermetic grid skip-surfacing fixture (R-8)",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "family": "vol_pricing",
            "readiness": "runnable",
            "dataset": "cores",
            "trigger_column": "grid_signal",
            "trigger_op": ">",
            "trigger_threshold": None,
            "trigger_threshold_grid": [10.0, 20.0],
            "structure": "iron_condor",
            "universe": ("SPY",),
        },
    )
    result = runner.run(hyp, regime_conditioning=False)
    artifact = _artifact(result)
    # Gate cell (best-sampled = thr 10) skips mirror the single-threshold shape.
    assert artifact["grid"]["gate_threshold"] == 10.0
    assert artifact["sim_skips"] == {
        "discovery": {"missing_underlying_close": 1},
        "oos": {},
    }
    # Every cell reports its own counts (the delist event fires in both).
    for cell in artifact["grid"]["cells"]:
        assert cell["sim_skips_discovery"] == {"missing_underlying_close": 1}
        assert cell["sim_skips_oos"] == {}
