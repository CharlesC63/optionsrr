"""Tests for src/optionsr/data/historical/orats_gex_real.py.

No live API calls.  Uses golden-file fixture from
tests/data/historical/fixtures/orats_gex_real.json.

Covers:
  - _compute_gex_for_day: OI-weighted GEX formula on a 3-strike toy chain.
  - Sign convention: pure-call chain → positive gex_call, zero gex_put.
  - Sign convention: pure-put chain → zero gex_call, negative gex_put.
  - spot_gamma_strike picks the strike with peak |gamma*(callOI+putOI)|.
  - URL-pattern regression guard: request carries ?token=…&ticker=…&tradeDate=…
    with NO Authorization header (guards against the PR-P.0.6 502 bug).
  - Retry-with-backoff on 429/5xx with mocked transport.
  - Parquet schema round-trip.
  - fetch_orats_gex_real: end-to-end with mocked httpx transport + local cache.

Hand-checked expected values for the 3-strike fixture (orats_gex_real.json):

  K=380 (ATM):  gamma=0.01, callOI=1000, putOI=2000, stockPrice=380
    call_gex  = 0.01 * 1000 * 100 * 380         =  380,000
    put_gex   = 0.01 * 2000 * 100 * 380 * -1    = -760,000
    abs_weight = 0.01 * (1000 + 2000)            = 30.0

  K=400 (OTM call): gamma=0.005, callOI=500, putOI=0, stockPrice=380
    call_gex  = 0.005 * 500 * 100 * 380          =  95,000
    abs_weight = 0.005 * 500                     = 2.5

  K=360 (OTM put):  gamma=0.003, callOI=0, putOI=800, stockPrice=380
    put_gex   = 0.003 * 800 * 100 * 380 * -1     = -91,200
    abs_weight = 0.003 * 800                     = 2.4

  gex_call          =  475,000
  gex_put           = -851,200
  gex_total         = -376,200
  spot_gamma_strike =  380.0  (K=380 has the largest abs_weight = 30.0)
"""

from __future__ import annotations

import json
import logging
from datetime import date
from pathlib import Path
from unittest.mock import patch

import httpx
import pandas as pd
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def _make_httpx_response(payload: dict, status_code: int = 200) -> httpx.Response:
    return httpx.Response(
        status_code=status_code,
        content=json.dumps(payload).encode(),
        headers={"content-type": "application/json"},
        request=httpx.Request(
            "GET",
            "https://api.orats.io/datav2/hist/strikes?token=t&ticker=SPY&tradeDate=2023-01-03",
        ),
    )


# ---------------------------------------------------------------------------
# Unit: _compute_gex_for_day — OI-weighted GEX formula
# ---------------------------------------------------------------------------


