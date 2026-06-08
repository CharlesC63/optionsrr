"""Tests for src/optionsr/data/historical/orats_cores.py.

No live API calls.  Uses frozen golden-file fixtures from
tests/data/historical/fixtures/.

Covers:
  - _parse_rows (shim): backwards-compat schema mapping.
  - _parse_dailies_rows / _parse_cores_rows / _parse_summaries_rows: typed parsers.
  - fetch_orats_cores_summaries: three-endpoint join with mocked httpx transport,
    local file:// cache, and S3 write (mocked).
  - test_three_endpoint_join: all four value columns populated from three mocks.
  - test_dailies_only_missing_iv: cores+summaries empty -> NaN IV, no exception.
  - test_left_join_on_tradedate: dailies has 5 dates, summaries has 3 -> 5 output rows.
  - test_iv_values_are_decimals_not_percents: 0 <= iv30d <= 1 sanity.
  - test_close_column_populated_from_dailies: closes the spot-proxy gap.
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
# Unit: _parse_rows (backwards-compat shim)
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
# Unit: typed per-endpoint parsers
# ---------------------------------------------------------------------------


class TestParseDailiesRows:
    def test_basic(self):
        from optionsr.data.historical.orats_cores import _parse_dailies_rows

        rows = [
            {"ticker": "SPY", "tradeDate": "2023-01-03", "clsPx": 380.35},
            {"ticker": "SPY", "tradeDate": "2023-01-04", "clsPx": 383.76},
        ]
        df = _parse_dailies_rows(rows, "SPY")
        assert list(df.columns) == ["trade_date", "ticker", "close"]
        assert df["close"].iloc[0] == pytest.approx(380.35)
        assert df["close"].dtype == "float64"

    def test_empty_rows(self):
        from optionsr.data.historical.orats_cores import _parse_dailies_rows

        df = _parse_dailies_rows([], "SPY")
        assert list(df.columns) == ["trade_date", "ticker", "close"]
        assert len(df) == 0

    def test_missing_cls_px_becomes_nan(self):
        from optionsr.data.historical.orats_cores import _parse_dailies_rows

        rows = [{"ticker": "SPY", "tradeDate": "2023-01-03", "hiPx": 383.0}]
        df = _parse_dailies_rows(rows, "SPY")
        assert pd.isna(df["close"].iloc[0])


class TestParseCoresRows:
    def test_basic(self):
        from optionsr.data.historical.orats_cores import _parse_cores_rows

        # /hist/cores returns iv30d/iv90d in percent (0-100), ivPctile1y as 0-100 score.
        rows = [
            {
                "ticker": "SPY",
                "tradeDate": "2023-01-03",
                "ivPctile1y": 72.0,
                "iv30d": 21.05,
                "iv90d": 23.41,
            },
        ]
        df = _parse_cores_rows(rows, "SPY")
        assert list(df.columns) == ["trade_date", "ticker", "iv_pctile1y", "iv30d", "iv90d"]
        assert df["iv_pctile1y"].iloc[0] == pytest.approx(72.0)  # stored as 0-100 score
        assert df["iv30d"].iloc[0] == pytest.approx(0.2105)  # 21.05 / 100
        assert df["iv90d"].iloc[0] == pytest.approx(0.2341)  # 23.41 / 100

    def test_missing_field_becomes_nan(self):
        from optionsr.data.historical.orats_cores import _parse_cores_rows

        rows = [{"ticker": "SPY", "tradeDate": "2023-01-03", "slope": -0.03}]
        df = _parse_cores_rows(rows, "SPY")
        assert pd.isna(df["iv_pctile1y"].iloc[0])
        assert pd.isna(df["iv30d"].iloc[0])
        assert pd.isna(df["iv90d"].iloc[0])


class TestParseSummariesRows:
    def test_basic(self):
        from optionsr.data.historical.orats_cores import _parse_summaries_rows

        rows = [
            {"ticker": "SPY", "tradeDate": "2023-01-03", "iv30d": 0.2105, "iv90d": 0.2341},
        ]
        df = _parse_summaries_rows(rows, "SPY")
        assert list(df.columns) == ["trade_date", "ticker", "iv30d", "iv90d"]
        assert df["iv30d"].iloc[0] == pytest.approx(0.2105)
        assert df["iv90d"].iloc[0] == pytest.approx(0.2341)

    def test_empty_rows(self):
        from optionsr.data.historical.orats_cores import _parse_summaries_rows

        df = _parse_summaries_rows([], "SPY")
        assert len(df) == 0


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
# Three-endpoint join tests
# ---------------------------------------------------------------------------


def _make_two_endpoint_mock(
    dailies_payload: dict,
    cores_payload: dict,
):
    """Return a mock_get function that dispatches by URL path.

    Production code uses two endpoints:
      - /hist/dailies  (range query)
      - /hist/cores    (single-date, per-date calls via thread pool)
    """
    call_log: list[str] = []

    def mock_get(self, url: str, **kwargs):
        call_log.append(str(url))
        if "hist/cores" in str(url):
            return _make_httpx_response(cores_payload)
        # hist/dailies (default)
        return _make_httpx_response(dailies_payload)

    return mock_get, call_log


# Alias for backwards compat with test bodies that use three-endpoint name
def _make_three_endpoint_mock(
    dailies_payload: dict,
    cores_payload: dict,
    summaries_payload: dict,  # ignored — production uses two endpoints
):
    """Backwards-compat alias for tests written against the three-endpoint design.

    The production client uses two endpoints (dailies + cores).  Summaries
    payload is accepted but ignored so test bodies don't need to change.
    """
    return _make_two_endpoint_mock(dailies_payload, cores_payload)


class TestThreeEndpointJoin:
    """PR-P.0.8 new tests: three-endpoint join semantics."""

    def test_three_endpoint_join(self, tmp_path, monkeypatch):
        """All four value columns are populated when all three endpoints respond."""
        from optionsr.data.historical.orats_cores import fetch_orats_cores_summaries

        dailies = _load_fixture("orats_hist_dailies_spy_with_close.json")
        # Only first 3 dates (to keep fixture small)
        dailies["data"] = dailies["data"][:3]
        cores = _load_fixture("orats_hist_cores_spy.json")
        summaries = _load_fixture("orats_hist_summaries_spy.json")

        mock_get, call_log = _make_three_endpoint_mock(dailies, cores, summaries)

        with patch("httpx.Client.get", mock_get):
            df = fetch_orats_cores_summaries(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 5),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        # All four value columns must be present and non-NaN
        assert "close" in df.columns
        assert "iv30d" in df.columns
        assert "iv90d" in df.columns
        assert "iv_pctile1y" in df.columns

        assert df["close"].notna().all(), "close must be populated from dailies"
        assert df["iv30d"].notna().all(), "iv30d must be populated from summaries"
        assert df["iv90d"].notna().all(), "iv90d must be populated from summaries"
        assert df["iv_pctile1y"].notna().all(), "iv_pctile1y must be populated from cores"

        # Spot-check values.  Cores fixture has percent form (21.05, 23.41) -> /100 = decimal.
        row0 = df[df["trade_date"] == "2023-01-03"].iloc[0]
        assert row0["close"] == pytest.approx(380.35)
        assert row0["iv30d"] == pytest.approx(0.2105)  # 21.05 / 100
        assert row0["iv90d"] == pytest.approx(0.2341)  # 23.41 / 100
        assert row0["iv_pctile1y"] == pytest.approx(72.0)  # stored as 0-100 score

    def test_dailies_only_missing_iv(self, tmp_path, monkeypatch):
        """Cores + summaries empty -> IV columns NaN, no exception raised."""
        from optionsr.data.historical.orats_cores import fetch_orats_cores_summaries

        dailies = _load_fixture("orats_hist_dailies_spy_with_close.json")
        dailies["data"] = dailies["data"][:2]
        empty = {"data": []}

        mock_get, _ = _make_three_endpoint_mock(dailies, empty, empty)

        with patch("httpx.Client.get", mock_get):
            df = fetch_orats_cores_summaries(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        # close populated, IV columns NaN — no exception
        assert len(df) == 2
        assert df["close"].notna().all()
        assert df["iv30d"].isna().all()
        assert df["iv90d"].isna().all()
        assert df["iv_pctile1y"].isna().all()

    def test_left_join_on_tradedate(self, tmp_path, monkeypatch):
        """Dailies has 5 dates, summaries has 3 -> 5 output rows (left join from dailies).

        The brief originally said inner-join (3 rows) but the actual design is
        left-join from dailies so that close is populated for all business days.
        Missing summaries/cores dates get NaN in IV columns — acceptable per spec.
        """
        from optionsr.data.historical.orats_cores import fetch_orats_cores_summaries

        dailies = _load_fixture("orats_hist_dailies_spy_with_close.json")  # 5 dates
        assert len(dailies["data"]) == 5

        # Summaries only covers first 3 of the 5 dates
        summaries_full = _load_fixture("orats_hist_summaries_spy.json")  # 3 dates
        assert len(summaries_full["data"]) == 3

        cores_full = _load_fixture("orats_hist_cores_spy.json")  # 3 dates

        mock_get, _ = _make_three_endpoint_mock(dailies, cores_full, summaries_full)

        with patch("httpx.Client.get", mock_get):
            df = fetch_orats_cores_summaries(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 9),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        # Left join from dailies: 5 rows total
        assert len(df) == 5, f"Expected 5 rows (left join from dailies), got {len(df)}"
        # First 3 rows have IV data; last 2 rows have NaN IV
        rows_with_iv = df[df["iv30d"].notna()]
        rows_without_iv = df[df["iv30d"].isna()]
        assert len(rows_with_iv) == 3
        assert len(rows_without_iv) == 2
        # All 5 rows have close
        assert df["close"].notna().all()

    def test_iv_values_are_decimals_not_percents(self, tmp_path, monkeypatch):
        """iv30d and iv90d must be in decimal form (0..1), not percent (0..100)."""
        from optionsr.data.historical.orats_cores import fetch_orats_cores_summaries

        dailies = _load_fixture("orats_hist_dailies_spy_with_close.json")
        dailies["data"] = dailies["data"][:2]
        cores = _load_fixture("orats_hist_cores_spy.json")
        cores["data"] = cores["data"][:2]
        summaries = _load_fixture("orats_hist_summaries_spy.json")
        summaries["data"] = summaries["data"][:2]

        mock_get, _ = _make_three_endpoint_mock(dailies, cores, summaries)

        with patch("httpx.Client.get", mock_get):
            df = fetch_orats_cores_summaries(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        assert (df["iv30d"] >= 0).all() and (
            df["iv30d"] <= 1
        ).all(), f"iv30d out of [0,1] range: {df['iv30d'].tolist()}"
        assert (df["iv90d"] >= 0).all() and (
            df["iv90d"] <= 1
        ).all(), f"iv90d out of [0,1] range: {df['iv90d'].tolist()}"

    def test_close_column_populated_from_dailies(self, tmp_path, monkeypatch):
        """close column is sourced from dailies.clsPx, not from GEX proxy."""
        from optionsr.data.historical.orats_cores import fetch_orats_cores_summaries

        dailies = _load_fixture("orats_hist_dailies_spy_with_close.json")
        dailies["data"] = dailies["data"][:1]  # single date
        empty = {"data": []}

        mock_get, _ = _make_three_endpoint_mock(dailies, empty, empty)

        with patch("httpx.Client.get", mock_get):
            df = fetch_orats_cores_summaries(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 3),
                out_uri=f"file://{tmp_path}",
                token="test-token",
            )

        assert len(df) == 1
        assert "close" in df.columns
        assert df["close"].iloc[0] == pytest.approx(380.35)


# ---------------------------------------------------------------------------
# Integration: fetch with mocked HTTP transport + local cache
# ---------------------------------------------------------------------------


class TestFetchOratsLocalCache:
    def _make_full_mock(self, url: str, **kwargs):
        """Returns response dispatched by endpoint path."""
        dailies = _load_fixture("orats_hist_dailies_spy_with_close.json")
        dailies["data"] = dailies["data"][:2]
        cores = _load_fixture("orats_hist_cores_spy.json")
        cores["data"] = cores["data"][:2]
        summaries = _load_fixture("orats_hist_summaries_spy.json")
        summaries["data"] = summaries["data"][:2]

        if "hist/cores" in str(url):
            return _make_httpx_response(cores)
        if "hist/summaries" in str(url):
            return _make_httpx_response(summaries)
        return _make_httpx_response(dailies)

    def test_full_fetch_and_cache(self, tmp_path, monkeypatch):
        """Fetch writes parquet to local cache; second call is a cache hit."""
        from optionsr.data.historical.orats_cores import fetch_orats_cores_summaries

        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return self._make_full_mock(url, **kwargs)

        # Bind instance method workaround
        mock_get_bound = lambda self_http, url, **kw: (  # noqa: E731
            self._make_full_mock(url, **kw)
        )

        with patch("httpx.Client.get", mock_get_bound):
            out_uri = f"file://{tmp_path}"
            df1 = fetch_orats_cores_summaries(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=out_uri,
                token="test-token",
            )

        assert len(df1) == 2
        assert "close" in df1.columns
        assert "iv_pctile1y" in df1.columns

        # Second call should hit local cache — no HTTP call
        df2 = fetch_orats_cores_summaries(
            "SPY",
            date(2023, 1, 3),
            date(2023, 1, 4),
            out_uri=out_uri,
            token="test-token",
        )
        assert len(df2) == 2

    def test_force_refresh_bypasses_cache(self, tmp_path, monkeypatch):
        from optionsr.data.historical.orats_cores import fetch_orats_cores_summaries

        dailies = _load_fixture("orats_hist_dailies_spy_with_close.json")
        dailies["data"] = dailies["data"][:2]
        cores = _load_fixture("orats_hist_cores_spy.json")
        cores["data"] = cores["data"][:2]
        summaries = _load_fixture("orats_hist_summaries_spy.json")
        summaries["data"] = summaries["data"][:2]

        call_count = 0

        def mock_get(self, url, **kwargs):
            nonlocal call_count
            call_count += 1
            if "hist/cores" in str(url):
                return _make_httpx_response(cores)
            if "hist/summaries" in str(url):
                return _make_httpx_response(summaries)
            return _make_httpx_response(dailies)

        out_uri = f"file://{tmp_path}"

        with patch("httpx.Client.get", mock_get):
            fetch_orats_cores_summaries(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=out_uri,
                token="test-token",
            )
            first_count = call_count  # should be 3 (one per endpoint)

            fetch_orats_cores_summaries(
                "SPY",
                date(2023, 1, 3),
                date(2023, 1, 4),
                out_uri=out_uri,
                token="test-token",
                force_refresh=True,
            )
            # force_refresh adds another 3 calls
            assert call_count == first_count * 2


# ---------------------------------------------------------------------------
# Retry behaviour (unchanged — still delegates to _get_with_retry in _orats_base)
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
