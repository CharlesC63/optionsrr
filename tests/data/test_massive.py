"""Hermetic tests for the Massive REST client (``optionsr.data.massive``).

No network, no key: the token resolver is exercised via env/dotfile monkeypatching
and the transport via ``httpx.MockTransport``. Pins fail-loud auth, next_url
pagination, 429 retry, error mapping, and the bar → frame normalization.
"""

from __future__ import annotations

import httpx
import pytest

from optionsr.data import massive
from optionsr.data.massive import (
    MassiveApiError,
    MassiveAuthError,
    MassiveClient,
    MassiveRateLimitError,
    resolve_massive_token,
)


# --- token resolver ----------------------------------------------------------
class TestResolveToken:
    def test_env_wins(self, monkeypatch, tmp_path):
        monkeypatch.setenv("MASSIVE_API_KEY", "from-env")
        assert resolve_massive_token(dotfile=tmp_path / "nope.env") == "from-env"

    def test_dotfile_fallback(self, monkeypatch, tmp_path):
        monkeypatch.delenv("MASSIVE_API_KEY", raising=False)
        dot = tmp_path / ".env"
        dot.write_text('UW_API_KEY=xyz\nMASSIVE_API_KEY="dotkey"\n', encoding="utf-8")
        assert resolve_massive_token(dotfile=dot) == "dotkey"

    def test_absent_fails_loud(self, monkeypatch, tmp_path):
        monkeypatch.delenv("MASSIVE_API_KEY", raising=False)
        with pytest.raises(MassiveAuthError, match="No Massive token"):
            resolve_massive_token(dotfile=tmp_path / "absent.env")


# --- transport helpers -------------------------------------------------------
def _client(handler, **kw) -> MassiveClient:
    transport = httpx.MockTransport(handler)
    http = httpx.Client(base_url=massive.MASSIVE_BASE_URL, transport=transport)
    return MassiveClient(token="test-token", client=http, sleep=lambda _s: None, **kw)


def _bar(t: int, c: float) -> dict:
    return {"t": t, "o": c, "h": c + 1, "l": c - 1, "c": c, "v": 100.0, "vw": c, "n": 5}


# --- pagination --------------------------------------------------------------
class TestAggregatesPagination:
    def test_follows_next_url_across_pages(self):
        calls: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(str(request.url))
            assert request.headers["Authorization"] == "Bearer test-token"
            if "cursor" not in request.url.query.decode():
                return httpx.Response(
                    200,
                    json={
                        "status": "OK",
                        "resultsCount": 2,
                        "results": [_bar(1, 10.0), _bar(2, 11.0)],
                        "next_url": f"{massive.MASSIVE_BASE_URL}/v2/aggs/next?cursor=abc",
                    },
                )
            return httpx.Response(
                200, json={"status": "OK", "resultsCount": 1, "results": [_bar(3, 12.0)]}
            )

        cli = _client(handler)
        rows = cli.aggregates("SPY", 1, "minute", "2026-05-01", "2026-05-02")
        assert [r["c"] for r in rows] == [10.0, 11.0, 12.0]
        assert len(calls) == 2  # initial + one next_url follow

    def test_max_pages_caps(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "status": "OK",
                    "results": [_bar(1, 10.0)],
                    "next_url": f"{massive.MASSIVE_BASE_URL}/v2/aggs/next?cursor=loop",
                },
            )

        cli = _client(handler)
        rows = cli.aggregates("SPY", 1, "minute", "a", "b", max_pages=3)
        assert len(rows) == 3  # stopped at the cap despite an always-present next_url


# --- error mapping -----------------------------------------------------------
class TestErrorMapping:
    @pytest.mark.parametrize("code", [401, 403])
    def test_auth_errors(self, code):
        cli = _client(lambda r: httpx.Response(code, text="denied"))
        with pytest.raises(MassiveAuthError):
            cli.aggregates("SPY", 1, "minute", "a", "b")

    def test_server_error(self):
        cli = _client(lambda r: httpx.Response(500, text="boom"))
        with pytest.raises(MassiveApiError):
            cli.get("/v2/aggs/x")

    def test_429_retries_then_succeeds(self):
        state = {"n": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            state["n"] += 1
            if state["n"] == 1:
                return httpx.Response(429, headers={"Retry-After": "0"}, text="slow down")
            return httpx.Response(200, json={"status": "OK", "results": [_bar(1, 9.0)]})

        cli = _client(handler)
        rows = cli.aggregates("SPY", 1, "minute", "a", "b")
        assert len(rows) == 1 and state["n"] == 2

    def test_429_exhausts_raises(self):
        cli = _client(lambda r: httpx.Response(429, text="nope"), max_retries=2)
        with pytest.raises(MassiveRateLimitError):
            cli.get("/v2/aggs/x")


# --- frame normalization -----------------------------------------------------
class TestBarsToFrame:
    def test_normalizes_and_sorts(self):
        df = MassiveClient.bars_to_frame([_bar(2_000, 11.0), _bar(1_000, 10.0)])
        assert list(df.columns) == [
            "timestamp",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "vwap",
            "n_trades",
        ]
        assert df["timestamp"].is_monotonic_increasing
        assert df.iloc[0]["close"] == 10.0  # sorted by time ascending
        assert str(df["timestamp"].dt.tz) == "UTC"

    def test_empty_is_typed_empty(self):
        df = MassiveClient.bars_to_frame([])
        assert df.empty
        assert "timestamp" in df.columns and "close" in df.columns