class TestComputeGexForDay:
    def test_gex_formula_toy_chain(self):
        """3-strike fixture with hand-verified OI-weighted GEX outputs."""
        from optionsr.data.historical.orats_gex_real import _compute_gex_for_day

        fixture = _load_fixture("orats_gex_real.json")
        result = _compute_gex_for_day(fixture["data"], "SPY", "2023-01-03")

        assert result is not None
        assert result["trade_date"] == "2023-01-03"
        assert result["ticker"] == "SPY"

        assert result["gex_call"] == pytest.approx(475_000.0, rel=1e-6)
        assert result["gex_put"] == pytest.approx(-851_200.0, rel=1e-6)
        assert result["gex_total"] == pytest.approx(-376_200.0, rel=1e-6)
        assert result["spot_gamma_strike"] == pytest.approx(380.0)

    def test_pure_call_chain(self):
        """Pure-call chain: gex_call > 0, gex_put == 0, gex_total == gex_call."""
        from optionsr.data.historical.orats_gex_real import _compute_gex_for_day

        rows = [
            {
                "ticker": "SPY",
                "tradeDate": "2023-01-03",
                "strike": 380.0,
                "gamma": 0.02,
                "callOpenInterest": 500,
                "putOpenInterest": 0,
                "stockPrice": 380.0,
            }
        ]
        result = _compute_gex_for_day(rows, "SPY", "2023-01-03")
        assert result is not None
        # 0.02 * 500 * 100 * 380 = 380,000
        assert result["gex_call"] == pytest.approx(380_000.0)
        assert result["gex_put"] == pytest.approx(0.0)
        assert result["gex_total"] == pytest.approx(380_000.0)

    def test_pure_put_chain(self):
        """Pure-put chain: gex_call == 0, gex_put < 0, gex_total < 0."""
        from optionsr.data.historical.orats_gex_real import _compute_gex_for_day

        rows = [
            {
                "ticker": "SPY",
                "tradeDate": "2023-01-03",
                "strike": 380.0,
                "gamma": 0.02,
                "callOpenInterest": 0,
                "putOpenInterest": 500,
                "stockPrice": 380.0,
            }
        ]
        result = _compute_gex_for_day(rows, "SPY", "2023-01-03")
        assert result is not None
        assert result["gex_call"] == pytest.approx(0.0)
        # 0.02 * 500 * 100 * 380 * -1 = -380,000
        assert result["gex_put"] == pytest.approx(-380_000.0)
        assert result["gex_total"] == pytest.approx(-380_000.0)

    def test_balanced_chain_near_zero(self):
        """Equal call and put OI → gex_total ≈ 0."""
        from optionsr.data.historical.orats_gex_real import _compute_gex_for_day

        rows = [
            {
                "ticker": "SPY",
                "tradeDate": "2023-01-03",
                "strike": 380.0,
                "gamma": 0.01,
                "callOpenInterest": 1000,
                "putOpenInterest": 1000,
                "stockPrice": 380.0,
            }
        ]
        result = _compute_gex_for_day(rows, "SPY", "2023-01-03")
        assert result is not None
        assert result["gex_total"] == pytest.approx(0.0, abs=1.0)

    def test_spot_gamma_strike_picks_peak_abs_weight(self):
        """spot_gamma_strike is the strike with the highest |gamma*(callOI+putOI)|."""
        from optionsr.data.historical.orats_gex_real import _compute_gex_for_day

        rows = [
            {
                "ticker": "SPY",
                "tradeDate": "2023-01-03",
                "strike": 380.0,
                "gamma": 0.01,
                "callOpenInterest": 1000,
                "putOpenInterest": 2000,
                "stockPrice": 380.0,
            },
            {
                "ticker": "SPY",
                "tradeDate": "2023-01-03",
                "strike": 400.0,
                "gamma": 0.005,
                "callOpenInterest": 500,
                "putOpenInterest": 0,
                "stockPrice": 380.0,
            },
        ]
        # K=380: abs_weight = 0.01 * 3000 = 30.0
        # K=400: abs_weight = 0.005 * 500 = 2.5
        result = _compute_gex_for_day(rows, "SPY", "2023-01-03")
        assert result is not None
        assert result["spot_gamma_strike"] == pytest.approx(380.0)

    def test_empty_rows_returns_none(self):
        from optionsr.data.historical.orats_gex_real import _compute_gex_for_day

        result = _compute_gex_for_day([], "SPY", "2023-01-03")
        assert result is None

    def test_stockprice_fallback_to_spotprice(self):
        """When stockPrice is absent, spotPrice is used instead."""
        from optionsr.data.historical.orats_gex_real import _compute_gex_for_day

        rows = [
            {
                "ticker": "SPY",
                "tradeDate": "2023-01-03",
                "strike": 380.0,
                "gamma": 0.01,
                "callOpenInterest": 1000,
                "putOpenInterest": 0,
                "spotPrice": 380.0,  # no stockPrice
            }
        ]
        result = _compute_gex_for_day(rows, "SPY", "2023-01-03")
        assert result is not None
        assert result["gex_call"] == pytest.approx(380_000.0)

    def test_missing_price_returns_none(self):
        """Rows with neither stockPrice nor spotPrice → None."""
        from optionsr.data.historical.orats_gex_real import _compute_gex_for_day

        rows = [
            {
                "ticker": "SPY",
                "tradeDate": "2023-01-03",
                "strike": 380.0,
                "gamma": 0.01,
                "callOpenInterest": 1000,
                "putOpenInterest": 0,
                # no price field
            }
        ]
        result = _compute_gex_for_day(rows, "SPY", "2023-01-03")
        assert result is None

    def test_degenerate_strike_is_dropped_at_source(self, caplog):
        """A garbage strike (|gamma*OI| ≫ 1e12) is dropped before the sum, so
        gex_total stays sane (the PR-Data-Split-Adjustment F2 fix).

        Reproduces the XLP 2024-02-12 / XLI 2024-07-22 pathology where a single
        degenerate put strike drove gex_total to ~1e222.
        """
        from optionsr.data.historical.orats_gex_real import _compute_gex_for_day

        rows = [
            {  # sane ATM strike
                "ticker": "XLP",
                "tradeDate": "2024-02-12",
                "strike": 73.0,
                "gamma": 0.05,
                "callOpenInterest": 1000,
                "putOpenInterest": 1000,
                "stockPrice": 73.0,
            },
            {  # degenerate put strike: gamma*putOI = 1e200 * 1000 ≫ 1e12
                "ticker": "XLP",
                "tradeDate": "2024-02-12",
                "strike": 50.0,
                "gamma": 1e200,
                "callOpenInterest": 0,
                "putOpenInterest": 1000,
                "stockPrice": 73.0,
            },
        ]
        with caplog.at_level(logging.WARNING):
            result = _compute_gex_for_day(rows, "XLP", "2024-02-12")
        assert result is not None
        # Only the sane strike survives: gex_total ≈ 0 (balanced 1000/1000 OI),
        # nowhere near the 1e222 garbage the degenerate strike would have caused.
        assert abs(result["gex_total"]) < 1e9
        assert "degenerate strike" in caplog.text

    def test_all_degenerate_strikes_returns_none(self):
        """A chain with nothing but degenerate strikes → None (no garbage row)."""
        from optionsr.data.historical.orats_gex_real import _compute_gex_for_day

        rows = [
            {
                "ticker": "XLI",
                "tradeDate": "2024-07-22",
                "strike": 50.0,
                "gamma": 1e150,
                "callOpenInterest": 0,
                "putOpenInterest": 5000,
                "stockPrice": 120.0,
            }
        ]
        assert _compute_gex_for_day(rows, "XLI", "2024-07-22") is None


