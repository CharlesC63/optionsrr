"""Hermetic tests for the Alpaca paper adapter (LOCK-029 amendment-1).

No network, no SDK: a fake gateway is injected. The load-bearing tests are that
(1) a non-paper ``place_order`` / ``cancel_order`` raises ``LiveTradingNotEnabled``
and never reaches the gateway, and (2) cash-settled index options are rejected
before any network call. There is no live Alpaca order path.
"""

from __future__ import annotations

import asyncio
import traceback
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from optionsr.agents.broker import (
    AlpacaAdapter,
    AlpacaCredentials,
    BrokerError,
    LiveTradingNotEnabled,
)
from optionsr.agents.broker.alpaca_adapter import (
    _account_event_from_msg,
    _build_order_payload,
    _map_alpaca_status,
    _quote_from_msg,
    _type_from_event,
)
from optionsr.agents.broker.symbology import is_occ21, occ21_to_alpaca, occ_symbol, parse_occ
from optionsr.contracts import (
    AccountEvent,
    BrokerAdapter,
    OrderLeg,
    OrderResult,
    OrderSpec,
    Quote,
)
from optionsr.lib.activity_log import read_activity

_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")

# OCC-21 option symbols (root space-padded to 6 chars).
_AAPL_C150 = occ_symbol("AAPL", date(2025, 1, 17), "C", 150)  # "AAPL  250117C00150000"
_AAPL_C155 = occ_symbol("AAPL", date(2025, 1, 17), "C", 155)
_AAPL_C160 = occ_symbol("AAPL", date(2025, 1, 17), "C", 160)
_AAPL_C165 = occ_symbol("AAPL", date(2025, 1, 17), "C", 165)
_AAPL_P145 = occ_symbol("AAPL", date(2025, 1, 17), "P", 145)
_AAPL_P140 = occ_symbol("AAPL", date(2025, 1, 17), "P", 140)
_SPXW_P5000 = occ_symbol("SPXW", date(2025, 6, 20), "P", 5000)
_NDX_P20000 = occ_symbol("NDX", date(2025, 6, 20), "P", 20000)
_RUT_P2000 = occ_symbol("RUT", date(2025, 6, 20), "P", 2000)

_PAPER_CREDS = AlpacaCredentials(env="paper", api_key="k", api_secret="s")


class FakeGateway:
    """Records calls; returns canned contract objects. No network, no SDK."""

    def __init__(self) -> None:
        self.submit_calls: list[tuple[str, OrderSpec, bool]] = []
        self.cancel_calls: list[tuple[str, str]] = []
        self.get_order_calls: list[tuple[str, str]] = []
        self.order_body: dict[str, object] = {
            "id": "ORD-1",
            "status": "canceled",  # raw venue vocabulary
            "filled_at": "2026-06-21T14:31:00Z",
            "legs": [{"symbol": "AAPL250117C00150000", "filled_avg_price": "1.10"}],
        }
        self.quotes: list[Quote] = [
            Quote(
                symbol="AAPL",
                bid=Decimal("150.10"),
                ask=Decimal("150.20"),
                bid_size=Decimal("3"),
                ask_size=Decimal("4"),
                as_of=datetime(2026, 6, 21, 14, 30, tzinfo=UTC),
            )
        ]
        self.events: list[AccountEvent] = [
            AccountEvent(
                account="PA123",
                event_type="fill",
                as_of=datetime(2026, 6, 21, 14, 30, tzinfo=UTC),
                payload={"order_id": "ORD-1"},
            )
        ]

    async def get_account_numbers(self) -> list[str]:
        return ["PA123"]

    async def get_balances(self, account: str) -> dict[str, object]:
        return {"cash": "100000.00"}

    async def get_positions(self, account: str) -> list[dict[str, object]]:
        return [{"symbol": "AAPL", "qty": 1}]

    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, object]]:
        return [{"symbol": "AAPL250117C00150000", "strike": 150}]

    async def submit_order(self, account: str, order: OrderSpec, *, dry_run: bool) -> OrderResult:
        self.submit_calls.append((account, order, dry_run))
        return OrderResult(
            order_id="ORD-1",
            status="received",
            submitted_at=datetime(2026, 6, 21, 14, 30, tzinfo=UTC),
        )

    async def cancel_order(self, account: str, order_id: str) -> None:
        self.cancel_calls.append((account, order_id))

    async def get_order(self, account: str, order_id: str) -> dict[str, object]:
        self.get_order_calls.append((account, order_id))
        return dict(self.order_body)

    async def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        for q in self.quotes:
            yield q

    async def stream_account(self, account: str) -> AsyncIterator[AccountEvent]:
        for e in self.events:
            yield e


