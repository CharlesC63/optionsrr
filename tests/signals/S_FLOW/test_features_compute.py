"""Unit tests for S-FLOW feature compute functions (f8, f9) + writer wire-up.

No network.  All payloads come from JSON fixtures under
``tests/signals/S_FLOW/fixtures/`` or are constructed inline.

Hand-computed values (locked in PR-E):
  * f8 against the canonical fixture, ``as_of=2026-05-18T14:30:00Z``,
    ``lookback=30min`` -> ``7/120 ≈ 0.0583333333``.
  * f9 against the same fixtures -> ``6.20311598375e-06`` (exact:
    ``5805 / 935_820_000``).
  * f9 with the 14:25 spot rows removed -> ``5.94325153374e-06``
    (i.e. ``38_750 / 6_520_000_000``).
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import math
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
import pytest

from optionsr.signals.S_FLOW import features as flow_features
from optionsr.signals.S_FLOW._common import (
    BUCKET_SIZE,
    DEFAULT_LOOKBACK,
    aggregate_buckets,
    extract_rows,
    filter_alerts,
    floor_to_minute,
    parse_iso_utc,
    parse_spot_series,
    require_tz_aware,
)
from optionsr.signals.S_FLOW.f8 import compute as f8_compute
from optionsr.signals.S_FLOW.f9 import compute as f9_compute

# ---------------------------------------------------------------------------
# Canonical anchors (must match the docstring header above).
# ---------------------------------------------------------------------------

AS_OF = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
F8_EXPECTED = 7 / 120  # 0.0583333333...
F9_EXPECTED = 5805 / 935_820_000  # 6.20311598375e-06
F9_MISSING_SPOT_EXPECTED = 38_750 / 6_520_000_000  # 5.94325153374e-06


# ---------------------------------------------------------------------------
# extract_rows
# ---------------------------------------------------------------------------


def test_extract_rows_missing_data_raises() -> None:
    with pytest.raises(ValueError, match="missing 'data' key"):
        extract_rows({})


def test_extract_rows_wrong_type_raises() -> None:
    with pytest.raises(ValueError, match="must be a list"):
        extract_rows({"data": "nope"})


# ---------------------------------------------------------------------------
# parse_iso_utc / require_tz_aware / floor_to_minute
# ---------------------------------------------------------------------------


def test_parse_iso_utc_accepts_z_suffix() -> None:
    t = parse_iso_utc("2026-05-18T14:00:30.000000Z")
    assert t == dt.datetime(2026, 5, 18, 14, 0, 30, tzinfo=dt.UTC)


def test_parse_iso_utc_accepts_offset_suffix() -> None:
    t = parse_iso_utc("2026-05-18T10:00:00-04:00")
    assert t == dt.datetime(2026, 5, 18, 14, 0, 0, tzinfo=dt.UTC)


def test_parse_iso_utc_rejects_naive() -> None:
    with pytest.raises(ValueError, match="tz-aware"):
        parse_iso_utc("2026-05-18T14:00:30")


def test_parse_iso_utc_rejects_non_string() -> None:
    with pytest.raises(TypeError, match="ISO 8601 string"):
        parse_iso_utc(1779136200)  # type: ignore[arg-type]


def test_require_tz_aware_rejects_naive() -> None:
    with pytest.raises(ValueError, match="as_of must be tz-aware"):
        require_tz_aware(dt.datetime(2026, 5, 18, 14, 30, 0))


def test_floor_to_minute_strips_subsecond() -> None:
    t = dt.datetime(2026, 5, 18, 14, 25, 45, 123_456, tzinfo=dt.UTC)
    assert floor_to_minute(t) == dt.datetime(2026, 5, 18, 14, 25, 0, tzinfo=dt.UTC)


# ---------------------------------------------------------------------------
# filter_alerts
# ---------------------------------------------------------------------------


def test_filter_alerts_naive_as_of_raises(flow_alerts_payload: dict) -> None:
    with pytest.raises(ValueError, match="as_of must be tz-aware"):
        filter_alerts(
            flow_alerts_payload["data"],
            ticker="SPY",
            as_of=dt.datetime(2026, 5, 18, 14, 30, 0),
        )


def test_filter_alerts_retains_seven_rows_from_fixture(
    flow_alerts_payload: dict,
) -> None:
    """11 rows in -> 7 retained (pre-lookback, post-as_of, wrong ticker,
    zero-premium are all dropped)."""
    retained = filter_alerts(flow_alerts_payload["data"], ticker="SPY", as_of=AS_OF)
    assert len(retained) == 7


def test_filter_alerts_drops_pre_lookback() -> None:
    rows = [
        {
            "created_at": "2026-05-18T13:59:59.000000Z",  # 1s before window
            "ticker": "SPY",
            "total_premium": "100",
            "total_ask_side_prem": "100",
            "total_bid_side_prem": "0",
        }
    ]
    retained = filter_alerts(rows, ticker="SPY", as_of=AS_OF)
    assert retained == []


def test_filter_alerts_inclusive_at_lookback_edge() -> None:
    rows = [
        {
            "created_at": "2026-05-18T14:00:00.000000Z",  # exactly as_of - 30m
            "ticker": "SPY",
            "total_premium": "100",
            "total_ask_side_prem": "100",
            "total_bid_side_prem": "0",
        }
    ]
    retained = filter_alerts(rows, ticker="SPY", as_of=AS_OF)
    assert len(retained) == 1


def test_filter_alerts_inclusive_at_as_of_edge() -> None:
    rows = [
        {
            "created_at": "2026-05-18T14:30:00.000000Z",  # exactly as_of
            "ticker": "SPY",
            "total_premium": "100",
            "total_ask_side_prem": "100",
            "total_bid_side_prem": "0",
        }
    ]
    retained = filter_alerts(rows, ticker="SPY", as_of=AS_OF)
    assert len(retained) == 1


def test_filter_alerts_drops_post_as_of() -> None:
    rows = [
        {
            "created_at": "2026-05-18T14:30:00.000001Z",
            "ticker": "SPY",
            "total_premium": "100",
            "total_ask_side_prem": "100",
            "total_bid_side_prem": "0",
        }
    ]
    retained = filter_alerts(rows, ticker="SPY", as_of=AS_OF)
    assert retained == []


def test_filter_alerts_drops_wrong_ticker(flow_alerts_payload: dict) -> None:
    retained = filter_alerts(flow_alerts_payload["data"], ticker="SPY", as_of=AS_OF)
    assert all(a["ticker"] == "SPY" for a in retained)


def test_filter_alerts_case_insensitive_ticker(flow_alerts_payload: dict) -> None:
    upper = filter_alerts(flow_alerts_payload["data"], ticker="SPY", as_of=AS_OF)
    lower = filter_alerts(flow_alerts_payload["data"], ticker="spy", as_of=AS_OF)
    assert len(upper) == len(lower) == 7


def test_filter_alerts_drops_zero_premium(flow_alerts_payload: dict) -> None:
    """The 14:18:00 row in the fixture has total_premium=0; it must be dropped.

    If the filter were not dropping it, an extra 14:18 bucket would
    appear in :func:`aggregate_buckets`, perturbing f9.  We assert the
    bucket set excludes 14:18 to nail this down.
    """
    retained = filter_alerts(flow_alerts_payload["data"], ticker="SPY", as_of=AS_OF)
    buckets = aggregate_buckets(retained)
    minute_18 = dt.datetime(2026, 5, 18, 14, 18, 0, tzinfo=dt.UTC)
    assert minute_18 not in buckets


def test_filter_alerts_drops_negative_premium() -> None:
    rows = [
        {
            "created_at": "2026-05-18T14:10:00.000000Z",
            "ticker": "SPY",
            "total_premium": "-100",
            "total_ask_side_prem": "0",
            "total_bid_side_prem": "0",
        }
    ]
    retained = filter_alerts(rows, ticker="SPY", as_of=AS_OF)
    assert retained == []


def test_filter_alerts_unparseable_timestamp_skipped() -> None:
    rows = [
        {
            "created_at": "not-a-timestamp",
            "ticker": "SPY",
            "total_premium": "100",
            "total_ask_side_prem": "100",
            "total_bid_side_prem": "0",
        }
    ]
    retained = filter_alerts(rows, ticker="SPY", as_of=AS_OF)
    assert retained == []


# ---------------------------------------------------------------------------
# aggregate_buckets
# ---------------------------------------------------------------------------


def test_aggregate_buckets_sums_within_minute(flow_alerts_payload: dict) -> None:
    retained = filter_alerts(flow_alerts_payload["data"], ticker="SPY", as_of=AS_OF)
    buckets = aggregate_buckets(retained)
    minute_25 = dt.datetime(2026, 5, 18, 14, 25, 0, tzinfo=dt.UTC)
    sf, tp = buckets[minute_25]
    # Two alerts in the 14:25 bucket: (60_000 - 40_000) + (40_000 - 0)
    assert sf == pytest.approx(60_000.0)
    # Premiums: 200_000 + 100_000
    assert tp == pytest.approx(300_000.0)


def test_aggregate_buckets_separate_minutes(flow_alerts_payload: dict) -> None:
    retained = filter_alerts(flow_alerts_payload["data"], ticker="SPY", as_of=AS_OF)
    buckets = aggregate_buckets(retained)
    expected = {
        dt.datetime(2026, 5, 18, h, m, 0, tzinfo=dt.UTC)
        for (h, m) in [
            (14, 0),
            (14, 5),
            (14, 10),
            (14, 15),
            (14, 20),
            (14, 25),
        ]
    }
    assert set(buckets) == expected


# ---------------------------------------------------------------------------
# parse_spot_series
# ---------------------------------------------------------------------------


def test_parse_spot_series_round_trips_sub_cent_price(
    spot_series_payload: dict,
) -> None:
    """The 14:02 row carries ``"599.5001"`` to prove sub-cent parsing."""
    spot = parse_spot_series(spot_series_payload, ticker="SPY")
    key = dt.datetime(2026, 5, 18, 14, 2, 0, tzinfo=dt.UTC)
    assert spot[key] == pytest.approx(599.5001, abs=1e-7)


def test_parse_spot_series_skips_wrong_ticker() -> None:
    payload = {
        "data": [
            {
                "start_time": "2026-05-18T14:00:00.000000Z",
                "ticker": "QQQ",
                "price": "400.00",
            }
        ]
    }
    assert parse_spot_series(payload, ticker="SPY") == {}


def test_parse_spot_series_skips_unparseable_price() -> None:
    payload = {
        "data": [
            {
                "start_time": "2026-05-18T14:00:00.000000Z",
                "ticker": "SPY",
                "price": "n/a",
            }
        ]
    }
    assert parse_spot_series(payload, ticker="SPY") == {}


def test_parse_spot_series_minute_floor_keys() -> None:
    """A non-minute-aligned timestamp is still floored to the minute."""
    payload = {
        "data": [
            {
                "start_time": "2026-05-18T14:00:42.123456Z",
                "ticker": "SPY",
                "price": "600.00",
            }
        ]
    }
    spot = parse_spot_series(payload, ticker="SPY")
    assert dt.datetime(2026, 5, 18, 14, 0, 0, tzinfo=dt.UTC) in spot


# ---------------------------------------------------------------------------
# f8 - aggressive_flow
# ---------------------------------------------------------------------------


def test_f8_returns_hand_computed_value(flow_alerts_payload: dict) -> None:
    val = f8_compute(flow_alerts_payload, ticker="SPY", as_of=AS_OF)
    assert val == pytest.approx(F8_EXPECTED, rel=1e-6)


def test_f8_empty_payload_returns_zero() -> None:
    val = f8_compute({"data": []}, ticker="SPY", as_of=AS_OF)
    assert val == 0.0


def test_f8_wrong_ticker_returns_zero(flow_alerts_payload: dict) -> None:
    val = f8_compute(flow_alerts_payload, ticker="NVDA", as_of=AS_OF)
    assert val == 0.0


def test_f8_all_ask_side_returns_plus_one() -> None:
    payload = {
        "data": [
            {
                "created_at": "2026-05-18T14:10:00.000000Z",
                "ticker": "SPY",
                "total_premium": "100000",
                "total_ask_side_prem": "100000",
                "total_bid_side_prem": "0",
            }
        ]
    }
    val = f8_compute(payload, ticker="SPY", as_of=AS_OF)
    assert val == pytest.approx(1.0)


def test_f8_all_bid_side_returns_minus_one() -> None:
    payload = {
        "data": [
            {
                "created_at": "2026-05-18T14:10:00.000000Z",
                "ticker": "SPY",
                "total_premium": "100000",
                "total_ask_side_prem": "0",
                "total_bid_side_prem": "100000",
            }
        ]
    }
    val = f8_compute(payload, ticker="SPY", as_of=AS_OF)
    assert val == pytest.approx(-1.0)


def test_f8_all_mid_market_returns_zero() -> None:
    """Alerts where ask_prem == bid_prem == 0 contribute 0 to numerator."""
    payload = {
        "data": [
            {
                "created_at": "2026-05-18T14:10:00.000000Z",
                "ticker": "SPY",
                "total_premium": "100000",
                "total_ask_side_prem": "0",
                "total_bid_side_prem": "0",
            }
        ]
    }
    val = f8_compute(payload, ticker="SPY", as_of=AS_OF)
    assert val == 0.0


def test_f8_naive_as_of_raises(flow_alerts_payload: dict) -> None:
    with pytest.raises(ValueError, match="tz-aware"):
        f8_compute(
            flow_alerts_payload,
            ticker="SPY",
            as_of=dt.datetime(2026, 5, 18, 14, 30, 0),
        )


def test_f8_respects_custom_lookback(flow_alerts_payload: dict) -> None:
    """Tightening the lookback to 5 minutes drops most alerts.

    With lookback=5min and as_of=14:30:00Z, only alerts in (14:25, 14:30]
    survive: the two 14:25 alerts.  Numerator: (60_000 - 40_000) +
    (40_000 - 0) = 60_000.  Denominator: 200_000 + 100_000 = 300_000.
    Expected f8 = 60_000 / 300_000 = 0.2.
    """
    val = f8_compute(
        flow_alerts_payload,
        ticker="SPY",
        as_of=AS_OF,
        lookback=dt.timedelta(minutes=5),
    )
    assert val == pytest.approx(0.2, rel=1e-9)


# ---------------------------------------------------------------------------
# f9 - vwks
# ---------------------------------------------------------------------------


def test_f9_returns_hand_computed_value(
    flow_alerts_payload: dict, spot_series_payload: dict
) -> None:
    val = f9_compute(
        flow_alerts_payload,
        spot_series_payload,
        ticker="SPY",
        as_of=AS_OF,
    )
    assert val == pytest.approx(F9_EXPECTED, rel=1e-3)


def test_f9_empty_alerts_returns_nan(spot_series_payload: dict) -> None:
    val = f9_compute({"data": []}, spot_series_payload, ticker="SPY", as_of=AS_OF)
    assert math.isnan(val)


def test_f9_insufficient_buckets_returns_nan(
    spot_series_payload: dict,
) -> None:
    """Only 4 single-minute alerts -> 4 buckets, below the MIN_BUCKETS=5 floor."""
    payload = {
        "data": [
            {
                "created_at": f"2026-05-18T14:{minute:02d}:00.000000Z",
                "ticker": "SPY",
                "total_premium": "100000",
                "total_ask_side_prem": "100000",
                "total_bid_side_prem": "0",
            }
            for minute in (0, 5, 10, 15)
        ]
    }
    val = f9_compute(payload, spot_series_payload, ticker="SPY", as_of=AS_OF)
    assert math.isnan(val)


def test_f9_zero_variance_returns_nan(spot_series_payload: dict) -> None:
    """6 buckets, all with identical signed_flow -> var=0 -> nan."""
    payload = {
        "data": [
            {
                "created_at": f"2026-05-18T14:{minute:02d}:00.000000Z",
                "ticker": "SPY",
                "total_premium": "100000",
                "total_ask_side_prem": "100000",
                "total_bid_side_prem": "0",
            }
            for minute in (0, 5, 10, 15, 20, 25)
        ]
    }
    val = f9_compute(payload, spot_series_payload, ticker="SPY", as_of=AS_OF)
    assert math.isnan(val)


def test_f9_perfect_positive_correlation_yields_positive_slope() -> None:
    """Construct 6 buckets where signed_flow == dP * k for k > 0."""
    alerts = []
    spot = []
    for i, minute in enumerate((0, 5, 10, 15, 20, 25)):
        ask = 100_000 * (i + 1)
        alerts.append(
            {
                "created_at": f"2026-05-18T14:{minute:02d}:00.000000Z",
                "ticker": "SPY",
                "total_premium": str(ask + 1000),
                "total_ask_side_prem": str(ask),
                "total_bid_side_prem": "0",
            }
        )
        # dP scales linearly with i: spot[b] = 600, spot[b+1m] = 600 + (i+1)
        spot.append(
            {
                "start_time": f"2026-05-18T14:{minute:02d}:00.000000Z",
                "ticker": "SPY",
                "price": "600.00",
            }
        )
        spot.append(
            {
                "start_time": f"2026-05-18T14:{minute + 1:02d}:00.000000Z",
                "ticker": "SPY",
                "price": f"{600.0 + (i + 1)}",
            }
        )
    val = f9_compute({"data": alerts}, {"data": spot}, ticker="SPY", as_of=AS_OF)
    assert val > 0


def test_f9_perfect_negative_correlation_yields_negative_slope() -> None:
    """Same construction as positive, but dP signs flipped."""
    alerts = []
    spot = []
    for i, minute in enumerate((0, 5, 10, 15, 20, 25)):
        ask = 100_000 * (i + 1)
        alerts.append(
            {
                "created_at": f"2026-05-18T14:{minute:02d}:00.000000Z",
                "ticker": "SPY",
                "total_premium": str(ask + 1000),
                "total_ask_side_prem": str(ask),
                "total_bid_side_prem": "0",
            }
        )
        spot.append(
            {
                "start_time": f"2026-05-18T14:{minute:02d}:00.000000Z",
                "ticker": "SPY",
                "price": "600.00",
            }
        )
        spot.append(
            {
                "start_time": f"2026-05-18T14:{minute + 1:02d}:00.000000Z",
                "ticker": "SPY",
                "price": f"{600.0 - (i + 1)}",
            }
        )
    val = f9_compute({"data": alerts}, {"data": spot}, ticker="SPY", as_of=AS_OF)
    assert val < 0


def test_f9_missing_spot_bucket_is_skipped_not_zero_filled(
    flow_alerts_payload: dict, spot_series_payload: dict
) -> None:
    """Drop the 14:25 spot rows.  The 14:25 bucket must be skipped (not
    zero-filled) and f9 must equal the hand-computed value over the
    remaining 5 buckets (``5.94325e-6``)."""
    pruned = copy.deepcopy(spot_series_payload)
    pruned_rows = []
    skip_minutes = {
        dt.datetime(2026, 5, 18, 14, 25, 0, tzinfo=dt.UTC),
        dt.datetime(2026, 5, 18, 14, 26, 0, tzinfo=dt.UTC),
    }
    for row in pruned["data"]:
        t = parse_iso_utc(row["start_time"])
        if floor_to_minute(t) in skip_minutes:
            continue
        pruned_rows.append(row)
    pruned["data"] = pruned_rows

    val = f9_compute(flow_alerts_payload, pruned, ticker="SPY", as_of=AS_OF)
    assert val == pytest.approx(F9_MISSING_SPOT_EXPECTED, rel=1e-3)


def test_f9_naive_as_of_raises(flow_alerts_payload: dict, spot_series_payload: dict) -> None:
    with pytest.raises(ValueError, match="tz-aware"):
        f9_compute(
            flow_alerts_payload,
            spot_series_payload,
            ticker="SPY",
            as_of=dt.datetime(2026, 5, 18, 14, 30, 0),
        )


# ---------------------------------------------------------------------------
# Fixture sanity assertions (catch fixture drift early)
# ---------------------------------------------------------------------------


def test_fixture_pre_lookback_alert_dropped(flow_alerts_payload: dict) -> None:
    """The 13:50 row is 40 minutes before as_of and must not survive."""
    retained = filter_alerts(flow_alerts_payload["data"], ticker="SPY", as_of=AS_OF)
    for a in retained:
        assert a["created_at"] >= AS_OF - DEFAULT_LOOKBACK


def test_fixture_post_as_of_alert_dropped(flow_alerts_payload: dict) -> None:
    """The 14:31 row is 1 minute after as_of and must not survive."""
    retained = filter_alerts(flow_alerts_payload["data"], ticker="SPY", as_of=AS_OF)
    for a in retained:
        assert a["created_at"] <= AS_OF


def test_fixture_qqq_alert_dropped(flow_alerts_payload: dict) -> None:
    retained = filter_alerts(flow_alerts_payload["data"], ticker="SPY", as_of=AS_OF)
    assert all(a["ticker"] == "SPY" for a in retained)


# ---------------------------------------------------------------------------
# compute_and_write_* (per-ticker writer wire-up)
# ---------------------------------------------------------------------------


def _read_value(path: Path) -> float:
    return float(pq.ParquetFile(path).read().column("value")[0].as_py())


def test_compute_and_write_aggressive_flow_persists_value(
    tmp_path: Path, flow_alerts_payload: dict
) -> None:
    value, path = flow_features.compute_and_write_aggressive_flow(
        flow_alerts_payload,
        ticker="SPY",
        as_of=AS_OF,
        root=tmp_path,
    )
    assert value == pytest.approx(F8_EXPECTED, rel=1e-6)
    assert path.is_file()
    assert _read_value(path) == pytest.approx(value, rel=1e-12)
    # Layout sanity.
    assert "S_FLOW/f8/ticker=SPY/asof_date=2026-05-18" in str(path)


def test_compute_and_write_vwks_persists_value(
    tmp_path: Path,
    flow_alerts_payload: dict,
    spot_series_payload: dict,
) -> None:
    value, path = flow_features.compute_and_write_vwks(
        flow_alerts_payload,
        spot_series_payload,
        ticker="SPY",
        as_of=AS_OF,
        root=tmp_path,
    )
    assert value == pytest.approx(F9_EXPECTED, rel=1e-3)
    assert _read_value(path) == pytest.approx(value, rel=1e-12)
    assert "S_FLOW/f9/ticker=SPY/asof_date=2026-05-18" in str(path)


def test_compute_and_write_aggressive_flow_idempotent_overwrite(
    tmp_path: Path, flow_alerts_payload: dict
) -> None:
    """Re-running at the same as_of overwrites the same file (the
    per_ticker_guard expects bit-identical recomputation)."""
    value1, path1 = flow_features.compute_and_write_aggressive_flow(
        flow_alerts_payload,
        ticker="SPY",
        as_of=AS_OF,
        root=tmp_path,
    )
    value2, path2 = flow_features.compute_and_write_aggressive_flow(
        flow_alerts_payload,
        ticker="SPY",
        as_of=AS_OF,
        root=tmp_path,
    )
    assert path1 == path2
    assert value1 == value2
    assert _read_value(path2) == pytest.approx(value2, rel=1e-12)


# ---------------------------------------------------------------------------
# Smoke-check: the fixtures on disk match the canonical anchors
# ---------------------------------------------------------------------------


def test_canonical_anchors_match_fixture(
    flow_alerts_payload: dict, spot_series_payload: dict
) -> None:
    """Loud check that the fixture files have not drifted from the anchors."""
    fixtures_dir = Path(__file__).parent / "fixtures"
    on_disk_alerts = json.loads((fixtures_dir / "flow_alerts.json").read_text(encoding="utf-8"))
    on_disk_spot = json.loads((fixtures_dir / "spot_series.json").read_text(encoding="utf-8"))
    assert on_disk_alerts == flow_alerts_payload
    assert on_disk_spot == spot_series_payload


# ---------------------------------------------------------------------------
# Constants sanity
# ---------------------------------------------------------------------------


def test_default_lookback_is_30_minutes() -> None:
    assert DEFAULT_LOOKBACK == dt.timedelta(minutes=30)


def test_bucket_size_is_1_minute() -> None:
    assert BUCKET_SIZE == dt.timedelta(minutes=1)


def _unused_typing_anchor(_: Any) -> None:  # pragma: no cover
    """Anchor that Any is imported (ruff would otherwise flag F401)."""
    return None
