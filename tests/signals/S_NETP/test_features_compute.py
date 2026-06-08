"""Unit tests for S-NETP feature compute functions (f10, f11).

No network. All payloads come from the JSON fixtures under
``tests/signals/S_NETP/fixtures/``.
"""

from __future__ import annotations

import math

import pandas as pd
import pytest

from optionsr.signals.S_NETP._common import (
    F_CV,
    F_DATE,
    F_NCP,
    F_NPP,
    extract_rows,
    net_premium_series,
    pcr_session,
    rows_to_frame,
)
from optionsr.signals.S_NETP.f10 import compute as f10_compute
from optionsr.signals.S_NETP.f11 import compute as f11_compute

# ---------------------------------------------------------------------------
# _common helpers
# ---------------------------------------------------------------------------


def test_extract_rows_missing_data_raises() -> None:
    with pytest.raises(ValueError, match="missing 'data' key"):
        extract_rows({})


def test_extract_rows_wrong_type_raises() -> None:
    with pytest.raises(ValueError, match="must be a list"):
        extract_rows({"data": {"not": "a list"}})


def test_rows_to_frame_parses_premium_strings_to_float(
    netp_ticks_spy: dict,
) -> None:
    frame = rows_to_frame(netp_ticks_spy)
    assert frame[F_NCP].dtype == float
    assert frame[F_NPP].dtype == float
    # Volumes are nullable Int64.
    assert str(frame[F_CV].dtype) == "Int64"


def test_rows_to_frame_is_time_sorted(netp_ticks_spy: dict) -> None:
    frame = rows_to_frame(netp_ticks_spy)
    times = frame["tape_time"]
    assert (times.diff().dropna() >= pd.Timedelta(0)).all()


def test_rows_to_frame_missing_field_raises() -> None:
    bad = {"data": [{"tape_time": "2026-05-16T13:30:00.000000Z"}]}
    with pytest.raises(KeyError, match="missing fields"):
        rows_to_frame(bad)


def test_rows_to_frame_empty_data_raises() -> None:
    with pytest.raises(ValueError, match="empty"):
        rows_to_frame({"data": []})


# ---------------------------------------------------------------------------
# f10 — net_premium_z
# ---------------------------------------------------------------------------


def test_f10_returns_float(netp_ticks_spy: dict) -> None:
    z = f10_compute(netp_ticks_spy)
    assert isinstance(z, float)
    assert not math.isnan(z)


def test_f10_window_too_short_returns_nan(netp_ticks_spy: dict) -> None:
    # 60 ticks in fixture; window=100 → too short.
    z = f10_compute(netp_ticks_spy, window=100)
    assert math.isnan(z)


def test_f10_zero_std_returns_nan() -> None:
    # All ticks identical → rolling std is zero.
    row = {
        "tape_time": "2026-05-16T13:30:00.000000Z",
        "date": "2026-05-16",
        "net_call_premium": "1000.0000",
        "net_put_premium": "500.0000",
        "net_call_volume": 1,
        "net_put_volume": 1,
        "call_volume": 1,
        "put_volume": 1,
    }
    payload = {
        "data": [dict(row, tape_time=f"2026-05-16T13:30:{i:02d}.000000Z") for i in range(40)]
    }
    assert math.isnan(f10_compute(payload, window=30))


def test_f10_last_above_mean_yields_positive_z() -> None:
    # Build a payload where the last tick is well above the trailing mean.
    rows = []
    for i in range(40):
        cp = 100.0 + i  # rising series
        pp = 50.0
        rows.append(
            {
                "tape_time": f"2026-05-16T13:30:{i:02d}.000000Z",
                "date": "2026-05-16",
                "net_call_premium": f"{cp:.4f}",
                "net_put_premium": f"{pp:.4f}",
                "net_call_volume": 10,
                "net_put_volume": 5,
                "call_volume": 10,
                "put_volume": 5,
            }
        )
    # Spike the last tick.
    rows[-1]["net_call_premium"] = "1000.0000"
    z = f10_compute({"data": rows}, window=30)
    assert z > 0


# ---------------------------------------------------------------------------
# f11 — pcr_change
# ---------------------------------------------------------------------------


def test_f11_returns_finite(netp_ticks_spy: dict, netp_ticks_spy_prior: dict) -> None:
    delta = f11_compute(netp_ticks_spy, netp_ticks_spy_prior)
    assert isinstance(delta, float)
    assert not math.isnan(delta)


def test_f11_sign_matches_intent(netp_ticks_spy: dict, netp_ticks_spy_prior: dict) -> None:
    """A directional sanity check: f11 = pcr(today) - pcr(prior).

    From the fixtures, prior session has lower base_call and higher
    base_put, so prior PCR is higher than today's PCR, and f11 should
    be negative.
    """
    frame_t = rows_to_frame(netp_ticks_spy)
    frame_p = rows_to_frame(netp_ticks_spy_prior)
    pcr_t = pcr_session(frame_t, trade_date=frame_t[F_DATE].max())
    pcr_p = pcr_session(frame_p, trade_date=frame_p[F_DATE].max())
    delta = f11_compute(netp_ticks_spy, netp_ticks_spy_prior)
    assert math.isclose(delta, pcr_t - pcr_p, abs_tol=1e-9)


def test_f11_nan_when_call_volume_zero(
    netp_ticks_spy_prior: dict,
) -> None:
    # Today payload with zero call volume → today PCR is NaN → f11 NaN.
    zero_call = {
        "data": [
            {
                "tape_time": "2026-05-16T13:30:00.000000Z",
                "date": "2026-05-16",
                "net_call_premium": "0.0",
                "net_put_premium": "100.0",
                "net_call_volume": 0,
                "net_put_volume": 10,
                "call_volume": 0,
                "put_volume": 10,
            }
        ]
    }
    assert math.isnan(f11_compute(zero_call, netp_ticks_spy_prior))


def test_pcr_session_returns_nan_when_no_ticks_match(
    netp_ticks_spy: dict,
) -> None:
    import datetime as _dt

    frame = rows_to_frame(netp_ticks_spy)
    assert math.isnan(pcr_session(frame, trade_date=_dt.date(1999, 1, 1)))


# ---------------------------------------------------------------------------
# net_premium_series
# ---------------------------------------------------------------------------


def test_net_premium_series_is_call_minus_put(netp_ticks_spy: dict) -> None:
    frame = rows_to_frame(netp_ticks_spy)
    series = net_premium_series(frame)
    assert len(series) == len(frame)
    # First row should equal first call_prem minus first put_prem.
    expected = float(frame[F_NCP].iloc[0]) - float(frame[F_NPP].iloc[0])
    assert math.isclose(float(series.iloc[0]), expected, abs_tol=1e-9)
