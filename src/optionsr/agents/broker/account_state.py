"""Read-only account-state snapshot for the L2 Sizing node (LOCK-029 §A6).

L2 needs current equity / cash / positions to size notional- and Kelly-based
orders. Those live in L5's reconciliation database ``state.db``. **L2 never
writes** -- L5 owns every write to ``state.db`` (§A6). This module is a pure
reader and nothing here can mutate account state.

The sqlite connection is opened in read-only URI mode
(``file:<path>?mode=ro&immutable=1``): any write attempted through it raises
``sqlite3.OperationalError``. Because L1/L2/L5 are parallel-eligible (§A11 step
3/4), ``state.db`` may not exist yet when L2 runs; in that case the reader falls
back to a YAML fixture (``config/runtime/account_state_fixture.yaml``) so L2 is
self-contained and hermetically testable until L5 merges. The fallback emits a
``broker.sizing.fixture_fallback`` activity event so the substitution is always
visible in the durable ledger. After L5 lands the fixture path becomes a
test-only convenience; production builds always carry ``state.db``.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Protocol, runtime_checkable

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel, ConfigDict

from optionsr.agents.broker.errors import AccountStateError
from optionsr.lib.activity_log import log_activity

__all__ = [
    "SCHEMA_VERSION",
    "AccountSnapshot",
    "AccountStateReader",
    "SqliteAccountStateReader",
    "readonly_connect",
]

_ACTOR = "account_state_reader"
_DOMAIN = "broker"
_ENV = "deterministic"

# Schema version L2 reads. L5 owns the writer; this is the read-side contract the
# inline test db pins. A mismatch is a hard error, never a silent best-effort read.
SCHEMA_VERSION = 1

# account_state.py -> broker -> agents -> optionsr -> src -> <repo root>
_REPO_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_FIXTURE = _REPO_ROOT / "config" / "runtime" / "account_state_fixture.yaml"


class AccountSnapshot(BaseModel):
    """Immutable point-in-time view of the trading account (LOCK-029 §A6)."""

    model_config = ConfigDict(frozen=True)

    equity: Decimal
    cash: Decimal
    positions: dict[str, Decimal]  # symbol -> signed quantity (equities + options)
    as_of: datetime


@runtime_checkable
class AccountStateReader(Protocol):
    """The read-only seam L2 depends on; any reader implementing it is injectable."""

    def snapshot(self) -> AccountSnapshot: ...


def readonly_connect(db_path: Path) -> sqlite3.Connection:
    """Open ``db_path`` read-only and immutable (LOCK-029 §A6).

    ``mode=ro`` forbids writes (an ``INSERT``/``UPDATE`` raises
    ``sqlite3.OperationalError``); ``immutable=1`` promises the file will not
    change underneath us so sqlite can skip locking. Exposed so tests can assert
    the read-only posture directly against the same URI the reader uses.
    """
    return sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)


class SqliteAccountStateReader:
    """Read-only ``state.db`` reader with a YAML-fixture fallback (LOCK-029 §A6)."""

    def __init__(
        self,
        db_path: Path,
        *,
        fixture_path: Path | None = None,
        activity_root: Path | None = None,
    ) -> None:
        self._db_path = db_path
        self._fixture_path = fixture_path if fixture_path is not None else _DEFAULT_FIXTURE
        self._activity_root = activity_root

    def snapshot(self) -> AccountSnapshot:
        """Return the current snapshot from ``state.db``, or the fixture fallback."""
        if self._db_path.exists():
            return self._read_db()
        return self._read_fixture()

    def _read_db(self) -> AccountSnapshot:
        conn = readonly_connect(self._db_path)
        try:
            ver_row = conn.execute("SELECT version FROM schema_version").fetchone()
            if ver_row is None:
                raise AccountStateError("state.db has no schema_version row")
            (version,) = ver_row
            if int(version) != SCHEMA_VERSION:
                raise AccountStateError(
                    f"state.db schema version {version} != expected {SCHEMA_VERSION}"
                )
            row = conn.execute("SELECT equity, cash, as_of FROM account LIMIT 1").fetchone()
            if row is None:
                raise AccountStateError("state.db has no account row")
            equity, cash, as_of = row
            positions = {
                str(symbol): Decimal(str(qty))
                for symbol, qty in conn.execute("SELECT symbol, quantity FROM positions")
            }
        finally:
            conn.close()
        return AccountSnapshot.model_validate(
            {
                "equity": Decimal(str(equity)),
                "cash": Decimal(str(cash)),
                "positions": positions,
                "as_of": as_of,
            }
        )

    def _read_fixture(self) -> AccountSnapshot:
        if not self._fixture_path.is_file():
            raise AccountStateError(
                "account state unavailable: no state.db at "
                f"{self._db_path} and no fixture at {self._fixture_path}"
            )
        doc = yaml.safe_load(self._fixture_path.read_text(encoding="utf-8")) or {}
        snapshot = AccountSnapshot.model_validate(doc)
        log_activity(
            "broker.sizing.fixture_fallback",
            domain=_DOMAIN,
            env=_ENV,
            actor=_ACTOR,
            correlation_id="account_state",
            activity_root=self._activity_root,
            db_path=str(self._db_path),
            fixture_path=str(self._fixture_path),
        )
        return snapshot