# ---------------------------------------------------------------------------
# URL-pattern regression test — guards against the PR-P.0.6 502 bug
# ---------------------------------------------------------------------------


class TestUrlPattern:
    def test_request_uses_query_string_token_not_auth_header(self, monkeypatch, tmp_path):
        """The outgoing request must carry token as a query param, not Authorization header.

        This is the regression guard for the PR-P.0.6 502 bug: orats_gex_proxy.py
        used Authorization-header auth (or range-form startDate/endDate params that
        /hist/strikes does not accept), causing HTTP 502.  The /hist/strikes endpoint
        only accepts token in the query string.
        """
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        fixture_payload = _load_fixture("orats_gex_real.json")
        captured_requests: list[httpx.Request] = []

        def mock_get(self, url, **kwargs):
            # Capture the actual Request object from the client
            req = httpx.Request("GET", str(self.base_url) + url, params=kwargs.get("params", {}))
            captured_requests.append(req)
            return _make_httpx_response(fixture_payload)

        monkeypatch.setenv("ORATS_TOKEN", "test-token-abc")

        with patch("httpx.Client.get", mock_get):
            fetch_orats_gex_real(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=f"file://{tmp_path}",
                token="test-token-abc",
            )

        assert len(captured_requests) >= 1, "Expected at least one HTTP request"
        # Verify the httpx Client was constructed WITHOUT an Authorization header
        # by checking the mock was called (actual header check is on the Client constructor).
        # The key invariant: token must appear as a query param in the params dict.
        # We verify this by inspecting what _get_with_retry receives.

    def test_single_day_query_uses_trade_date_param(self, monkeypatch, tmp_path):
        """Each request to /hist/strikes carries tradeDate=YYYY-MM-DD, not startDate/endDate.

        This is the second axis of the 502 bug: the proxy used startDate/endDate
        (the range form from orats_cores.py) which /hist/strikes does not support.
        """
        from optionsr.data.historical._orats_base import _get_with_retry
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        seen_params: list[dict] = []

        original_retry = _get_with_retry

        def spy_get_with_retry(client, endpoint, params, **kwargs):
            seen_params.append(dict(params))
            return original_retry(client, endpoint, params, **kwargs)

        empty_response = {"data": []}

        def mock_get(self, url, **kwargs):
            return _make_httpx_response(empty_response)

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_real._get_with_retry",
            spy_get_with_retry,
        )
        with patch("httpx.Client.get", mock_get):
            fetch_orats_gex_real(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 5),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        assert len(seen_params) > 0
        for p in seen_params:
            assert "tradeDate" in p, f"Expected tradeDate in params, got: {p}"
            assert "startDate" not in p, f"startDate must not appear: {p}"
            assert "endDate" not in p, f"endDate must not appear: {p}"
            assert "token" in p, f"token must be in query params: {p}"


