"""Campaign-runner condor cost seam — the chartered CostModel flows through
``_price`` (LOCK-052 D5 #2).

The sim-level 4-leg pin lives in ``tests/sleeves/A/test_iron_condor_costs.py``;
this file pins the RUNNER dispatch: the ``iron_condor`` branch of
``EdgeCampaignRunner._price`` debits exactly what the shared CostModel prices
for the same four legs. This is the seam the retired 37-220x proxy lived
behind — the runner handed the condor sim a ``cost_bps`` knob (charging
``credit * bps``) while every vertical dispatch already passed the CostModel.

LOCK-040 D6.1 hygiene: no cost number appears in this file. The model under
test IS ``CostModel.from_yaml()`` (config/costs.yaml, the single source of
every cost assumption) and every expectation is computed through that same
instance at the same fixture-chain fill prices the sim crosses.
"""

from __future__ import annotations

import datetime as dt
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.types import Hypothesis
from optionsr.sleeves._common.sim_helpers import CostModel

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_NOW = datetime(2023, 1, 1, tzinfo=UTC)
# EDGE-02 (iv_pctile_1y > 95, iron_condor) — the runnable condor edge the
# campaign_runner suite keys on (tests/agents/research/test_campaign_runner.py).
_CONDOR_EDGE = "EDGE-02-ivpctile-extreme-short"


def _hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id=_CONDOR_EDGE,
        edge_id=_CONDOR_EDGE,
        mechanism="a real mechanism statement for the test",
        as_of=_NOW,
    )


def _iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    """SPY above the EDGE-02 trigger threshold on three discovery days."""
    if ticker != "SPY":
        return pd.DataFrame(columns=["trade_date", "iv_pctile_1y"])
    rows = [("2023-02-01", 96.0), ("2023-03-01", 97.0), ("2023-04-01", 98.0)]
    return pd.DataFrame({"trade_date": [r[0] for r in rows], "iv_pctile_1y": [r[1] for r in rows]})


def _wide_chain(premium_mult: float = 1.0) -> pd.DataFrame:
    """A 6-strike chain around spot=100 pricing a clean 16Δ/30Δ condor
    (mirrors the ``tests/sleeves/A/test_iron_condor_costs.py`` fixture).

    ``premium_mult`` scales ONLY the four option quote columns (strikes and
    deltas untouched), so the SAME legs are selected at a scaled entry credit.
    """
    rows = [
        # strike, call_delta, cbid, cask, pbid, pask
        (80.0, 0.90, 20.1, 20.3, 0.30, 0.34),
        (90.0, 0.84, 11.0, 11.2, 0.55, 0.60),  # long put wing (|pΔ|≈.16)
        (95.0, 0.70, 6.0, 6.2, 1.00, 1.05),  # short put (|pΔ|≈.30)
        (105.0, 0.30, 1.20, 1.25, 5.9, 6.1),  # short call (cΔ≈.30)
        (110.0, 0.16, 0.55, 0.58, 10.2, 10.5),  # long call wing
        (120.0, 0.05, 0.10, 0.12, 19.8, 20.2),
    ]
    df = pd.DataFrame(
        rows,
        columns=["strike", "delta", "callBidPrice", "callAskPrice", "putBidPrice", "putAskPrice"],
    )
    for col in ("callBidPrice", "callAskPrice", "putBidPrice", "putAskPrice"):
        df[col] = df[col] * premium_mult
    df["expirDate"] = dt.date(2024, 2, 2)
    df["dte"] = 31
    df["callOpenInterest"] = 500.0
    df["callVolume"] = 40.0
    df["putOpenInterest"] = 600.0
    df["putVolume"] = 50.0
    return df


def _make_runner(
    chain: pd.DataFrame, artifact_dir: Path, cost_model: CostModel | None = None
) -> EdgeCampaignRunner:
    return EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_iv_loader,
        chain_loader=lambda _t, _d: chain,
        underlying_loader=lambda _t, _d: 101.0,
        cost_model=cost_model,
        artifact_dir=artifact_dir,
    )


def _leg_price(chain: pd.DataFrame, strike: float, col: str) -> float:
    return float(chain.loc[chain["strike"] == strike, col].iloc[0])


def _leg_mid(chain: pd.DataFrame, strike: float, bid_col: str, ask_col: str) -> float:
    # B4 mid-fill convention (SESSION-27 add.18)
    return (_leg_price(chain, strike, bid_col) + _leg_price(chain, strike, ask_col)) / 2.0


