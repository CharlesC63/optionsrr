"""B4 (R1 stage 1): the mid-fill convention — end the entry-cost double count.

Ruled at the 2026-08-13 post-fill sitting (SESSION-27 add.18, B-queue).
AUDIT FINDING (EDGE15_TEST_AUDIT finding, dual-lens material): sims filled
sells at BID and buys at ASK (the full spread crossed) AND charged
``CostModel.leg_cost`` — which already includes ``half_spread_dollars`` —
per leg: the spread was paid ~1.5 times. ``config/costs.yaml`` documents the
slippage model as ``half_spread_crossed`` FROM MID; these tests pin the
convention the config documents: **fill every leg at its own bid/ask MID,
then charge ``leg_cost`` (fees + half-spread) on top.** Empirical anchor:
the fund's first real fill (TCA 2026-08-13) realized net-mid - 1.5c vs the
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


class TestCondorSkipTaxonomy:
    """B4 measurement finding (SESSION-28): ``IronCondorSimSkip`` predates and
    does NOT subclass ``OptionSimSkip``, so a bare ``mid_fill_price`` raise
    inside the condor fell through to the generic handler and was recorded as
    ``internal_error`` — fail-closed but taxonomy-polluting. The helper must
    raise the CONDOR'S OWN skip class there (the ``skip_exc`` pattern
    ``r5_leg_liquidity_gate`` already carries for exactly this reason)."""

    def test_zero_ask_wing_skips_with_structured_reason(self) -> None:
        from optionsr.sleeves.A.iron_condor_sim import simulate_iron_condor_pnl

        chain = pd.DataFrame(
            {
                "strike": [90, 95, 100, 105, 110],
                "delta": [0.85, 0.70, 0.50, 0.30, 0.15],
                "callBidPrice": [11.0, 7.5, 4.80, 2.80, 1.20],
                "callAskPrice": [11.4, 7.8, 5.00, 3.00, 1.35],
                # putAsk(90)=0.0: the long put wing has no ask. R5 still passes
                # (bid>0, rel_spread negative); pre-B4 validation allowed v=0 and
                # priced the wing as FREE. B4 must skip — with the STRUCTURED
                # reason, not internal_error.
                "putBidPrice": [0.10, 0.30, 0.90, 2.00, 4.10],
                "putAskPrice": [0.0, 0.34, 1.00, 2.20, 4.40],
                "expirDate": ["2024-02-12"] * 5,
                "dte": [41] * 5,
                "callOpenInterest": [500.0] * 5,
                "callVolume": [40.0] * 5,
                "putOpenInterest": [600.0] * 5,
                "putVolume": [50.0] * 5,
            }
        )
        import datetime as dt

        triggers = pd.DataFrame({"ticker": ["SPY"], "trade_date": [dt.date(2024, 1, 2)]})
        pnl, skips = simulate_iron_condor_pnl(
            triggers,
            orats_chain_loader=lambda _t, _d: chain,
            underlying_loader=lambda _t, _d: 100.0,
            cost_model=_COSTS,
        )
        assert len(pnl) == 0 and len(skips) == 1
        assert skips.iloc[0]["reason"] == "missing_quote_side"
        assert "long_put" in skips.iloc[0]["detail"]


class TestR5GateNullableDtypes:
    """B4 verifier finding: a pd.NA quote side on an object-dtype chain
    crashed the R5 gate (``float(pd.NA)`` raises TypeError) into
    ``internal_error`` BEFORE mid_fill_price's structured validation could
    run. The gate must pd.isna-guard bid/ask (as it already does oi/vol) and
    skip structurally — fail-closed either way; this pins the label."""

    def test_pd_na_quote_side_skips_structurally(self) -> None:
        import datetime as dt

        from optionsr.sleeves.A.put_credit_vertical_sim import simulate_put_credit_vertical_pnl

        chain = pd.DataFrame(
            {
                "strike": [90, 95, 100, 105, 110],
                "delta": [0.85, 0.70, 0.50, 0.30, 0.15],
                "callBidPrice": [11.0, 7.5, 4.80, 2.80, 1.20],
                "callAskPrice": [11.4, 7.8, 5.00, 3.00, 1.35],
                "putBidPrice": [0.10, 0.30, 0.90, 2.00, 4.10],
                "putAskPrice": pd.array([pd.NA, 0.34, 1.00, 2.20, 4.40], dtype=object),
                "expirDate": ["2024-02-12"] * 5,
                "dte": [41] * 5,
                "callOpenInterest": [500.0] * 5,
                "callVolume": [40.0] * 5,
                "putOpenInterest": [600.0] * 5,
                "putVolume": [50.0] * 5,
            }
        )
        pnl, skips = simulate_put_credit_vertical_pnl(
            pd.DataFrame({"ticker": ["SPY"], "trade_date": [dt.date(2024, 1, 2)]}),
            chain_loader=lambda _t, _d: chain,
            underlying_loader=lambda _t, _d: 100.0,
            cost_model=_COSTS,
        )
        assert len(pnl) == 0 and len(skips) == 1
        assert skips.iloc[0]["reason"] == "leg_liquidity"  # NOT internal_error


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
