#!/usr/bin/env python
"""Operator-run Alpaca PAPER credentials/connectivity preflight. READ-ONLY.

Converts the route-day credential/first-contact unknowns (gap map G4 and part
of G9, ``optionsr_logs/memos/PAPER_FILL_GAP_MAP_2026-07-31.md``) into a
pre-checked box: resolves the staged ``ALPACA_PAPER_API_KEY``/``SECRET``
(process env then git-ignored ``.env`` -- the LOCK-029 amendment-1 resolver),
issues GET reads of the account and (optionally) the market clock against the
adapter's HARDCODED paper REST base, and prints a checklist: account number,
status, options trading level, buying power, blocked flags, clock. Exit 0 only
when every line passes; a ``BrokerAuthError`` (missing or venue-rejected
credentials) exits non-zero with a clear message.

Safety, by construction:

* Read-only. The transport seam exposes exactly two GET reads (account,
  clock). No writing HTTP verb and no order surface exists anywhere in this
  module -- there is no method that writes (a source-scan test enforces this).
* Paper-only. The REST base is imported from the adapter's hardcoded
  paper-venue constant (LOCK-034 D4); there is NO base-URL argument, flag, or
  environment override. ``_assert_paper`` re-checks both the credential venue
  and the endpoint host before any network object is built, raising
  ``LiveTradingNotEnabled`` otherwise -- mirroring the adapter's boundary.
* Credential material is NEVER printed: output is a whitelist of account
  fields, and ``AlpacaCredentials`` redacts on repr/str (LOCK-028 hygiene).

    PYTHONPATH=src python scripts/broker/preflight_paper_account.py [--skip-clock]

Not part of CI -- run by the operator (scripts/broker/** is operator authority,
LOCK-029 D5). Hermetic tests inject a fake gateway; the network path is
exercised only when the operator runs this script.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol

# Make the in-tree ``optionsr`` package importable when run directly on a fresh
# checkout (mirrors scripts/init_state_db.py). parents[2] == repo root.
_REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC = _REPO_ROOT / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from optionsr.agents.broker.alpaca_adapter import _REST_BASE  # noqa: E402
from optionsr.agents.broker.config import (  # noqa: E402
    AlpacaCredentials,
    resolve_alpaca_credentials,
)
from optionsr.agents.broker.errors import (  # noqa: E402
    BrokerAuthError,
    BrokerError,
    LiveTradingNotEnabled,
)
from optionsr.lib.activity_log import log_activity  # noqa: E402

# The only host this script may ever speak to. ``_REST_BASE`` is the adapter's
# hardcoded paper-venue constant; this prefix pins it against drift.
_PAPER_HOST_PREFIX = "https://paper-api.alpaca.markets/"
# Alpaca's venue requirement for multi-leg option strategies (the canary is a
# 2-leg mleg vertical): options approval level 3. A venue-mechanical constant
# like the endpoint URL -- NOT an operator-set risk number (LOCK-040 §D6.1
# untouched; the account on record already holds level 3 per
# SESSION-24_HANDOFF_2026-07-30.md).
_MLEG_OPTIONS_LEVEL = 3

_ACTOR = "preflight_paper_account.py"
_DOMAIN = "broker"


class _ReadOnlyPaperGateway(Protocol):
    """Transport seam: exactly two GET reads. No write method exists."""

    async def get_account(self) -> dict[str, Any]: ...
    async def get_clock(self) -> dict[str, Any]: ...


def _assert_endpoint_is_paper() -> None:
    """The paper boundary, endpoint edition (LOCK-034 D4). No bypass."""
    if not str(_REST_BASE).startswith(_PAPER_HOST_PREFIX):
        raise LiveTradingNotEnabled(
            f"preflight blocked: REST base {_REST_BASE!r} is not the hardcoded Alpaca "
            "paper venue. This script speaks to the paper endpoint only (LOCK-034 D4); "
            "there is no base-URL argument and no bypass."
        )


def _assert_paper(credentials: AlpacaCredentials) -> None:
    """Re-check the credential venue AND the endpoint before any network object."""
    if credentials.env != "paper":
        raise LiveTradingNotEnabled(
            f"preflight blocked: credentials.env={credentials.env!r} is not 'paper'. "
            "The Alpaca stack is paper-venue only (LOCK-029 amendment-1); there is no bypass."
        )
    _assert_endpoint_is_paper()


class _PreflightHttpxGateway:
    """GET-only production transport against the hardcoded paper REST base.

    Never exercised in CI -- hermetic tests inject a fake gateway; the operator
    exercises this path out of band. 401/403 map to ``BrokerAuthError`` so the
    auth-failure exit is uniform and never echoes credential material.
    """

    def __init__(self, credentials: AlpacaCredentials) -> None:
        _assert_paper(credentials)
        self._creds = credentials

    @property
    def _headers(self) -> dict[str, str]:  # pragma: no cover - network path
        return {
            "APCA-API-KEY-ID": self._creds.api_key,
            "APCA-API-SECRET-KEY": self._creds.api_secret,
        }

    async def _get_json(self, path: str) -> dict[str, Any]:  # pragma: no cover - network path
        import httpx

        async with httpx.AsyncClient(base_url=_REST_BASE, headers=self._headers) as client:
            resp = await client.get(path)
        if resp.status_code in (401, 403):
            raise BrokerAuthError(
                f"Alpaca paper rejected the credentials (HTTP {resp.status_code} on GET {path}). "
                "Verify ALPACA_PAPER_API_KEY / ALPACA_PAPER_API_SECRET in the environment or the "
                "git-ignored .env (values are never printed)."
            )
        resp.raise_for_status()
        body = resp.json()
        if not isinstance(body, dict):
            raise BrokerError(f"GET {path} returned non-object JSON ({type(body).__name__})")
        return body

    async def get_account(self) -> dict[str, Any]:  # pragma: no cover - network path
        return await self._get_json("/account")

    async def get_clock(self) -> dict[str, Any]:  # pragma: no cover - network path
        return await self._get_json("/clock")


# ---------------------------------------------------------------------------
# Checklist (whitelisted account fields only; never the raw body, never keys)
# ---------------------------------------------------------------------------
def _checklist_line(ok: bool, label: str, detail: str = "") -> bool:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}{(' -- ' + detail) if detail else ''}")
    return ok


def _decimal_or_none(raw: Any) -> Decimal | None:
    if raw is None:
        return None
    try:
        return Decimal(str(raw))
    except ArithmeticError:
        return None


def _int_or_none(raw: Any) -> int | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        return int(str(raw))
    except ValueError:
        return None


async def _run(gateway: _ReadOnlyPaperGateway, *, check_clock: bool) -> int:
    results: list[bool] = []
    results.append(_checklist_line(True, "endpoint_is_paper", _REST_BASE))

    account = await gateway.get_account()

    number = str(account.get("account_number") or "")
    results.append(
        _checklist_line(bool(number), "account_fetch", f"account_number={number or '<absent>'}")
    )

    status = str(account.get("status") or "")
    results.append(_checklist_line(status == "ACTIVE", "account_status", status or "<absent>"))

    trading_level = _int_or_none(account.get("options_trading_level"))
    approved_level = _int_or_none(account.get("options_approved_level"))
    level = trading_level if trading_level is not None else approved_level
    results.append(
        _checklist_line(
            level is not None and level >= _MLEG_OPTIONS_LEVEL,
            "options_level",
            f"trading={trading_level} approved={approved_level} "
            f"(venue requires >= {_MLEG_OPTIONS_LEVEL} for multi-leg option strategies)",
        )
    )

    blocked = {
        name: bool(account.get(name))
        for name in ("trading_blocked", "account_blocked", "trade_suspended_by_user")
    }
    results.append(
        _checklist_line(
            not any(blocked.values()),
            "not_blocked",
            " ".join(f"{name}={value}" for name, value in blocked.items()),
        )
    )

    buying_power = _decimal_or_none(account.get("buying_power"))
    cash = _decimal_or_none(account.get("cash"))
    equity = _decimal_or_none(account.get("equity"))
    results.append(
        _checklist_line(
            buying_power is not None,
            "buying_power",
            f"buying_power={buying_power} cash={cash} equity={equity} "
            f"currency={account.get('currency')}",
        )
    )

    if check_clock:
        try:
            clock = await gateway.get_clock()
        except BrokerError as exc:
            results.append(_checklist_line(False, "clock", str(exc)))
        else:
            is_open = clock.get("is_open")
            results.append(
                _checklist_line(
                    isinstance(is_open, bool),
                    "clock",
                    f"is_open={is_open} next_open={clock.get('next_open')} "
                    f"next_close={clock.get('next_close')}",
                )
            )

    ok = all(results)
    print("=== preflight PASS ===" if ok else "=== preflight FAIL ===")
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Read-only Alpaca PAPER credentials/connectivity preflight: GET the "
            "account (and clock) against the hardcoded paper endpoint. No order "
            "surface exists in this script."
        ),
    )
    parser.add_argument(
        "--skip-clock",
        action="store_true",
        help="Skip the market-clock read (account check only).",
    )
    return parser


def main(argv: list[str] | None = None, *, gateway: _ReadOnlyPaperGateway | None = None) -> int:
    args = _build_parser().parse_args(argv)
    cid = f"preflight-paper-{datetime.now(UTC):%Y%m%dT%H%M%S}"
    print("\n=== preflight_paper_account (Alpaca PAPER venue, read-only) ===")
    log_activity(
        "broker.preflight_start",
        domain=_DOMAIN,
        env="paper",
        actor=_ACTOR,
        correlation_id=cid,
        injected_gateway=gateway is not None,
    )
    try:
        _assert_endpoint_is_paper()
        if gateway is None:
            credentials = resolve_alpaca_credentials("paper")
            _checklist_line(
                True,
                "credentials_resolved",
                "ALPACA_PAPER_API_KEY/SECRET present (values redacted, never printed)",
            )
            gateway = _PreflightHttpxGateway(credentials)
        rc = asyncio.run(_run(gateway, check_clock=not args.skip_clock))
    except BrokerAuthError as exc:
        print(f"error: Alpaca paper authentication failed: {exc}", file=sys.stderr)
        log_activity(
            "broker.preflight_done",
            domain=_DOMAIN,
            env="paper",
            actor=_ACTOR,
            correlation_id=cid,
            passed=False,
            reason="auth",
        )
        return 1
    except BrokerError as exc:
        print(f"error: preflight aborted: {exc}", file=sys.stderr)
        log_activity(
            "broker.preflight_done",
            domain=_DOMAIN,
            env="paper",
            actor=_ACTOR,
            correlation_id=cid,
            passed=False,
            reason=type(exc).__name__,
        )
        return 1
    except Exception as exc:  # a connectivity preflight must diagnose, not traceback
        print(f"error: preflight failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        log_activity(
            "broker.preflight_done",
            domain=_DOMAIN,
            env="paper",
            actor=_ACTOR,
            correlation_id=cid,
            passed=False,
            reason=type(exc).__name__,
        )
        return 1
    log_activity(
        "broker.preflight_done",
        domain=_DOMAIN,
        env="paper",
        actor=_ACTOR,
        correlation_id=cid,
        passed=rc == 0,
    )
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