class BlockingGateway(FakeGateway):
    """Yields one item per stream then blocks forever; records cleanup."""

    def __init__(self) -> None:
        super().__init__()
        self.quotes_closed = False
        self.account_closed = False

    async def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        try:
            yield self.quotes[0]
            await asyncio.Event().wait()
        finally:
            self.quotes_closed = True

    async def stream_account(self, account: str) -> AsyncIterator[AccountEvent]:
        try:
            yield self.events[0]
            await asyncio.Event().wait()
        finally:
            self.account_closed = True


def _fixed_cid(prefix: str) -> str:
    return f"{prefix}-fixed"


def _adapter(env: str, gw: FakeGateway, tmp: Path) -> AlpacaAdapter:
    return AlpacaAdapter(
        env,  # type: ignore[arg-type]
        gateway=gw,
        credentials=_PAPER_CREDS,
        activity_root=tmp,
        cid_factory=_fixed_cid,
    )


def _single_equity() -> OrderSpec:
    return OrderSpec(
        legs=[OrderLeg(occ_symbol="AAPL", action="BUY_TO_OPEN", quantity=1)],
        limit_price=Decimal("-150.00"),
    )


def _call_debit_spread() -> OrderSpec:
    return OrderSpec(
        legs=[
            OrderLeg(occ_symbol=_AAPL_C150, action="BUY_TO_OPEN", quantity=1),
            OrderLeg(occ_symbol=_AAPL_C155, action="SELL_TO_OPEN", quantity=1),
        ],
        limit_price=Decimal("-1.50"),
    )


def _iron_condor() -> OrderSpec:
    return OrderSpec(
        legs=[
            OrderLeg(occ_symbol=_AAPL_P145, action="SELL_TO_OPEN", quantity=1),
            OrderLeg(occ_symbol=_AAPL_P140, action="BUY_TO_OPEN", quantity=1),
            OrderLeg(occ_symbol=_AAPL_C160, action="SELL_TO_OPEN", quantity=1),
            OrderLeg(occ_symbol=_AAPL_C165, action="BUY_TO_OPEN", quantity=1),
        ],
        limit_price=Decimal("0.90"),  # net credit
    )


# --- Protocol conformance --------------------------------------------------


def test_adapter_conforms_to_broker_adapter_protocol() -> None:
    assert issubclass(AlpacaAdapter, BrokerAdapter)


def test_instance_is_broker_adapter() -> None:
    adapter = AlpacaAdapter("paper", credentials=_PAPER_CREDS)
    assert isinstance(adapter, BrokerAdapter)


def test_all_eight_methods_present() -> None:
    for name in (
        "get_accounts",
        "get_balances",
        "get_positions",
        "get_option_chain",
        "place_order",
        "cancel_order",
        "stream_quotes",
        "stream_account",
    ):
        assert callable(getattr(AlpacaAdapter, name)), name


# --- paper-only enforcement (load-bearing) ---------------------------------


@pytest.mark.parametrize("bad_env", ["cert", "prod"])
def test_constructor_rejects_non_paper_env(bad_env: str) -> None:
    with pytest.raises(ValueError):
        AlpacaAdapter(bad_env, credentials=_PAPER_CREDS)  # type: ignore[arg-type]


def test_constructor_rejects_credential_env_mismatch() -> None:
    cert_creds = AlpacaCredentials(env="cert", api_key="k", api_secret="s")  # type: ignore[arg-type]
    with pytest.raises(BrokerError):
        AlpacaAdapter("paper", credentials=cert_creds)


async def test_place_order_blocks_when_env_mutated_to_prod(tmp_path: Path) -> None:
    """The assertion is at call-site, not just ctor-time (object.__setattr__ shim)."""
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    object.__setattr__(adapter, "_env", "prod")
    with pytest.raises(LiveTradingNotEnabled):
        await adapter.place_order("PA123", _single_equity())
    assert gw.submit_calls == []  # the gateway was never reached


