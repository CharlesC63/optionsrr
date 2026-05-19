"""Tests for src/optionsr/data/historical/orats_gex_proxy.py.

No live API calls.  Uses frozen golden-file fixture from
tests/data/historical/fixtures/orats_gex_proxy.json.

Covers:
  - _compute_gex_from_strikes: GEX formula on a 3-strike toy chain.
  - fetch_orats_gex_proxy: end-to-end with mocked httpx transport,
    local file:// cache.
  - Retry behaviour: 429 triggers back-off and eventual success.
  - Auth resolution precedence (SM -> env -> dotenv) with mocked transport.
  - Parquet schema/dtypes round-trip.

Hand-checked expected values for the toy chain fixture
(orats_gex_proxy.json, trade_date 2023-01-03):
  ATM call  (K=380, gamma=0.01, OI=1000, spot=380, sign=+1):
      gex = 0.01 * 1000 * 100 * 380 * 1  =  380,000
  ATM put   (K=380, gamma=0.01, OI=2000, spot=380, sign=-1):
      gex = 0.01 * 2000 * 100 * 380 * -1 = -760,000
  OTM call  (K=400, gamma=0.005, OI=500, spot=380, sign=+1):
      gex = 0.005 * 500 * 100 * 380 * 1  =  95,000

  gex_call          =  380,000 + 95,000 = 475,000
  gex_put           = -760,000
  gex_total         =  475,000 - 760,000 = -285,000
  spot_gamma_strike =  380.0  (ATM put has |gex| = 760,000, the largest)
"""

from __future__ import annotations

import json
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
        request=httpx.Request("GET", "https://api.orats.io/datav2/hist/strikes"),
    )


# ---------------------------------------------------------------------------
# Unit: _compute_gex_from_strikes — toy chain formula validation
# ---------------------------------------------------------------------------


class TestComputeGexFormula:
    def test_gex_formula_toy_chain(self):
        """Three-strike toy chain with hand-verified expected outputs."""
        from optionsr.data.historical.orats_gex_proxy import _compute_gex_from_strikes

        fixture = _load_fixture("orats_gex_proxy.json")
        rows = fixture["data"]
        df = _compute_gex_from_strikes(rows, "SPY")

        assert len(df) == 1
        row = df.iloc[0]

        assert row["trade_date"] == "2023-01-03"
        assert row["ticker"] == "SPY"

        # Hand-computed expected values (see module docstring above)
        assert row["gex_total"] == pytest.approx(-285_000.0, rel=1e-6)
        assert row["gex_call"] == pytest.approx(475_000.0, rel=1e-6)
        assert row["gex_put"] == pytest.approx(-760_000.0, rel=1e-6)
        assert row["spot_gamma_strike"] == pytest.approx(380.0)

    def test_output_columns(self):
        from optionsr.data.historical.orats_gex_proxy import _compute_gex_from_strikes

        fixture = _load_fixture("orats_gex_proxy.json")
        df = _compute_gex_from_strikes(fixture["data"], "SPY")

        expected_cols = [
            "trade_date",
            "ticker",
            "gex_total",
            "gex_call",
            "gex_put",
            "spot_gamma_strike",
        ]
        assert list(df.columns) == expected_cols

    def test_empty_rows_returns_empty_df(self):
        from optionsr.data.historical.orats_gex_proxy import _compute_gex_from_strikes

        df = _compute_gex_from_strikes([], "SPY")
        assert len(df) == 0
        assert set(df.columns) == {
            "trade_date",
            "ticker",
            "gex_total",
            "gex_call",
            "gex_put",
            "spot_gamma_strike",
        }

    def test_call_only_chain(self):
        """All calls: gex_put must be 0.0, gex_total == gex_call."""
        from optionsr.data.historical.orats_gex_proxy import _compute_gex_from_strikes

        rows = [
            {
                "ticker": "SPY",
                "tradeDate": "2023-01-03",
                "strike": 380.0,
                "callPut": "C",
                "gamma": 0.02,
                "oi": 500,
                "close": 380.0,
            },
        ]
        df = _compute_gex_from_strikes(rows, "SPY")
        row = df.iloc[0]
        # gex = 0.02 * 500 * 100 * 380 * 1 = 380,000
        assert row["gex_call"] == pytest.approx(380_000.0)
        assert row["gex_put"] == pytest.approx(0.0)
        assert row["gex_total"] == pytest.approx(380_000.0)

    def test_put_only_chain(self):
        """All puts: gex_call must be 0.0, gex_total < 0."""
        from optionsr.data.historical.orats_gex_proxy import _compute_gex_from_strikes

        rows = [
            {
                "ticker": "SPY",
                "tradeDate": "2023-01-03",
                "strike": 380.0,
                "callPut": "P",
                "gamma": 0.02,
                "oi": 500,
                "close": 380.0,
            },
        ]
        df = _compute_gex_from_strikes(rows, "SPY")
        row = df.iloc[0]
        assert row["gex_call"] == pytest.approx(0.0)
        assert row["gex_put"] == pytest.approx(-380_000.0)
        assert row["gex_total"] == pytest.approx(-380_000.0)

    def test_schema_dtypes(self):
        from optionsr.data.historical.orats_gex_proxy import _compute_gex_from_strikes

        fixture = _load_fixture("orats_gex_proxy.json")
        df = _compute_gex_from_strikes(fixture["data"], "SPY")

        assert df["gex_total"].dtype == "float64"
        assert df["gex_call"].dtype == "float64"
        assert df["gex_put"].dtype == "float64"
        assert df["spot_gamma_strike"].dtype == "float64"
        assert df["trade_date"].dtype == object
        assert df["ticker"].dtype == object

    def test_missing_columns_returns_empty(self):
        """Rows without 'gamma' or 'oi' should yield an empty DataFrame."""
        from optionsr.data.historical.orats_gex_proxy import _compute_gex_from_strikes

        rows = [{"ticker": "SPY", "tradeDate": "2023-01-03", "strike": 380.0, "callPut": "C"}]
        df = _compute_gex_from_strikes(rows, "SPY")
        assert len(df) == 0


