"""O-5: the R5 per-leg liquidity gate — excluded, never fantasy-filled."""

from __future__ import annotations

import datetime as dt

import pandas as pd

from optionsr.agents.research.campaign_runner import _lake_long_to_wide_chain
from optionsr.sleeves._common.sim_helpers import CostModel
from optionsr.sleeves.A.iron_condor_sim import simulate_iron_condor_pnl

_TRADE = dt.date(2024, 1, 2)

# Synthetic per-leg cost model (no costs.yaml read) — these tests pin the R5
# liquidity gate, not cost values; the chartered-schedule cost pins live in
# tests/sleeves/A/test_iron_condor_costs.py.
_COST_MODEL = CostModel(
    commission_per_contract=0.65,
    exchange_fee_per_contract=0.10,
    clearing_fee_per_contract=0.05,
    min_commission_per_order=1.0,
    max_commission_pct_of_premium=1.0,
    sec_section_31_per_dollar_notional=0.0000278,
    orf_per_contract=0.02,
    taf_per_contract=0.0,
    mega_cap_tickers=frozenset({"SPY"}),
    mega_cap_half_spread_cents=1.0,
    large_cap_half_spread_cents=2.5,
    mid_cap_half_spread_cents=5.0,
    small_cap_half_spread_cents=10.0,
)


def _wide_chain(*, with_liquidity: bool = True, **overrides: dict) -> pd.DataFrame:
    """A 6-strike chain around spot=100 that prices a clean 16Δ/30Δ condor."""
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
    df["expirDate"] = dt.date(2024, 2, 2)
    df["dte"] = 31
    if with_liquidity:
        df["callOpenInterest"] = 500.0
        df["callVolume"] = 40.0
        df["putOpenInterest"] = 600.0
        df["putVolume"] = 50.0
    for col, values in overrides.items():
        df[col] = values
    return df


def _run(chain: pd.DataFrame, **kw: object):
    triggers = pd.DataFrame({"ticker": ["XYZ"], "trade_date": [_TRADE]})
    return simulate_iron_condor_pnl(
        triggers,
        orats_chain_loader=lambda _t, _d: chain,
        underlying_loader=lambda _t, _d: 101.0,
        cost_model=_COST_MODEL,
        **kw,  # type: ignore[arg-type]
    )


def test_liquid_chain_prices_normally() -> None:
    pnl, skips = _run(_wide_chain())
    assert len(pnl) == 1 and skips.empty
    assert pnl.iloc[0]["entry_credit"] > 0


def test_zero_oi_leg_is_excluded_not_fantasy_filled() -> None:
    chain = _wide_chain()
    chain.loc[chain["strike"] == 90.0, "putOpenInterest"] = 0.0  # dead long-put wing
    pnl, skips = _run(chain)
    assert pnl.empty
    assert list(skips["reason"]) == ["leg_liquidity"]
    assert "long_put" in skips.iloc[0]["detail"]


def test_zero_volume_leg_is_excluded() -> None:
    chain = _wide_chain()
    chain.loc[chain["strike"] == 105.0, "callVolume"] = 0.0
    pnl, skips = _run(chain)
    assert pnl.empty and list(skips["reason"]) == ["leg_liquidity"]


def test_wide_relative_spread_is_excluded() -> None:
    chain = _wide_chain()
    # long call wing quoted 0.05 / 0.55: rel spread = 0.5/0.3 >> 0.60 cap
    chain.loc[chain["strike"] == 110.0, ["callBidPrice", "callAskPrice"]] = [0.05, 0.55]
    pnl, skips = _run(chain)
    assert pnl.empty and list(skips["reason"]) == ["leg_liquidity"]
    assert "rel_spread" in skips.iloc[0]["detail"]


def test_missing_liquidity_columns_fail_closed() -> None:
    pnl, skips = _run(_wide_chain(with_liquidity=False))
    assert pnl.empty
    assert list(skips["reason"]) == ["liquidity_columns_missing"]


def test_gate_parameters_are_tunable() -> None:
    chain = _wide_chain()
    chain.loc[:, "callVolume"] = 0.0
    pnl, skips = _run(chain, min_leg_volume=0)  # explicit relaxation prices again
    assert len(pnl) == 1 and skips.empty


def test_lake_pivot_carries_per_leg_liquidity() -> None:
    long_df = pd.DataFrame(
        {
            "trade_date": ["2024-01-02"] * 4,
            "ticker": ["XYZ"] * 4,
            "expir_date": ["2024-02-02"] * 4,
            "strike": [95.0, 95.0, 105.0, 105.0],
            "option_type": ["C", "P", "C", "P"],
            "bid": [6.0, 1.0, 1.2, 5.9],
            "ask": [6.2, 1.05, 1.25, 6.1],
            "mid_iv": [0.2] * 4,
            "delta": [0.70, -0.30, 0.30, -0.70],
            "gamma": [0.01] * 4,
            "theta": [-0.02] * 4,
            "vega": [0.1] * 4,
            "open_interest": [11, 22, 33, 44],
            "volume": [1, 2, 3, 4],
        }
    )
    wide = _lake_long_to_wide_chain(long_df, _TRADE)
    assert wide is not None
    row95 = wide[wide["strike"] == 95.0].iloc[0]
    assert row95["callOpenInterest"] == 11 and row95["putOpenInterest"] == 22
    assert row95["callVolume"] == 1 and row95["putVolume"] == 2
