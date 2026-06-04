"""Hand-computed tests for the SPX 0DTE pricing approximation.

Covers the BSM core (a textbook value), put-call parity, monotonicity in strike,
terminal-payoff convergence as t->expiry, smile interpolation edge cases, and the
multi-leg structure pricing/settlement. No market-accuracy claims (that is the
validation script's job once captured chains accrue).
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pytest

from optionsr.sims.zero_dte_pricer import (
    Leg,
    Smile,
    bs_price,
    intrinsic,
    price_structure,
    settle_structure,
    year_fraction_to_close,
)

# --- BSM core ----------------------------------------------------------------


def test_bsm_textbook_value():
    # S=100, K=100, T=1, r=5%, sigma=20% -> call ~ 10.4506, put ~ 5.5735.
    c = bs_price(100, 100, 1.0, 0.05, 0.20, is_call=True)
    p = bs_price(100, 100, 1.0, 0.05, 0.20, is_call=False)
    assert c == pytest.approx(10.4506, abs=1e-3)
    assert p == pytest.approx(5.5735, abs=1e-3)


@pytest.mark.parametrize("is_call", [True, False])
def test_put_call_parity(is_call):
    # C - P = S - K e^{-rT} for the same inputs.
    S, K, T, r, sig = 4200.0, 4250.0, 0.5, 0.04, 0.18
    c = bs_price(S, K, T, r, sig, is_call=True)
    p = bs_price(S, K, T, r, sig, is_call=False)
    assert (c - p) == pytest.approx(S - K * np.exp(-r * T), abs=1e-6)


def test_call_decreasing_put_increasing_in_strike():
    S, T, r, sig = 5000.0, 0.02, 0.04, 0.15
    strikes = np.arange(4800, 5200, 25.0)
    calls = [bs_price(S, k, T, r, sig, True) for k in strikes]
    puts = [bs_price(S, k, T, r, sig, False) for k in strikes]
    assert all(c1 >= c2 for c1, c2 in zip(calls, calls[1:], strict=False))  # call falls with K
    assert all(p1 <= p2 for p1, p2 in zip(puts, puts[1:], strict=False))  # put rises with K


def test_terminal_payoff_convergence():
    S, K, r, sig = 5010.0, 5000.0, 0.04, 0.20
    # T -> 0 from above converges to intrinsic; T <= 0 returns intrinsic exactly.
    near = bs_price(S, K, 1e-7, r, sig, True)
    assert near == pytest.approx(intrinsic(S, K, True), abs=1e-2)
    assert bs_price(S, K, 0.0, r, sig, True) == intrinsic(S, K, True)
    assert bs_price(S, K, -1.0, r, sig, False) == intrinsic(S, K, False)


def test_zero_vol_limit_is_discounted_intrinsic_of_forward():
    S, K, T, r = 5000.0, 4900.0, 0.5, 0.05
    fwd = S * np.exp(r * T)
    expect = np.exp(-r * T) * max(fwd - K, 0.0)
    assert bs_price(S, K, T, r, 0.0, True) == pytest.approx(expect, abs=1e-9)


# --- smile interpolation -----------------------------------------------------


def test_smile_linear_interp_and_flat_wings():
    sm = Smile(strikes=np.array([4900.0, 5000.0, 5100.0]), ivs=np.array([0.20, 0.16, 0.22]))
    assert sm.iv_at(5000.0) == pytest.approx(0.16)
    assert sm.iv_at(4950.0) == pytest.approx(0.18)  # midpoint of 0.20,0.16
    assert sm.iv_at(4000.0) == pytest.approx(0.20)  # flat below the lowest knot
    assert sm.iv_at(9000.0) == pytest.approx(0.22)  # flat above the highest knot


def test_smile_from_chain_cleans_nan_dup_unsorted():
    strikes = [5100.0, 4900.0, 5000.0, 5000.0, 4950.0]
    ivs = [0.22, 0.20, 0.16, np.nan, -1.0]  # one NaN, one nonpositive -> dropped
    sm = Smile.from_chain(strikes, ivs)
    assert list(sm.strikes) == [4900.0, 5000.0, 5100.0]
    assert sm.iv_at(5000.0) == pytest.approx(0.16)


def test_smile_validation_rejects_bad_input():
    with pytest.raises(ValueError):
        Smile(strikes=np.array([5000.0, 4900.0]), ivs=np.array([0.2, 0.2]))  # not ascending
    with pytest.raises(ValueError):
        Smile(strikes=np.array([5000.0]), ivs=np.array([-0.1]))  # nonpositive iv


# --- time to close -----------------------------------------------------------


def test_year_fraction_to_close():
    expiry = dt.date(2026, 6, 4)
    # 10:00 ET, 6 hours before the 16:00 close -> 6/(365*24) years.
    now = dt.datetime(2026, 6, 4, 10, 0)
    assert year_fraction_to_close(now, expiry) == pytest.approx(6.0 / (365.0 * 24.0), abs=1e-9)
    # after the close -> 0.
    assert year_fraction_to_close(dt.datetime(2026, 6, 4, 16, 30), expiry) == 0.0


# --- multi-leg structures ----------------------------------------------------


def _flat_smile(iv: float = 0.15) -> Smile:
    return Smile(strikes=np.array([1000.0, 9000.0]), ivs=np.array([iv, iv]))


def test_call_vertical_value_and_settlement():
    # Long 5000 call / short 5050 call (a 50-wide call debit spread).
    legs = [Leg(5000.0, True, +1.0), Leg(5050.0, True, -1.0)]
    expiry = dt.date(2026, 6, 4)
    now = dt.datetime(2026, 6, 4, 10, 0)
    val = price_structure(legs, 5020.0, now, expiry, _flat_smile(), rate=0.04)
    assert 0.0 < val < 50.0  # a debit spread is worth between 0 and its width
    # settle ITM through both strikes -> max width 50.
    assert settle_structure(legs, 5100.0) == pytest.approx(50.0)
    # settle below both -> 0.
    assert settle_structure(legs, 4900.0) == pytest.approx(0.0)


def test_iron_condor_converges_to_settlement_into_the_close():
    # short 4950 put / long 4900 put / short 5050 call / long 5100 call.
    legs = [
        Leg(4900.0, False, +1.0),
        Leg(4950.0, False, -1.0),
        Leg(5050.0, True, -1.0),
        Leg(5100.0, True, +1.0),
    ]
    expiry = dt.date(2026, 6, 4)
    smile = _flat_smile(0.14)
    spot_close = 5000.0  # inside the body -> condor keeps the full credit (settles 0)
    one_min_before = dt.datetime(2026, 6, 4, 15, 59)
    near = price_structure(legs, spot_close, one_min_before, expiry, smile, rate=0.04)
    settle = settle_structure(legs, spot_close)
    assert near == pytest.approx(settle, abs=0.5)  # converges to settlement at the close
    assert settle == pytest.approx(0.0)
