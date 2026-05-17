"""Unit tests for the S-SM UW client and shared transport.

No live network calls.  ``httpx`` is mocked via ``MockTransport``.

Coverage:
  * Token resolver precedence (env -> dotfile when SM unavailable).
  * Endpoint allow-list (hallucination guard).
  * Auth headers (Bearer + UW-CLIENT-API-ID).
  * Cache behaviour (long TTL by default).
  * Snapshotter is fire-and-forget.
  * 401/403 -> UwAuthError, 429 -> UwRateLimitError, 5xx -> UwApiError.
  * SSmClient.recent_trades() takes no ticker (market-wide endpoint).
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from optionsr.data.uw import (
    InMemoryCache,
    NullSnapshotter,
    UwApiError,
    UwAuthError,
    UwClient,
    UwRateLimitError,
    resolve_uw_token,
)
from optionsr.signals.S_SM.client import ENDPOINTS, SSmClient

# ---------------------------------------------------------------------------
# Token resolver
# ---------------------------------------------------------------------------


def test_resolve_uw_token_prefers_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.setenv("UW_API_KEY", "env-token-sm")
    token = resolve_uw_token(secret_id="optionsr/test/nope")
    assert token == "env-token-sm"


def test_resolve_uw_token_falls_back_to_dotfile(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.delenv("UW_API_KEY", raising=False)
    dotfile = tmp_path / ".env"
    dotfile.write_text("UW_API_KEY=dotfile-token-sm\n")
    token = resolve_uw_token(secret_id="optionsr/test/nope", dotfile=dotfile)
    assert token == "dotfile-token-sm"


def test_resolve_uw_token_raises_when_no_source(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.delenv("UW_API_KEY", raising=False)
    nowhere = tmp_path / "no_dotfile"
    with pytest.raises(UwAuthError, match="No UW token"):
        resolve_uw_token(secret_id="optionsr/test/nope", dotfile=nowhere)


# ---------------------------------------------------------------------------
# UwClient transport, with MockTransport
# ---------------------------------------------------------------------------


def _mock_client(handler, *, allowed=None, sleeve="S_SM_TEST") -> UwClient:
    transport = httpx.MockTransport(handler)
    client = UwClient(
        token="test-token",
        allowed_endpoints=allowed or ENDPOINTS,
        cache=InMemoryCache(),
        snapshotter=NullSnapshotter(),
        sleeve=sleeve,
    )
    client._http = httpx.Client(
        base_url=client.BASE_URL,
        transport=transport,
        timeout=client.timeout,
        headers=dict(client._http.headers),
    )
    return client


def test_allow_list_rejects_unknown_endpoint() -> None:
    client = _mock_client(lambda req: httpx.Response(200, json={"data": []}))
    with pytest.raises(ValueError, match="not in allowed_endpoints"):
        client.fetch("/api/insider/transactions")  # different smart-money endpoint


def test_fetch_returns_json_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/congress/recent-trades"
        return httpx.Response(200, json={"data": [{"ticker": "SPY"}]})

    client = _mock_client(handler)
    payload = client.fetch("/api/congress/recent-trades")
    assert payload == {"data": [{"ticker": "SPY"}]}


def test_auth_header_is_bearer_with_client_id() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["authorization"] = request.headers.get("authorization")
        captured["uw_client_api_id"] = request.headers.get("uw-client-api-id")
        return httpx.Response(200, json={"data": [{}]})

    client = _mock_client(handler)
    client.fetch("/api/congress/recent-trades")
    assert captured["authorization"] == "Bearer test-token"
    assert captured["uw_client_api_id"] == "100001"


def test_cache_hit_avoids_second_transport_call() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json={"data": [{"i": calls["n"]}]})

    client = _mock_client(handler)
    p1 = client.fetch("/api/congress/recent-trades", cache_ttl=3600)
    p2 = client.fetch("/api/congress/recent-trades", cache_ttl=3600)
    assert calls["n"] == 1
    assert p1 == p2


def test_401_raises_uw_auth_error() -> None:
    client = _mock_client(lambda req: httpx.Response(401, json={"error": "no"}))
    with pytest.raises(UwAuthError):
        client.fetch("/api/congress/recent-trades")


def test_403_raises_uw_auth_error() -> None:
    client = _mock_client(lambda req: httpx.Response(403, json={"error": "no"}))
    with pytest.raises(UwAuthError):
        client.fetch("/api/congress/recent-trades")


def test_429_raises_uw_rate_limit_error() -> None:
    client = _mock_client(lambda req: httpx.Response(429, json={"error": "slow"}))
    with pytest.raises(UwRateLimitError):
        client.fetch("/api/congress/recent-trades")


def test_5xx_raises_uw_api_error() -> None:
    client = _mock_client(lambda req: httpx.Response(500, text="boom"))
    with pytest.raises(UwApiError, match="server error"):
        client.fetch("/api/congress/recent-trades")


def test_non_json_response_raises_uw_api_error() -> None:
    client = _mock_client(lambda req: httpx.Response(200, text="not json"))
    with pytest.raises(UwApiError, match="non-JSON"):
        client.fetch("/api/congress/recent-trades")


def test_snapshotter_failure_is_silent() -> None:
    class BoomSnapshotter:
        def write(self, **kwargs):  # type: ignore[no-untyped-def]
            raise RuntimeError("S3 down")

    client = _mock_client(lambda req: httpx.Response(200, json={"data": [{"ok": 1}]}))
    client.snapshotter = BoomSnapshotter()  # type: ignore[assignment]
    payload = client.fetch("/api/congress/recent-trades")
    assert payload == {"data": [{"ok": 1}]}


# ---------------------------------------------------------------------------
# SSmClient (sleeve wrapper)
# ---------------------------------------------------------------------------


def test_ssm_client_declares_endpoints() -> None:
    assert ENDPOINTS == ["/api/congress/recent-trades"]


def test_ssm_client_recent_trades_hits_correct_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The wrapper hits the right path with no ticker."""
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        return httpx.Response(200, json={"data": [{"ok": True}]})

    monkeypatch.setenv("UW_API_KEY", "test-token")
    sclient = SSmClient(
        cache=InMemoryCache(),
        snapshotter=NullSnapshotter(),
    )
    sclient._client._http = httpx.Client(
        base_url=sclient._client.BASE_URL,
        transport=httpx.MockTransport(handler),
        timeout=sclient._client.timeout,
        headers=dict(sclient._client._http.headers),
    )
    sclient.recent_trades()
    assert captured["path"] == "/api/congress/recent-trades"
