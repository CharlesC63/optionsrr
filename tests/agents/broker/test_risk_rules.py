"""Pure-function tests for the L3 risk-check math (LOCK-029 amendment-1 §A3).

These exercise :mod:`optionsr.agents.broker.risk_rules` in isolation -- no
node, no I/O, no clock. Every path is deterministic; the math is the contract.
The position check is worst-case (this order in full + directional bounds of
working orders) with a no-worsening exemption so risk-reducing orders are
never trapped.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from optionsr.agents.broker.risk_rules import (
    Breach,
    order_deltas,
    order_notional_estimate,
    order_package_count,
    pending_exposure,
    position_limit_breaches,
    resulting_positions,
)
from optionsr.contracts import OrderLeg, OrderSpec

_OCC = "AAPL  260117C00150000"  # OCC-21: root padded to 6, YYMMDD, C/P, strike*1000
_OCC2 = "AAPL  260117P00140000"
_EQUITY = "AAPL"

_NO_PENDING: dict[str, tuple[Decimal, Decimal]] = {}


def _leg(symbol: str = _OCC, action: str = "BUY_TO_OPEN", quantity: int = 1) -> OrderLeg:
    return OrderLeg(occ_symbol=symbol, action=action, quantity=quantity)


def _spec(*legs: OrderLeg) -> OrderSpec:
    return OrderSpec(legs=list(legs), limit_price=Decimal("-1.00"))


# -- order_deltas / resulting_positions ----------------------------------------


def test_buy_adds_and_sell_subtracts() -> None:
    assert order_deltas([_leg(action="BUY_TO_OPEN", quantity=2)]) == {_OCC: Decimal(2)}
    assert order_deltas([_leg(action="SELL_TO_CLOSE", quantity=2)]) == {_OCC: Decimal(-2)}


def test_legs_of_one_order_net_per_symbol() -> None:
    legs = [
        _leg(symbol=_OCC, action="BUY_TO_OPEN", quantity=3),
        _leg(symbol=_OCC2, action="SELL_TO_OPEN", quantity=3),
    ]
    assert order_deltas(legs) == {_OCC: Decimal(3), _OCC2: Decimal(-3)}


def test_resulting_positions_passes_untouched_symbols_through() -> None:
    current = {_EQUITY: Decimal(100)}
    out = resulting_positions(current, [_leg(symbol=_OCC, quantity=1)])
    assert out[_EQUITY] == Decimal(100)
    assert out[_OCC] == Decimal(1)
    assert current == {_EQUITY: Decimal(100)}  # input not mutated


def test_short_open_builds_a_short_and_cover_flattens_it() -> None:
    out = resulting_positions({}, [_leg(action="SELL_TO_OPEN", quantity=4)])
    assert out[_OCC] == Decimal(-4)
    out = resulting_positions({_OCC: Decimal(-4)}, [_leg(action="BUY_TO_CLOSE", quantity=4)])
    assert out[_OCC] == Decimal(0)


# -- pending_exposure ------------------------------------------------------------


def test_pending_exposure_splits_directional_sums() -> None:
    working = [
        _spec(_leg(action="BUY_TO_OPEN", quantity=2)),
        _spec(_leg(action="SELL_TO_OPEN", quantity=3)),
    ]
    assert pending_exposure(working) == {_OCC: (Decimal(2), Decimal(-3))}


def test_pending_exposure_nets_legs_within_one_order_first() -> None:
    # A same-symbol buy-2/sell-1 order is a net +1 package, not +2 and -1.
    spread = _spec(_leg(action="BUY_TO_OPEN", quantity=2), _leg(action="SELL_TO_OPEN", quantity=1))
    assert pending_exposure([spread]) == {_OCC: (Decimal(1), Decimal(0))}


def test_pending_exposure_empty_for_no_working_orders() -> None:
    assert pending_exposure([]) == {}


# -- position_limit_breaches -------------------------------------------------------


def test_at_limit_is_not_a_breach_and_over_limit_is() -> None:
    legs = [_leg(quantity=10)]
    assert position_limit_breaches({}, _NO_PENDING, legs, max_position_quantity=10) == []
    breaches = position_limit_breaches({}, _NO_PENDING, legs, max_position_quantity=9)
    assert breaches == [Breach(scope=_OCC, observed="10", limit="9")]


def test_short_exposure_breaches_on_absolute_value() -> None:
    legs = [_leg(action="SELL_TO_OPEN", quantity=11)]
    breaches = position_limit_breaches({}, _NO_PENDING, legs, max_position_quantity=10)
    assert breaches == [Breach(scope=_OCC, observed="11", limit="10")]


def test_only_touched_symbols_are_examined() -> None:
    # A pre-existing overweight the order does not trade is not this order's breach.
    current = {_EQUITY: Decimal(999)}
    legs = [_leg(symbol=_OCC, quantity=1)]
    assert position_limit_breaches(current, _NO_PENDING, legs, max_position_quantity=10) == []


def test_risk_reducing_order_on_over_cap_position_is_exempt() -> None:
    # 12 -> 11 is still over the cap of 10 but does not worsen it: no breach.
    current = {_OCC: Decimal(12)}
    legs = [_leg(action="SELL_TO_CLOSE", quantity=1)]
    assert position_limit_breaches(current, _NO_PENDING, legs, max_position_quantity=10) == []


def test_worsening_an_over_cap_position_breaches() -> None:
    current = {_OCC: Decimal(12)}
    legs = [_leg(action="BUY_TO_OPEN", quantity=1)]
    breaches = position_limit_breaches(current, _NO_PENDING, legs, max_position_quantity=10)
    assert breaches == [Breach(scope=_OCC, observed="13", limit="10")]


def test_pending_buys_fold_into_the_worst_case() -> None:
    pending = {_OCC: (Decimal(6), Decimal(0))}
    legs = [_leg(quantity=6)]
    breaches = position_limit_breaches({}, pending, legs, max_position_quantity=10)
    assert breaches == [Breach(scope=_OCC, observed="12", limit="10")]


def test_pending_sells_do_not_license_a_bigger_buy() -> None:
    # Worst case for a buy assumes the working sell may NOT fill: 8 + 3 = 11.
    current = {_OCC: Decimal(8)}
    pending = {_OCC: (Decimal(0), Decimal(-6))}
    legs = [_leg(quantity=3)]
    breaches = position_limit_breaches(current, pending, legs, max_position_quantity=10)
    assert breaches == [Breach(scope=_OCC, observed="11", limit="10")]


def test_breaches_are_symbol_sorted() -> None:
    legs = [_leg(symbol=_OCC2, quantity=20), _leg(symbol=_OCC, quantity=20)]
    breaches = position_limit_breaches({}, _NO_PENDING, legs, max_position_quantity=10)
    assert [b.scope for b in breaches] == sorted([_OCC, _OCC2])


# -- order_package_count -----------------------------------------------------------


def test_package_count_is_the_largest_leg_quantity() -> None:
    legs = [_leg(quantity=3), _leg(symbol=_OCC2, action="SELL_TO_OPEN", quantity=3)]
    assert order_package_count(legs) == 3
    assert order_package_count([_leg(quantity=7)]) == 7


def test_package_count_requires_at_least_one_leg() -> None:
    with pytest.raises(ValueError):
        order_package_count([])


# -- order_notional_estimate --------------------------------------------------------


def test_option_orders_carry_the_100_multiplier() -> None:
    legs = [_leg(quantity=2)]
    notional = order_notional_estimate(Decimal("-1.50"), legs, is_option_leg=lambda s: True)
    assert notional == Decimal("300.00")  # 1.50 x 2 packages x 100


def test_equity_orders_have_multiplier_one() -> None:
    legs = [_leg(symbol=_EQUITY, quantity=10)]
    notional = order_notional_estimate(Decimal("25.00"), legs, is_option_leg=lambda s: False)
    assert notional == Decimal("250.00")


def test_debit_sign_is_stripped_by_abs() -> None:
    legs = [_leg(quantity=1)]
    debit = order_notional_estimate(Decimal("-2.00"), legs, is_option_leg=lambda s: True)
    credit = order_notional_estimate(Decimal("2.00"), legs, is_option_leg=lambda s: True)
    assert debit == credit == Decimal("200.00")


def test_mixed_legs_use_option_multiplier_when_any_leg_is_occ() -> None:
    legs = [_leg(symbol=_EQUITY, quantity=1), _leg(symbol=_OCC, quantity=1)]
    notional = order_notional_estimate(Decimal("1.00"), legs, is_option_leg=lambda s: s == _OCC)
    assert notional == Decimal("100")
