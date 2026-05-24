"""Unit tests for the historical fetch dispatch in OratsClient.

Verifies Bug-A fix: when trade_date is provided, fetch() routes to the
historical mirror endpoint (datav2/hist/<endpoint>) instead of the live
snapshot endpoint (datav2/<endpoint>).  When trade_date is None, the live
path is unchanged.

No live network calls — httpx.MockTransport is used throughout.
"""

from __future__ import annotations

from typing import Any

import httpx

from optionsr.signals.S_IV.client import (
    _HIST_PREFIX,
    ORATS_BASE_URL,
    NullSnapshotter,
    OratsClient,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_SAMPLE_SUMMARIES_RESPONSE: dict[str, Any] = {
    "data": [
        {
            "ticker": "SPY",
            "tradeDate": "2024-07-15",
            "dlt25Iv30d": 0.10485,
            "dlt75Iv30d": 0.12285,
            "iv30d": 0.1084,
        }
    ]
}

_SAMPLE_LIVE_RESPONSE: dict[str, Any] = {
    "data": [
        {
            "ticker": "SPY",
            "tradeDate": "2026-05-24",
            "dlt25Iv30d": 0.1295,
            "dlt75Iv30d": 0.1692,
            "iv30d": 0.1350,
        }
    ]
}


class _CapturingTransport(httpx.BaseTransport):
    """Records every request for later inspection; returns a fixed response."""

    def __init__(self, response_body: dict[str, Any]) -> None:
        self.requests: list[httpx.Request] = []
        self._body = response_body

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(
            200,
            json=self._body,
            request=request,
        )


def _make_client(transport: httpx.BaseTransport) -> OratsClient:
    """Build an OratsClient whose underlying httpx transport is replaced."""
    client = OratsClient.__new__(OratsClient)
    client.token = "test-token"
    client.base_url = ORATS_BASE_URL
    client.cache = None
    client.snapshotter = NullSnapshotter()
    client.timeout = 10.0
    client._http = httpx.Client(
        base_url=ORATS_BASE_URL,
        transport=transport,
        headers={"Accept": "application/json"},
    )
    return client


# ---------------------------------------------------------------------------
# Bug-A tests: URL routing
# ---------------------------------------------------------------------------


def test_live_path_hits_snapshot_endpoint() -> None:
    """trade_date=None routes to datav2/summaries (live snapshot)."""
    transport = _CapturingTransport(_SAMPLE_LIVE_RESPONSE)
    client = _make_client(transport)

    client.fetch("summaries", ticker="SPY", trade_date=None)

    assert len(transport.requests) == 1
    req = transport.requests[0]
    # Path must be /datav2/summaries — no hist/ prefix
    assert req.url.path == "/datav2/summaries", f"Unexpected path: {req.url.path}"
    # No tradeDate param on live path
    assert "tradeDate" not in dict(
        req.url.params
    ), f"tradeDate should be absent on live fetch; params={dict(req.url.params)}"


def test_historical_path_hits_hist_endpoint() -> None:
    """trade_date=date(...) routes to datav2/hist/summaries."""
    transport = _CapturingTransport(_SAMPLE_SUMMARIES_RESPONSE)
    client = _make_client(transport)

    client.fetch("summaries", ticker="SPY", trade_date="2024-07-15")

    assert len(transport.requests) == 1
    req = transport.requests[0]
    # Path must be /datav2/hist/summaries
    assert req.url.path == f"/datav2/{_HIST_PREFIX}/summaries", f"Unexpected path: {req.url.path}"
    # tradeDate param must be present
    params = dict(req.url.params)
    assert (
        params.get("tradeDate") == "2024-07-15"
    ), f"Expected tradeDate=2024-07-15; got params={params}"


def test_hist_hv_not_double_prefixed() -> None:
    """hist/hv with trade_date must NOT become hist/hist/hv."""
    transport = _CapturingTransport({"data": []})
    client = _make_client(transport)

    client.fetch("hist/hv", ticker="SPY", trade_date="2024-07-15")

    assert len(transport.requests) == 1
    req = transport.requests[0]
    # Should be /datav2/hist/hv, not /datav2/hist/hist/hv
    assert req.url.path == "/datav2/hist/hv", f"Double-prefix detected: {req.url.path}"


def test_hist_hv_no_trade_date_is_unchanged() -> None:
    """hist/hv with trade_date=None hits /datav2/hist/hv (no extra prefix)."""
    transport = _CapturingTransport({"data": []})
    client = _make_client(transport)

    client.fetch("hist/hv", ticker="SPY", trade_date=None)

    req = transport.requests[0]
    assert req.url.path == "/datav2/hist/hv", f"Unexpected path for live hist/hv: {req.url.path}"


# ---------------------------------------------------------------------------
# Bug-A tests: response parsing is identical on both paths
# ---------------------------------------------------------------------------


def test_historical_response_parsed_identically_to_live() -> None:
    """Both live and historical fetch() return the same dict structure."""
    live_transport = _CapturingTransport(_SAMPLE_LIVE_RESPONSE)
    hist_transport = _CapturingTransport(_SAMPLE_SUMMARIES_RESPONSE)

    live_client = _make_client(live_transport)
    hist_client = _make_client(hist_transport)

    live_result = live_client.fetch("summaries", ticker="SPY", trade_date=None)
    hist_result = hist_client.fetch("summaries", ticker="SPY", trade_date="2024-07-15")

    # Both must return a dict with a "data" list
    assert "data" in live_result
    assert "data" in hist_result
    assert isinstance(live_result["data"], list)
    assert isinstance(hist_result["data"], list)
    assert len(live_result["data"]) > 0
    assert len(hist_result["data"]) > 0

    # Both rows must expose the same keys
    live_row = live_result["data"][0]
    hist_row = hist_result["data"][0]
    assert set(live_row.keys()) == set(
        hist_row.keys()
    ), f"Key mismatch: live={set(live_row.keys())} hist={set(hist_row.keys())}"


def test_cache_key_includes_trade_date() -> None:
    """Cache key for a historical fetch differs from the live fetch."""
    from optionsr.signals.S_IV.client import OratsClient as _OC

    live_key = _OC._cache_key("summaries", "SPY", None, None)
    hist_key = _OC._cache_key("summaries", "SPY", "2024-07-15", None)
    assert live_key != hist_key, "Live and historical cache keys must differ"
    assert "2024-07-15" in hist_key
