"""Hermetic tests for the tastytrade adapter (LOCK-028).

No network, no SDK: a fake gateway is injected. The load-bearing test is that a
prod ``place_order`` / ``cancel_order`` raises ``LiveTradingNotEnabled`` and never
reaches the gateway -- there is no live-order path.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from optionsr.agents.broker import (
    BrokerError,
    LiveTradingNotEnabled,
    TastytradeAdapter,
    TastytradeCredentials,
)
from optionsr.contracts import AccountEvent, BrokerAdapter, OrderLeg, OrderResult, OrderSpec, Quote
from optionsr.lib.activity_log import read_activity

_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")


class FakeGateway:
    """Records calls; returns canned contract objects. No network, no SDK."""

    def __init__(self) -> None:
        self.submit_calls: list[tuple[str, OrderSpec, bool]] = []
        self.cancel_calls: list[tuple[str, str]] = []
        self.quotes: list[Quote] = [
            Quote(
                symbol=".SPXW250620P5000",
                bid=Decimal("1.10"),
                ask=Decimal("1.20"),
                bid_size=Decimal("5"),
                ask_size=Decimal("7"),
                as_of=datetime(2026, 6, 8, 14, 30, tzinfo=UTC),
            )
        ]
        self.events: list[AccountEvent] = [
            AccountEvent(
                account="5WX01234",
                event_type="order",
                as_of=datetime(2026, 6, 8, 14, 30, tzinfo=UTC),
                payload={"order_id": "ORD-1"},
            )
        ]

    async def get_account_numbers(self) -> list[str]:
        return ["5WX01234"]

    async def get_balances(self, account: str) -> dict[str, object]:
        return {"cash-balance": "1000.00"}

    async def get_positions(self, account: str) -> list[dict[str, object]]:
        return [{"symbol": "SPXW  250620P05000000", "quantity": 1}]

    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, object]]:
        return [{"strike": 5000, "call": "X", "put": "Y"}]

    async def submit_order(self, account: str, order: OrderSpec, *, dry_run: bool) -> OrderResult:
        self.submit_calls.append((account, order, dry_run))
        return OrderResult(
            order_id="ORD-1",
            status="live",
            submitted_at=datetime(2026, 6, 8, 14, 30, tzinfo=UTC),
        )

    async def cancel_order(self, account: str, order_id: str) -> None:
        self.cancel_calls.append((account, order_id))

    async def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        for q in self.quotes:
            yield q

    async def stream_account(self, account: str) -> AsyncIterator[AccountEvent]:
        for e in self.events:
            yield e


def _fixed_cid(prefix: str) -> str:
    return f"{prefix}-fixed"


def _vertical() -> OrderSpec:
    return OrderSpec(
        legs=[
            OrderLeg(occ_symbol="SPXW  250620P05000000", action="SELL_TO_OPEN", quantity=1),
            OrderLeg(occ_symbol="SPXW  250620P04900000", action="BUY_TO_OPEN", quantity=1),
        ],
        limit_price=Decimal("0.40"),
    )


def _adapter(env: str, gw: FakeGateway, tmp: Path) -> TastytradeAdapter:
    return TastytradeAdapter(env, gateway=gw, activity_root=tmp, cid_factory=_fixed_cid)  # type: ignore[arg-type]


# --- the load-bearing safety tests ----------------------------------------


async def test_prod_place_order_raises_and_never_calls_gateway(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("prod", gw, tmp_path)
    with pytest.raises(LiveTradingNotEnabled) as exc:
        await adapter.place_order("5WX01234", _vertical())
    assert "LOCK-028" in str(exc.value)
    assert "bypass" in str(exc.value).lower()
    assert gw.submit_calls == []  # the gateway was never reached


async def test_prod_cancel_order_raises_and_never_calls_gateway(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("prod", gw, tmp_path)
    with pytest.raises(LiveTradingNotEnabled):
        await adapter.cancel_order("5WX01234", "ORD-1")
    assert gw.cancel_calls == []


async def test_prod_block_is_logged(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("prod", gw, tmp_path)
    with pytest.raises(LiveTradingNotEnabled):
        await adapter.place_order("5WX01234", _vertical())
    events = {r["event"] for r in read_activity("broker", _TODAY, activity_root=tmp_path)}
    assert "broker.live_blocked" in events
    assert "broker.order_submit" not in events  # never logged a submit


async def test_no_bypass_via_constructor_or_env(tmp_path: Path, monkeypatch) -> None:
    """There is no flag/arg/env that flips prod into accepting orders."""
    monkeypatch.setenv("TT_ENV", "cert")
    monkeypatch.setenv("ALLOW_LIVE", "1")  # nonexistent knob; must have no effect
    gw = FakeGateway()
    adapter = TastytradeAdapter("prod", gateway=gw, activity_root=tmp_path)
    with pytest.raises(LiveTradingNotEnabled):
        await adapter.place_order("5WX01234", _vertical())
    assert gw.submit_calls == []


# --- cert happy path + logging --------------------------------------------


async def test_cert_place_order_submits_and_threads_correlation_id(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("cert", gw, tmp_path)
    result = await adapter.place_order("5WX01234", _vertical())
    assert result.order_id == "ORD-1"
    assert result.status == "live"
    # gateway was called with a real (non-dry-run) submit
    assert len(gw.submit_calls) == 1
    assert gw.submit_calls[0][2] is False
    # submit + ack are logged under one correlation id
    recs = [r for r in read_activity("broker", _TODAY, activity_root=tmp_path)]
    by_event = {r["event"]: r for r in recs}
    assert "broker.order_submit" in by_event
    assert "broker.order_ack" in by_event
    assert by_event["broker.order_submit"]["correlation_id"] == "ord-fixed"
    assert by_event["broker.order_ack"]["correlation_id"] == "ord-fixed"


async def test_cert_cancel_order_succeeds(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("cert", gw, tmp_path)
    await adapter.cancel_order("5WX01234", "ORD-1")
    assert gw.cancel_calls == [("5WX01234", "ORD-1")]


async def test_reads_allowed_in_prod(tmp_path: Path) -> None:
    """Read/stream surface is allowed in prod (read-only); only orders are gated."""
    gw = FakeGateway()
    adapter = _adapter("prod", gw, tmp_path)
    assert await adapter.get_accounts() == ["5WX01234"]
    assert await adapter.get_balances("5WX01234") == {"cash-balance": "1000.00"}
    positions = await adapter.get_positions("5WX01234")
    assert positions[0]["quantity"] == 1
    chain = await adapter.get_option_chain("SPX", date(2025, 6, 20))
    assert chain[0]["strike"] == 5000


async def test_stream_quotes_and_account(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("cert", gw, tmp_path)
    quotes = [q async for q in adapter.stream_quotes([".SPXW250620P5000"])]
    assert quotes[0].symbol == ".SPXW250620P5000"
    events = [e async for e in adapter.stream_account("5WX01234")]
    assert events[0].event_type == "order"


# --- contract conformance + construction guards ----------------------------


def test_adapter_conforms_to_broker_adapter_protocol() -> None:
    assert issubclass(TastytradeAdapter, BrokerAdapter)


def test_constructor_rejects_bad_env(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        TastytradeAdapter("paper", gateway=FakeGateway(), activity_root=tmp_path)  # type: ignore[arg-type]


def test_constructor_rejects_credential_env_mismatch(tmp_path: Path) -> None:
    """A cert adapter can never be built on prod credentials (live session)."""
    prod_creds = TastytradeCredentials(
        env="prod", client_id="i", client_secret="s", refresh_token="r"
    )
    with pytest.raises(BrokerError):
        TastytradeAdapter("cert", credentials=prod_creds, activity_root=tmp_path)


def test_from_env_defaults_to_cert(tmp_path: Path) -> None:
    environ = {
        "TT_CERT_CLIENT_ID": "id",
        "TT_CERT_CLIENT_SECRET": "secret",
        "TT_CERT_REFRESH_TOKEN": "refresh",
    }
    adapter = TastytradeAdapter.from_env(environ=environ, activity_root=tmp_path)
    assert adapter._env == "cert"
