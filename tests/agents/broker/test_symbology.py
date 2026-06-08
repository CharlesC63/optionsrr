"""Golden-fixture symbology tests for SPX/SPXW/SPY/XSP (LOCK-028)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from optionsr.agents.broker import symbology as sym

# (root, expiry, right, strike, occ_21char, dxlink) — strings are exact.
# OCC root is space-padded to 6; strike is price*1000 zero-padded to 8.
GOLDEN_FIXTURES = [
    ("SPX", date(2025, 6, 20), "C", 5800, "SPX   250620C05800000", ".SPX250620C5800"),
    ("SPXW", date(2025, 6, 20), "P", 5000, "SPXW  250620P05000000", ".SPXW250620P5000"),
    ("SPXW", date(2025, 6, 20), "C", 6000, "SPXW  250620C06000000", ".SPXW250620C6000"),
    ("SPY", date(2025, 6, 20), "C", 550, "SPY   250620C00550000", ".SPY250620C550"),
    ("XSP", date(2025, 6, 20), "P", 580, "XSP   250620P00580000", ".XSP250620P580"),
    ("SPY", date(2025, 6, 20), "C", Decimal("5.50"), "SPY   250620C00005500", ".SPY250620C5.5"),
]


@pytest.mark.parametrize("root,expiry,right,strike,occ,dxlink", GOLDEN_FIXTURES)
def test_occ_symbol_golden(root, expiry, right, strike, occ, dxlink) -> None:
    built = sym.occ_symbol(root, expiry, right, strike)
    assert built == occ
    assert len(built) == 21


@pytest.mark.parametrize("root,expiry,right,strike,occ,dxlink", GOLDEN_FIXTURES)
def test_dxlink_symbol_golden(root, expiry, right, strike, occ, dxlink) -> None:
    assert sym.dxlink_symbol(root, expiry, right, strike) == dxlink


@pytest.mark.parametrize("root,expiry,right,strike,occ,dxlink", GOLDEN_FIXTURES)
def test_parse_occ_roundtrip(root, expiry, right, strike, occ, dxlink) -> None:
    parts = sym.parse_occ(occ)
    assert parts.root == root
    assert parts.expiration == expiry
    assert parts.right == right
    assert parts.strike == Decimal(str(strike))


def test_dxlink_strike_strips_trailing_zeros() -> None:
    assert sym.dxlink_strike(5000) == "5000"
    assert sym.dxlink_strike(Decimal("5.50")) == "5.5"
    assert sym.dxlink_strike(5.5) == "5.5"
    assert sym.dxlink_strike(Decimal("5800")) == "5800"


def test_occ_strike_encoding() -> None:
    assert sym.occ_strike(5000) == "05000000"
    assert sym.occ_strike(Decimal("5.50")) == "00005500"
    assert sym.occ_strike(550) == "00550000"


def test_is_third_friday() -> None:
    # June 2025: Fridays 6, 13, 20, 27 -> 3rd Friday = 20.
    assert sym.is_third_friday(date(2025, 6, 20)) is True
    assert sym.is_third_friday(date(2025, 6, 13)) is False
    assert sym.is_third_friday(date(2025, 6, 27)) is False


def test_spx_root_selection() -> None:
    # 3rd-Friday monthly -> SPX; any other day (incl. 0DTE) -> SPXW.
    assert sym.spx_root(date(2025, 6, 20)) == "SPX"
    assert sym.spx_root(date(2025, 6, 18)) == "SPXW"


def test_resolve_symbols_spx_auto_root_and_override() -> None:
    # Auto: a non-3rd-Friday SPX expiry resolves to SPXW.
    occ, dx = sym.resolve_symbols("SPX", date(2025, 6, 18), "C", 6000)
    assert occ.startswith("SPXW  ")
    assert dx == ".SPXW250618C6000"
    # Override: force the PM weekly (SPXW) on a 3rd Friday.
    occ2, dx2 = sym.resolve_symbols("SPX", date(2025, 6, 20), "C", 6000, root="SPXW")
    assert occ2 == "SPXW  250620C06000000"
    assert dx2 == ".SPXW250620C6000"
    # Non-SPX underlyings use their own root.
    occ3, dx3 = sym.resolve_symbols("SPY", date(2025, 6, 20), "C", 550)
    assert occ3 == "SPY   250620C00550000"
    assert dx3 == ".SPY250620C550"


def test_occ_symbol_rejects_bad_inputs() -> None:
    with pytest.raises(ValueError):
        sym.occ_symbol("TOOLONGROOT", date(2025, 6, 20), "C", 100)
    with pytest.raises(ValueError):
        sym.occ_symbol("SPY", date(2025, 6, 20), "X", 100)
    with pytest.raises(ValueError):
        sym.occ_strike(-1)


def test_occ_strike_fails_loud_on_unrepresentable() -> None:
    # sub-1/1000 precision must fail rather than silently round
    with pytest.raises(ValueError):
        sym.occ_strike(Decimal("5.1234"))
    # > 8 digits (strike >= 100000) must fail rather than overflow
    with pytest.raises(ValueError):
        sym.occ_strike(100000)
