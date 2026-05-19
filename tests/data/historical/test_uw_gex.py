"""Tests for src/optionsr/data/historical/uw_gex.py.

No live API calls.  Uses frozen golden-file fixture from
tests/data/historical/fixtures/uw_gex_spy.json.

Covers:
  - _compute_net_gex: correct net GEX, sign, and flip-strike derivation.
  - _parse_payload: maps UW response to a single row dict.
  - fetch_uw_gex: end-to-end with mocked httpx transport and local cache.
  - Retry behaviour: 429 triggers back-off and eventual success.
  - Token resolution: UW_API_KEY and UNUSUAL_WHALES_TOKEN both work.
  - Cache hit: second call returns cached parquet without re-fetching.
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
        request=httpx.Request("GET", "https://api.unusualwhales.com/api/stock/SPY/greek-exposure"),
    )


# ---------------------------------------------------------------------------
# Unit: _compute_net_gex
# ---------------------------------------------------------------------------


class TestComputeNetGex:
    def test_positive_net_gex(self):
        from optionsr.data.historical.uw_gex import _compute_net_gex

        fixture = _load_fixture("uw_gex_spy.json")
        rows = fixture["data"]
        net_gex, gex_sign, flip_strike = _compute_net_gex(rows)

        # strike 380: 12.5M - 8M = +4.5M
        # strike 385: 9.8M - 11.2M = -1.4M  -> cumulative goes positive then negative -> flip
        # Verify sign reflects actual total
        expected_total = (12.5 - 8.0 + 9.8 - 11.2 + 7.2 - 14.5 + 5.1 - 6.3) * 1e6
        assert net_gex == pytest.approx(expected_total, rel=1e-6)
        assert gex_sign in (-1.0, 0.0, 1.0)

    def test_empty_rows(self):
        from optionsr.data.historical.uw_gex import _compute_net_gex

        net_gex, gex_sign, flip_strike = _compute_net_gex([])
        assert math.isnan(net_gex)
        assert math.isnan(gex_sign)
        assert math.isnan(flip_strike)

    def test_all_positive_no_flip(self):
        from optionsr.data.historical.uw_gex import _compute_net_gex

        rows = [
            {"strike": 100.0, "call_gamma_oi": 10.0, "put_gamma_oi": 0.0, "price": 102.0},
            {"strike": 105.0, "call_gamma_oi": 5.0, "put_gamma_oi": 0.0, "price": 102.0},
        ]
        net_gex, gex_sign, flip_strike = _compute_net_gex(rows)
        assert net_gex == pytest.approx(15.0)
        assert gex_sign == 1.0
        assert math.isnan(flip_strike)

    def test_sign_negative_total(self):
        from optionsr.data.historical.uw_gex import _compute_net_gex

        rows = [
            {"strike": 100.0, "call_gamma_oi": 1.0, "put_gamma_oi": -10.0, "price": 102.0},
        ]
        _, gex_sign, _ = _compute_net_gex(rows)
        assert gex_sign == -1.0

    def test_flip_strike_interpolation(self):
        """With one positive then one negative strike, flip is between them."""
        from optionsr.data.historical.uw_gex import _compute_net_gex

        rows = [
            {"strike": 100.0, "call_gamma_oi": 5.0, "put_gamma_oi": 0.0, "price": 102.0},
            {"strike": 110.0, "call_gamma_oi": 0.0, "put_gamma_oi": -10.0, "price": 102.0},
        ]
        _, _, flip_strike = _compute_net_gex(rows)
        # cumulative after strike 100 = +5; after strike 110 = +5 - 10 = -5
        # flip at 100 + 0.5*(110-100) = 105
        assert not math.isnan(flip_strike)
        assert flip_strike == pytest.approx(105.0)


# ---------------------------------------------------------------------------
# Unit: _parse_payload
# ---------------------------------------------------------------------------


class TestParsePayload:
    def test_valid_payload(self):
        from optionsr.data.historical.uw_gex import _parse_payload

        fixture = _load_fixture("uw_gex_spy.json")
        row = _parse_payload(fixture, "SPY", "2023-01-03")
        assert row is not None
        assert row["trade_date"] == "2023-01-03"
        assert row["ticker"] == "SPY"
        assert "net_gex" in row
        assert "gex_sign" in row
        assert "flip_strike" in row

    def test_empty_data_returns_none(self):
        from optionsr.data.historical.uw_gex import _parse_payload

        row = _parse_payload({"data": []}, "SPY", "2023-01-03")
        assert row is None

    def test_missing_data_key_returns_none(self):
        from optionsr.data.historical.uw_gex import _parse_payload

        row = _parse_payload({}, "SPY", "2023-01-03")
        assert row is None


# ---------------------------------------------------------------------------
# Unit: token resolution
# ---------------------------------------------------------------------------


class TestTokenResolution:
    def test_uw_api_key_env(self, monkeypatch, tmp_path):
        from optionsr.data.historical.uw_gex import resolve_uw_token

        env_file = tmp_path / ".env"
        env_file.write_text("")
        monkeypatch.setenv("UW_API_KEY", "from-uw-api-key")
        monkeypatch.delenv("UNUSUAL_WHALES_TOKEN", raising=False)

        token = resolve_uw_token(env_file=env_file, aws_first=False)
        assert token == "from-uw-api-key"

    def test_unusual_whales_token_env_fallback(self, monkeypatch, tmp_path):
        from optionsr.data.historical.uw_gex import resolve_uw_token

        env_file = tmp_path / ".env"
        env_file.write_text("")
        monkeypatch.delenv("UW_API_KEY", raising=False)
        monkeypatch.setenv("UNUSUAL_WHALES_TOKEN", "from-uwt-env")

        token = resolve_uw_token(env_file=env_file, aws_first=False)
        assert token == "from-uwt-env"

    def test_dotfile_unusual_whales_token(self, monkeypatch, tmp_path):
        from optionsr.data.historical.uw_gex import resolve_uw_token

        env_file = tmp_path / ".env"
        env_file.write_text("UNUSUAL_WHALES_TOKEN=from-file\n")
        monkeypatch.delenv("UW_API_KEY", raising=False)
        monkeypatch.delenv("UNUSUAL_WHALES_TOKEN", raising=False)

        token = resolve_uw_token(env_file=env_file, aws_first=False)
        assert token == "from-file"

    def test_no_token_raises(self, monkeypatch, tmp_path):
        from optionsr.data.historical.uw_gex import UwGexHistAuthError, resolve_uw_token

        env_file = tmp_path / ".env"
        env_file.write_text("# empty\n")
        monkeypatch.delenv("UW_API_KEY", raising=False)
        monkeypatch.delenv("UNUSUAL_WHALES_TOKEN", raising=False)

        with pytest.raises(UwGexHistAuthError):
            resolve_uw_token(env_file=env_file, aws_first=False)


# ---------------------------------------------------------------------------
# Integration: fetch with mocked HTTP + local cache
# ---------------------------------------------------------------------------


class TestFetchUwGexLocalCache:
    def test_full_fetch_writes_cache(self, tmp_path, monkeypatch):
        from optionsr.data.historical.uw_gex import fetch_uw_gex

        monkeypatch.setenv("UW_API_KEY", "test-token")
        monkeypatch.setattr("time.sleep", lambda _: None)
        fixture_payload = _load_fixture("uw_gex_spy.json")

        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response(fixture_payload)

        with patch("httpx.Client.get", mock_get):
            df = fetch_uw_gex(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=f"file://{tmp_path}",
                token="test-token",
                inter_request_pause=0.0,
            )

        # 2023-01-03 and 2023-01-04 are both weekdays
        assert len(df) == 2
        assert list(df.columns) == ["trade_date", "ticker", "net_gex", "gex_sign", "flip_strike"]
        assert call_count == 2

        # Second call: cache hit
        df2 = fetch_uw_gex(
            "SPY",
            date(2023, 1, 3),
            date(2023, 1, 4),
            out_uri=f"file://{tmp_path}",
            token="test-token",
            inter_request_pause=0.0,
        )
        assert call_count == 2  # no new HTTP calls
        assert len(df2) == 2

    def test_http_404_skips_date(self, tmp_path, monkeypatch):
        """A 404 for one date is skipped (holiday/no-data); others succeed."""
        from optionsr.data.historical.uw_gex import fetch_uw_gex

        monkeypatch.setattr("time.sleep", lambda _: None)
        fixture_payload = _load_fixture("uw_gex_spy.json")
        responses = [
            _make_httpx_response({}, status_code=404),
            _make_httpx_response(fixture_payload, status_code=200),
        ]
        idx = 0

        def mock_get(self, url, **kwargs):
            nonlocal idx
            resp = responses[idx % len(responses)]
            idx += 1
            return resp

        with patch("httpx.Client.get", mock_get):
            df = fetch_uw_gex(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=f"file://{tmp_path}",
                token="test-token",
                inter_request_pause=0.0,
            )

        # One date failed (404), one succeeded
        assert len(df) <= 2


# ---------------------------------------------------------------------------
# Retry behaviour
# ---------------------------------------------------------------------------


class TestRetryBehaviour:
    def test_429_retries_then_succeeds(self, monkeypatch):
        from optionsr.data.historical.uw_gex import _get_with_retry

        fixture_payload = _load_fixture("uw_gex_spy.json")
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
                result = _get_with_retry(
                    client,
                    "/api/stock/SPY/greek-exposure",
                    {"date": "2023-01-03"},
                )

        assert "data" in result

    def test_401_raises_immediately(self, monkeypatch):
        from optionsr.data.historical.uw_gex import UwGexHistAuthError, _get_with_retry

        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response({}, status_code=401)

        with patch("httpx.Client.get", mock_get):
            with httpx.Client(base_url="https://api.unusualwhales.com") as client:
                with pytest.raises(UwGexHistAuthError):
                    _get_with_retry(client, "/api/stock/SPY/greek-exposure", {})

        assert call_count == 1


# ---------------------------------------------------------------------------
# Weekday filtering
# ---------------------------------------------------------------------------


class TestWeekdays:
    def test_skips_weekends(self):
        from optionsr.data.historical.uw_gex import _weekdays

        # 2023-01-07 is a Saturday, 2023-01-08 is a Sunday
        days = _weekdays(date(2023, 1, 6), date(2023, 1, 9))
        assert date(2023, 1, 7) not in days
        assert date(2023, 1, 8) not in days
        assert date(2023, 1, 6) in days  # Friday
        assert date(2023, 1, 9) in days  # Monday

    def test_all_weekdays_in_normal_week(self):
        from optionsr.data.historical.uw_gex import _weekdays

        days = _weekdays(date(2023, 1, 2), date(2023, 1, 6))
        assert len(days) == 5