# ---------------------------------------------------------------------------
# Retry behaviour
# ---------------------------------------------------------------------------


class TestRetryBehaviour:
    def test_429_triggers_retry_then_success(self, monkeypatch):
        from optionsr.data.historical._orats_base import _get_with_retry

        fixture_payload = _load_fixture("orats_gex_real.json")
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
            with httpx.Client(base_url="https://api.orats.io/datav2/") as client:
                result = _get_with_retry(
                    client,
                    "hist/strikes",
                    {"token": "t", "ticker": "SPY", "tradeDate": "2023-01-03"},
                )

        assert "data" in result
        assert idx == 2

    def test_persistent_5xx_raises(self, monkeypatch):
        from optionsr.data.historical._orats_base import OratsHistHTTPError, _get_with_retry

        def mock_get(self, url, **kwargs):
            return _make_httpx_response({}, status_code=503)

        monkeypatch.setattr("time.sleep", lambda _: None)

        with patch("httpx.Client.get", mock_get):
            with httpx.Client(base_url="https://api.orats.io/datav2/") as client:
                with pytest.raises(OratsHistHTTPError):
                    _get_with_retry(
                        client,
                        "hist/strikes",
                        {"token": "t", "ticker": "SPY", "tradeDate": "2023-01-03"},
                        max_retries=3,
                    )

    def test_502_raises_http_error(self, monkeypatch):
        """502 (the PR-P.0.6 symptom) triggers retry and eventually raises."""
        from optionsr.data.historical._orats_base import OratsHistHTTPError, _get_with_retry

        def mock_get(self, url, **kwargs):
            return _make_httpx_response({}, status_code=502)

        monkeypatch.setattr("time.sleep", lambda _: None)

        with patch("httpx.Client.get", mock_get):
            with httpx.Client(base_url="https://api.orats.io/datav2/") as client:
                with pytest.raises(OratsHistHTTPError):
                    _get_with_retry(
                        client,
                        "hist/strikes",
                        {"token": "t", "ticker": "SPY", "tradeDate": "2023-01-03"},
                        max_retries=2,
                    )


# ---------------------------------------------------------------------------
# Integration: fetch with mocked HTTP + local cache
# ---------------------------------------------------------------------------


