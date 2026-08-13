"""Alpaca paper-trading broker adapter (LOCK-029 amendment-1 §A1/§A3/§A4/§A11).

Sibling to :mod:`optionsr.agents.broker.tastytrade_adapter`. Implements the same
``BrokerAdapter`` contract (``optionsr.contracts``) over Alpaca's **paper** venue
using the already-pinned ``httpx`` (REST) and ``websockets`` (streams). There is
NO ``alpaca-py`` dependency: the REST/WS surface is written directly behind an
internal ``_BrokerGateway`` seam, so the data-stack ``httpx<0.28`` pin (LOCK-029
D3 ordering invariant) is never perturbed and the adapter's enforcement / logging
/ contract translation stay testable hermetically (a fake gateway is injected in
tests; production uses ``_AlpacaHttpxGateway``).

Load-bearing safety (mirrors LOCK-028's cert boundary): ``place_order`` and
``cancel_order`` hard-assert ``env == "paper"`` and raise ``LiveTradingNotEnabled``
otherwise. There is NO flag, argument, or environment variable that bypasses the
assertion, and there are NO live-trading endpoint constants anywhere in this
module. The only Alpaca venue this adapter speaks to is the paper venue.

Asset classes (§A4): equities + multi-leg options (Alpaca paper accepts up to
4-leg orders). Cash-settled European index options (SPX/NDX/RUT and their weekly
roots) do NOT trade on Alpaca; an order whose any leg roots to one of those is
rejected with a clean ``BrokerError`` route-hint *before any network call* --
those contracts remain on the tastytrade venue.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import AsyncIterator, Callable, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import reduce
from math import gcd
from pathlib import Path
from typing import Any, Literal, Protocol, final

from optionsr.agents.broker.config import (
    AlpacaCredentials,
    BrokerEnv,
    resolve_alpaca_credentials,
)
from optionsr.agents.broker.errors import BrokerError, LiveTradingNotEnabled
from optionsr.agents.broker.symbology import is_occ21, occ21_to_alpaca
from optionsr.contracts import AccountEvent, OrderResult, OrderSpec, Quote
from optionsr.lib.activity_log import log_activity

__all__ = ["AlpacaAdapter"]

_ACTOR = "alpaca_adapter"
_DOMAIN = "broker"

# --- paper-venue endpoints (hardcoded; NO live endpoints anywhere) ----------
# Only paper-/data-/stream-prefixed Alpaca hosts are referenced below; the live
# trading host is intentionally absent -- no constant, fallback, comment, or
# docstring names it (a source-scan test enforces this).
_REST_BASE = "https://paper-api.alpaca.markets/v2"
_DATA_BASE = "https://data.alpaca.markets/v2"
_OPTIONS_DATA_BASE = "https://data.alpaca.markets/v1beta1"
# Chain pagination backstop: 50 pages x 1000 snapshots = 50k contracts, far
# above any single-expiry chain; hitting it means a non-terminating token.
_MAX_CHAIN_PAGES = 50
_WS_EQUITY_QUOTES = "wss://stream.data.alpaca.markets/v2/{feed}"
_WS_OPTIONS_INDICATIVE = "wss://stream.data.alpaca.markets/v1beta1/indicative"
_WS_TRADE_UPDATES = "wss://paper-api.alpaca.markets/stream"

# Cash-settled index option roots that Alpaca paper does not list. Detected by
# OCC root so we can reject before touching the network (they route to tastytrade).
_INDEX_ROOTS = frozenset({"SPX", "SPXW", "NDX", "NDXP", "RUT", "RUTW"})

_ROUTE_REJECT_MSG = "Cash-settled index options route to tastytrade; Alpaca paper rejects."

# Contract leg action -> Alpaca order side.
_SIDE: dict[str, str] = {
    "BUY_TO_OPEN": "buy",
    "BUY_TO_CLOSE": "buy",
    "SELL_TO_OPEN": "sell",
    "SELL_TO_CLOSE": "sell",
}
# Contract leg action -> Alpaca multi-leg position_intent.
_POSITION_INTENT: dict[str, str] = {
    "BUY_TO_OPEN": "buy_to_open",
    "SELL_TO_OPEN": "sell_to_open",
    "BUY_TO_CLOSE": "buy_to_close",
    "SELL_TO_CLOSE": "sell_to_close",
}
# Alpaca order status -> contract OrderResult.status. Exhaustive; an unknown
# status raises BrokerError rather than silently defaulting (acceptance test).
_STATUS_MAP: dict[str, str] = {
    "new": "received",
    "accepted": "received",
    "pending_new": "received",
    "accepted_for_bidding": "received",
    "partially_filled": "live",
    "done_for_day": "live",
    "replaced": "live",
    "filled": "filled",
    "canceled": "cancelled",
    "expired": "cancelled",
    "pending_cancel": "cancelled",
    "rejected": "rejected",
    "suspended": "rejected",
}
# Alpaca trade_updates `event` -> contract AccountEvent.event_type. Unknown
# events degrade to "status" (a stream must never crash on an unmodeled event).
_EVENT_TYPE_MAP: dict[str, str] = {
    "new": "order",
    "fill": "fill",
    "partial_fill": "fill",
    "canceled": "order",
    "rejected": "order",
}

# Clip an RFC-3339 fractional-seconds field to 6 digits (Alpaca emits ns).
_FRAC_RE = re.compile(r"(\.\d{6})\d+")


class _BrokerGateway(Protocol):
    """Internal transport seam. Not a stable contract; an implementation detail.

    Mirrors the tastytrade adapter's ``_BrokerGateway`` so the same hermetic
    fake shape works for both venues.
    """

    async def get_account_numbers(self) -> list[str]: ...
    async def get_balances(self, account: str) -> dict[str, Any]: ...
    async def get_positions(self, account: str) -> list[dict[str, Any]]: ...
    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]: ...
    async def submit_order(
        self, account: str, order: OrderSpec, *, dry_run: bool
    ) -> OrderResult: ...
    async def cancel_order(self, account: str, order_id: str) -> None: ...
    async def get_order(self, account: str, order_id: str) -> dict[str, Any]: ...
    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]: ...
    def stream_account(self, account: str) -> AsyncIterator[AccountEvent]: ...


# ---------------------------------------------------------------------------
# Pure translation helpers (no network, no SDK -- unit-tested directly).
# ---------------------------------------------------------------------------
def _occ_root(occ_symbol: str) -> str:
    """Return the routing root for a leg symbol (option root or equity ticker)."""
    if is_occ21(occ_symbol):
        return occ_symbol[0:6].rstrip().upper()
    return occ_symbol.strip().upper()


def _assert_routable(order: OrderSpec) -> None:
    """Reject orders Alpaca paper cannot route (cash-settled index options)."""
    for leg in order.legs:
        if _occ_root(leg.occ_symbol) in _INDEX_ROOTS:
            raise BrokerError(_ROUTE_REJECT_MSG)


def _alpaca_symbol(occ_symbol: str) -> str:
    """Equity tickers pass through; OCC-21 option symbols become Alpaca-compact."""
    return occ21_to_alpaca(occ_symbol) if is_occ21(occ_symbol) else occ_symbol


def _build_order_payload(order: OrderSpec) -> dict[str, Any]:
    """Translate an ``OrderSpec`` into an Alpaca ``POST /v2/orders`` payload.

    Limit-price sign convention (load-bearing): OptionsRR's ``OrderSpec.limit_price``
    follows the tastytrade convention -- **negative = debit (you pay), positive =
    credit (you receive)**. Alpaca's ``limit_price`` is **always the positive net
    price**; the debit/credit direction is carried by each leg's ``side`` /
    ``position_intent``. So we send ``abs(limit_price)`` and let the sides encode
    direction. Worked example: a call debit spread quoted at ``Decimal("-1.50")``
    (pay $1.50) becomes ``limit_price="1.50"`` with a ``buy_to_open`` long leg and
    a ``sell_to_open`` short leg.

    Single leg -> ``order_class="simple"`` (equity or option). Two-to-four legs ->
    ``order_class="mleg"`` with a per-leg ``ratio_qty`` and a package ``qty`` (the
    GCD of the leg quantities). Index-option orders are rejected before any payload
    is built.
    """
    _assert_routable(order)
    limit_price = f"{abs(order.limit_price):f}"  # fixed-point; always positive
    if len(order.legs) == 1:
        leg = order.legs[0]
        return {
            "symbol": _alpaca_symbol(leg.occ_symbol),
            "qty": leg.quantity,
            "side": _SIDE[leg.action],
            "type": "limit",
            "limit_price": limit_price,
            "time_in_force": "day",
            "order_class": "simple",
        }
    quantities = [leg.quantity for leg in order.legs]
    package_qty = reduce(gcd, quantities)
    legs = [
        {
            "symbol": _alpaca_symbol(leg.occ_symbol),
            "ratio_qty": leg.quantity // package_qty,
            "side": _SIDE[leg.action],
            "position_intent": _POSITION_INTENT[leg.action],
        }
        for leg in order.legs
    ]
    return {
        "order_class": "mleg",
        "qty": package_qty,
        "type": "limit",
        "limit_price": limit_price,
        "time_in_force": "day",
        "legs": legs,
    }


def _map_alpaca_status(raw: Any) -> str:
    """Map an Alpaca order status onto a contract ``OrderResult.status`` value."""
    key = str(raw).strip().lower()
    try:
        return _STATUS_MAP[key]
    except KeyError:
        raise BrokerError(f"unmapped Alpaca order status: {raw!r}") from None


def _parse_rfc3339(ts: str) -> datetime:
    """Parse an Alpaca RFC-3339 timestamp (nanoseconds clipped to micros)."""
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    s = _FRAC_RE.sub(r"\1", s)
    return datetime.fromisoformat(s)


def _quote_from_msg(msg: dict[str, Any]) -> Quote:
    """Build a contract ``Quote`` from an Alpaca WS ``q`` (quote) message.

    Alpaca quote fields: ``S`` symbol, ``bp`` bid price, ``ap`` ask price,
    ``bs`` bid size, ``as`` ask size, ``t`` RFC-3339 timestamp.
    """
    return Quote(
        symbol=str(msg["S"]),
        bid=Decimal(str(msg["bp"])),
        ask=Decimal(str(msg["ap"])),
        bid_size=Decimal(str(msg["bs"])),
        ask_size=Decimal(str(msg["as"])),
        as_of=_parse_rfc3339(str(msg["t"])),
    )


def _type_from_event(event: str) -> str:
    """Map an Alpaca trade_updates ``event`` onto a contract event_type."""
    return _EVENT_TYPE_MAP.get(event.strip().lower(), "status")


def _account_event_from_msg(
    account: str, msg: dict[str, Any], *, received_at: datetime
) -> AccountEvent | None:
    """Build an ``AccountEvent`` from an Alpaca account-stream message.

    ``trade_updates`` map via :func:`_type_from_event`; ``account_updates`` map
    to ``"balance"``. Any other stream returns ``None`` (skip).
    """
    stream = msg.get("stream")
    data = msg.get("data") or {}
    if stream == "trade_updates":
        ts = data.get("timestamp") or data.get("at")
        as_of = _parse_rfc3339(ts) if isinstance(ts, str) else received_at
        return AccountEvent(
            account=account,
            event_type=_type_from_event(str(data.get("event", ""))),  # type: ignore[arg-type]
            as_of=as_of,
            payload=dict(data),
        )
    if stream == "account_updates":
        return AccountEvent(
            account=account,
            event_type="balance",
            as_of=received_at,
            payload=dict(data),
        )
    return None


def _new_cid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


@final
class AlpacaAdapter:
    """``BrokerAdapter`` implementation for the Alpaca paper venue.

    ``env`` is fixed at construction and must be ``"paper"``. ``data_feed``
    selects the market-data feed (``"iex"`` is free / paper-default; ``"sip"``
    needs a paid subscription).
    """

    def __init__(
        self,
        env: BrokerEnv,
        *,
        gateway: _BrokerGateway | None = None,
        credentials: AlpacaCredentials | None = None,
        activity_root: Path | None = None,
        cid_factory: Callable[[str], str] = _new_cid,
        data_feed: Literal["iex", "sip"] = "iex",
    ) -> None:
        if env != "paper":
            raise ValueError(f"AlpacaAdapter env must be 'paper', got {env!r}")
        # Cross-validate the paper gate (self._env) against the credential venue
        # (credentials.env) so the two can never disagree (mirrors LOCK-028).
        if credentials is not None and credentials.env != env:
            raise BrokerError(
                f"credentials.env={credentials.env!r} does not match adapter env={env!r}; "
                "refusing to build a mismatched session (LOCK-029 amendment-1)."
            )
        self._env: BrokerEnv = env
        self._gateway = gateway
        self._credentials = credentials
        self._activity_root = activity_root
        self._cid_factory = cid_factory
        self._data_feed: Literal["iex", "sip"] = data_feed

    # -- construction helpers -------------------------------------------------

    @classmethod
    def from_env(
        cls,
        env: Literal["paper"] = "paper",
        *,
        environ: dict[str, str] | None = None,
        dotfile: Path | None = None,
        activity_root: Path | None = None,
        data_feed: Literal["iex", "sip"] = "iex",
    ) -> AlpacaAdapter:
        """Build an adapter resolving Alpaca paper credentials from env / ``.env``."""
        creds = resolve_alpaca_credentials(env, environ=environ, dotfile=dotfile)
        return cls(
            env,
            credentials=creds,
            activity_root=activity_root,
            data_feed=data_feed,
        )

    # -- internal -------------------------------------------------------------

    def _gw(self) -> _BrokerGateway:
        if self._gateway is None:
            if self._credentials is None:
                raise BrokerError(
                    "AlpacaAdapter has neither an injected gateway nor credentials; "
                    "use AlpacaAdapter.from_env() or inject a gateway."
                )
            self._gateway = _AlpacaHttpxGateway(self._credentials, data_feed=self._data_feed)
        return self._gateway

    def _log(self, event: str, *, correlation_id: str, **fields: Any) -> None:
        log_activity(
            event,
            domain=_DOMAIN,
            env=self._env,
            actor=_ACTOR,
            correlation_id=correlation_id,
            activity_root=self._activity_root,
            **fields,
        )

    def _assert_paper(self, operation: str, *, correlation_id: str) -> None:
        """The paper boundary. No bypass: reads the construction-time env only."""
        if self._env != "paper":
            self._log(
                "broker.live_blocked",
                correlation_id=correlation_id,
                operation=operation,
                reason="env is not 'paper'; no live-order path exists (LOCK-029 amendment-1)",
            )
            raise LiveTradingNotEnabled(
                f"{operation} blocked: env={self._env!r} is not 'paper'. The Alpaca "
                "adapter trades the paper venue only (LOCK-029 amendment-1); there is "
                "no live Alpaca order path. There is no bypass."
            )

    # -- read surface (no order gate) -----------------------------------------

    async def get_accounts(self) -> list[str]:
        cid = self._cid_factory("acct")
        accounts = await self._gw().get_account_numbers()
        self._log("broker.get_accounts", correlation_id=cid, count=len(accounts))
        return accounts

    async def get_balances(self, account: str) -> dict[str, Any]:
        cid = self._cid_factory("bal")
        self._log("broker.get_balances", correlation_id=cid, account=account)
        return await self._gw().get_balances(account)

    async def get_positions(self, account: str) -> list[dict[str, Any]]:
        cid = self._cid_factory("pos")
        positions = await self._gw().get_positions(account)
        self._log("broker.get_positions", correlation_id=cid, account=account, count=len(positions))
        return positions

    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]:
        cid = self._cid_factory("chain")
        self._log(
            "broker.get_option_chain",
            correlation_id=cid,
            symbol=symbol,
            expiration=expiration.isoformat(),
        )
        return await self._gw().get_option_chain(symbol, expiration)

    async def get_order(self, account: str, order_id: str) -> dict[str, Any]:
        """One order's current venue state (the reconcile pass's read surface).

        Returns the gateway's order body with ``status`` normalised onto the
        contract ``OrderResult.status`` vocabulary via the same exhaustive map
        ``submit_order`` uses (an unmapped venue status raises ``BrokerError``);
        every other field (``legs``, ``filled_avg_price``, ``filled_qty``,
        ``filled_at``) passes through verbatim.
        """
        cid = self._cid_factory("ordq")
        self._log("broker.get_order", correlation_id=cid, account=account, order_id=order_id)
        body = await self._gw().get_order(account, order_id)
        return {**body, "status": _map_alpaca_status(body.get("status"))}

    # -- order surface (paper-only; LiveTradingNotEnabled otherwise) ----------

    async def place_order(self, account: str, order: OrderSpec) -> OrderResult:
        cid = self._cid_factory("ord")
        # Enforce the paper boundary BEFORE any gateway/network interaction.
        self._assert_paper("place_order", correlation_id=cid)
        # Reject un-routable (cash-settled index) orders before the gateway too.
        try:
            _assert_routable(order)
        except BrokerError as exc:
            self._log(
                "broker.order_rejected_route",
                correlation_id=cid,
                account=account,
                reason=str(exc),
            )
            raise
        self._log(
            "broker.order_submit",
            correlation_id=cid,
            account=account,
            legs=[leg.model_dump() for leg in order.legs],
            order_type=order.order_type,
            time_in_force=order.time_in_force,
            limit_price=str(order.limit_price),
        )
        try:
            result = await self._gw().submit_order(account, order, dry_run=False)
        except Exception as exc:
            self._log("broker.order_error", correlation_id=cid, account=account, error=str(exc))
            raise
        self._log(
            "broker.order_ack",
            correlation_id=cid,
            account=account,
            order_id=result.order_id,
            status=result.status,
        )
        return result

    async def cancel_order(self, account: str, order_id: str) -> None:
        cid = self._cid_factory("cxl")
        self._assert_paper("cancel_order", correlation_id=cid)
        self._log("broker.order_cancel", correlation_id=cid, account=account, order_id=order_id)
        try:
            await self._gw().cancel_order(account, order_id)
        except Exception as exc:
            self._log("broker.order_error", correlation_id=cid, account=account, error=str(exc))
            raise
        self._log("broker.order_cancelled", correlation_id=cid, account=account, order_id=order_id)

    # -- streaming surface ----------------------------------------------------
    # Plain methods (not async generators) so the "open" observability event is
    # logged eagerly at call time, not lazily on first iteration.

    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        cid = self._cid_factory("q")
        self._log("broker.stream_quotes_open", correlation_id=cid, symbols=list(symbols))
        return self._iter_quotes(symbols)

    async def _iter_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        async for quote in self._gw().stream_quotes(symbols):
            yield quote

    def stream_account(self, account: str) -> AsyncIterator[AccountEvent]:
        cid = self._cid_factory("acctev")
        self._log("broker.stream_account_open", correlation_id=cid, account=account)
        return self._iter_account(account)

    async def _iter_account(self, account: str) -> AsyncIterator[AccountEvent]:
        async for event in self._gw().stream_account(account):
            yield event


# ---------------------------------------------------------------------------
# Production gateway. Uses the pinned httpx + websockets directly against the
# Alpaca PAPER venue. Lazy-imports its transports (keeps the module import light
# and the network path clearly cordoned). Never exercised in CI -- hermetic
# tests inject a fake gateway; operator-verified out of band.
# ---------------------------------------------------------------------------
class _AlpacaHttpxGateway:
    """Translates the contract surface to direct Alpaca paper REST/WS calls."""

    def __init__(
        self, credentials: AlpacaCredentials, *, data_feed: Literal["iex", "sip"] = "iex"
    ) -> None:
        self._creds = credentials
        self._data_feed = data_feed

    @property
    def _headers(self) -> dict[str, str]:  # pragma: no cover - network path
        return {
            "APCA-API-KEY-ID": self._creds.api_key,
            "APCA-API-SECRET-KEY": self._creds.api_secret,
        }

    async def get_account_numbers(self) -> list[str]:  # pragma: no cover - network path
        import httpx

        async with httpx.AsyncClient(base_url=_REST_BASE, headers=self._headers) as client:
            resp = await client.get("/account")
            resp.raise_for_status()
            body = resp.json()
        return [str(body["account_number"])]

    async def get_balances(self, account: str) -> dict[str, Any]:  # pragma: no cover
        import httpx

        async with httpx.AsyncClient(base_url=_REST_BASE, headers=self._headers) as client:
            resp = await client.get("/account")
            resp.raise_for_status()
            body: dict[str, Any] = resp.json()
        return body

    async def get_positions(self, account: str) -> list[dict[str, Any]]:  # pragma: no cover
        import httpx

        async with httpx.AsyncClient(base_url=_REST_BASE, headers=self._headers) as client:
            resp = await client.get("/positions")
            resp.raise_for_status()
            body: list[dict[str, Any]] = resp.json()
        return body

    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]:
        # ROUTE-DAY 2026-08-13 G9 fix: this endpoint returns SYMBOL-SORTED
        # pages (calls sort before puts) with a next_page_token; a first-page-
        # only read returned zero puts for any liquid expiry, breaking both
        # chain-mode staging and the route path's arrival-quote snapshot.
        # Paginate to exhaustion; a non-terminating token fails LOUD.
        import httpx

        params = {
            "feed": "indicative",
            "expiration_date_gte": expiration.isoformat(),
            "expiration_date_lte": expiration.isoformat(),
            "limit": "1000",
        }
        out: list[dict[str, Any]] = []
        page_token: str | None = None
        async with httpx.AsyncClient(base_url=_OPTIONS_DATA_BASE, headers=self._headers) as client:
            for _page in range(_MAX_CHAIN_PAGES):
                query = dict(params)
                if page_token is not None:
                    query["page_token"] = page_token
                resp = await client.get(f"/options/snapshots/{symbol}", params=query)
                resp.raise_for_status()
                body = resp.json()
                if not isinstance(body, dict):
                    # Review adoption: a 200 with a non-dict body must not
                    # silently truncate the chain mid-pagination.
                    raise BrokerError(
                        f"option chain page for {symbol} returned a non-dict body "
                        f"({type(body).__name__}); refusing a truncated chain"
                    )
                snapshots = body.get("snapshots", {})
                out.extend({"symbol": k, **v} for k, v in snapshots.items())
                next_token = body.get("next_page_token")
                if not next_token:
                    return out
                page_token = str(next_token)
        raise BrokerError(
            f"option chain pagination for {symbol} {expiration.isoformat()} did not "
            f"terminate within {_MAX_CHAIN_PAGES} pages; refusing a truncated chain"
        )

    async def submit_order(
        self, account: str, order: OrderSpec, *, dry_run: bool
    ) -> OrderResult:  # pragma: no cover - network path
        import httpx

        # dry_run is a no-op on the paper venue (the whole venue is a sandbox);
        # _build_order_payload raises BrokerError for un-routable index legs.
        payload = _build_order_payload(order)
        async with httpx.AsyncClient(base_url=_REST_BASE, headers=self._headers) as client:
            resp = await client.post("/orders", json=payload)
            resp.raise_for_status()
            body = resp.json()
        return OrderResult(
            order_id=str(body["id"]),
            status=_map_alpaca_status(body["status"]),  # type: ignore[arg-type]
            submitted_at=datetime.now(UTC),
            message=None,
        )

    async def cancel_order(self, account: str, order_id: str) -> None:  # pragma: no cover
        import httpx

        async with httpx.AsyncClient(base_url=_REST_BASE, headers=self._headers) as client:
            resp = await client.delete(f"/orders/{order_id}")
            resp.raise_for_status()

    async def get_order(
        self, account: str, order_id: str
    ) -> dict[str, Any]:  # pragma: no cover - network path
        import httpx

        async with httpx.AsyncClient(base_url=_REST_BASE, headers=self._headers) as client:
            resp = await client.get(f"/orders/{order_id}")
            resp.raise_for_status()
            body: dict[str, Any] = resp.json()
        return body

    async def stream_quotes(
        self, symbols: Sequence[str]
    ) -> AsyncIterator[Quote]:  # pragma: no cover - network path
        import json

        import websockets

        url = _WS_EQUITY_QUOTES.format(feed=self._data_feed)
        async with websockets.connect(url) as ws:
            await ws.send(
                json.dumps(
                    {"action": "auth", "key": self._creds.api_key, "secret": self._creds.api_secret}
                )
            )
            await ws.send(json.dumps({"action": "subscribe", "quotes": list(symbols)}))
            async for raw in ws:
                for msg in json.loads(raw):
                    if isinstance(msg, dict) and msg.get("T") == "q":
                        yield _quote_from_msg(msg)

    async def stream_account(
        self, account: str
    ) -> AsyncIterator[AccountEvent]:  # pragma: no cover - network path
        import json

        import websockets

        async with websockets.connect(_WS_TRADE_UPDATES) as ws:
            await ws.send(
                json.dumps(
                    {"action": "auth", "key": self._creds.api_key, "secret": self._creds.api_secret}
                )
            )
            await ws.send(json.dumps({"action": "listen", "data": {"streams": ["trade_updates"]}}))
            async for raw in ws:
                msg = json.loads(raw)
                if not isinstance(msg, dict):
                    continue
                event = _account_event_from_msg(account, msg, received_at=datetime.now(UTC))
                if event is not None:
                    yield event
