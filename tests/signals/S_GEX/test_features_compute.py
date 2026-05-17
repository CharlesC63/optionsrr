"""Unit tests for S-GEX feature compute functions (f6, f7).

No network. All payloads come from the JSON fixtures under
``tests/signals/S_GEX/fixtures/`` or are constructed inline.
"""

from __future__ import annotations

import math

import pytest

from optionsr.signals.S_GEX._common import (
    F_CALL_OI,
    F_PUT_OI,
    F_STRIKE,
    atm_sigma_dollar,
    extract_rows,
    net_gex_per_strike,
    net_gex_total,
    rows_to_frame,
    spot_from_payload,
    zero_gamma_flip,
)
from optionsr.signals.S_GEX.f6 import compute as f6_compute
from optionsr.signals.S_GEX.f7 import compute as f7_compute

# ---------------------------------------------------------------------------
# _common helpers - extract_rows + rows_to_frame
# ---------------------------------------------------------------------------


def test_extract_rows_missing_data_raises() -> None:
    with pytest.raises(ValueError, match="missing 'data' key"):
        extract_rows({})


def test_extract_rows_wrong_type_raises() -> None:
    with pytest.raises(ValueError, match="must be a list"):
        extract_rows({"data": {"not": "a list"}})


def test_rows_to_frame_empty_data_raises() -> None:
    with pytest.raises(ValueError, match="empty"):
        rows_to_frame({"data": []})


def test_rows_to_frame_missing_field_raises() -> None:
    bad = {"data": [{"strike": "580.0"}]}
    with pytest.raises(KeyError, match="missing fields"):
        rows_to_frame(bad)


def test_rows_to_frame_parses_decimals(spot_exposures_spy: dict) -> None:
    frame = rows_to_frame(spot_exposures_spy)
    assert frame[F_STRIKE].dtype == float
    assert frame[F_CALL_OI].dtype == float
    assert frame[F_PUT_OI].dtype == float


def test_rows_to_frame_is_strike_sorted(spot_exposures_spy: dict) -> None:
    frame = rows_to_frame(spot_exposures_spy)
    diffs = frame[F_STRIKE].diff().dropna()
    assert (diffs >= 0).all()


# ---------------------------------------------------------------------------
# net_gex helpers
# ---------------------------------------------------------------------------


def test_net_gex_per_strike_is_call_plus_put(spot_exposures_spy: dict) -> None:
    frame = rows_to_frame(spot_exposures_spy)
    series = net_gex_per_strike(frame)
    assert len(series) == len(frame)
    expected_first = float(frame[F_CALL_OI].iloc[0]) + float(frame[F_PUT_OI].iloc[0])
    assert math.isclose(float(series.iloc[0]), expected_first, abs_tol=1e-6)


def test_net_gex_total_matches_manual_sum(spot_exposures_spy: dict) -> None:
    frame = rows_to_frame(spot_exposures_spy)
    expected = float((frame[F_CALL_OI] + frame[F_PUT_OI]).sum())
    assert math.isclose(net_gex_total(frame), expected, abs_tol=1e-6)


# ---------------------------------------------------------------------------
# spot_from_payload
# ---------------------------------------------------------------------------


def test_spot_from_payload_uses_row_price(spot_exposures_spy: dict) -> None:
    frame = rows_to_frame(spot_exposures_spy)
    assert spot_from_payload(spot_exposures_spy, frame) == 580.0


def test_spot_from_payload_prefers_top_level() -> None:
    payload = {
        "price": 100.0,
        "data": [
            {
                "strike": "100",
                "call_gamma_oi": "1.0",
                "put_gamma_oi": "-1.0",
                "price": "999.0",  # should be ignored
            }
        ],
    }
    frame = rows_to_frame(payload)
    assert spot_from_payload(payload, frame) == 100.0


def test_spot_from_payload_raises_when_no_source() -> None:
    payload = {
        "data": [
            {
                "strike": "100",
                "call_gamma_oi": "1.0",
                "put_gamma_oi": "-1.0",
            }
        ]
    }
    frame = rows_to_frame(payload)
    with pytest.raises(KeyError, match="cannot determine current spot"):
        spot_from_payload(payload, frame)


# ---------------------------------------------------------------------------
# zero_gamma_flip
# ---------------------------------------------------------------------------


def test_zero_gamma_flip_interpolates_between_bracketing_strikes(
    spot_exposures_spy: dict,
) -> None:
    frame = rows_to_frame(spot_exposures_spy)
    flip = zero_gamma_flip(frame)
    # Constructed fixture: flip falls between 582.5 and 583.0,
    # interpolated to ~582.963.
    assert 582.5 < flip < 583.0
    assert math.isclose(flip, 582.9629629, abs_tol=1e-3)