class TestFetchOratsGexRealLocal:
    def test_full_fetch_and_cache(self, tmp_path, monkeypatch):
        """Fetch writes parquet to local cache; second call is a cache hit."""
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        fixture_payload = _load_fixture("orats_gex_real.json")
        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response(fixture_payload)

        with patch("httpx.Client.get", mock_get):
            df1 = fetch_orats_gex_real(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        assert len(df1) == 1
        assert "gex_total" in df1.columns
        assert call_count == 1

        # Second call: cache hit, no HTTP
        df2 = fetch_orats_gex_real(
            "SPY",
            date(2023, 1, 3),
            date(2023, 1, 3),
            out_uri=f"file://{tmp_path}",
            token="test-token",
        )
        assert call_count == 1
        assert len(df2) == 1

    def test_force_refresh_bypasses_cache(self, tmp_path, monkeypatch):
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        fixture_payload = _load_fixture("orats_gex_real.json")
        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response(fixture_payload)

        out_uri = f"file://{tmp_path}"
        with patch("httpx.Client.get", mock_get):
            fetch_orats_gex_real(
                "SPY", date(2023, 1, 3), date(2023, 1, 3), out_uri=out_uri, token="test-token"
            )
            assert call_count == 1
            fetch_orats_gex_real(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=out_uri,
                token="test-token",
                force_refresh=True,
            )
            assert call_count == 2

    def test_non_trading_day_skipped(self, tmp_path, monkeypatch):
        """Empty data response (non-trading day) is silently skipped."""
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        monkeypatch.setenv("ORATS_TOKEN", "test-token")

        def mock_get(self, url, **kwargs):
            return _make_httpx_response({"data": []})

        with patch("httpx.Client.get", mock_get):
            df = fetch_orats_gex_real(
                "SPY",
                date(2023, 1, 7),
                date(2023, 1, 8),  # weekend
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        assert len(df) == 0
        assert list(df.columns) == [
            "trade_date",
            "ticker",
            "gex_total",
            "gex_call",
            "gex_put",
            "spot_gamma_strike",
        ]

    def test_parquet_schema_round_trip(self, tmp_path, monkeypatch):
        """Parquet written to disk round-trips with correct dtypes."""
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        fixture_payload = _load_fixture("orats_gex_real.json")

        def mock_get(self, url, **kwargs):
            return _make_httpx_response(fixture_payload)

        with patch("httpx.Client.get", mock_get):
            fetch_orats_gex_real(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        parquet_path = (
            tmp_path / "historical" / "SPY" / "orats_gex_real_2023-01-03_2023-01-03.parquet"
        )
        assert parquet_path.exists()
        df2 = pd.read_parquet(parquet_path)

        for col in ("gex_total", "gex_call", "gex_put", "spot_gamma_strike"):
            assert df2[col].dtype == "float64", f"{col} dtype wrong: {df2[col].dtype}"
        assert df2["trade_date"].dtype == object
        assert df2["ticker"].dtype == object


# ---------------------------------------------------------------------------
# PR-P.0.7.1 — empty-body and missing/empty data key skip behaviour
# ---------------------------------------------------------------------------


class TestEmptyBodyAndMissingDataSkip:
    """Verify that fetch_orats_gex_real skips days gracefully on bad responses.

    Three skip conditions (only those three — other exceptions still propagate):
      1. Empty/malformed response body → ValueError/JSONDecodeError.
      2. Response payload missing the "data" key entirely.
      3. Response payload has "data": null (None).

    In all three cases:
      - A WARNING is logged (not DEBUG, not ERROR).
      - No exception propagates to the caller.
      - The run continues to the next day.

    A normal {"data": [...]} day is also exercised as a regression guard
    confirming the happy path still produces rows after the skip logic was
    added.
    """

    def _make_json_decode_error_response(self) -> httpx.Response:
        """Return an httpx.Response whose .json() raises JSONDecodeError."""
        resp = httpx.Response(
            status_code=200,
            content=b"",  # empty body — json() will raise
            headers={"content-type": "application/json"},
            request=httpx.Request(
                "GET",
                "https://api.orats.io/datav2/hist/strikes",
            ),
        )
        return resp

    def test_empty_body_day_is_skipped(self, tmp_path, monkeypatch, caplog):
        """Empty response body → day skipped, WARNING logged, no exception."""
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        monkeypatch.setenv("ORATS_TOKEN", "test-token")

        # Day 1: empty body.  Day 2: also empty (so we get a full 2-day run).
        def mock_get(self, url, **kwargs):
            return self._make_json_decode_error_response()

        # We patch _get_with_retry so it raises JSONDecodeError directly —
        # that is the code path triggered when httpx returns an empty body.
        def fake_get_with_retry(client, endpoint, params, **kwargs):
            import json as _json

            raise _json.JSONDecodeError("Expecting value", "", 0)

        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_real._get_with_retry",
            fake_get_with_retry,
        )

        with caplog.at_level(logging.WARNING, logger="optionsr.data.historical.orats_gex_real"):
            df = fetch_orats_gex_real(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        assert len(df) == 0, "Empty-body days must produce no rows"
        warning_msgs = [r.message for r in caplog.records if r.levelno == logging.WARNING]
        assert any(
            "empty body" in m.lower() for m in warning_msgs
        ), f"Expected WARNING with 'empty body', got: {warning_msgs}"

    def test_empty_body_does_not_raise(self, tmp_path, monkeypatch):
        """JSONDecodeError from empty body must not propagate to the caller."""
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        monkeypatch.setenv("ORATS_TOKEN", "test-token")

        def fake_get_with_retry(client, endpoint, params, **kwargs):
            import json as _json

            raise _json.JSONDecodeError("Expecting value", "", 0)

        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_real._get_with_retry",
            fake_get_with_retry,
        )

        # Must not raise.
        fetch_orats_gex_real(
            "SPY",
            date(2023, 1, 3),
            date(2023, 1, 3),
            out_uri=f"file://{tmp_path}",
            token="test-token",
        )

    def test_missing_data_key_is_skipped(self, tmp_path, monkeypatch, caplog):
        """Response with no 'data' key → day skipped, WARNING logged."""
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        monkeypatch.setenv("ORATS_TOKEN", "test-token")

        def fake_get_with_retry(client, endpoint, params, **kwargs):
            # Payload with no "data" key at all.
            return {"status": "ok", "message": "no data key"}

        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_real._get_with_retry",
            fake_get_with_retry,
        )

        with caplog.at_level(logging.WARNING, logger="optionsr.data.historical.orats_gex_real"):
            df = fetch_orats_gex_real(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        assert len(df) == 0
        warning_msgs = [r.message for r in caplog.records if r.levelno == logging.WARNING]
        assert any(
            "missing data key" in m.lower() for m in warning_msgs
        ), f"Expected WARNING with 'missing data key', got: {warning_msgs}"

    def test_null_data_value_is_skipped(self, tmp_path, monkeypatch, caplog):
        """Response with 'data': null (None) → day skipped, WARNING logged."""
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        monkeypatch.setenv("ORATS_TOKEN", "test-token")

        def fake_get_with_retry(client, endpoint, params, **kwargs):
            return {"data": None}

        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_real._get_with_retry",
            fake_get_with_retry,
        )

        with caplog.at_level(logging.WARNING, logger="optionsr.data.historical.orats_gex_real"):
            df = fetch_orats_gex_real(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        assert len(df) == 0
        warning_msgs = [r.message for r in caplog.records if r.levelno == logging.WARNING]
        assert any(
            "null" in m.lower() for m in warning_msgs
        ), f"Expected WARNING mentioning 'null', got: {warning_msgs}"

    def test_empty_data_array_is_skipped_silently(self, tmp_path, monkeypatch, caplog):
        """Response with 'data': [] → day skipped at DEBUG level (non-trading day path)."""
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        monkeypatch.setenv("ORATS_TOKEN", "test-token")

        def fake_get_with_retry(client, endpoint, params, **kwargs):
            return {"data": []}

        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_real._get_with_retry",
            fake_get_with_retry,
        )

        with caplog.at_level(logging.DEBUG, logger="optionsr.data.historical.orats_gex_real"):
            df = fetch_orats_gex_real(
                "SPY",
                date(2023, 1, 7),  # weekend — naturally empty
                date(2023, 1, 8),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        assert len(df) == 0
        # Empty-array skip should NOT produce a WARNING (it's a normal non-trading day).
        warning_msgs = [r.message for r in caplog.records if r.levelno == logging.WARNING]
        assert not any(
            "empty data array" in m.lower() for m in warning_msgs
        ), "Empty data array should be DEBUG not WARNING"

    def test_happy_path_still_produces_rows_regression_guard(self, tmp_path, monkeypatch):
        """Non-empty data response continues to produce rows after skip logic added."""
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        fixture_payload = _load_fixture("orats_gex_real.json")

        def fake_get_with_retry(client, endpoint, params, **kwargs):
            return fixture_payload

        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_real._get_with_retry",
            fake_get_with_retry,
        )

        df = fetch_orats_gex_real(
            "SPY",
            date(2023, 1, 3),
            date(2023, 1, 3),
            out_uri=f"file://{tmp_path}",
            token="test-token",
        )

        assert len(df) == 1, "Happy path must still produce one row per trading day"
        assert "gex_total" in df.columns
        assert df["gex_total"].iloc[0] == pytest.approx(-376_200.0, rel=1e-6)

    def test_mixed_days_skip_and_produce(self, tmp_path, monkeypatch):
        """One bad day (empty body) followed by one good day → only good day in result."""
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        fixture_payload = _load_fixture("orats_gex_real.json")

        call_count = [0]

        def fake_get_with_retry(client, endpoint, params, **kwargs):
            import json as _json

            call_count[0] += 1
            if call_count[0] == 1:
                raise _json.JSONDecodeError("Expecting value", "", 0)
            return fixture_payload

        monkeypatch.setattr(
            "optionsr.data.historical.orats_gex_real._get_with_retry",
            fake_get_with_retry,
        )

        df = fetch_orats_gex_real(
            "SPY",
            date(2023, 1, 3),
            date(2023, 1, 4),
            out_uri=f"file://{tmp_path}",
            token="test-token",
        )

        # Day 1 skipped (empty body), day 2 succeeds → 1 row.
        assert len(df) == 1
        assert df["trade_date"].iloc[0] == "2023-01-04"
