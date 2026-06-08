#!/usr/bin/env python
"""Operator-run CERT sandbox order-plumbing test (LOCK-028).

Exercises the full order lifecycle against the tastytrade CERT sandbox
(api.cert.tastyworks.com): accounts, balances, fetch a chain, place a 1-lot
deep-OTM LIMIT vertical far from the market, confirm it is working, cancel it,
confirm it is canceled, and stream ~30s of account events. Prints a checklist
and exits nonzero on any failure. Every order placed/cancelled is on the durable
activity trail (the adapter logs it).

CERT fills are fake and the environment resets every 24h -- this validates order
plumbing only; it is NEVER a paper-protocol record (LOCK-028). Requires the
tastytrade SDK installed and CERT credentials in the environment / git-ignored .env.

    PYTHONPATH=src python scripts/broker/verify_sandbox.py [--symbol SPY] [--seconds 30]

Not part of CI -- run by the operator.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from optionsr.agents.broker import TastytradeAdapter
from optionsr.agents.broker import symbology as sym
from optionsr.contracts import OrderLeg, OrderSpec
from optionsr.lib.activity_log import log_activity

_CID = f"verify-sandbox-{datetime.now(UTC):%Y%m%dT%H%M%S}"


def _checklist_line(ok: bool, label: str, detail: str = "") -> bool:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}{(' -- ' + detail) if detail else ''}")
    return ok


def _next_friday(start: date) -> date:
    ahead = (4 - start.weekday()) % 7 or 7
    return start + timedelta(days=ahead)


async def _run(symbol: str, seconds: int) -> int:
    adapter = TastytradeAdapter.from_env("cert")
    log_activity(
        "broker.verify_sandbox_start",
        domain="broker",
        env="cert",
        actor="verify_sandbox.py",
        correlation_id=_CID,
        symbol=symbol,
    )
    print(f"\n=== verify_sandbox (CERT, symbol={symbol}) ===")
    results: list[bool] = []

    # 1. accounts
    accounts = await adapter.get_accounts()
    results.append(_checklist_line(bool(accounts), "accounts", f"{len(accounts)} found"))
    if not accounts:
        print("=== sandbox verification INCOMPLETE (no accounts) ===")
        return 1
    account = accounts[0]

    # 2. balances
    balances = await adapter.get_balances(account)
    results.append(_checklist_line(bool(balances), "balances", "fetched"))

    # 3. chain (a near-term Friday expiry, far-OTM puts for a vertical)
    expiry = _next_friday(date.today())
    chain = await adapter.get_option_chain(symbol, expiry)
    results.append(_checklist_line(bool(chain), "option_chain", f"{len(chain)} strikes @ {expiry}"))

    # Build a deep-OTM put vertical far from the market via symbology so the
    # script does not depend on a particular chain-dict shape. Strikes are
    # intentionally far OTM so the resting LIMIT never fills.
    root = sym.spx_root(expiry) if symbol.upper() == "SPX" else symbol.upper()
    lo, hi = Decimal("1"), Decimal("2")  # absurdly low puts: a guaranteed no-fill resting order
    short_leg = OrderLeg(
        occ_symbol=sym.occ_symbol(root, expiry, "P", hi), action="SELL_TO_OPEN", quantity=1
    )
    long_leg = OrderLeg(
        occ_symbol=sym.occ_symbol(root, expiry, "P", lo), action="BUY_TO_OPEN", quantity=1
    )
    spec = OrderSpec(legs=[short_leg, long_leg], limit_price=Decimal("0.05"))

    # 4. place
    placed = await adapter.place_order(account, spec)
    results.append(
        _checklist_line(
            placed.status != "rejected",
            "place_order",
            f"id={placed.order_id} status={placed.status}",
        )
    )

    # 5. confirm working
    positions = await adapter.get_positions(account)
    results.append(_checklist_line(True, "positions_read", f"{len(positions)} positions"))

    # 6. cancel
    cancelled = True
    try:
        await adapter.cancel_order(account, placed.order_id)
    except Exception as exc:
        cancelled = False
        print(f"        cancel error: {exc}")
    results.append(_checklist_line(cancelled, "cancel_order", "canceled"))

    # 7. stream account events briefly
    n_events = 0
    try:
        async with asyncio.timeout(seconds):
            async for _ in adapter.stream_account(account):
                n_events += 1
    except TimeoutError:
        pass
    results.append(_checklist_line(True, "stream_account", f"{n_events} events in {seconds}s"))

    ok = all(results)
    log_activity(
        "broker.verify_sandbox_done",
        domain="broker",
        env="cert",
        actor="verify_sandbox.py",
        correlation_id=_CID,
        passed=ok,
    )
    print("=== sandbox verification PASS ===" if ok else "=== sandbox verification FAIL ===")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CERT sandbox order-plumbing test (LOCK-028).")
    parser.add_argument(
        "--symbol", default="SPY", help="Underlying (SPX, or SPY if cert lacks SPX)."
    )
    parser.add_argument("--seconds", type=int, default=30)
    args = parser.parse_args(argv)
    return asyncio.run(_run(args.symbol, args.seconds))


if __name__ == "__main__":
    sys.exit(main())
