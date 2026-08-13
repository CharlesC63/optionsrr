"""Smoke + payoff tests for the five PR-SIM-01 Sleeve-A structure sims.

Each sim is priced on a hand-built ORATS chain (one in-band expiry, dte 41) so the
selected strikes and intrinsic payoffs are predictable, plus a degenerate
no-eligible-expiry chain that must route to a structured skip (the
``<Structure>SimSkip`` path). All five share the ``sleeves/_common`` column
contract and settle at intrinsic at the chosen expiry.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable

import pandas as pd
import pytest

from optionsr.sleeves._common.sim_helpers import PNL_COLUMNS, CostModel, OptionSimSkip
from optionsr.sleeves.A.call_credit_vertical_sim import (
    CallCreditVerticalSimSkip,
    simulate_call_credit_vertical_pnl,
)
from optionsr.sleeves.A.long_call_sim import LongCallSimSkip, simulate_long_call_pnl
from optionsr.sleeves.A.long_put_sim import LongPutSimSkip, simulate_long_put_pnl
from optionsr.sleeves.A.put_credit_vertical_sim import (
    PutCreditVerticalSimSkip,
    simulate_put_credit_vertical_pnl,
)
from optionsr.sleeves.A.put_debit_vertical_sim import (
    PutDebitVerticalSimSkip,
    simulate_put_debit_vertical_pnl,
)

TRADE_DATE = dt.date(2024, 1, 2)
EXPIRY_STR = "2024-02-12"  # 41 calendar days -> dte 41 in the [25, 45] band

# (name, simulate_fn, SkipClass, is_credit)
SIMS = [
    ("long_call", simulate_long_call_pnl, LongCallSimSkip, False),
    ("long_put", simulate_long_put_pnl, LongPutSimSkip, False),
    ("put_debit_vertical", simulate_put_debit_vertical_pnl, PutDebitVerticalSimSkip, False),
    ("call_credit_vertical", simulate_call_credit_vertical_pnl, CallCreditVerticalSimSkip, True),
    ("put_credit_vertical", simulate_put_credit_vertical_pnl, PutCreditVerticalSimSkip, True),
]


def _chain(dte: int = 41) -> Callable[[str, dt.date], pd.DataFrame]:
    """Five-strike call+put chain at one expiry. Call deltas: 0.85/0.70/0.50/
    0.30/0.15 at K 90/95/100/105/110 (|put delta| = 1 - call delta)."""

    def _loader(_ticker: str, _date: dt.date) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "strike": [90, 95, 100, 105, 110],
                "delta": [0.85, 0.70, 0.50, 0.30, 0.15],
                "callBidPrice": [11.0, 7.5, 4.80, 2.80, 1.20],
                "callAskPrice": [11.4, 7.8, 5.00, 3.00, 1.35],
                "putBidPrice": [0.10, 0.30, 0.90, 2.00, 4.10],
                "putAskPrice": [0.12, 0.34, 1.00, 2.20, 4.40],
                "expirDate": [EXPIRY_STR] * 5,
                "dte": [dte] * 5,
                # R5 per-leg liquidity columns (shared fail-closed gate, hoisted
                # from the iron-condor sim): liquid everywhere so the pricing
                # assertions below are undisturbed; the gate's own trip paths
                # are pinned in tests/sleeves/A/test_r5_all_sims.py.
                "callOpenInterest": [500.0] * 5,
                "callVolume": [40.0] * 5,
                "putOpenInterest": [600.0] * 5,
                "putVolume": [50.0] * 5,
            }
        )

    return _loader


def _triggers() -> pd.DataFrame:
    return pd.DataFrame({"ticker": ["SPY"], "trade_date": [TRADE_DATE]})


def _underlying(price: float) -> Callable[[str, dt.date], float]:
    return lambda _t, _d: price


@pytest.mark.parametrize(("name", "fn", "_skip", "is_credit"), SIMS)
def test_columns_finite_and_credit_sign(
    name: str, fn: Callable[..., object], _skip: type, is_credit: bool
) -> None:
    pnl, skips = fn(
        _triggers(),
        chain_loader=_chain(),
        underlying_loader=_underlying(100.0),
        cost_model=CostModel.from_yaml(),
    )
    assert list(pnl.columns) == list(PNL_COLUMNS)
    assert len(pnl) == 1 and len(skips) == 0
    row = pnl.iloc[0]
    assert row["structure"] == name
    assert bool(row["is_credit"]) is is_credit
    assert row["entry_credit_or_debit"] > 0  # always a positive premium
    assert pd.notna(row["net_pnl"]) and pd.notna(row["pnl_dollars"])


def test_skip_class_subclasses_base() -> None:
    for _name, _fn, skip_cls, _ic in SIMS:
        assert issubclass(skip_cls, OptionSimSkip)


@pytest.mark.parametrize(("name", "fn", "skip_cls", "_ic"), SIMS)
def test_no_eligible_expiry_routes_to_skip(
    name: str, fn: Callable[..., object], skip_cls: type, _ic: bool
) -> None:
    # dte=10 is outside the [25, 45] band -> the shared _pick_expiry raises and the
    # event lands in skips (not priced), exercising the <Structure>SimSkip path.
    pnl, skips = fn(
        _triggers(),
        chain_loader=_chain(dte=10),
        underlying_loader=_underlying(100.0),
        cost_model=CostModel.from_yaml(),
    )
    assert len(pnl) == 0
    assert len(skips) == 1
    assert skips.iloc[0]["reason"] == "no_eligible_expiry"
    assert issubclass(skip_cls, OptionSimSkip)  # the named skip type exists


def test_long_call_intrinsic_payoff_itm() -> None:
    # B4 RE-PIN: long call K=105, debit = callMid(105) = 2.90 (old ask pin
    # 3.00; the -0.10 is the un-double-counted half-spread — leg_cost still
    # charges the config half-spread). S=120 -> (15-2.90)*100 = 1210.
    pnl, _ = simulate_long_call_pnl(
        _triggers(),
        chain_loader=_chain(),
        underlying_loader=_underlying(120.0),
        cost_model=CostModel.from_yaml(),
    )
    row = pnl.iloc[0]
    assert row["entry_credit_or_debit"] == pytest.approx(2.90)
    assert row["pnl_dollars"] == pytest.approx(1210.0)
    assert row["net_pnl"] == pytest.approx(1210.0 - row["cost_dollars"])


def test_put_credit_vertical_max_loss_when_short_deep_itm() -> None:
    # B4 RE-PIN (SESSION-27 add.18 mid-fill convention; old pin 0.18):
    # bull put: short |put delta| 0.30 -> K=95, long 0.15 -> K=90, width 5,
    # credit = putMid(95) - putMid(90) = 0.32 - 0.11 = 0.21 (was bid-ask
    # 0.30 - 0.12 = 0.18; the +0.03 IS the un-double-counted half-spreads —
    # leg_cost still charges the config half-spread on top). S=85 -> both ITM,
    # liability clipped to width 5 -> pnl_dollars = (0.21 - 5)*100 = -479.
    pnl, _ = simulate_put_credit_vertical_pnl(
        _triggers(),
        chain_loader=_chain(),
        underlying_loader=_underlying(85.0),
        cost_model=CostModel.from_yaml(),
    )
    row = pnl.iloc[0]
    assert row["is_credit"]
    assert row["entry_credit_or_debit"] == pytest.approx(0.21)
    assert row["pnl_dollars"] == pytest.approx((0.21 - 5.0) * 100)


def test_call_credit_vertical_keeps_credit_when_otm() -> None:
    # bear call: short call delta 0.30 -> K=105, long 0.15 -> K=110, width 5,
    # credit = callBid(105) - callAsk(110) = 2.80 - 1.35 = 1.45. S=100 -> both OTM
    # -> liability 0 -> pnl_dollars = full credit 145.
    pnl, _ = simulate_call_credit_vertical_pnl(
        _triggers(),
        chain_loader=_chain(),
        underlying_loader=_underlying(100.0),
        cost_model=CostModel.from_yaml(),
    )
    row = pnl.iloc[0]
    # B4 RE-PIN: mids 2.90 - 1.275 = 1.625 (old bid/ask 1.45).
    assert row["entry_credit_or_debit"] == pytest.approx(1.625)
    assert row["pnl_dollars"] == pytest.approx(162.5)


def test_missing_quote_routes_to_skip() -> None:
    # B4: an invalid (negative) ask on the long-call strike -> the both-sides
    # validation skips missing_quote_side (old reason: missing_quote).
    # (A NaN quote on a liquidity-columned chain is caught EARLIER by the R5
    # gate as ``leg_liquidity`` — mid becomes non-positive so the rel-spread
    # check fails closed, exactly like the iron-condor sim; a negative print
    # slips past the spread arithmetic and exercises ``_require_quote``.)
    def _bad_chain(_t: str, _d: dt.date) -> pd.DataFrame:
        df = _chain()("SPY", TRADE_DATE)
        df.loc[df["strike"] == 105, "callAskPrice"] = -1.0
        return df

    pnl, skips = simulate_long_call_pnl(
        _triggers(),
        chain_loader=_bad_chain,
        underlying_loader=_underlying(100.0),
        cost_model=CostModel.from_yaml(),
    )
    assert len(pnl) == 0 and len(skips) == 1
    assert skips.iloc[0]["reason"] == "missing_quote_side"


def _price_at(fn: Callable[..., object], spot: float, **kw: object) -> pd.Series:
    pnl, skips = fn(
        _triggers(),
        chain_loader=_chain(),
        underlying_loader=_underlying(spot),
        cost_model=CostModel.from_yaml(),
        **kw,
    )
    assert len(pnl) == 1 and len(skips) == 0
    return pnl.iloc[0]


def test_long_put_intrinsic_payoff() -> None:
    # B4 RE-PIN: K=95, debit = putMid(95) = 0.32 (old ask pin 0.34).
    itm = _price_at(simulate_long_put_pnl, 80.0)  # value max(95-80,0)=15
    assert itm["entry_credit_or_debit"] == pytest.approx(0.32)
    assert itm["pnl_dollars"] == pytest.approx((15.0 - 0.32) * 100)
    otm = _price_at(simulate_long_put_pnl, 100.0)  # value 0
    assert otm["pnl_dollars"] == pytest.approx(-32.0)


def test_put_debit_vertical_max_gain_and_loss() -> None:
    # B4 RE-PIN: long95/short90, MID debit = 0.32 - 0.11 = 0.21 (old
    # ask-bid 0.24).
    gain = _price_at(simulate_put_debit_vertical_pnl, 80.0)  # clip(15-10,0,5)=5
    assert gain["entry_credit_or_debit"] == pytest.approx(0.21)
    assert gain["pnl_dollars"] == pytest.approx((5.0 - 0.21) * 100)  # max gain
    loss = _price_at(simulate_put_debit_vertical_pnl, 100.0)  # value 0
    assert loss["pnl_dollars"] == pytest.approx(-0.21 * 100)  # max loss = -debit


def test_call_credit_vertical_max_loss() -> None:
    # B4 RE-PIN: short105/long110, width 5, MID credit 1.625 (old 1.45).
    # S=120 -> liability clip 5.
    loss = _price_at(simulate_call_credit_vertical_pnl, 120.0)
    assert loss["pnl_dollars"] == pytest.approx((1.625 - 5.0) * 100)  # -(width-credit)*100


def test_put_credit_vertical_max_gain() -> None:
    # B4 RE-PIN: short95/long90, MID credit 0.21 (old bid/ask pin 0.18).
    # S=100 -> both OTM -> full credit.
    gain = _price_at(simulate_put_credit_vertical_pnl, 100.0)
    assert gain["is_credit"]
    assert gain["pnl_dollars"] == pytest.approx(21.0)


# (structure-owned non-positive-premium skip) -> chain that inverts the picked legs.
# The credit-vertical overrides keep BOTH legs' quoted spreads inside the R5
# rel-spread cap (0.60) so the non-positive-premium path — not the liquidity
# gate — is what routes the skip (the gate runs before quote pricing).
_NONPOS = {
    # name: ((column, strike, value), ...), expected reason
    # B4: a positive-both-sides MID is always positive, so the single-leg
    # non_positive_debit guard is structurally unreachable via quote data —
    # a zeroed side now routes the both-sides validation skip instead.
    "long_call": ([("callAskPrice", 105, 0.0)], "missing_quote_side"),
    "long_put": ([("putAskPrice", 95, 0.0)], "missing_quote_side"),
    # B4: inverted-but-uncrossed quotes force a negative MID debit.
    "put_debit_vertical": (
        [("putBidPrice", 95, 0.04), ("putAskPrice", 95, 0.06)],
        "non_positive_debit",
    ),
    "call_credit_vertical": (
        [("callBidPrice", 105, 1.30), ("callAskPrice", 105, 1.35), ("callAskPrice", 110, 1.50)],
        "non_positive_credit",
    ),
    "put_credit_vertical": (
        [("putBidPrice", 90, 0.35), ("putAskPrice", 90, 0.40)],
        "non_positive_credit",
    ),
}


@pytest.mark.parametrize(("name", "fn", "_skip", "_ic"), SIMS)
def test_non_positive_premium_routes_to_structure_skip(
    name: str, fn: Callable[..., object], _skip: type, _ic: bool
) -> None:
    overrides, expected = _NONPOS[name]

    def _bad(_t: str, _d: dt.date) -> pd.DataFrame:
        df = _chain()("SPY", TRADE_DATE)
        for col, strike, val in overrides:
            df.loc[df["strike"] == strike, col] = val
        return df

    pnl, skips = fn(
        _triggers(),
        chain_loader=_bad,
        underlying_loader=_underlying(100.0),
        cost_model=CostModel.from_yaml(),
    )
    assert len(pnl) == 0 and len(skips) == 1
    assert skips.iloc[0]["reason"] == expected


def test_put_credit_vertical_weekly_dte_band_override_binds() -> None:
    """PR-SYS-WIRES-046: put_credit_vertical joins the dv None-defaulting expiry policy.

    The dte-10 chain that the frozen [25, 45] band rejects (the
    no_eligible_expiry skip test above) must PRICE under EDGE-15's etched
    weekly band — proof the override genuinely reaches ``_pick_expiry``;
    omitted params keep the frozen defaults byte-identical (every default-band
    test in this file).
    """
    pnl, skips = simulate_put_credit_vertical_pnl(
        _triggers(),
        chain_loader=_chain(dte=10),
        underlying_loader=_underlying(100.0),
        cost_model=CostModel.from_yaml(),
        target_dte=10,
        target_dte_low=7,
        target_dte_high=14,
    )
    assert len(skips) == 0 and len(pnl) == 1
    row = pnl.iloc[0]
    assert row["dte"] == 10
    assert bool(row["is_credit"]) is True


def test_put_credit_vertical_dte_band_picks_nearest_to_target() -> None:
    # Two expiries (dte 10 and 41): the weekly [7, 14]@10 band must select the
    # 10-dte expiry; the frozen default [25, 45]@35 must select the 41-dte one.
    near_expiry = "2024-01-12"  # TRADE_DATE + 10 days

    def _two_expiry_chain(_t: str, _d: dt.date) -> pd.DataFrame:
        far = _chain()("SPY", TRADE_DATE)
        near = _chain(dte=10)("SPY", TRADE_DATE)
        near = near.assign(expirDate=near_expiry)
        return pd.concat([near, far], ignore_index=True)

    weekly, _ = simulate_put_credit_vertical_pnl(
        _triggers(),
        chain_loader=_two_expiry_chain,
        underlying_loader=_underlying(100.0),
        cost_model=CostModel.from_yaml(),
        target_dte=10,
        target_dte_low=7,
        target_dte_high=14,
    )
    assert weekly.iloc[0]["dte"] == 10
    assert pd.Timestamp(weekly.iloc[0]["expiry"]) == pd.Timestamp(near_expiry)

    frozen, _ = simulate_put_credit_vertical_pnl(
        _triggers(),
        chain_loader=_two_expiry_chain,
        underlying_loader=_underlying(100.0),
        cost_model=CostModel.from_yaml(),
    )
    assert frozen.iloc[0]["dte"] == 41
    assert pd.Timestamp(frozen.iloc[0]["expiry"]) == pd.Timestamp(EXPIRY_STR)


def test_configurable_deltas_change_selected_strikes() -> None:
    import json

    # Default bull put picks short |0.30|->K95 / long |0.15|->K90. Override to
    # short |0.50|->call delta 0.50->K100 / long |0.30|->call delta 0.70->K95.
    row = _price_at(simulate_put_credit_vertical_pnl, 100.0, long_delta=0.30, short_delta=0.50)
    legs = {leg["side"]: leg["strike"] for leg in json.loads(row["legs_json"])}
    assert legs["sell"] == 100.0  # short moved up from default 95
    assert legs["buy"] == 95.0  # long moved up from default 90
    # And the default path still picks 95/90 (regression guard on the override).
    default = _price_at(simulate_put_credit_vertical_pnl, 100.0)
    dlegs = {leg["side"]: leg["strike"] for leg in json.loads(default["legs_json"])}
    assert dlegs["sell"] == 95.0 and dlegs["buy"] == 90.0


# --- P0 fix (c): the four shared-signature sims join the None-defaulting -----
# --- expiry-policy convention (frozen defaults unchanged at 25-45/35) --------

_CONVERTED_SIMS = [
    ("long_call", simulate_long_call_pnl),
    ("long_put", simulate_long_put_pnl),
    ("put_debit_vertical", simulate_put_debit_vertical_pnl),
    ("call_credit_vertical", simulate_call_credit_vertical_pnl),
]


@pytest.mark.parametrize(("name", "simulate"), _CONVERTED_SIMS)
def test_none_dte_policy_resolves_the_frozen_default(name: str, simulate) -> None:
    """Explicit None target_dte* == omitting them entirely (byte-identical
    pricing): None resolves to the sim's own frozen 25-45/35 default, so the
    runner can forward the spec fields unconditionally."""
    kwargs = dict(
        chain_loader=_chain(),
        underlying_loader=_underlying(103.0),
        cost_model=CostModel.from_yaml(),
    )
    bare_pnl, bare_skips = simulate(_triggers(), **kwargs)
    none_pnl, none_skips = simulate(
        _triggers(),
        target_dte=None,
        target_dte_low=None,
        target_dte_high=None,
        **kwargs,
    )
    assert len(bare_skips) == 0 and len(none_skips) == 0
    pd.testing.assert_frame_equal(bare_pnl, none_pnl)


@pytest.mark.parametrize(("name", "simulate"), _CONVERTED_SIMS)
def test_declared_dte_band_binds_on_every_converted_sim(name: str, simulate) -> None:
    # A band excluding the fixture's dte-41 expiry must route to the skip
    # path — the declared policy genuinely reaches expiry selection.
    pnl, skips = simulate(
        _triggers(),
        target_dte=50,
        target_dte_low=46,
        target_dte_high=60,
        chain_loader=_chain(),
        underlying_loader=_underlying(103.0),
        cost_model=CostModel.from_yaml(),
    )
    assert len(pnl) == 0
    assert len(skips) == 1
