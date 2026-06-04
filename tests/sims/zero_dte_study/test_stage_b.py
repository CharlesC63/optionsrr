"""Hermetic tests for Stage-B (no network — fake smile loader + synthetic events)."""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from optionsr.sims.zero_dte_costs import CostModel
from optionsr.sims.zero_dte_pricer import Smile
from optionsr.sims.zero_dte_study.stage_b import (
    bs_delta,
    build_credit_vertical,
    build_debit_vertical,
    run_stage_b,
)


def _flat_smile() -> Smile:
    return Smile.from_chain(strikes=np.arange(4800.0, 5200.0, 5.0), ivs=np.full(80, 0.15))


def _cost() -> CostModel:
    return CostModel(bin_edges=np.array([-0.05, 0.05]), half_spread_by_bin=np.array([0.05]))


class TestStructures:
    def test_debit_vertical_long_is_first_second_otm_call(self):
        legs = build_debit_vertical(5000.0, is_long=True)
        assert (legs[0].strike, legs[0].is_call, legs[0].qty) == (5005.0, True, 1.0)
        assert (legs[1].strike, legs[1].is_call, legs[1].qty) == (5010.0, True, -1.0)

    def test_debit_vertical_short_is_put_spread(self):
        legs = build_debit_vertical(5000.0, is_long=False)
        assert legs[0].is_call is False and legs[0].qty == 1.0
        assert legs[1].strike < legs[0].strike  # lower put bought

    def test_credit_vertical_bullish_sells_put_near_25delta(self):
        legs = build_credit_vertical(5000.0, is_long=True, smile=_flat_smile(), tte=0.01)
        short, wing = legs
        assert short.is_call is False and short.qty == -1.0  # sell put
        assert wing.qty == 1.0 and wing.strike == short.strike - 10.0  # 10pt wing
        assert abs(abs(bs_delta(5000.0, short.strike, 0.01, 0.15, False)) - 0.25) < 0.07

    def test_bs_delta_atm_call_near_half(self):
        assert abs(bs_delta(5000.0, 5000.0, 0.01, 0.15, True) - 0.5) < 0.05


def _events(n: int, *, drift: float) -> pd.DataFrame:
    """n synthetic long events; exit_spot = entry_spot*(1+drift) for a known PnL sign."""
    base = dt.datetime(2025, 1, 6, 9, 35)
    rows = []
    rng = np.random.default_rng(1)
    for i in range(n):
        es = 5000.0 + rng.normal(0, 5)
        rows.append(
            {
                "indicator": "KdeSupportResistance",
                "direction": "long",
                "window": "OPEN",
                "hold_min": 5,
                "entry_pos": i,
                "exit_pos": i + 1,
                "entry_spot": es,
                "exit_spot": es * (1 + drift),
                "entry_et": base,
                "exit_et": base + dt.timedelta(minutes=5),
                "expiry": dt.date(2025, 1, 6),
                "edge": float(rng.normal(0, 1)),
                "is_long": True,
            }
        )
    return pd.DataFrame(rows)


class TestRunStageB:
    def test_two_structures_per_passer_no_network(self):
        ev = _events(40, drift=0.002)  # upward drift -> debit call vertical gains
        res = run_stage_b(ev, ev, n_study=844, cost=_cost(), smile_loader=lambda exp: _flat_smile())
        assert len(res) == 2  # debit_vertical + credit_vertical
        assert set(res["structure"]) == {"debit_vertical", "credit_vertical"}
        assert (res["n_study"] == 844).all()
        assert res["n_events"].iloc[0] == 40

    def test_dsr_at_large_n_blocks_advancement(self):
        # Even a positive drift should NOT advance at N_study=844 (DSR deflation).
        ev = _events(40, drift=0.001)
        res = run_stage_b(ev, ev, n_study=844, cost=_cost(), smile_loader=lambda exp: _flat_smile())
        assert not res["advanced"].any()  # honest multiple-testing hurdle

    def test_missing_smile_skips_event(self):
        ev = _events(40, drift=0.002)
        res = run_stage_b(ev, ev, n_study=844, cost=_cost(), smile_loader=lambda exp: None)
        # No smile -> no priced events -> n_events 0 -> not advanced.
        assert (res["n_events"] == 0).all()
        assert not res["advanced"].any()
