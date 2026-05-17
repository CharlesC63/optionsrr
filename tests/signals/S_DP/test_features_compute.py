"""Unit tests for S-DP feature compute functions (f12).

No network. All payloads come from the JSON fixture under
``tests/signals/S_DP/fixtures/`` or are constructed inline.
"""

from __future__ import annotations

import math

import pytest

from optionsr.signals.S_DP._common import (
    F_CANCELED,
    F_SIDE,
    F_SIZE,
    extract_rows,
    imbalance_ratio,
    infer_side,
    rows_to_frame,
)
from optionsr.signals.S_DP.f12 import compute as f12_compute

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
    bad = {"data": [{"executed_at": "2026-05-16T13:30:00.000000Z"}]}
    with pytest.raises(KeyError, match="missing fields"):
        rows_to_frame(bad)


def test_rows_to_frame_parses_decimal_strings_to_float(
    darkpool_spy: dict,
) -> None:
    frame = rows_to_frame(darkpool_spy)
    assert frame["price"].dtype == float
    assert frame["premium"].dtype == float
    assert frame["nbbo_bid"].dtype == float
    assert frame["nbbo_ask"].dtype == float
    assert str(frame[F_SIZE].dtype) == "Int64"


def test_rows_to_frame_drops_cancelled_prints(darkpool_spy: dict) -> None:
    frame = rows_to_frame(darkpool_spy)
    # Fixture has 50 prints, 1 cancelled -> 49 after filter.
    assert len(frame) == 49
    assert not frame[F_CANCELED].any()


def test_rows_to_frame_is_time_sorted(darkpool_spy: dict) -> None:
    frame = rows_to_frame(darkpool_spy)
    times = frame["executed_at"]
    diffs = times.diff().dropna()
    assert (diffs.dt.total_seconds() >= 0).all()


def test_rows_to_frame_side_column_present(darkpool_spy: dict) -> None:
    frame = rows_to_frame(darkpool_spy)
    assert F_SIDE in frame.columns
    assert set(frame[F_SIDE].unique()) <= {"buy", "sell", "mid"}


def test_rows_to_frame_handles_missing_canceled_field() -> None:
    """Older payloads may omit ``canceled``; default it to False."""
    payload = {
        "data": [
            {
                "executed_at": "2026-05-16T13:30:00.000000Z",
                "price": "100.00",
                "size": 500,
                "premium": "50000.00",
                "nbbo_bid": "99.99",
                "nbbo_ask": "100.01",
            }
        ]
    }
    frame = rows_to_frame(payload)
    assert len(frame) == 1
    assert frame[F_CANCELED].iloc[0] is False or frame[F_CANCELED].iloc[0] == False  # noqa: E712


# ---------------------------------------------------------------------------
# infer_side
# ---------------------------------------------------------------------------


def test_infer_side_at_or_above_ask_is_buy() -> None:
    assert infer_side(100.05, 99.99, 100.01) == "buy"
    assert infer_side(100.01, 99.99, 100.01) == "buy"  # equality counts


def test_infer_side_at_or_below_bid_is_sell() -> None:
    assert infer_side(99.95, 99.99, 100.01) == "sell"
    assert infer_side(99.99, 99.99, 100.01) == "sell"  # equality counts


def test_infer_side_between_bid_and_ask_is_mid() -> None:
    assert infer_side(100.00, 99.99, 100.01) == "mid"


def test_infer_side_nan_inputs_collapse_to_mid() -> None:
    assert infer_side(float("nan"), 99.99, 100.01) == "mid"
    assert infer_side(100.0, float("nan"), 100.01) == "mid"
    assert infer_side(100.0, 99.99, float("nan")) == "mid"


# ---------------------------------------------------------------------------
# imbalance_ratio
# ---------------------------------------------------------------------------