# ---------------------------------------------------------------------------
# Unit: token resolution (SM -> env -> dotenv)
# ---------------------------------------------------------------------------


class TestTokenResolution:
    def test_env_var_wins_over_dotfile(self, monkeypatch, tmp_path):
        from optionsr.data.historical._orats_base import resolve_orats_token

        env_file = tmp_path / ".env"
        env_file.write_text("ORATS_TOKEN=from-file\n")
        monkeypatch.setenv("ORATS_TOKEN", "from-env")

        token = resolve_orats_token(env_file=env_file, aws_first=False)
        assert token == "from-env"

    def test_dotfile_fallback(self, monkeypatch, tmp_path):
        from optionsr.data.historical._orats_base import resolve_orats_token

        env_file = tmp_path / ".env"
        env_file.write_text("ORATS_TOKEN=from-file\n")
        monkeypatch.delenv("ORATS_TOKEN", raising=False)

        token = resolve_orats_token(env_file=env_file, aws_first=False)
        assert token == "from-file"

    def test_no_token_raises(self, monkeypatch, tmp_path):
        from optionsr.data.historical._orats_base import OratsHistAuthError, resolve_orats_token

        env_file = tmp_path / ".env"
        env_file.write_text("# empty\n")
        monkeypatch.delenv("ORATS_TOKEN", raising=False)

        with pytest.raises(OratsHistAuthError):
            resolve_orats_token(env_file=env_file, aws_first=False)


# ---------------------------------------------------------------------------
# Integration: fetch with mocked HTTP + local cache
# ---------------------------------------------------------------------------


class TestFetchOratsGexLocal:
    def test_full_fetch_and_cache(self, tmp_path, monkeypatch):
        """Fetch writes parquet to local cache; second call is a cache hit."""
        from optionsr.data.historical.orats_gex_proxy import fetch_orats_gex_proxy

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        fixture_payload = _load_fixture("orats_gex_proxy.json")
        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response(fixture_payload)

        with patch("httpx.Client.get", mock_get):
            out_uri = f"file://{tmp_path}"
            df1 = fetch_orats_gex_proxy(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=out_uri,
                token="test-token",
            )

        assert len(df1) == 1
        assert "gex_total" in df1.columns
        assert call_count == 1

        # Second call: cache hit, no HTTP
        df2 = fetch_orats_gex_proxy(
            "SPY",
            date(2023, 1, 3),
            date(2023, 1, 3),
            out_uri=out_uri,
            token="test-token",
        )
        assert call_count == 1
        assert len(df2) == 1

    def test_force_refresh_bypasses_cache(self, tmp_path, monkeypatch):
        from optionsr.data.historical.orats_gex_proxy import fetch_orats_gex_proxy

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        fixture_payload = _load_fixture("orats_gex_proxy.json")
        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response(fixture_payload)

        out_uri = f"file://{tmp_path}"
        with patch("httpx.Client.get", mock_get):
            fetch_orats_gex_proxy(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=out_uri,
                token="test-token",
            )
            assert call_count == 1

            fetch_orats_gex_proxy(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=out_uri,
                token="test-token",
                force_refresh=True,
            )
            assert call_count == 2

    def test_parquet_schema_round_trip(self, tmp_path, monkeypatch):
        """Parquet written to disk round-trips with correct dtypes."""
        from optionsr.data.historical.orats_gex_proxy import fetch_orats_gex_proxy

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        fixture_payload = _load_fixture("orats_gex_proxy.json")

        def mock_get(self, url, **kwargs):
            return _make_httpx_response(fixture_payload)

        out_uri = f"file://{tmp_path}"
        with patch("httpx.Client.get", mock_get):
            fetch_orats_gex_proxy(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=out_uri,
                token="test-token",
            )

        # Re-read from disk
        parquet_path = (
            tmp_path / "historical" / "SPY" / "orats_gex_proxy_2023-01-03_2023-01-03.parquet"
        )
        assert parquet_path.exists()
        df2 = pd.read_parquet(parquet_path)

        for col in ("gex_total", "gex_call", "gex_put", "spot_gamma_strike"):
            assert df2[col].dtype == "float64", f"{col} dtype wrong: {df2[col].dtype}"


# ---------------------------------------------------------------------------
# Retry behaviour
# ---------------------------------------------------------------------------


class TestRetryBehaviour:
    def test_429_triggers_retry_then_success(self, monkeypatch):
        from optionsr.data.historical._orats_base import _get_with_retry

        fixture_payload = _load_fixture("orats_gex_proxy.json")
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
                result = _get_with_retry(client, "hist/strikes", {"token": "t", "ticker": "SPY"})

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
                        {"token": "t", "ticker": "SPY"},
                        max_retries=3,
                    )

    def test_401_raises_auth_error_immediately(self, monkeypatch):
        from optionsr.data.historical._orats_base import OratsHistAuthError, _get_with_retry

        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response({}, status_code=401)

        with patch("httpx.Client.get", mock_get):
            with httpx.Client(base_url="https://api.orats.io/datav2/") as client:
                with pytest.raises(OratsHistAuthError):
                    _get_with_retry(client, "hist/strikes", {"token": "bad"})

        assert call_count == 1  # no retry on auth failures
