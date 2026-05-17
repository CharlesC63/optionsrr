"""Unit tests for ``optionsr.signals.S_IV.client``.

Covers:
    * Hybrid token resolver: AWS SM → env var → .env file → error.
    * Endpoint allow-list (LOCK-007 defence).
    * Cache hit / miss / TTL plumbing through ``InMemoryCache``.
    * Snapshot fire-and-forget semantics (NullSnapshotter).
    * Auth + HTTP error mapping.

No live network calls.  ``httpx`` is mocked via ``MockTransport``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest

from optionsr.signals.S_IV.client import (
    DEFAULT_ENV_FILE,
    S_IV_ALLOWED_ENDPOINTS,
    InMemoryCache,
    NullSnapshotter,
    OratsAuthError,
    OratsClient,
    OratsEndpointError,
    OratsHTTPError,
    _load_env_file,
    resolve_orats_token,
)

# ---------------------------------------------------------------------------
# Token resolver
# ---------------------------------------------------------------------------


def test_resolve_token_from_env_var(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ORATS_TOKEN", "env-token-abc")
    token = resolve_orats_token(env_file=Path("/nonexistent"), aws_first=False)
    assert token == "env-token-abc"


def test_resolve_token_from_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_path = tmp_path / "env"
    env_path.write_text("ORATS_TOKEN=file-token-xyz\nOTHER=ignored\n")
    monkeypatch.delenv("ORATS_TOKEN", raising=False)
    token = resolve_orats_token(env_file=env_path, aws_first=False)
    assert token == "file-token-xyz"


def test_resolve_token_strips_quotes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_path = tmp_path / "env"
    env_path.write_text('ORATS_TOKEN="quoted-token"\n')
    monkeypatch.delenv("ORATS_TOKEN", raising=False)
    assert resolve_orats_token(env_file=env_path, aws_first=False) == "quoted-token"


def test_resolve_token_env_var_wins_over_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_path = tmp_path / "env"
    env_path.write_text("ORATS_TOKEN=file-token\n")
    monkeypatch.setenv("ORATS_TOKEN", "env-token")
    assert resolve_orats_token(env_file=env_path, aws_first=False) == "env-token"


def test_resolve_token_raises_when_nothing_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ORATS_TOKEN", raising=False)
    empty = tmp_path / "empty"
    empty.write_text("")
    with pytest.raises(OratsAuthError, match="No ORATS token found"):
        resolve_orats_token(env_file=empty, aws_first=False)


def test_default_env_file_path_is_home_optionsrr_env() -> None:
    """Sanity: the default path matches the manual + user's local layout."""
    assert DEFAULT_ENV_FILE == Path.home() / ".optionsrr" / ".env"


def test_load_env_file_tolerates_comments_and_blanks(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text(
        "# comment\n"
        "\n"
        "ORATS_TOKEN=abc\n"
        "  TRIMMED  =  def  \n"
    )
    result = _load_env_file(env)
    assert result["ORATS_TOKEN"] == "abc"
    assert result["TRIMMED"] == "def"


def test_load_env_file_missing_returns_empty(tmp_path: Path) -> None:
    assert _load_env_file(tmp_path / "absent") == {}


# ---------------------------------------------------------------------------
# Endpoint allow-list
# ---------------------------------------------------------------------------


def _make_client(handler: Any) -> OratsClient:
    """Build an OratsClient backed by a mocked httpx transport."""
    transport = httpx.MockTransport(handler)
    client = OratsClient(token="test", cache=InMemoryCache(), snapshotter=NullSnapshotter())
    client._http = httpx.Client(
        base_url=client.base_url, transport=transport, timeout=client.timeout
    )
    return client


def test_allowed_endpoints_match_appendix_e() -> None:
    assert S_IV_ALLOWED_ENDPOINTS == {
        "strikes",
        "summaries",
        "cores",
        "hist/hv",
        "ivrank",
    }


def test_disallowed_endpoint_raises() -> None:
    client = OratsClient(token="test", cache=None, snapshotter=None)
    with pytest.raises(OratsEndpointError, match="not permitted"):
        client.fetch("monies/forecast", ticker="SPY")


# ---------------------------------------------------------------------------
# Successful fetch + cache
# ---------------------------------------------------------------------------


def test_fetch_returns_parsed_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"ticker": "SPY", "iv30d": 0.16}]})

    client = _make_client(handler)
    payload = client.fetch("summaries", ticker="SPY")
    assert payload["data"][0]["iv30d"] == 0.16