def test_imbalance_ratio_pure_buy_returns_one() -> None:
    payload = {
        "data": [
            {
                "executed_at": f"2026-05-16T13:30:{i:02d}.000000Z",
                "price": "100.05",  # at ask
                "size": 1000,
                "premium": "100050.00",
                "nbbo_bid": "99.99",
                "nbbo_ask": "100.01",
                "canceled": False,
            }
            for i in range(5)
        ]
    }
    frame = rows_to_frame(payload)
    assert imbalance_ratio(frame) == 1.0


def test_imbalance_ratio_pure_sell_returns_minus_one() -> None:
    payload = {
        "data": [
            {
                "executed_at": f"2026-05-16T13:30:{i:02d}.000000Z",
                "price": "99.95",  # at bid
                "size": 500,
                "premium": "49975.00",
                "nbbo_bid": "99.99",
                "nbbo_ask": "100.01",
                "canceled": False,
            }
            for i in range(5)
        ]
    }
    frame = rows_to_frame(payload)
    assert imbalance_ratio(frame) == -1.0


def test_imbalance_ratio_all_mid_returns_zero() -> None:
    payload = {
        "data": [
            {
                "executed_at": f"2026-05-16T13:30:{i:02d}.000000Z",
                "price": "100.00",  # mid
                "size": 500,
                "premium": "50000.00",
                "nbbo_bid": "99.99",
                "nbbo_ask": "100.01",
                "canceled": False,
            }
            for i in range(5)
        ]
    }
    frame = rows_to_frame(payload)
    # All mid -> buy=0, sell=0, total>0 -> ratio = 0.
    assert imbalance_ratio(frame) == 0.0


def test_imbalance_ratio_nan_when_total_volume_zero() -> None:
    # All prints cancelled -> rows_to_frame returns an empty frame.
    payload = {
        "data": [
            {
                "executed_at": "2026-05-16T13:30:00.000000Z",
                "price": "100.00",
                "size": 1000,
                "premium": "100000.00",
                "nbbo_bid": "99.99",
                "nbbo_ask": "100.01",
                "canceled": True,
            }
        ]
    }
    frame = rows_to_frame(payload)
    assert frame.empty
    assert math.isnan(imbalance_ratio(frame))


# ---------------------------------------------------------------------------
# f12 - dp_imbalance
# ---------------------------------------------------------------------------


def test_f12_returns_finite_float(darkpool_spy: dict) -> None:
    val = f12_compute(darkpool_spy)
    assert isinstance(val, float)
    assert not math.isnan(val)


def test_f12_in_unit_range(darkpool_spy: dict) -> None:
    val = f12_compute(darkpool_spy)
    assert -1.0 <= val <= 1.0


def test_f12_positive_on_buyer_biased_fixture(darkpool_spy: dict) -> None:
    """Fixture is generated with ~45% buy, ~30% sell -> imbalance > 0."""
    val = f12_compute(darkpool_spy)
    assert val > 0.0


def test_f12_matches_manual_calc(darkpool_spy: dict) -> None:
    """End-to-end sanity: f12 = manual (buy_vol - sell_vol) / total_vol."""
    frame = rows_to_frame(darkpool_spy)
    sizes = frame[F_SIZE].astype("Int64")
    buy = float(sizes.loc[frame[F_SIDE] == "buy"].sum())
    sell = float(sizes.loc[frame[F_SIDE] == "sell"].sum())
    total = float(sizes.sum())
    expected = (buy - sell) / total
    val = f12_compute(darkpool_spy)
    assert math.isclose(val, expected, abs_tol=1e-12)


def test_f12_nan_when_all_cancelled() -> None:
    payload = {
        "data": [
            {
                "executed_at": f"2026-05-16T13:30:{i:02d}.000000Z",
                "price": "100.00",
                "size": 500,
                "premium": "50000.00",
                "nbbo_bid": "99.99",
                "nbbo_ask": "100.01",
                "canceled": True,
            }
            for i in range(3)
        ]
    }
    assert math.isnan(f12_compute(payload))


def test_f12_nan_when_empty_data_raises() -> None:
    with pytest.raises(ValueError, match="empty"):
        f12_compute({"data": []})