async def test_cancel_order_blocks_when_env_mutated_to_prod(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    object.__setattr__(adapter, "_env", "prod")
    with pytest.raises(LiveTradingNotEnabled):
        await adapter.cancel_order("PA123", "ORD-1")
    assert gw.cancel_calls == []


async def test_blocked_order_is_logged(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    object.__setattr__(adapter, "_env", "prod")
    with pytest.raises(LiveTradingNotEnabled):
        await adapter.place_order("PA123", _single_equity())
    events = {r["event"] for r in read_activity("broker", _TODAY, activity_root=tmp_path)}
    assert "broker.live_blocked" in events
    assert "broker.order_submit" not in events


async def test_no_bypass_via_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Narrow regression guard: no env-var knob exists that re-enables ordering.

    The load-bearing call-site guarantee is carried by the object.__setattr__
    tests above; this asserts that a plausibly-named bypass var (read nowhere)
    cannot flip a mutated-to-prod adapter back into accepting orders.
    """
    monkeypatch.setenv("ALLOW_LIVE", "1")  # nonexistent knob; must have no effect
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    object.__setattr__(adapter, "_env", "prod")
    with pytest.raises(LiveTradingNotEnabled):
        await adapter.place_order("PA123", _single_equity())
    assert gw.submit_calls == []


# --- paper happy path + logging --------------------------------------------


async def test_paper_place_order_submits_and_threads_correlation_id(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    result = await adapter.place_order("PA123", _single_equity())
    assert result.order_id == "ORD-1"
    assert result.status == "received"
    assert len(gw.submit_calls) == 1
    assert gw.submit_calls[0][2] is False  # not a dry run
    by_event = {r["event"]: r for r in read_activity("broker", _TODAY, activity_root=tmp_path)}
    assert "broker.order_submit" in by_event
    assert "broker.order_ack" in by_event
    assert by_event["broker.order_submit"]["correlation_id"] == "ord-fixed"
    assert by_event["broker.order_ack"]["correlation_id"] == "ord-fixed"


async def test_paper_cancel_order_succeeds(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    await adapter.cancel_order("PA123", "ORD-1")
    assert gw.cancel_calls == [("PA123", "ORD-1")]


async def test_read_surface(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    assert await adapter.get_accounts() == ["PA123"]
    assert await adapter.get_balances("PA123") == {"cash": "100000.00"}
    positions = await adapter.get_positions("PA123")
    assert positions[0]["qty"] == 1
    chain = await adapter.get_option_chain("AAPL", date(2025, 1, 17))
    assert chain[0]["strike"] == 150


async def test_get_order_normalizes_status_and_passes_body_through(tmp_path: Path) -> None:
    """Reconcile-pass surface: venue status -> contract vocabulary, rest verbatim."""
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    body = await adapter.get_order("PA123", "ORD-1")
    assert gw.get_order_calls == [("PA123", "ORD-1")]
    assert body["status"] == "cancelled"  # venue "canceled" -> contract form
    assert body["legs"] == gw.order_body["legs"]  # everything else verbatim
    assert body["filled_at"] == gw.order_body["filled_at"]


async def test_get_order_unmapped_status_raises(tmp_path: Path) -> None:
    gw = FakeGateway()
    gw.order_body["status"] = "teleported"
    adapter = _adapter("paper", gw, tmp_path)
    with pytest.raises(BrokerError, match="unmapped Alpaca order status"):
        await adapter.get_order("PA123", "ORD-1")


# --- order translation -----------------------------------------------------


def test_single_leg_equity_payload() -> None:
    payload = _build_order_payload(_single_equity())
    assert payload == {
        "symbol": "AAPL",
        "qty": 1,
        "side": "buy",
        "type": "limit",
        "limit_price": "150.00",  # sign flip: -150.00 (debit) -> positive
        "time_in_force": "day",
        "order_class": "simple",
    }


def test_two_leg_vertical_payload_mleg_and_sign_flip() -> None:
    payload = _build_order_payload(_call_debit_spread())
    assert payload["order_class"] == "mleg"
    assert payload["limit_price"] == "1.50"  # -1.50 debit -> positive net
    assert payload["qty"] == 1
    legs = payload["legs"]
    assert len(legs) == 2
    assert legs[0] == {
        "symbol": "AAPL250117C00150000",  # OCC-21 -> Alpaca-compact (root unpadded)
        "ratio_qty": 1,
        "side": "buy",
        "position_intent": "buy_to_open",
    }
    assert legs[1] == {
        "symbol": "AAPL250117C00155000",
        "ratio_qty": 1,
        "side": "sell",
        "position_intent": "sell_to_open",
    }


def test_four_leg_iron_condor_payload() -> None:
    payload = _build_order_payload(_iron_condor())
    assert payload["order_class"] == "mleg"
    assert len(payload["legs"]) == 4
    assert payload["limit_price"] == "0.90"  # credit: abs() no-op on a positive net
    intents = [leg["position_intent"] for leg in payload["legs"]]
    assert intents == ["sell_to_open", "buy_to_open", "sell_to_open", "buy_to_open"]


def test_mleg_ratio_qty_with_non_unit_quantities() -> None:
    # 2x1 ratio: gcd(2,1)=1 -> package qty 1, per-leg ratio_qty [2, 1]
    ratio = OrderSpec(
        legs=[
            OrderLeg(occ_symbol=_AAPL_C150, action="BUY_TO_OPEN", quantity=2),
            OrderLeg(occ_symbol=_AAPL_C155, action="SELL_TO_OPEN", quantity=1),
        ],
        limit_price=Decimal("-2.00"),
    )
    payload = _build_order_payload(ratio)
    assert payload["qty"] == 1
    assert [leg["ratio_qty"] for leg in payload["legs"]] == [2, 1]

    # 2+2 balanced: gcd(2,2)=2 -> package qty 2, per-leg ratio_qty [1, 1]
    balanced = OrderSpec(
        legs=[
            OrderLeg(occ_symbol=_AAPL_C150, action="BUY_TO_OPEN", quantity=2),
            OrderLeg(occ_symbol=_AAPL_C155, action="SELL_TO_OPEN", quantity=2),
        ],
        limit_price=Decimal("-2.00"),
    )
    payload2 = _build_order_payload(balanced)
    assert payload2["qty"] == 2
    assert [leg["ratio_qty"] for leg in payload2["legs"]] == [1, 1]


@pytest.mark.parametrize("sym", [_SPXW_P5000, _NDX_P20000, _RUT_P2000])
def test_index_options_rejected_in_payload(sym: str) -> None:
    order = OrderSpec(
        legs=[OrderLeg(occ_symbol=sym, action="BUY_TO_OPEN", quantity=1)],
        limit_price=Decimal("-1.00"),
    )
    with pytest.raises(BrokerError, match="route to tastytrade"):
        _build_order_payload(order)


async def test_index_option_rejected_before_network_call(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    order = OrderSpec(
        legs=[OrderLeg(occ_symbol=_SPXW_P5000, action="BUY_TO_OPEN", quantity=1)],
        limit_price=Decimal("-1.00"),
    )
    with pytest.raises(BrokerError, match="route to tastytrade"):
        await adapter.place_order("PA123", order)
    assert gw.submit_calls == []  # never reached the gateway
    events = {r["event"] for r in read_activity("broker", _TODAY, activity_root=tmp_path)}
    assert "broker.order_rejected_route" in events
    assert "broker.order_submit" not in events


# --- status mapping --------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("new", "received"),
        ("accepted", "received"),
        ("pending_new", "received"),
        ("accepted_for_bidding", "received"),
        ("partially_filled", "live"),
        ("done_for_day", "live"),
        ("replaced", "live"),
        ("filled", "filled"),
        ("canceled", "cancelled"),
        ("expired", "cancelled"),
        ("pending_cancel", "cancelled"),
        ("rejected", "rejected"),
        ("suspended", "rejected"),
        ("NEW", "received"),  # case-insensitive
    ],
)
def test_status_mapping(raw: str, expected: str) -> None:
    assert _map_alpaca_status(raw) == expected


def test_unknown_status_raises() -> None:
    with pytest.raises(BrokerError, match="unmapped Alpaca order status"):
        _map_alpaca_status("teleported")


# --- streaming -------------------------------------------------------------


def test_quote_from_msg() -> None:
    msg = {
        "T": "q",
        "S": "AAPL",
        "bp": 150.10,
        "ap": 150.20,
        "bs": 3,
        "as": 4,
        "t": "2026-06-21T14:30:00.123456789Z",  # nanoseconds clipped to micros
    }
    q = _quote_from_msg(msg)
    assert q.symbol == "AAPL"
    assert q.bid == Decimal("150.10")
    assert q.ask == Decimal("150.20")
    assert q.bid_size == Decimal("3")
    assert q.ask_size == Decimal("4")
    assert q.as_of == datetime(2026, 6, 21, 14, 30, 0, 123456, tzinfo=UTC)


async def test_stream_quotes_yields_quotes(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    quotes = [q async for q in adapter.stream_quotes(["AAPL"])]
    assert quotes[0].symbol == "AAPL"
    assert quotes[0].bid == Decimal("150.10")


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        ("new", "order"),
        ("fill", "fill"),
        ("partial_fill", "fill"),
        ("canceled", "order"),
        ("rejected", "order"),
        ("replaced", "status"),  # unmodeled -> safe default, never crashes the stream
    ],
)
def test_type_from_event(event: str, expected: str) -> None:
    assert _type_from_event(event) == expected


def test_account_event_from_trade_update() -> None:
    msg = {
        "stream": "trade_updates",
        "data": {"event": "fill", "timestamp": "2026-06-21T14:30:00Z", "order": {"id": "ORD-1"}},
    }
    ev = _account_event_from_msg("PA123", msg, received_at=datetime(2026, 1, 1, tzinfo=UTC))
    assert ev is not None
    assert ev.event_type == "fill"
    assert ev.account == "PA123"
    assert ev.as_of == datetime(2026, 6, 21, 14, 30, tzinfo=UTC)  # message ts, not received_at
    assert ev.payload["order"]["id"] == "ORD-1"


def test_account_event_from_account_update() -> None:
    msg = {"stream": "account_updates", "data": {"cash": "100000"}}
    received = datetime(2026, 6, 21, 14, 30, tzinfo=UTC)
    ev = _account_event_from_msg("PA123", msg, received_at=received)
    assert ev is not None
    assert ev.event_type == "balance"
    assert ev.as_of == received


def test_account_event_unknown_stream_is_skipped() -> None:
    ev = _account_event_from_msg(
        "PA123", {"stream": "listening"}, received_at=datetime(2026, 1, 1, tzinfo=UTC)
    )
    assert ev is None


async def test_stream_account_yields_events(tmp_path: Path) -> None:
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    events = [e async for e in adapter.stream_account("PA123")]
    assert events[0].event_type == "fill"


async def test_stream_quotes_graceful_cancel(tmp_path: Path) -> None:
    gw = BlockingGateway()
    adapter = _adapter("paper", gw, tmp_path)
    seen: list[Quote] = []

    async def consume() -> None:
        async for q in adapter.stream_quotes(["AAPL"]):
            seen.append(q)

    task = asyncio.create_task(consume())
    for _ in range(10):  # let it yield the first quote and block on the Event
        await asyncio.sleep(0)
    assert len(seen) == 1
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert gw.quotes_closed is True  # cleanup ran; no orphaned generator


async def test_stream_account_graceful_cancel(tmp_path: Path) -> None:
    gw = BlockingGateway()
    adapter = _adapter("paper", gw, tmp_path)
    seen: list[AccountEvent] = []

    async def consume() -> None:
        async for e in adapter.stream_account("PA123"):
            seen.append(e)

    task = asyncio.create_task(consume())
    for _ in range(10):
        await asyncio.sleep(0)
    assert len(seen) == 1
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert gw.account_closed is True


# --- credential hygiene ----------------------------------------------------


async def test_gateway_traceback_does_not_leak_credentials(tmp_path: Path) -> None:
    creds = AlpacaCredentials(env="paper", api_key="SECRET_KEY_X", api_secret="SECRET_SECRET_Y")

    class RaisingGateway(FakeGateway):
        async def submit_order(
            self, account: str, order: OrderSpec, *, dry_run: bool
        ) -> OrderResult:
            # Interpolating the creds object exercises the redacting __repr__.
            raise BrokerError(f"connect failed for {creds}")

    adapter = AlpacaAdapter(
        "paper",
        gateway=RaisingGateway(),
        credentials=creds,
        activity_root=tmp_path,
        cid_factory=_fixed_cid,
    )
    with pytest.raises(BrokerError):
        try:
            await adapter.place_order("PA123", _single_equity())
        except BrokerError:
            tb = traceback.format_exc()
            assert "SECRET_KEY_X" not in tb
            assert "SECRET_SECRET_Y" not in tb
            assert "<redacted>" in tb
            raise


async def test_gateway_error_is_logged_without_secrets(tmp_path: Path) -> None:
    creds = AlpacaCredentials(env="paper", api_key="LEAKY_KEY_Z", api_secret="LEAKY_SECRET_W")

    class RaisingGateway(FakeGateway):
        async def submit_order(
            self, account: str, order: OrderSpec, *, dry_run: bool
        ) -> OrderResult:
            raise BrokerError(f"boom {creds}")

    adapter = AlpacaAdapter(
        "paper",
        gateway=RaisingGateway(),
        credentials=creds,
        activity_root=tmp_path,
        cid_factory=_fixed_cid,
    )
    with pytest.raises(BrokerError):
        await adapter.place_order("PA123", _single_equity())
    records = read_activity("broker", _TODAY, activity_root=tmp_path)
    blob = repr(records)
    assert "LEAKY_KEY_Z" not in blob
    assert "LEAKY_SECRET_W" not in blob
    assert any(r["event"] == "broker.order_error" for r in records)


# --- symbology round-trip --------------------------------------------------


def test_occ21_to_alpaca_strips_root_padding() -> None:
    assert occ21_to_alpaca(_AAPL_C150) == "AAPL250117C00150000"
    # date / right / strike fields are byte-identical to the OCC-21 tail
    assert occ21_to_alpaca(_AAPL_C150)[-15:] == _AAPL_C150[6:]


def test_is_occ21_discriminates_equity_from_option() -> None:
    assert is_occ21(_AAPL_C150) is True
    assert is_occ21("AAPL") is False
    assert is_occ21("AAPL  250117X00150000") is False  # bad right field


def test_occ21_alpaca_round_trips_via_parse_occ() -> None:
    # Re-pad the Alpaca-compact symbol and confirm parse_occ recovers the parts.
    parts = parse_occ(_AAPL_C150)
    assert parts.root == "AAPL"
    assert parts.strike == Decimal("150")
    assert occ21_to_alpaca(_AAPL_C150) == parts.root + _AAPL_C150[6:]


def test_occ21_to_alpaca_rejects_non_occ() -> None:
    with pytest.raises(ValueError):
        occ21_to_alpaca("AAPL")


# --- hard-constraint guards (no live host, no alpaca-py) --------------------


def test_no_live_endpoint_or_alpaca_py_in_adapter_source() -> None:
    """The bare live trading host and the alpaca-py SDK must appear nowhere."""
    src = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "optionsr"
        / "agents"
        / "broker"
        / "alpaca_adapter.py"
    ).read_text(encoding="utf-8")
    # The ONLY permitted occurrence of the trading host is the `paper-` prefix.
    assert "api.alpaca.markets" not in src.replace("paper-api.alpaca.markets", "")
    # No alpaca-py SDK dependency: it must never be imported (constraint 3).
    for raw in src.splitlines():
        line = raw.strip()
        assert not line.startswith(("import alpaca", "from alpaca ", "from alpaca."))


# --- production constructor + lazy-gateway guard ---------------------------


def test_from_env_builds_paper_adapter() -> None:
    adapter = AlpacaAdapter.from_env(
        environ={"ALPACA_PAPER_API_KEY": "k", "ALPACA_PAPER_API_SECRET": "s"},
        data_feed="sip",
    )
    assert adapter._env == "paper"
    assert adapter._credentials is not None
    assert adapter._credentials.env == "paper"
    assert adapter._data_feed == "sip"  # ctor kwarg threaded through


async def test_gw_without_gateway_or_credentials_raises(tmp_path: Path) -> None:
    adapter = AlpacaAdapter("paper", activity_root=tmp_path)
    with pytest.raises(BrokerError, match="neither an injected gateway nor credentials"):
        await adapter.get_accounts()


async def test_stream_open_events_logged_eagerly(tmp_path: Path) -> None:
    """The plain-method design logs the open event at call time, before iteration."""
    gw = FakeGateway()
    adapter = _adapter("paper", gw, tmp_path)
    # The returned generators are intentionally NOT iterated.
    adapter.stream_quotes(["AAPL"])
    adapter.stream_account("PA123")
    events = {r["event"] for r in read_activity("broker", _TODAY, activity_root=tmp_path)}
    assert "broker.stream_quotes_open" in events
    assert "broker.stream_account_open" in events