def test_zero_gamma_flip_nan_when_no_crossing() -> None:
    # All positive GEX -> no crossing.
    payload = {
        "data": [
            {"strike": str(s), "call_gamma_oi": "10.0", "put_gamma_oi": "-1.0"}
            for s in range(100, 110)
        ]
    }
    frame = rows_to_frame(payload)
    assert math.isnan(zero_gamma_flip(frame))


def test_zero_gamma_flip_returns_exact_strike_when_cumulative_is_zero() -> None:
    # cumulative = -1, -1 + 1 = 0, 0 + 5 = 5 -> flip at the strike where cum hits 0.
    payload = {
        "data": [
            {"strike": "100", "call_gamma_oi": "0.0", "put_gamma_oi": "-1.0"},
            {"strike": "101", "call_gamma_oi": "1.0", "put_gamma_oi": "0.0"},
            {"strike": "102", "call_gamma_oi": "5.0", "put_gamma_oi": "0.0"},
        ]
    }
    frame = rows_to_frame(payload)
    assert zero_gamma_flip(frame) == 101.0


# ---------------------------------------------------------------------------
# atm_sigma_dollar
# ---------------------------------------------------------------------------


def test_atm_sigma_dollar_matches_bs_formula() -> None:
    spot = 580.0
    iv = 0.18
    expected = spot * iv * math.sqrt(30.0 / 365.0)
    assert math.isclose(atm_sigma_dollar(spot, iv), expected, abs_tol=1e-9)


def test_atm_sigma_dollar_nan_on_bad_inputs() -> None:
    assert math.isnan(atm_sigma_dollar(-1.0, 0.18))
    assert math.isnan(atm_sigma_dollar(580.0, -0.1))
    assert math.isnan(atm_sigma_dollar(580.0, 0.18, horizon_days=0))
    assert math.isnan(atm_sigma_dollar(float("nan"), 0.18))


# ---------------------------------------------------------------------------
# f6 - gex_sign
# ---------------------------------------------------------------------------


def test_f6_returns_plus_one_on_positive_total(spot_exposures_spy: dict) -> None:
    assert f6_compute(spot_exposures_spy) == 1


def test_f6_returns_minus_one_on_negative_total() -> None:
    payload = {
        "data": [
            {"strike": str(s), "call_gamma_oi": "1.0", "put_gamma_oi": "-10.0"}
            for s in range(100, 105)
        ]
    }
    assert f6_compute(payload) == -1


def test_f6_returns_zero_on_exactly_zero_total() -> None:
    payload = {
        "data": [
            {"strike": "100", "call_gamma_oi": "5.0", "put_gamma_oi": "-5.0"},
            {"strike": "101", "call_gamma_oi": "3.0", "put_gamma_oi": "-3.0"},
        ]
    }
    assert f6_compute(payload) == 0


def test_f6_raises_on_empty() -> None:
    with pytest.raises(ValueError, match="empty"):
        f6_compute({"data": []})


# ---------------------------------------------------------------------------
# f7 - gex_distance
# ---------------------------------------------------------------------------


def test_f7_returns_expected_value(
    spot_exposures_spy: dict, orats_summaries_spy: dict
) -> None:
    val = f7_compute(spot_exposures_spy, orats_summaries_spy)
    # Spot 580, flip ~582.963, iv30d 0.18 -> sigma ~29.93 -> distance ~-0.099.
    assert math.isclose(val, -0.098995, abs_tol=1e-3)


def test_f7_sign_below_flip_is_negative(
    spot_exposures_spy: dict, orats_summaries_spy: dict
) -> None:
    """Spot 580 is below the flip ~582.96 -> distance is negative."""
    val = f7_compute(spot_exposures_spy, orats_summaries_spy)
    assert val < 0


def test_f7_nan_when_no_flip(orats_summaries_spy: dict) -> None:
    payload = {
        "data": [
            {
                "strike": str(s),
                "call_gamma_oi": "10.0",
                "put_gamma_oi": "-1.0",
                "price": "580.00",
            }
            for s in range(575, 585)
        ]
    }
    assert math.isnan(f7_compute(payload, orats_summaries_spy))


def test_f7_raises_when_iv30d_missing(spot_exposures_spy: dict) -> None:
    summ = {"data": [{"tradeDate": "2026-05-16"}]}  # no iv30d
    with pytest.raises(KeyError, match="iv30d"):
        f7_compute(spot_exposures_spy, summ)


def test_f7_raises_when_summaries_data_missing(spot_exposures_spy: dict) -> None:
    with pytest.raises(ValueError, match="missing 'data' key"):
        f7_compute(spot_exposures_spy, {})


def test_f7_raises_when_summaries_data_empty(spot_exposures_spy: dict) -> None:
    with pytest.raises(ValueError, match="empty"):
        f7_compute(spot_exposures_spy, {"data": []})


def test_f7_nan_when_iv30d_non_positive(spot_exposures_spy: dict) -> None:
    summ = {"data": [{"iv30d": 0.0}]}
    assert math.isnan(f7_compute(spot_exposures_spy, summ))
