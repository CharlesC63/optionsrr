"""Iron-condor cost model — the chartered per-leg schedule (LOCK-052 D5 #2).

Pins the fix for the 37-220x understatement: the condor sim no longer charges a
``credit * bps`` proxy; it charges FOUR per-leg entry costs through the shared
PR-SIM-01 :class:`CostModel` (sell-side fees on the two short legs), exactly
like the vertical sims. Hermetic: every dollar figure flows from a SYNTHETIC
tmp-path costs.yaml (the ``tests/sleeves/_common/test_cost_model_tiers.py``
fixture convention) and the expected values are computed via the SAME CostModel
the sim uses — no real-file dollar values are pinned here.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import yaml

from optionsr.sleeves._common.sim_helpers import CostModel
from optionsr.sleeves.A.iron_condor_sim import simulate_iron_condor_pnl

_TRADE = dt.date(2024, 1, 2)


def _costs_yaml() -> dict[str, Any]:
    """A minimal synthetic costs.yaml mirroring the real file's structure
    (values copied from tests/sleeves/_common/test_cost_model_tiers.py — a
    TEST FIXTURE population, not the production schedule)."""
    return {
        "broker": {
            "commission_per_contract_usd": 0.65,
            "exchange_fee_per_contract_usd": 0.30,
            "clearing_fee_per_contract_usd": 0.04,
            "min_commission_per_order_usd": 1.00,
            "max_commission_pct_of_premium": 1.00,
        },
        "slippage": {
            "model": "half_spread_crossed",
            "tiers": {
                "mega_cap": {"half_spread_cents_per_contract": 1.0, "tickers": ["SPY", "QQQ"]},
                "large_cap": {"half_spread_cents_per_contract": 2.5},
                "mid_cap": {"half_spread_cents_per_contract": 5.0},
                "small_cap": {"half_spread_cents_per_contract": 10.0},
            },
        },
        "regulatory": {
            "sec_section_31_per_dollar_notional": 0.0000278,
            "orf_per_contract_usd": 0.0494,
            "taf_per_contract_usd": 0.00279,
        },
    }


@pytest.fixture
def cost_model(tmp_path: Path) -> CostModel:
    path = tmp_path / "costs.yaml"
    path.write_text(yaml.safe_dump(_costs_yaml()))
    return CostModel.from_yaml(path)


def _wide_chain(premium_mult: float = 1.0) -> pd.DataFrame:
    """A 6-strike chain around spot=100 pricing a clean 16Δ/30Δ condor.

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


def _run_one(chain: pd.DataFrame, cost_model: CostModel) -> pd.Series:
    triggers = pd.DataFrame({"ticker": ["XYZ"], "trade_date": [_TRADE]})
    pnl, skips = simulate_iron_condor_pnl(
        triggers,
        orats_chain_loader=lambda _t, _d: chain,
        underlying_loader=lambda _t, _d: 101.0,
        cost_model=cost_model,
    )
    assert len(pnl) == 1 and skips.empty
    return pnl.iloc[0]


def _leg_price(chain: pd.DataFrame, strike: float, col: str) -> float:
    return float(chain.loc[chain["strike"] == strike, col].iloc[0])


def _leg_mid(chain: pd.DataFrame, strike: float, bid_col: str, ask_col: str) -> float:
    # B4 mid-fill convention (SESSION-27 add.18)
    return (_leg_price(chain, strike, bid_col) + _leg_price(chain, strike, ask_col)) / 2.0


def _expected_four_leg_cost(chain: pd.DataFrame, row: pd.Series, cm: CostModel) -> float:
    """The chartered 4-leg entry cost, via the SAME CostModel the sim uses —
    B4: every leg at its own bid/ask MID (old: shorts at bids, longs at asks)."""
    return (
        cm.leg_cost(
            ticker="XYZ",
            price=_leg_mid(chain, row["short_put_K"], "putBidPrice", "putAskPrice"),
            side="sell",
        )
        + cm.leg_cost(
            ticker="XYZ",
            price=_leg_mid(chain, row["short_call_K"], "callBidPrice", "callAskPrice"),
            side="sell",
        )
        + cm.leg_cost(
            ticker="XYZ",
            price=_leg_mid(chain, row["long_put_K"], "putBidPrice", "putAskPrice"),
            side="buy",
        )
        + cm.leg_cost(
            ticker="XYZ",
            price=_leg_mid(chain, row["long_call_K"], "callBidPrice", "callAskPrice"),
            side="buy",
        )
    )


def test_entry_cost_is_four_per_leg_costs_with_sell_fees_on_shorts(cost_model: CostModel) -> None:
    """cost_dollars == the sum of FOUR CostModel.leg_cost charges at the entry
    fill prices, sell-side (SEC §31 + ORF + TAF) on the two short legs only."""
    chain = _wide_chain()
    row = _run_one(chain, cost_model)
    expected = _expected_four_leg_cost(chain, row, cost_model)
    assert row["cost_dollars"] == pytest.approx(expected)
    assert row["net_pnl"] == pytest.approx(row["pnl_dollars"] - expected)
    # The sell side really is dearer: swapping the short legs to "buy" must
    # strictly lower the total (the sell-side fees are charged, not vacuous).
    all_buy = sum(
        cost_model.leg_cost(ticker="XYZ", price=_leg_price(chain, row[k], c), side="buy")
        for k, c in (
            ("short_put_K", "putBidPrice"),
            ("short_call_K", "callBidPrice"),
            ("long_put_K", "putAskPrice"),
            ("long_call_K", "callAskPrice"),
        )
    )
    assert row["cost_dollars"] > all_buy


def test_cost_is_independent_of_credit_size(cost_model: CostModel) -> None:
    """The structural fix: cost is per-contract-per-leg, NOT proportional to
    credit. Doubling every quote doubles the entry credit but must NOT double
    the cost (under the retired ``credit * bps`` proxy it doubled exactly)."""
    chain_1x = _wide_chain()
    chain_2x = _wide_chain(premium_mult=2.0)
    row_1x = _run_one(chain_1x, cost_model)
    row_2x = _run_one(chain_2x, cost_model)

    # Same legs selected; the credit really did double.
    for k in ("short_put_K", "long_put_K", "short_call_K", "long_call_K"):
        assert row_2x[k] == row_1x[k]
    assert row_2x["entry_credit"] == pytest.approx(2.0 * row_1x["entry_credit"])

    # Both costs equal the CostModel's own schedule at their fill prices...
    assert row_1x["cost_dollars"] == pytest.approx(
        _expected_four_leg_cost(chain_1x, row_1x, cost_model)
    )
    assert row_2x["cost_dollars"] == pytest.approx(
        _expected_four_leg_cost(chain_2x, row_2x, cost_model)
    )
    # ...and the doubled credit did NOT double the cost (the regression pin).
    assert row_2x["cost_dollars"] < 2.0 * row_1x["cost_dollars"]
