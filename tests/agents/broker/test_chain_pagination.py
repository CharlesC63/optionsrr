"""G9 first-contact fix (ROUTE DAY 2026-08-13): option-chain fetch must paginate.

Alpaca's ``/v1beta1/options/snapshots/{symbol}`` returns symbol-sorted pages
(calls sort before puts: ``C`` < ``P``) with a ``next_page_token``. The
first-page-only fetch therefore returned ZERO puts for any liquid expiry —
staging failed loud ("chain has 0 P strike(s)") and the route path's
arrival-quote snapshot would have failed the same way. Discovered live on
route morning by the operator's chain-mode staging attempt; the diagnostic
curl showed page one all-calls with a token. These tests drive the REAL
``_AlpacaHttpxGateway`` through a mocked httpx transport.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import httpx
import pytest

from optionsr.agents.broker.alpaca_adapter import _AlpacaHttpxGateway
from optionsr.agents.broker.config import AlpacaCredentials


def _creds() -> AlpacaCredentials:
    return AlpacaCredentials(env="paper", api_key="k", api_secret="s")


def _snapshot_page(symbols: list[str], token: str | None) -> dict[str, Any]:
    return {
        "snapshots": {s: {"latestQuote": {"ap": 1.0, "bp": 0.9}} for s in symbols},
        "next_page_token": token,
    }


def _paged_transport(
    pages: list[dict[str, Any]], seen: list[dict[str, str]]
) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        params = dict(request.url.params)
        seen.append(params)
        token = params.get("page_token")
        if token is None:
            body = pages[0]
        else:
            body = pages[int(token)]
        return httpx.Response(200, content=json.dumps(body))

    return httpx.MockTransport(handler)


def _gateway_with(monkeypatch: pytest.MonkeyPatch, transport: httpx.MockTransport) -> _AlpacaHttpxGateway:
    real_client = httpx.AsyncClient

    def client_factory(**kwargs: Any) -> httpx.AsyncClient:
        kwargs.pop("transport", None)
        return real_client(
            transport=transport, base_url=kwargs.get("base_url", ""), headers=kwargs.get("headers")
        )

    monkeypatch.setattr(httpx, "AsyncClient", client_factory)
    return _AlpacaHttpxGateway(_creds())


async def _fetch(gw: _AlpacaHttpxGateway) -> list[dict[str, Any]]:
    return await gw.get_option_chain("SPY", date(2026, 9, 11))


def test_chain_fetch_follows_next_page_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """Calls-only page 1 + puts on page 2: BOTH must come back (the route-day bug)."""
    import asyncio

    calls = [f"SPY260911C{500000 + i * 5000:08d}" for i in range(3)]
    puts = [f"SPY260911P{700000 + i * 5000:08d}" for i in range(3)]
    pages = [
        _snapshot_page(calls, "1"),
        _snapshot_page(puts, None),
    ]
    seen: list[dict[str, str]] = []
    gw = _gateway_with(monkeypatch, _paged_transport(pages, seen))
    chain = asyncio.run(_fetch(gw))
    symbols = {e["symbol"] for e in chain}
    assert symbols == set(calls) | set(puts)  # puts MUST survive pagination
    assert len(seen) == 2
    assert seen[1].get("page_token") == "1"  # second request carried the token
    # both requests keep the expiry filter + a large page limit
    for params in seen:
        assert params["expiration_date_gte"] == "2026-09-11"
        assert params["expiration_date_lte"] == "2026-09-11"
        assert params.get("limit") == "1000"


def test_chain_fetch_single_page_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio

    pages = [_snapshot_page(["SPY260911P00722000"], None)]
    seen: list[dict[str, str]] = []
    gw = _gateway_with(monkeypatch, _paged_transport(pages, seen))
    chain = asyncio.run(_fetch(gw))
    assert [e["symbol"] for e in chain] == ["SPY260911P00722000"]
    assert len(seen) == 1


def test_chain_fetch_runaway_pagination_fails_loud(monkeypatch: pytest.MonkeyPatch) -> None:
    """A token that never terminates must raise, not loop forever."""
    import asyncio

    from optionsr.agents.broker.errors import BrokerError

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=json.dumps(_snapshot_page(["SPY260911C00500000"], "again")),
        )

    gw = _gateway_with(monkeypatch, httpx.MockTransport(handler))
    with pytest.raises(BrokerError):
        asyncio.run(_fetch(gw))
