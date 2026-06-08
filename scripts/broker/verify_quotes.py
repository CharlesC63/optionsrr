#!/usr/bin/env python
"""Operator-run PROD quote smoke test (LOCK-028). READ-ONLY -- NO orders.

Streams ~60s of SPX/SPY/XSP quotes over DXLink and prints per-symbol staleness
stats. This is also the Phase-3 paper-fill quote-source smoke test. It NEVER
places an order (prod order entry is blocked at the adapter; this script only
reads). Requires the tastytrade SDK installed and prod credentials in the
environment / git-ignored .env.

    PYTHONPATH=src python scripts/broker/verify_quotes.py [--seconds 60]

Not part of CI -- run by the operator.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import UTC, datetime

from optionsr.agents.broker import TastytradeAdapter
from optionsr.lib.activity_log import log_activity

_SYMBOLS = ["SPX", "SPY", "XSP"]


async def _run(seconds: int) -> int:
    adapter = TastytradeAdapter.from_env("prod")
    log_activity(
        "broker.verify_quotes_start",
        domain="broker",
        env="prod",
        actor="verify_quotes.py",
        correlation_id=f"verify-quotes-{datetime.now(UTC):%Y%m%dT%H%M%S}",
        symbols=_SYMBOLS,
        seconds=seconds,
    )

    counts: dict[str, int] = {s: 0 for s in _SYMBOLS}
    last_seen: dict[str, datetime] = {}
    started = datetime.now(UTC)

    try:
        async with asyncio.timeout(seconds):
            async for quote in adapter.stream_quotes(_SYMBOLS):
                key = quote.symbol.lstrip(".")
                counts[key] = counts.get(key, 0) + 1
                last_seen[key] = datetime.now(UTC)
    except TimeoutError:
        pass

    print("\n=== verify_quotes (PROD, read-only) ===")
    ok = True
    now = datetime.now(UTC)
    for sym in _SYMBOLS:
        n = counts.get(sym, 0)
        if sym in last_seen:
            staleness = (now - last_seen[sym]).total_seconds()
            print(
                f"  [{'PASS' if n else 'FAIL'}] {sym:4s}  ticks={n:5d}  last_age={staleness:6.2f}s"
            )
        else:
            print(f"  [FAIL] {sym:4s}  ticks=0  (no quotes received)")
            ok = False
    elapsed = (now - started).total_seconds()
    print(f"  elapsed={elapsed:.1f}s  total_ticks={sum(counts.values())}")
    print("=== quote stream OK ===" if ok else "=== quote stream INCOMPLETE ===")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PROD read-only quote smoke test (LOCK-028).")
    parser.add_argument("--seconds", type=int, default=60)
    args = parser.parse_args(argv)
    return asyncio.run(_run(args.seconds))


if __name__ == "__main__":
    sys.exit(main())
