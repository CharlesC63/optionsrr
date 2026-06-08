"""tastytrade broker adapter (LOCK-028).

Implements the ``BrokerAdapter`` contract (``optionsr.contracts``) over the pinned
``tastytrade`` SDK. The SDK is NOT a resolved project dependency (it requires
``httpx>=0.28.1``, which conflicts with the pinned data-stack ``httpx<0.28``); it
is lazy-imported and installed in the execution/verify environment only.

Load-bearing safety (LOCK-028): ``place_order`` and ``cancel_order`` hard-assert
``env == "cert"`` and raise ``LiveTradingNotEnabled`` otherwise. There is NO flag,
argument, or environment variable that bypasses the assertion. After this module
there is no live-order path anywhere in OptionsRR.

The SDK specifics live behind an internal ``_BrokerGateway`` seam so the adapter's
enforcement / logging / contract translation are testable hermetically (a fake
gateway is injected in tests); production uses ``_SdkGateway`` which lazy-imports
``tastytrade``.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Callable, Sequence
from datetime import date
from pathlib import Path
from typing import Any, Protocol, final

from optionsr.agents.broker.config import BrokerEnv, TastytradeCredentials, resolve_credentials
from optionsr.agents.broker.errors import BrokerError, LiveTradingNotEnabled
from optionsr.contracts import AccountEvent, OrderResult, OrderSpec, Quote
from optionsr.lib.activity_log import log_activity

__all__ = ["TastytradeAdapter"]

_ACTOR = "tastytrade_adapter"
_DOMAIN = "broker"

# Contract leg action -> tastytrade OrderAction StrEnum value.
_ACTION_VALUES: dict[str, str] = {
    "BUY_TO_OPEN": "Buy to Open",
    "SELL_TO_OPEN": "Sell to Open",
    "BUY_TO_CLOSE": "Buy to Close",
    "SELL_TO_CLOSE": "Sell to Close",
}


class _BrokerGateway(Protocol):
    """Internal SDK seam. Not a stable contract; an implementation detail."""

    async def get_account_numbers(self) -> list[str]: ...
    async def get_balances(self, account: str) -> dict[str, Any]: ...
    async def get_positions(self, account: str) -> list[dict[str, Any]]: ...
    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]: ...
    async def submit_order(
        self, account: str, order: OrderSpec, *, dry_run: bool
    ) -> OrderResult: ...
    async def cancel_order(self, account: str, order_id: str) -> None: ...
    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]: ...
    def stream_account(self, account: str) -> AsyncIterator[AccountEvent]: ...


def _new_cid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


@final
class TastytradeAdapter:
    """``BrokerAdapter`` implementation. ``env`` is fixed at construction."""

    def __init__(
        self,
        env: BrokerEnv,
        *,
        gateway: _BrokerGateway | None = None,
        credentials: TastytradeCredentials | None = None,
        activity_root: Path | None = None,
        cid_factory: Callable[[str], str] = _new_cid,
    ) -> None:
        if env not in ("cert", "prod"):
            raise ValueError(f"env must be 'cert' or 'prod', got {env!r}")
        # Cross-validate the cert gate (self._env) against the SDK live/test
        # switch (credentials.env) so the two can never disagree: an env=="cert"
        # adapter can never be built on prod credentials (a live session).
        if credentials is not None and credentials.env != env:
            raise BrokerError(
                f"credentials.env={credentials.env!r} does not match adapter env={env!r}; "
                "refusing to build a mismatched session (LOCK-028)."
            )
        self._env: BrokerEnv = env
        self._gateway = gateway
        self._credentials = credentials
        self._activity_root = activity_root
        self._cid_factory = cid_factory

    # -- construction helpers -------------------------------------------------

    @classmethod
    def from_env(
        cls,
        env: BrokerEnv | None = None,
        *,
        environ: dict[str, str] | None = None,
        dotfile: Path | None = None,
        activity_root: Path | None = None,
    ) -> TastytradeAdapter:
        """Build an adapter resolving credentials from the environment / .env.

        ``env`` defaults to ``$TT_ENV`` and then to ``"cert"`` (the safe default).
        """
        import os

        src = os.environ if environ is None else environ
        resolved_env: BrokerEnv = env or _coerce_env(src.get("TT_ENV", "cert"))
        creds = resolve_credentials(resolved_env, environ=environ, dotfile=dotfile)
        return cls(resolved_env, credentials=creds, activity_root=activity_root)

    # -- internal -------------------------------------------------------------

    def _gw(self) -> _BrokerGateway:
        if self._gateway is None:
            if self._credentials is None:
                raise BrokerError(
                    "TastytradeAdapter has neither an injected gateway nor credentials; "
                    "use TastytradeAdapter.from_env() or inject a gateway."
                )
            self._gateway = _SdkGateway(self._credentials)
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

    def _assert_cert(self, operation: str, *, correlation_id: str) -> None:
        """The sandbox boundary. No bypass: reads the construction-time env only."""
        if self._env != "cert":
            self._log(
                "broker.live_blocked",
                correlation_id=correlation_id,
                operation=operation,
                reason="env is not 'cert'; no live-order path exists (LOCK-028)",
            )
            raise LiveTradingNotEnabled(
                f"{operation} blocked: env={self._env!r} is not 'cert'. There is no "
                "live-order path in OptionsRR (LOCK-028); enabling live order entry "
                "requires a future LOCK-029 live-risk charter. There is no bypass."
            )

    # -- read surface (allowed in cert and prod) ------------------------------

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

    # -- order surface (cert-only; LiveTradingNotEnabled otherwise) -----------

    async def place_order(self, account: str, order: OrderSpec) -> OrderResult:
        cid = self._cid_factory("ord")
        # Enforce the sandbox boundary BEFORE any gateway/network interaction.
        self._assert_cert("place_order", correlation_id=cid)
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
        self._assert_cert("cancel_order", correlation_id=cid)
        self._log("broker.order_cancel", correlation_id=cid, account=account, order_id=order_id)
        try:
            await self._gw().cancel_order(account, order_id)
        except Exception as exc:
            self._log("broker.order_error", correlation_id=cid, account=account, error=str(exc))
            raise
        self._log("broker.order_cancelled", correlation_id=cid, account=account, order_id=order_id)

    # -- streaming surface (allowed in cert and prod) -------------------------
    # These are plain methods (not async generators) so the "open" observability
    # event is logged eagerly at call time, not lazily on first iteration.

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


def _coerce_env(value: str) -> BrokerEnv:
    v = value.strip().lower()
    if v in ("cert", "prod"):
        return v  # type: ignore[return-value]
    raise ValueError(f"TT_ENV must be 'cert' or 'prod', got {value!r}")


# ---------------------------------------------------------------------------
# Production gateway. Lazy-imports tastytrade; never imported by hermetic tests.
# Not exercised in CI (network path); operator-verified via scripts/broker/.
# ---------------------------------------------------------------------------
class _SdkGateway:
    """Translates the contract surface to the real tastytrade SDK calls."""

    def __init__(self, credentials: TastytradeCredentials) -> None:
        try:
            import tastytrade  # noqa: F401
        except ImportError as exc:  # pragma: no cover - network/install path
            raise BrokerError(
                "The 'tastytrade' SDK is not installed. It is pinned tastytrade>=12.4,<13 "
                "(LOCK-028) and installed in the execution/verify environment only -- it "
                "requires httpx>=0.28.1, which conflicts with the pinned data-stack httpx<0.28. "
                "Install it (e.g. `pip install 'tastytrade>=12.4,<13'`) before running "
                "live/verify operations."
            ) from exc
        self._creds = credentials
        self._session: Any | None = None

    def _ensure_session(self) -> Any:  # pragma: no cover - network path
        if self._session is None:
            from tastytrade import Session

            self._session = Session(
                self._creds.client_secret,
                self._creds.refresh_token,
                is_test=(self._creds.env == "cert"),
            )
        return self._session

    async def get_account_numbers(self) -> list[str]:  # pragma: no cover - network path
        from tastytrade import Account

        accounts = await Account.get(self._ensure_session())
        return [a.account_number for a in accounts]

    async def _account(self, account: str) -> Any:  # pragma: no cover - network path
        from tastytrade import Account

        return await Account.get(self._ensure_session(), account)

    async def get_balances(self, account: str) -> dict[str, Any]:  # pragma: no cover
        acct = await self._account(account)
        balances = await acct.get_balances(self._ensure_session())
        return balances.model_dump() if hasattr(balances, "model_dump") else dict(balances)

    async def get_positions(self, account: str) -> list[dict[str, Any]]:  # pragma: no cover
        acct = await self._account(account)
        positions = await acct.get_positions(self._ensure_session())
        return [p.model_dump() if hasattr(p, "model_dump") else dict(p) for p in positions]

    async def get_option_chain(
        self, symbol: str, expiration: date
    ) -> list[dict[str, Any]]:  # pragma: no cover - network path
        from tastytrade.instruments import NestedOptionChain

        chains = await NestedOptionChain.get(self._ensure_session(), symbol)
        # NestedOptionChain.get returns one entry PER ROOT symbol (e.g. SPX
        # returns both the AM-settled SPX monthly root and the PM-settled SPXW
        # weekly/0DTE root). Iterate all roots, not just chains[0], or the core
        # SPX 0DTE strikes (which live under SPXW) would be silently dropped.
        out: list[dict[str, Any]] = []
        for chain in chains:
            for exp in chain.expirations:
                if str(exp.expiration_date) != expiration.isoformat():
                    continue
                for strike in exp.strikes:
                    dumped = strike.model_dump() if hasattr(strike, "model_dump") else dict(strike)
                    dumped.setdefault("root_symbol", getattr(chain, "root_symbol", None))
                    out.append(dumped)
        return out

    async def submit_order(
        self, account: str, order: OrderSpec, *, dry_run: bool
    ) -> OrderResult:  # pragma: no cover - network path
        from datetime import UTC, datetime

        from tastytrade.instruments import Option
        from tastytrade.order import NewOrder, OrderAction, OrderTimeInForce, OrderType

        session = self._ensure_session()
        acct = await self._account(account)
        legs = []
        for leg in order.legs:
            option = await Option.get(session, leg.occ_symbol)
            legs.append(option.build_leg(leg.quantity, OrderAction(_ACTION_VALUES[leg.action])))
        new_order = NewOrder(
            time_in_force=OrderTimeInForce.DAY,
            order_type=OrderType.LIMIT,
            legs=legs,
            price=order.limit_price,
        )
        resp = await acct.place_order(session, new_order, dry_run=dry_run)
        placed = getattr(resp, "order", None)
        order_id = str(getattr(placed, "id", "dry_run") if placed is not None else "dry_run")
        status = "dry_run" if dry_run else _map_status(getattr(placed, "status", "received"))
        return OrderResult(
            order_id=order_id,
            status=status,
            submitted_at=datetime.now(UTC),
            message=None,
        )

    async def cancel_order(self, account: str, order_id: str) -> None:  # pragma: no cover
        acct = await self._account(account)
        await acct.delete_order(self._ensure_session(), int(order_id))

    async def stream_quotes(
        self, symbols: Sequence[str]
    ) -> AsyncIterator[Quote]:  # pragma: no cover - network path
        from datetime import UTC, datetime
        from decimal import Decimal

        from tastytrade import DXLinkStreamer
        from tastytrade.dxfeed import Quote as DxQuote

        async with DXLinkStreamer(self._ensure_session()) as streamer:
            await streamer.subscribe(DxQuote, list(symbols))
            async for q in streamer.listen(DxQuote):
                yield Quote(
                    symbol=str(q.event_symbol),
                    bid=Decimal(str(q.bid_price)),
                    ask=Decimal(str(q.ask_price)),
                    bid_size=Decimal(str(q.bid_size)),
                    ask_size=Decimal(str(q.ask_size)),
                    as_of=datetime.now(UTC),
                )

    async def stream_account(
        self, account: str
    ) -> AsyncIterator[AccountEvent]:  # pragma: no cover - network path
        from datetime import UTC, datetime

        from tastytrade import Account, AlertStreamer
        from tastytrade.order import PlacedOrder

        acct = await Account.get(self._ensure_session(), account)
        async with AlertStreamer(self._ensure_session()) as streamer:
            await streamer.subscribe_accounts([acct])
            async for event in streamer.listen(PlacedOrder):
                yield AccountEvent(
                    account=account,
                    event_type="order",
                    as_of=datetime.now(UTC),
                    payload=event.model_dump() if hasattr(event, "model_dump") else {},
                )


def _map_status(raw: Any) -> str:  # pragma: no cover - network path
    s = str(raw).lower()
    if "fill" in s:
        return "filled"
    if "cancel" in s:
        return "cancelled"
    if "reject" in s:
        return "rejected"
    if "live" in s or "rout" in s or "work" in s:
        return "live"
    return "received"
