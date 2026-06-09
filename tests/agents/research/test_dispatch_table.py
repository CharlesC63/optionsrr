"""Dispatch-table parity + end-to-end campaign routing for PR-SIM-01.

(1) ``_SIM_DISPATCH`` and ``_STRUCTURES_WITH_ENGINE`` stay in lock-step and every
default-factory attribute resolves to a callable sim — catches future drift where
a structure is added to one but not the other. (2) Each of the five new
structures runs a full campaign end-to-end through the real dispatch + real sims
(only the lake/chain/underlying loaders are faked) and reaches a priced ``ok``
result, never ``blocked_on_engine``.
"""

from __future__ import annotations

import datetime as dt
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from optionsr.agents.research.campaign_runner import (
    _SIM_DISPATCH,
    _STRUCTURES_WITH_ENGINE,
    EdgeCampaignRunner,
)
from optionsr.agents.research.types import Hypothesis

NEW_STRUCTURES = [
    "long_call",
    "long_put",
    "put_debit_vertical",
    "call_credit_vertical",
    "put_credit_vertical",
]


def test_dispatch_and_engine_set_match() -> None:
    assert _STRUCTURES_WITH_ENGINE == frozenset(_SIM_DISPATCH)
    # The seven wired structures: the original two + the five PR-SIM-01 additions.
    assert set(_SIM_DISPATCH) == {"iron_condor", "debit_vertical", *NEW_STRUCTURES}


def test_every_default_factory_resolves_to_a_callable() -> None:
    runner = EdgeCampaignRunner(
        discovery_window=(dt.date(2023, 1, 1), dt.date(2023, 6, 30)),
        oos_window=(dt.date(2023, 7, 1), dt.date(2023, 12, 31)),
    )
    for structure, (override_attr, default_attr) in _SIM_DISPATCH.items():
        assert hasattr(runner, override_attr), f"{structure} override attr missing"
        assert getattr(runner, override_attr) is None  # not injected by default
        factory = getattr(runner, default_attr)
        sim = factory()
        assert callable(sim), f"{structure} default factory did not return a callable"


# --- end-to-end campaign routing per new structure --------------------------

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))


def _fake_iv_loader(_ticker: str, _dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    if _ticker != "SPY":
        return pd.DataFrame(columns=["trade_date", "iv_pctile_1y"])
    rows = [
        ("2023-02-01", 96.0),
        ("2023-03-01", 97.0),  # 2 discovery
        ("2023-08-01", 98.0),
        ("2023-09-01", 99.0),  # 2 oos
    ]
    return pd.DataFrame({"trade_date": [r[0] for r in rows], "iv_pctile_1y": [r[1] for r in rows]})


def _fake_chain(_ticker: str, trade_date: dt.date) -> pd.DataFrame:
    expiry = pd.Timestamp(trade_date) + pd.Timedelta(days=35)  # dte 35, in [25, 45]
    return pd.DataFrame(
        {
            "strike": [90, 95, 100, 105, 110],
            "delta": [0.85, 0.70, 0.50, 0.30, 0.15],
            "callBidPrice": [11.0, 7.5, 4.80, 2.80, 1.20],
            "callAskPrice": [11.4, 7.8, 5.00, 3.00, 1.35],
            "putBidPrice": [0.10, 0.30, 0.90, 2.00, 4.10],
            "putAskPrice": [0.12, 0.34, 1.00, 2.20, 4.40],
            "expirDate": [expiry.strftime("%Y-%m-%d")] * 5,
            "dte": [35] * 5,
        }
    )


def _runnable_hypothesis(structure: str) -> Hypothesis:
    # An unknown edge_id -> the runner builds an EdgeSpec from params; mark it a
    # RUNNABLE vol-pricing edge so it routes to the engine (not blocked).
    return Hypothesis(
        hypothesis_id=f"H-{structure}",
        sleeve_id=f"SIM-{structure}",
        edge_id=f"EDGE-SIM01-{structure}",
        mechanism="synthetic runnable edge for the PR-SIM-01 dispatch integration test",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "family": "vol_pricing",
            "readiness": "runnable",
            "dataset": "cores",
            "trigger_column": "iv_pctile_1y",
            "trigger_op": ">",
            "trigger_threshold": 90.0,
            "structure": structure,
            "universe": ("SPY",),
        },
    )


def test_resolve_spec_reads_configurable_deltas_from_params() -> None:
    # PR-SIM-01: an agent-proposed (non-seed) edge can override strike deltas via
    # params; _resolve_spec must surface them onto the EdgeSpec (None otherwise).
    runner = EdgeCampaignRunner(discovery_window=_DISC, oos_window=_OOS)
    hyp = _runnable_hypothesis("put_credit_vertical")
    hyp.params["long_delta"] = 0.20
    hyp.params["short_delta"] = 0.45
    spec = runner._resolve_spec(hyp)
    assert spec.long_delta == 0.20
    assert spec.short_delta == 0.45
    # Omitted -> None (sim uses its own default).
    bare = runner._resolve_spec(_runnable_hypothesis("long_call"))
    assert bare.long_delta is None and bare.short_delta is None


@pytest.mark.parametrize("structure", NEW_STRUCTURES)
def test_new_structure_campaign_runs_end_to_end(structure: str, tmp_path: Path) -> None:
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_fake_iv_loader,
        chain_loader=_fake_chain,
        underlying_loader=lambda _t, _d: 101.0,
        artifact_dir=tmp_path / "art",
    )
    result = runner.run(_runnable_hypothesis(structure), regime_conditioning=False)
    # The decisive assertion: a wired structure is NOT blocked_on_engine.
    assert result.status == "ok", f"{structure} -> {result.status}: {result.blocked_reason}"
    assert len(result.net_pnls) == 2  # 2 discovery entry-days priced
    assert len(result.oos_net_stopfill) == 2  # 2 oos entry-days priced
    assert all(pd.notna(p) for p in result.net_pnls)
