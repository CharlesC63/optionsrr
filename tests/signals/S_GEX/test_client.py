"""Unit tests for the S-GEX UW client and shared transport.

No live network calls.  ``httpx`` is mocked via ``MockTransport``.

Coverage:
  * Token resolver precedence (env -> dotfile when SM unavailable).
  * Endpoint allow-list (hallucination guard).
  * Ticker substitution.
  * Auth headers (Bearer + UW-CLIENT-API-ID).
  * Cache behaviour.
  * Snapshotter is fire-and-forget.
  * 401/403 -> UwAuthError, 429 -> UwRateLimitError, 5xx -> UwApiError.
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
from optionsr.signals.S_GEX.client import ENDPOINTS, SGexClient

# ---------------------------------------------------------------------------
# Token resolver
# ---------------------------------------------------------------------------


def test_resolve_uw_token_prefers_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.setenv("UW_API_KEY", "env-token-gex")
    token = resolve_uw_token(secret_id="optionsr/test/nope")
    assert token == "env-token-gex"


def test_resolve_uw_token_falls_back_to_dotfile(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.delenv("UW_API_KEY", raising=False)
    dotfile = tmp_path / ".env"
    dotfile.write_text("UW_API_KEY=dotfile-token-gex\n")
    token = resolve_uw_token(secret_id="optionsr/test/nope", dotfile=dotfile)
    assert token == "dotfile-token-gex"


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


def _mock_client(handler, *, allowed=None, sleeve="S_GEX_TEST") -> UwClient:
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
        client.fetch("/api/options/flow", ticker="SPY")  # hallucinated path


def test_endpoint_requires_ticker_when_template_has_one() -> None:
    client = _mock_client(lambda req: httpx.Response(200, json={"data": []}))
    with pytest.raises(ValueError, match="requires a ticker"):
        client.fetch("/api/stock/{ticker}/spot-exposures/strike")


def test_fetch_returns_json_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "/api/stock/SPY/spot-exposures/strike" in str(request.url)
        return httpx.Response(200, json={"data": [{"strike": "580.00"}]})

    client = _mock_client(handler)
    payload = client.fetch(
        "/api/stock/{ticker}/spot-exposures/strike", ticker="SPY"
    )
    assert payload == {"data": [{"strike": "580.00"}]}


def test_auth_header_is_bearer_with_client_id() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["authorization"] = request.headers.get("authorization")
        captured["uw_client_api_id"] = request.headers.get("uw-client-api-id")
        return httpx.Response(200, json={"data": [{}]})

    client = _mock_client(handler)
    client.fetch("/api/stock/{ticker}/spot-exposures/strike", ticker="SPY")
    assert captured["authorization"] == "Bearer test-token"
    assert captured["uw_client_api_id"] == "100001"


def test_cache_hit_avoids_second_transport_call() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json={"data": [{"i": calls["n"]}]})

    client = _mock_client(handler)
    p1 = client.fetch(
        "/api/stock/{ticker}/spot-exposures/strike", ticker="SPY", cache_ttl=60
    )
    p2 = client.fetch(
        "/api/stock/{ticker}/spot-exposures/strike", ticker="SPY", cache_ttl=60
    )
    assert calls["n"] == 1
    assert p1 == p2


def test_cache_ttl_zero_disables_cache() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json={"data": [{"i": calls["n"]}]})

    client = _mock_client(handler)
    client.fetch(
        "/api/stock/{ticker}/spot-exposures/strike", ticker="SPY", cache_ttl=0
    )
    client.fetch(
        "/api/stock/{ticker}/spot-exposures/strike", ticker="SPY", cache_ttl=0
    )
    assert calls["n"] == 2


def test_401_raises_uw_auth_error() -> None:
    client = _mock_client(lambda req: httpx.Response(401, json={"error": "no"}))
    with pytest.raises(UwAuthError):
        client.fetch("/api/stock/{ticker}/spot-exposures/strike", ticker="SPY")


def test_403_raises_uw_auth_error() -> None:
    client = _mock_client(lambda req: httpx.Response(403, json={"error": "no"}))
    with pytest.raises(UwAuthError):
        client.fetch("/api/stock/{ticker}/spot-exposures/strike", ticker="SPY")


def test_429_raises_uw_rate_limit_error() -> None:
    client = _mock_client(lambda req: httpx.Response(429, json={"error": "slow"}))
    with pytest.raises(UwRateLimitError):
        client.fetch("/api/stock/{ticker}/spot-exposures/strike", ticker="SPY")


def test_5xx_raises_uw_api_error() -> None:
    client = _mock_client(lambda req: httpx.Response(500, text="boom"))
    with pytest.raises(UwApiError, match="server error"):
        client.fetch("/api/stock/{ticker}/spot-exposures/strike", ticker="SPY")


def test_non_json_response_raises_uw_api_error() -> None:
    client = _mock_client(lambda req: httpx.Response(200, text="not json"))
    with pytest.raises(UwApiError, match="non-JSON"):
        client.fetch("/api/stock/{ticker}/spot-exposures/strike", ticker="SPY")


def test_snapshotter_failure_is_silent() -> None:
    class BoomSnapshotter:
        def write(self, **kwargs):  # type: ignore[no-untyped-def]
            raise RuntimeError("S3 down")

    client = _mock_client(lambda req: httpx.Response(200, json={"data": [{"ok": 1}]}))
    client.snapshotter = BoomSnapshotter()  # type: ignore[assignment]
    payload = client.fetch(
        "/api/stock/{ticker}/spot-exposures/strike", ticker="SPY"
    )
    assert payload == {"data": [{"ok": 1}]}


# ---------------------------------------------------------------------------
# SGexClient (sleeve wrapper)
# ---------------------------------------------------------------------------


def test_sgex_client_declares_endpoints() -> None:
    assert ENDPOINTS == ["/api/stock/{ticker}/spot-exposures/strike"]


def test_sgex_client_passes_through_ticker(monkeypatch: pytest.MonkeyPatch) -> None:
    """The wrapper substitutes ``{ticker}`` correctly."""
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        return httpx.Response(200, json={"data": [{"ok": True}]})

    monkeypatch.setenv("UW_API_KEY", "test-token")
    sclient = SGexClient(
        cache=InMemoryCache(),
        snapshotter=NullSnapshotter(),
    )
    sclient._client._http = httpx.Client(
        base_url=sclient._client.BASE_URL,
        transport=httpx.MockTransport(handler),
        timeout=sclient._client.timeout,
        headers=dict(sclient._client._http.headers),
    )
    sclient.spot_exposures("QQQ")
    assert captured["path"] == "/api/stock/QQQ/spot-exposures/strike"
