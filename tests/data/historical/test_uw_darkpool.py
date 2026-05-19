"""Tests for src/optionsr/data/historical/uw_darkpool.py.

No live API calls.  Uses frozen golden-file fixture from
tests/data/historical/fixtures/uw_darkpool_spy.json.

Covers:
  - _infer_side: NBBO-edge classification matches S_DP._common convention.
  - _parse_payload: cancelled prints are filtered; imbalance is correct.
  - fetch_uw_darkpool: end-to-end with mocked httpx and local cache.
  - Retry behaviour on 429/5xx.
  - Cache hit path.
"""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def _make_httpx_response(payload: dict, status_code: int = 200) -> httpx.Response:
    return httpx.Response(
        status_code=status_code,
        content=json.dumps(payload).encode(),
        headers={"content-type": "application/json"},
        request=httpx.Request("GET", "https://api.unusualwhales.com/api/darkpool/SPY"),
    )


# ---------------------------------------------------------------------------
# Unit: _infer_side
# ---------------------------------------------------------------------------


class TestInferSide:
    def test_at_ask_is_buy(self):
        from optionsr.data.historical.uw_darkpool import _infer_side

        assert _infer_side(100.50, 100.48, 100.50) == "buy"

    def test_above_ask_is_buy(self):
        from optionsr.data.historical.uw_darkpool import _infer_side

        assert _infer_side(100.55, 100.48, 100.50) == "buy"

    def test_at_bid_is_sell(self):
        from optionsr.data.historical.uw_darkpool import _infer_side

        assert _infer_side(100.48, 100.48, 100.50) == "sell"

    def test_below_bid_is_sell(self):
        from optionsr.data.historical.uw_darkpool import _infer_side

        assert _infer_side(100.45, 100.48, 100.50) == "sell"

    def test_at_mid_is_mid(self):
        from optionsr.data.historical.uw_darkpool import _infer_side

        assert _infer_side(100.49, 100.48, 100.50) == "mid"

    def test_nan_price_is_mid(self):
        from optionsr.data.historical.uw_darkpool import _infer_side

        assert _infer_side(math.nan, 100.48, 100.50) == "mid"

    def test_nan_nbbo_is_mid(self):
        from optionsr.data.historical.uw_darkpool import _infer_side

        assert _infer_side(100.50, math.nan, 100.50) == "mid"


# ---------------------------------------------------------------------------
# Unit: _parse_payload
# ---------------------------------------------------------------------------


class TestParsePayload:
    def test_fixture_aggregation(self):
        """Fixture has 4 prints; 1 cancelled.  Verify counts and imbalance."""
        from optionsr.data.historical.uw_darkpool import _parse_payload

        fixture = _load_fixture("uw_darkpool_spy.json")
        row = _parse_payload(fixture, "SPY", "2023-01-03")

        assert row is not None
        assert row["trade_date"] == "2023-01-03"
        assert row["ticker"] == "SPY"
        # 3 non-cancelled prints: sizes 5000, 3000, 7500
        assert row["dp_print_count"] == 3
        assert row["dp_volume"] == pytest.approx(15500.0)
        # Print 1: price=382.50, bid=382.48, ask=382.52 -> mid (5000, not counted buy/sell)
        # Print 2: price=382.45, bid=382.46 -> price < bid -> sell (3000)
        # Print 3: price=382.60, ask=382.58 -> price > ask -> buy (7500)
        assert row["dp_buy_volume"] == pytest.approx(7500.0)
        assert row["dp_sell_volume"] == pytest.approx(3000.0)
        expected_imbalance = (7500.0 - 3000.0) / 15500.0
        assert row["dp_imbalance"] == pytest.approx(expected_imbalance)

    def test_empty_data_returns_none(self):
        from optionsr.data.historical.uw_darkpool import _parse_payload

        assert _parse_payload({"data": []}, "SPY", "2023-01-03") is None

    def test_all_cancelled_returns_none(self):
        from optionsr.data.historical.uw_darkpool import _parse_payload

        payload = {
            "data": [
                {
                    "executed_at": "2023-01-03T10:00:00Z",
                    "price": "382.50",
                    "size": 1000,
                    "premium": "382500.00",
                    "nbbo_bid": "382.48",
                    "nbbo_ask": "382.52",
                    "canceled": True,
                }
            ]
        }
        assert _parse_payload(payload, "SPY", "2023-01-03") is None

    def test_imbalance_bounds(self):
        """Imbalance must be in [-1, 1]."""
        from optionsr.data.historical.uw_darkpool import _parse_payload

        # All buy
        payload = {
            "data": [
                {
                    "executed_at": "2023-01-03T10:00:00Z",
                    "price": "382.55",
                    "size": 1000,
                    "premium": "382550.00",
                    "nbbo_bid": "382.48",
                    "nbbo_ask": "382.52",
                    "canceled": False,
                }
            ]
        }
        row = _parse_payload(payload, "SPY", "2023-01-03")
        assert row is not None
        assert row["dp_imbalance"] == pytest.approx(1.0)

    def test_output_schema_keys(self):
        from optionsr.data.historical.uw_darkpool import OUTPUT_SCHEMA, _parse_payload

        fixture = _load_fixture("uw_darkpool_spy.json")
        row = _parse_payload(fixture, "SPY", "2023-01-03")
        assert row is not None
        for key in OUTPUT_SCHEMA:
            assert key in row


