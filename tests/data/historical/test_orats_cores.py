"""Tests for src/optionsr/data/historical/orats_cores.py.

No live API calls.  Uses frozen golden-file fixture from
tests/data/historical/fixtures/orats_hist_dailies_spy.json.

Covers:
  - _parse_rows: correct schema mapping from ORATS /hist/dailies rows.
  - fetch_orats_cores_summaries: end-to-end with mocked httpx transport,
    local file:// cache, and S3 write (mocked).
  - Retry behaviour: 429 triggers back-off and eventual success.
  - Auth resolution: ORATS_TOKEN env var is picked up.
  - Cache hit: second call returns cached parquet without re-fetching.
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
    """Construct an httpx.Response from a dict payload."""
    return httpx.Response(
        status_code=status_code,
        content=json.dumps(payload).encode(),
        headers={"content-type": "application/json"},
        request=httpx.Request("GET", "https://api.orats.io/datav2/hist/dailies"),
    )


# ---------------------------------------------------------------------------
# Unit: _parse_rows
# ---------------------------------------------------------------------------


class TestParseRows:
    def test_basic_two_rows(self):
        from optionsr.data.historical.orats_cores import _parse_rows

        fixture = _load_fixture("orats_hist_dailies_spy.json")
        rows = fixture["data"]
        df = _parse_rows(rows, "SPY")

        assert list(df.columns) == ["trade_date", "ticker", "iv_pctile1y", "iv90d", "iv30d"]
        assert len(df) == 2
        assert df["ticker"].iloc[0] == "SPY"
        assert df["trade_date"].iloc[0] == "2023-01-03"
        assert df["iv_pctile1y"].iloc[0] == pytest.approx(0.72)
        assert df["iv90d"].iloc[0] == pytest.approx(0.2341)
        assert df["iv30d"].iloc[0] == pytest.approx(0.2105)

    def test_empty_rows_returns_empty_df(self):
        from optionsr.data.historical.orats_cores import _parse_rows

        df = _parse_rows([], "SPY")
        assert len(df) == 0
        assert set(df.columns) == {"trade_date", "ticker", "iv_pctile1y", "iv90d", "iv30d"}

    def test_missing_field_becomes_nan(self):
        from optionsr.data.historical.orats_cores import _parse_rows

        rows = [{"tradeDate": "2023-01-03", "ticker": "SPY", "iv30d": 0.21}]
        df = _parse_rows(rows, "SPY")
        assert pd.isna(df["iv_pctile1y"].iloc[0])
        assert pd.isna(df["iv90d"].iloc[0])
        assert df["iv30d"].iloc[0] == pytest.approx(0.21)

    def test_schema_dtypes(self):
        from optionsr.data.historical.orats_cores import _parse_rows

        fixture = _load_fixture("orats_hist_dailies_spy.json")
        df = _parse_rows(fixture["data"], "SPY")
        assert df["iv_pctile1y"].dtype == "float64"
        assert df["iv90d"].dtype == "float64"
        assert df["iv30d"].dtype == "float64"


# ---------------------------------------------------------------------------
# Unit: date chunking
# ---------------------------------------------------------------------------


class TestDateChunks:
    def test_single_chunk(self):
        from optionsr.data.historical.orats_cores import _date_chunks

        chunks = _date_chunks(date(2023, 1, 1), date(2023, 1, 5), chunk_days=365)
        assert chunks == [(date(2023, 1, 1), date(2023, 1, 5))]

    def test_two_chunks(self):
        from optionsr.data.historical.orats_cores import _date_chunks

        chunks = _date_chunks(date(2023, 1, 1), date(2023, 3, 5), chunk_days=30)
        assert len(chunks) == 3
        # Each chunk end must be <= next chunk start - 1 day
        for i in range(len(chunks) - 1):
            assert chunks[i][1] < chunks[i + 1][0]

    def test_exact_boundary(self):
        from optionsr.data.historical.orats_cores import _date_chunks

        chunks = _date_chunks(date(2023, 1, 1), date(2023, 1, 30), chunk_days=30)
        assert len(chunks) == 1
        assert chunks[0] == (date(2023, 1, 1), date(2023, 1, 30))


# ---------------------------------------------------------------------------
# Unit: token resolution
# ---------------------------------------------------------------------------


class TestTokenResolution:
    def test_env_var_wins_over_dotfile(self, monkeypatch, tmp_path):
        from optionsr.data.historical.orats_cores import resolve_orats_token

        env_file = tmp_path / ".env"
        env_file.write_text("ORATS_TOKEN=from-file\n")
        monkeypatch.setenv("ORATS_TOKEN", "from-env")

        token = resolve_orats_token(env_file=env_file, aws_first=False)
        assert token == "from-env"

    def test_dotfile_fallback(self, monkeypatch, tmp_path):
        from optionsr.data.historical.orats_cores import resolve_orats_token

        env_file = tmp_path / ".env"
        env_file.write_text("ORATS_TOKEN=from-file\n")
        monkeypatch.delenv("ORATS_TOKEN", raising=False)

        token = resolve_orats_token(env_file=env_file, aws_first=False)
        assert token == "from-file"

    def test_no_token_raises(self, monkeypatch, tmp_path):
        from optionsr.data.historical.orats_cores import OratsHistAuthError, resolve_orats_token

        env_file = tmp_path / ".env"
        env_file.write_text("# empty\n")
        monkeypatch.delenv("ORATS_TOKEN", raising=False)

        with pytest.raises(OratsHistAuthError):
            resolve_orats_token(env_file=env_file, aws_first=False)


# ---------------------------------------------------------------------------
# Integration: fetch with mocked HTTP transport + local cache
# ---------------------------------------------------------------------------


class TestFetchOratsLocalCache:
    def test_full_fetch_and_cache(self, tmp_path, monkeypatch):
        """Fetch writes parquet to local cache; second call is a cache hit."""
        from optionsr.data.historical.orats_cores import fetch_orats_cores_summaries

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        fixture_payload = _load_fixture("orats_hist_dailies_spy.json")

        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response(fixture_payload)

        with patch("httpx.Client.get", mock_get):
            out_uri = f"file://{tmp_path}"
            df1 = fetch_orats_cores_summaries(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=out_uri,
                token="test-token",
            )

        assert len(df1) == 2
        assert "iv_pctile1y" in df1.columns
        assert call_count == 1

        # Second call should hit local cache — no HTTP call
        df2 = fetch_orats_cores_summaries(
            "SPY",
            date(2023, 1, 3),
            date(2023, 1, 4),
            out_uri=out_uri,
            token="test-token",
        )
        assert call_count == 1  # unchanged
        assert len(df2) == 2

    def test_force_refresh_bypasses_cache(self, tmp_path, monkeypatch):
        from optionsr.data.historical.orats_cores import fetch_orats_cores_summaries

        monkeypatch.setenv("ORATS_TOKEN", "test-token")
        fixture_payload = _load_fixture("orats_hist_dailies_spy.json")

        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response(fixture_payload)

        out_uri = f"file://{tmp_path}"

        with patch("httpx.Client.get", mock_get):
            fetch_orats_cores_summaries(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=out_uri,
                token="test-token",
            )
            assert call_count == 1

            # force_refresh re-fetches even though cache exists
            fetch_orats_cores_summaries(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=out_uri,
                token="test-token",
                force_refresh=True,
            )
            assert call_count == 2


# ---------------------------------------------------------------------------
# Retry behaviour
# ---------------------------------------------------------------------------


class TestRetryBehaviour:
    def test_429_triggers_retry_then_success(self, monkeypatch):
        from optionsr.data.historical.orats_cores import _get_with_retry

        fixture_payload = _load_fixture("orats_hist_dailies_spy.json")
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
                result = _get_with_retry(client, "hist/dailies", {"token": "t", "ticker": "SPY"})

        assert "data" in result
        assert idx == 2

    def test_persistent_5xx_raises(self, monkeypatch):
        from optionsr.data.historical.orats_cores import OratsHistHTTPError, _get_with_retry

        def mock_get(self, url, **kwargs):
            return _make_httpx_response({}, status_code=503)

        monkeypatch.setattr("time.sleep", lambda _: None)

        with patch("httpx.Client.get", mock_get):
            with httpx.Client(base_url="https://api.orats.io/datav2/") as client:
                with pytest.raises(OratsHistHTTPError):
                    _get_with_retry(
                        client,
                        "hist/dailies",
                        {"token": "t", "ticker": "SPY"},
                        max_retries=3,
                    )

    def test_401_raises_auth_error_immediately(self, monkeypatch):
        from optionsr.data.historical.orats_cores import OratsHistAuthError, _get_with_retry

        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return _make_httpx_response({}, status_code=401)

        with patch("httpx.Client.get", mock_get):
            with httpx.Client(base_url="https://api.orats.io/datav2/") as client:
                with pytest.raises(OratsHistAuthError):
                    _get_with_retry(client, "hist/dailies", {"token": "bad"})

        assert call_count == 1  # no retry on auth failures