def test_fetch_token_is_query_param_not_header() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        return httpx.Response(200, json={"data": [{}]})

    client = _make_client(handler)
    client.fetch("summaries", ticker="SPY")

    assert "token=test" in captured["url"]
    # Token must NOT be in any Authorization header (ORATS rejects header auth).
    assert "authorization" not in {k.lower() for k in captured["headers"]}


def test_cache_hit_avoids_http() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json={"data": [{"ticker": "SPY"}]})

    client = _make_client(handler)
    client.fetch("summaries", ticker="SPY")
    client.fetch("summaries", ticker="SPY")
    assert calls["n"] == 1  # second call served from cache


def test_cache_key_includes_trade_date() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json={"data": [{}]})

    client = _make_client(handler)
    client.fetch("strikes", ticker="SPY", trade_date="2026-05-16")
    client.fetch("strikes", ticker="SPY", trade_date="2026-05-15")
    # Different trade_date => different cache key => 2 HTTP calls.  This is
    # the §13 #7 ("never mix horizons") defence at the cache layer.
    assert calls["n"] == 2


def test_cache_isolates_tickers() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json={"data": [{}]})

    client = _make_client(handler)
    client.fetch("summaries", ticker="SPY")
    client.fetch("summaries", ticker="QQQ")
    assert calls["n"] == 2


# ---------------------------------------------------------------------------
# Auth + HTTP errors
# ---------------------------------------------------------------------------


def test_401_raises_orats_auth_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"message": "unauthorized"})

    client = _make_client(handler)
    with pytest.raises(OratsAuthError, match="auth failed"):
        client.fetch("summaries", ticker="SPY")


def test_403_raises_orats_auth_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"message": "forbidden"})

    client = _make_client(handler)
    with pytest.raises(OratsAuthError):
        client.fetch("summaries", ticker="SPY")


def test_500_raises_orats_http_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    client = _make_client(handler)
    with pytest.raises(OratsHTTPError, match="HTTP 500"):
        client.fetch("summaries", ticker="SPY")


# ---------------------------------------------------------------------------
# Snapshot behaviour
# ---------------------------------------------------------------------------


class _RecordingSnapshotter:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def write(
        self,
        *,
        ticker: str,
        trade_date: str,
        endpoint: str,
        payload: dict[str, Any],
    ) -> None:
        self.calls.append(
            {"ticker": ticker, "trade_date": trade_date, "endpoint": endpoint}
        )


def test_snapshot_fires_for_strikes_summaries_cores() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"ticker": "SPY"}]})

    snap = _RecordingSnapshotter()
    client = OratsClient(token="t", cache=InMemoryCache(), snapshotter=snap)
    client._http = httpx.Client(
        base_url=client.base_url,
        transport=httpx.MockTransport(handler),
        timeout=client.timeout,
    )

    client.fetch("strikes", ticker="SPY", trade_date="2026-05-16")
    client.fetch("summaries", ticker="SPY")
    client.fetch("cores", ticker="SPY")
    assert {c["endpoint"] for c in snap.calls} == {"strikes", "summaries", "cores"}


def test_snapshot_skipped_for_hist_and_ivrank() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{}]})

    snap = _RecordingSnapshotter()
    client = OratsClient(token="t", cache=InMemoryCache(), snapshotter=snap)
    client._http = httpx.Client(
        base_url=client.base_url,
        transport=httpx.MockTransport(handler),
        timeout=client.timeout,
    )

    client.fetch("hist/hv", ticker="SPY")
    client.fetch("ivrank", ticker="SPY")
    assert snap.calls == []


# ---------------------------------------------------------------------------
# Convenience accessors
# ---------------------------------------------------------------------------


def test_endpoint_methods_route_correctly() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        return httpx.Response(200, json={"data": [{}]})

    client = _make_client(handler)
    client.strikes("SPY", trade_date="2026-05-16")
    client.summaries("SPY")
    client.cores("SPY")
    client.hist_hv("SPY")
    client.ivrank("SPY")

    # All paths end with the bare endpoint slug.
    assert any(p.endswith("/strikes") for p in seen)
    assert any(p.endswith("/summaries") for p in seen)
    assert any(p.endswith("/cores") for p in seen)
    assert any(p.endswith("/hist/hv") for p in seen)
    assert any(p.endswith("/ivrank") for p in seen)


def test_empty_token_after_resolve_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    # Empty string explicit token bypasses resolver and should still raise.
    with pytest.raises(OratsAuthError):
        OratsClient(token="")
