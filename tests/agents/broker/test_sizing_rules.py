"""Pure-function tests for the L2 sizing rules (LOCK-029 amendment-1 §A3).

These exercise :mod:`optionsr.agents.broker.sizing_rules` in isolation -- no
node, no I/O, no clock. Every path is deterministic; the math is the contract.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from optionsr.agents.broker.errors import SizingError
from optionsr.agents.broker.sizing_rules import (
    SizingOutcome,
    apply_kelly_cap,
    kelly_fraction,
    size_fixed_contracts,
    size_fixed_notional,
)

# ---------------------------------------------------------------------------
# size_fixed_contracts
# ---------------------------------------------------------------------------


def test_fixed_contracts_assigns_count_per_leg() -> None:
    out = size_fixed_contracts((1, 1), contracts=3)
    assert out == SizingOutcome(quantities=(3, 3), package_count=3, warnings=())


def test_fixed_contracts_preserves_ratios_when_present() -> None:
    # Forward-compat: once OrderLeg.ratio lands, quantity = contracts * ratio.
    out = size_fixed_contracts((2, 1), contracts=3)
    assert out.quantities == (6, 3)
    assert out.package_count == 3


def test_fixed_contracts_rejects_non_positive_count() -> None:
    for bad in (0, -1):
        with pytest.raises(SizingError, match="contracts > 0"):
            size_fixed_contracts((1,), contracts=bad)


def test_fixed_contracts_rejects_empty_legs() -> None:
    with pytest.raises(SizingError, match="at least one leg"):
        size_fixed_contracts((), contracts=3)


def test_rules_reject_non_positive_ratio() -> None:
    with pytest.raises(SizingError, match="ratio must be strictly positive"):
        size_fixed_contracts((1, 0), contracts=3)


# ---------------------------------------------------------------------------
# size_fixed_notional -- options path
# ---------------------------------------------------------------------------


def test_fixed_notional_option_vertical_floors_packages() -> None:
    # one package of a $2.00 debit spread costs 2.00 * 100 = $200.
    # floor(10000 / 200) = 50; both legs get 50.
    out = size_fixed_notional(
        (1, 1),
        target_notional=Decimal("10000"),
        is_option=True,
        limit_price=Decimal("-2.00"),
        spot_price=None,
    )
    assert out.quantities == (50, 50)
    assert out.package_count == 50
    assert out.warnings == ()


def test_fixed_notional_option_uses_abs_limit_price_credit_side() -> None:
    # A credit (positive limit_price) costs the same per package in magnitude.
    out = size_fixed_notional(
        (1, 1),
        target_notional=Decimal("10000"),
        is_option=True,
        limit_price=Decimal("2.00"),
        spot_price=None,
    )
    assert out.package_count == 50


def test_fixed_notional_option_floor_to_one_warns() -> None:
    # floor(50 / 200) == 0 -> floored to 1 with a warning, never a zero leg.
    out = size_fixed_notional(
        (1, 1),
        target_notional=Decimal("50"),
        is_option=True,
        limit_price=Decimal("-2.00"),
        spot_price=None,
    )
    assert out.quantities == (1, 1)
    assert out.package_count == 1
    assert len(out.warnings) == 1
    assert "floored" in out.warnings[0]


def test_fixed_notional_option_requires_limit_price() -> None:
    with pytest.raises(SizingError, match="requires the order's limit_price"):
        size_fixed_notional(
            (1,),
            target_notional=Decimal("10000"),
            is_option=True,
            limit_price=None,
            spot_price=None,
        )


def test_fixed_notional_option_rejects_zero_limit_price() -> None:
    with pytest.raises(SizingError, match="non-zero"):
        size_fixed_notional(
            (1,),
            target_notional=Decimal("10000"),
            is_option=True,
            limit_price=Decimal("0"),
            spot_price=None,
        )


# ---------------------------------------------------------------------------
# size_fixed_notional -- equity path
# ---------------------------------------------------------------------------


def test_fixed_notional_equity_floors_shares() -> None:
    # floor(10000 / 150) = 66.
    out = size_fixed_notional(
        (1,),
        target_notional=Decimal("10000"),
        is_option=False,
        limit_price=None,
        spot_price=Decimal("150"),
    )
    assert out.quantities == (66,)
    assert out.package_count == 66


def test_fixed_notional_equity_requires_spot_price() -> None:
    with pytest.raises(SizingError, match=r"spot_price"):
        size_fixed_notional(
            (1,),
            target_notional=Decimal("10000"),
            is_option=False,
            limit_price=None,
            spot_price=None,
        )


def test_fixed_notional_equity_rejects_non_positive_spot() -> None:
    with pytest.raises(SizingError, match="spot_price must be positive"):
        size_fixed_notional(
            (1,),
            target_notional=Decimal("10000"),
            is_option=False,
            limit_price=None,
            spot_price=Decimal("0"),
        )


def test_fixed_notional_rejects_non_positive_target() -> None:
    for bad in (Decimal("0"), Decimal("-1")):
        with pytest.raises(SizingError, match="target_notional > 0"):
            size_fixed_notional(
                (1,),
                target_notional=bad,
                is_option=True,
                limit_price=Decimal("-2.00"),
                spot_price=None,
            )


# ---------------------------------------------------------------------------
# kelly_fraction / apply_kelly_cap
# ---------------------------------------------------------------------------


def test_kelly_fraction_is_mean_over_var() -> None:
    assert kelly_fraction(0.01, 0.02) == pytest.approx(0.5)


def test_kelly_fraction_rejects_non_positive_var() -> None:
    for bad in (0.0, -0.01):
        with pytest.raises(SizingError, match="var must be positive"):
            kelly_fraction(0.01, bad)


def test_apply_kelly_cap_clamps_high_fraction() -> None:
    assert apply_kelly_cap(0.5, 0.25) == 0.25


def test_apply_kelly_cap_leaves_low_fraction() -> None:
    assert apply_kelly_cap(0.1, 0.25) == pytest.approx(0.1)


def test_apply_kelly_cap_passes_negative_through() -> None:
    # A negative-edge fraction stays negative (the cap is a ceiling, not a
    # floor); the downstream target_notional<=0 guard turns it into an error.
    assert apply_kelly_cap(-0.3, 0.25) == -0.3


def test_apply_kelly_cap_rejects_non_positive_cap() -> None:
    with pytest.raises(SizingError, match="kelly_cap must be positive"):
        apply_kelly_cap(0.5, 0.0)


# ---------------------------------------------------------------------------
# determinism
# ---------------------------------------------------------------------------


def test_pure_functions_are_deterministic() -> None:
    a = size_fixed_notional(
        (1, 1),
        target_notional=Decimal("10000"),
        is_option=True,
        limit_price=Decimal("-2.00"),
        spot_price=None,
    )
    b = size_fixed_notional(
        (1, 1),
        target_notional=Decimal("10000"),
        is_option=True,
        limit_price=Decimal("-2.00"),
        spot_price=None,
    )
    assert a == b
