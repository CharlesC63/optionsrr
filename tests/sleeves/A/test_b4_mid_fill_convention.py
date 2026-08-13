"""B4 (R1 stage 1): the mid-fill convention — end the entry-cost double count.

Ruled at the 2026-08-13 post-fill sitting (SESSION-27 add.18, B-queue).
AUDIT FINDING (EDGE15_TEST_AUDIT finding, dual-lens material): sims filled
sells at BID and buys at ASK (the full spread crossed) AND charged
``CostModel.leg_cost`` — which already includes ``half_spread_dollars`` —
per leg: the spread was paid ~1.5 times. ``config/costs.yaml`` documents the
slippage model as ``half_spread_crossed`` FROM MID; these tests pin the
convention the config documents: **fill every leg at its own bid/ask MID,
then charge ``leg_cost`` (fees + half-spread) on top.** Empirical anchor:
the fund's first real fill (TCA 2026-08-13) realized net-mid − 1.5c vs the
model's 2c/spread — the mid+half-spread convention is the honest one.

A leg missing EITHER side of its quote can no longer price silently off one
side: it must skip loudly (the population shift this causes is part of the
B4 before/after measurement).
"""

from __future__ import annotations

import pandas as pd
import pytest

from optionsr.sleeves._common.sim_helpers import CostModel, mid_fill_price

_COSTS = CostModel(
    commission_per_contract=0.65,
    exchange_fee_per_contract=0.30,
    clearing_fee_per_contract=0.04,
    min_commission_per_order=0.0,
    orf_per_contract=0.02,
    taf_per_contract=0.01,
    sec_section_31_per_dollar_notional=0.0,
    max_commission_pct_of_premium=100.0,
    mega_cap_half_spread_cents=1.0,
    large_cap_half_spread_cents=2.5,
    mid_cap_half_spread_cents=5.0,
    small_cap_half_spread_cents=10.0,
    mega_cap_tickers=frozenset({"SPY"}),
    large_cap_tickers=frozenset(),
    mid_cap_tickers=frozenset(),
    small_cap_tickers=frozenset(),
    default_tier="mid_cap",
)


def _row(**cols: object) -> pd.Series:
    return pd.Series(cols)


class TestMidFillHelper:
    def test_mid_of_both_sides(self) -> None:
        row = _row(putBidPrice=4.70, putAskPrice=4.90)
        assert mid_fill_price(row, "putBidPrice", "putAskPrice", leg="short_put") == pytest.approx(
            4.80
        )

    def test_missing_ask_skips_loudly(self) -> None:
        row = _row(putBidPrice=4.70, putAskPrice=0.0)
        with pytest.raises(Exception) as exc:
            mid_fill_price(row, "putBidPrice", "putAskPrice", leg="short_put")
        assert "missing_quote_side" in str(exc.value)

    def test_missing_bid_skips_loudly(self) -> None:
        row = _row(putBidPrice=float("nan"), putAskPrice=2.10)
        with pytest.raises(Exception) as exc:
            mid_fill_price(row, "putBidPrice", "putAskPrice", leg="long_put")
        assert "missing_quote_side" in str(exc.value)

    def test_crossed_market_skips_loudly(self) -> None:
        row = _row(putBidPrice=5.00, putAskPrice=4.00)
        with pytest.raises(Exception) as exc:
            mid_fill_price(row, "putBidPrice", "putAskPrice", leg="short_put")
        assert "crossed_quote" in str(exc.value)


class TestCreditVerticalMidConvention:
    """put_credit_vertical entry: credit = short MID - long MID (not bid-ask)."""

    def test_entry_credit_is_mid_to_mid(self) -> None:
        from optionsr.sleeves.A.put_credit_vertical_sim import _entry_credit_and_cost

        short = _row(putBidPrice=4.70, putAskPrice=4.90, strike=722.0)
        long_ = _row(putBidPrice=2.00, putAskPrice=2.10, strike=717.0)
        credit, cost, short_mid, long_mid = _entry_credit_and_cost(
            short_leg=short, long_leg=long_, ticker="SPY", cost_model=_COSTS
        )
        assert credit == pytest.approx(4.80 - 2.05)  # mids, NOT 4.70 - 2.10
        # cost = leg_cost at the mid prices (fees + half-spread), unchanged form
        expected = _COSTS.leg_cost(ticker="SPY", price=4.80, side="sell") + _COSTS.leg_cost(
            ticker="SPY", price=2.05, side="buy"
        )
        assert cost == pytest.approx(expected)
        assert (short_mid, long_mid) == (pytest.approx(4.80), pytest.approx(2.05))
