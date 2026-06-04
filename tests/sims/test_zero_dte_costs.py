"""Hermetic tests for the 0DTE spread-crossing cost model (no network)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sims.zero_dte_costs import TICK, CostModel, calibrate_cost_model


def _chain(spot: float) -> pd.DataFrame:
    # Wider spreads in the wings, tight ATM — typical 0DTE shape.
    rows = []
    for k in range(int(spot * 0.97), int(spot * 1.03), 5):
        m = abs(k / spot - 1.0)
        half = 0.05 + m * 20  # ATM ~0.05, wings wider
        mid = max(0.1, 5 - m * 100)
        rows.append({"strike": k, "bid": mid - half, "ask": mid + half, "right": "C"})
    return pd.DataFrame(rows)


def test_calibrate_buckets_by_moneyness():
    spot = 5000.0
    cm = calibrate_cost_model(_chain(spot), spot)
    assert cm.n_calibration_rows > 0
    # ATM half-spread should be at/above the floor and below a deep-wing one.
    atm = cm.leg_half_spread(spot, spot)
    wing = cm.leg_half_spread(spot * 1.025, spot)
    assert atm >= TICK
    assert wing > atm


def test_floor_enforced():
    spot = 5000.0
    # All quotes zero-width -> half-spread 0 -> floor applies.
    chain = pd.DataFrame(
        {"strike": [4950, 5000, 5050], "bid": [1.0, 1.0, 1.0], "ask": [1.0, 1.0, 1.0]}
    )
    cm = calibrate_cost_model(chain, spot)
    assert cm.leg_half_spread(5000, spot) == TICK


def test_round_trip_is_four_crossings_for_a_vertical():
    spot = 5000.0
    cm = calibrate_cost_model(_chain(spot), spot)
    legs = [5005.0, 5010.0]
    rt = cm.round_trip_cost(legs, spot)
    expected = 2.0 * (cm.leg_half_spread(5005, spot) + cm.leg_half_spread(5010, spot))
    assert rt == expected  # entry + exit, both legs


def test_invalid_quotes_excluded_and_empty_bin_uses_floor():
    spot = 5000.0
    chain = pd.DataFrame(
        {"strike": [5000, 5005], "bid": [2.0, -1.0], "ask": [2.2, 0.0]}  # 2nd row invalid
    )
    cm = calibrate_cost_model(chain, spot)
    assert cm.n_calibration_rows == 1
    # A moneyness bin with no calibration data falls back to the floor.
    far = cm.leg_half_spread(spot * 1.20, spot)
    assert far == TICK


def test_spot_must_be_positive():
    import pytest

    with pytest.raises(ValueError, match="spot must be positive"):
        calibrate_cost_model(_chain(5000.0), 0.0)


def test_model_is_frozen_dataclass():
    cm = CostModel(bin_edges=np.array([-0.01, 0.0, 0.01]), half_spread_by_bin=np.array([0.1, 0.2]))
    import dataclasses

    assert dataclasses.is_dataclass(cm)
    with __import__("pytest").raises(dataclasses.FrozenInstanceError):
        cm.floor = 1.0  # type: ignore[misc]