# ---------------------------------------------------------------------------
# Integration: fetch with mocked HTTP + local cache
# ---------------------------------------------------------------------------


class TestFetchUwDarkpoolLocalCache:
    def test_full_fetch_and_schema(self, tmp_path, monkeypatch):
        from optionsr.data.historical.uw_darkpool import OUTPUT_SCHEMA, fetch_uw_darkpool

        monkeypatch.setenv("UW_API_KEY", "test-token")
        monkeypatch.setattr("time.sleep", lambda _: None)
        fixture_payload = _load_fixture("uw_darkpool_spy.json")

        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response(fixture_payload)

        with patch("httpx.Client.get", mock_get):
            df = fetch_uw_darkpool(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=f"file://{tmp_path}",
                token="test-token",
                inter_request_pause=0.0,
            )

        assert len(df) == 2
        for col in OUTPUT_SCHEMA:
            assert col in df.columns
        assert call_count == 2

    def test_cache_hit_no_refetch(self, tmp_path, monkeypatch):
        from optionsr.data.historical.uw_darkpool import fetch_uw_darkpool

        monkeypatch.setenv("UW_API_KEY", "test-token")
        monkeypatch.setattr("time.sleep", lambda _: None)
        fixture_payload = _load_fixture("uw_darkpool_spy.json")

        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response(fixture_payload)

        out_uri = f"file://{tmp_path}"

        with patch("httpx.Client.get", mock_get):
            fetch_uw_darkpool(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=out_uri,
                token="test-token",
                inter_request_pause=0.0,
            )
            assert call_count == 2

        # Second call: should hit local cache
        fetch_uw_darkpool(
            "SPY",
            date(2023, 1, 3),
            date(2023, 1, 4),
            out_uri=out_uri,
            token="test-token",
            inter_request_pause=0.0,
        )
        assert call_count == 2  # no new HTTP calls

    def test_int64_dtype_for_print_count(self, tmp_path, monkeypatch):
        from optionsr.data.historical.uw_darkpool import fetch_uw_darkpool

        monkeypatch.setenv("UW_API_KEY", "test-token")
        monkeypatch.setattr("time.sleep", lambda _: None)
        fixture_payload = _load_fixture("uw_darkpool_spy.json")

        def mock_get(self, url, **kwargs):
            return _make_httpx_response(fixture_payload)

        with patch("httpx.Client.get", mock_get):
            df = fetch_uw_darkpool(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=f"file://{tmp_path}",
                token="test-token",
                inter_request_pause=0.0,
            )

        assert df["dp_print_count"].dtype.name == "int64"


# ---------------------------------------------------------------------------
# Retry behaviour
# ---------------------------------------------------------------------------


class TestRetryBehaviour:
    def test_429_retries_then_succeeds(self, monkeypatch):
        from optionsr.data.historical.uw_darkpool import _get_with_retry

        fixture_payload = _load_fixture("uw_darkpool_spy.json")
        responses = [
            _make_httpx_response({}, status_code=429),
            _make_httpx_response(fixture_payload, status_code=200),
        ]
        idx = 0

        def mock_get(self, url, **kwargs):
            nonlocal idx
            resp = responses[idx]
            idx += 1
            return resp

        monkeypatch.setattr("time.sleep", lambda _: None)

        with patch("httpx.Client.get", mock_get):
            with httpx.Client(base_url="https://api.unusualwhales.com") as client:
                result = _get_with_retry(client, "/api/darkpool/SPY", {"date": "2023-01-03"})

        assert "data" in result

    def test_403_raises_auth_error(self, monkeypatch):
        from optionsr.data.historical.uw_darkpool import UwDpHistAuthError, _get_with_retry

        def mock_get(self, url, **kwargs):
            return _make_httpx_response({}, status_code=403)

        with patch("httpx.Client.get", mock_get):
            with httpx.Client(base_url="https://api.unusualwhales.com") as client:
                with pytest.raises(UwDpHistAuthError):
                    _get_with_retry(client, "/api/darkpool/SPY", {})

    def test_persistent_503_raises(self, monkeypatch):
        from optionsr.data.historical.uw_darkpool import UwDpHistHTTPError, _get_with_retry

        def mock_get(self, url, **kwargs):
            return _make_httpx_response({}, status_code=503)

        monkeypatch.setattr("time.sleep", lambda _: None)

        with patch("httpx.Client.get", mock_get):
            with httpx.Client(base_url="https://api.unusualwhales.com") as client:
                with pytest.raises(UwDpHistHTTPError):
                    _get_with_retry(client, "/api/darkpool/SPY", {}, max_retries=3)
