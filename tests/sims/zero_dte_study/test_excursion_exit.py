"""Hermetic tests for the excursion + structure-translation analysis (no network).

Pins: the session max-favorable-reach math, the conditional minute-by-minute curve
(MFE run-max + P(reach +10 by minute)), the six directional structure legs, the
zero-cost (patient-mid) model, and the structure summary aggregation.
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from optionsr.sims.zero_dte_pricer import Smile, price_structure, year_fraction_to_close
from optionsr.sims.zero_dte_study.excursion import (
    _session_reach,
    conditional_curves,
)
from optionsr.sims.zero_dte_study.structure_pnl import (
    STRUCTURES,
    _legs,
    _pv,
    summarize,
    zero_cost_model,
)


def _flat_smile(spot: float = 5000.0) -> Smile:
    strikes = np.arange(spot - 500, spot + 505, 5.0)
    return Smile.from_chain(strikes=strikes, ivs=np.full(len(strikes), 0.20))


# --- excursion ---------------------------------------------------------------


def test_session_reach_golden():
    high = np.array([100.0, 105, 102, 108])
    low = np.array([100.0, 98, 101, 95])
    close = np.array([100.0, 101, 102, 103])
    r = _session_reach(high, low, close, horizon=2)
    # i0: max(105-100, 100-98)=5 ; i1: max(108-101,101-95)=7 ; i2: max(108-102,102-95)=7 ; i3: nan
    assert r[0] == 5.0 and r[1] == 7.0 and r[2] == 7.0
    assert np.isnan(r[3])


def test_conditional_curves_mfe_and_reach10():
    close = np.array([100.0, 100, 100, 100])
    high = np.array([100.0, 103, 102, 111])
    low = np.array([100.0, 99, 98, 95])
    dk = np.array([0, 0, 0, 0])
    cur = conditional_curves(np.array([0]), None, high, low, close, dk, is_long=True, max_min=3)
    assert cur.loc[cur.minute == 1, "mfe_median"].iloc[0] == 3.0  # run-max favorable
    assert cur.loc[cur.minute == 2, "mfe_median"].iloc[0] == 3.0  # 2 < 3, run-max holds
    assert cur.loc[cur.minute == 3, "mfe_median"].iloc[0] == 11.0  # +11 reached
    assert cur.loc[cur.minute == 1, "p_reach10_by_m"].iloc[0] == 0.0
    assert cur.loc[cur.minute == 3, "p_reach10_by_m"].iloc[0] == 1.0

    short = conditional_curves(np.array([0]), None, high, low, close, dk, is_long=False, max_min=3)
    # short favorable = entry - low ; min low 95 -> +5 favorable, never reaches +10
    assert short.loc[short.minute == 3, "mfe_median"].iloc[0] == 5.0
    assert short.loc[short.minute == 3, "p_reach10_by_m"].iloc[0] == 0.0


# --- structure translation ---------------------------------------------------


def test_structure_legs_directions():
    smile = _flat_smile()
    call, up = _legs("long_call", 5000.0, smile, 0.001)
    assert up is True and len(call) == 1 and call[0].is_call and call[0].qty == 1.0
    put, up = _legs("long_put", 5000.0, smile, 0.001)
    assert up is False and not put[0].is_call
    cdv, up = _legs("call_debit_vertical", 5000.0, smile, 0.001)
    assert up is True and len(cdv) == 2 and cdv[0].qty == 1.0 and cdv[1].qty == -1.0
    pcs, up = _legs("put_credit_spread", 5000.0, smile, 0.001)
    assert up is True and pcs[0].qty == -1.0 and not pcs[0].is_call  # sell a put
    assert set(STRUCTURES) == {
        "long_call",
        "long_put",
        "call_debit_vertical",
        "put_debit_vertical",
        "put_credit_spread",
        "call_credit_spread",
    }


def test_zero_cost_model_is_free():
    cm = zero_cost_model()
    assert cm.round_trip_cost([4990.0, 5010.0], 5000.0) == 0.0


def test_pv_long_call_gains_on_up_move():
    smile = _flat_smile()
    d = dt.date(2025, 6, 2)
    t0 = dt.datetime(2025, 6, 2, 9, 45)
    legs, _ = _legs("long_call", 5000.0, smile, year_fraction_to_close(t0, d))
    base = price_structure(legs, 5000.0, t0, d, smile, 0.04)
    up10 = _pv(legs, 5010.0, t0, 10, d, smile)
    # ATM call gains ~half of a +10 move (delta ~0.5), and stays well below the full +10
    assert 3.0 < (up10 - base) < 9.0


def test_summarize_medians():
    per = pd.DataFrame(
        {
            "structure": ["long_call", "long_call", "put_debit_vertical"],
            "pnl_10_crossed": [5.0, 7.0, 0.5],
            "pnl_10_patient": [5.5, 7.5, 1.0],
            "pnl_60_crossed": [4.0, 6.0, 0.4],
            "pnl_60_patient": [4.5, 6.5, 0.9],
            "theta_10": [-0.1, -0.2, -0.05],
            "theta_30": [-0.3, -0.4, -0.1],
            "theta_60": [-0.6, -0.8, -0.2],
            "breakeven_move_crossed": [1.0, 1.0, 9.0],
            "breakeven_move_patient": [0.5, 0.5, 7.0],
            "rt_cost": [0.3, 0.3, 0.6],
        }
    )
    s = summarize(per)
    lc = s[s["structure"] == "long_call"].iloc[0]
    assert lc["pnl_10_crossed"] == 6.0 and lc["n_dates"] == 2  # median(5,7)=6
    assert "pricer_band_pts" in s.columns and lc["pricer_band_pts"] == pytest.approx(5.98)