def _expected_four_leg_cost(chain: pd.DataFrame, row: pd.Series, cm: CostModel) -> float:
    """The chartered 4-leg ENTRY cost via the SAME CostModel the runner is
    given — B4: every leg at its own bid/ask MID (old: shorts at bids, longs
    at asks) — a plain sum of independent per-leg charges (no package
    discount). The intrinsic-expiry settlement charges no exit transaction
    (the shared sim_helpers convention), so this entry sum IS the event's
    whole cost.
    """
    return (
        cm.leg_cost(
            ticker="SPY",
            price=_leg_mid(chain, row["short_put_K"], "putBidPrice", "putAskPrice"),
            side="sell",
        )
        + cm.leg_cost(
            ticker="SPY",
            price=_leg_mid(chain, row["short_call_K"], "callBidPrice", "callAskPrice"),
            side="sell",
        )
        + cm.leg_cost(
            ticker="SPY",
            price=_leg_mid(chain, row["long_put_K"], "putBidPrice", "putAskPrice"),
            side="buy",
        )
        + cm.leg_cost(
            ticker="SPY",
            price=_leg_mid(chain, row["long_call_K"], "callBidPrice", "callAskPrice"),
            side="buy",
        )
    )


def test_condor_dispatch_debits_the_injected_cost_model(tmp_path: Path) -> None:
    """Every priced condor event debits exactly the 4-leg CostModel sum —
    the injected model flows through the runner's iron_condor dispatch."""
    cm = CostModel.from_yaml()
    chain = _wide_chain()
    runner = _make_runner(chain, tmp_path / "art", cost_model=cm)
    panel, skips = runner.price_discovery_panel(_hyp())

    assert skips.empty
    assert len(panel) == 3  # the three discovery triggers, all priced
    for _, row in panel.iterrows():
        expected = _expected_four_leg_cost(chain, row, cm)
        assert row["cost_dollars"] == pytest.approx(expected)
        assert row["net_pnl"] == pytest.approx(row["pnl_dollars"] - expected)


def test_condor_default_cost_model_is_the_ratified_yaml(tmp_path: Path) -> None:
    """With NO injected model the condor dispatch falls back to
    ``CostModel.from_yaml()`` (config/costs.yaml) — identical debits to an
    explicitly injected from_yaml model, like every sibling structure."""
    chain = _wide_chain()
    runner = _make_runner(chain, tmp_path / "art", cost_model=None)
    panel, skips = runner.price_discovery_panel(_hyp())

    assert skips.empty and len(panel) == 3
    cm = CostModel.from_yaml()
    for _, row in panel.iterrows():
        assert row["cost_dollars"] == pytest.approx(_expected_four_leg_cost(chain, row, cm))


def test_condor_seam_cost_is_not_proportional_to_credit(tmp_path: Path) -> None:
    """The structural regression pin AT THE SEAM: doubling every quote doubles
    the entry credit but must NOT double the debit (under the retired
    runner-level ``cost_bps`` proxy the panel's cost doubled exactly)."""
    cm = CostModel.from_yaml()
    chain_1x = _wide_chain()
    chain_2x = _wide_chain(premium_mult=2.0)
    panel_1x, _ = _make_runner(chain_1x, tmp_path / "a1", cost_model=cm).price_discovery_panel(
        _hyp()
    )
    panel_2x, _ = _make_runner(chain_2x, tmp_path / "a2", cost_model=cm).price_discovery_panel(
        _hyp()
    )
    row_1x, row_2x = panel_1x.iloc[0], panel_2x.iloc[0]

    # Same legs selected; the credit really did double.
    for k in ("short_put_K", "long_put_K", "short_call_K", "long_call_K"):
        assert row_2x[k] == row_1x[k]
    assert row_2x["entry_credit"] == pytest.approx(2.0 * row_1x["entry_credit"])
    # Both debits equal the CostModel's own schedule at their fill prices...
    assert row_1x["cost_dollars"] == pytest.approx(_expected_four_leg_cost(chain_1x, row_1x, cm))
    assert row_2x["cost_dollars"] == pytest.approx(_expected_four_leg_cost(chain_2x, row_2x, cm))
    # ...and the doubled credit did NOT double the debit.
    assert row_2x["cost_dollars"] < 2.0 * row_1x["cost_dollars"]
