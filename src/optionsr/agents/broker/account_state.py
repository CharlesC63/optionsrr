"""Read-only account-state snapshot for the L2 Sizing node (LOCK-029 §A6).

L2 needs current equity / cash / positions to size notional- and Kelly-based
orders. Those live in L5's reconciliation ledger ``state.db``. **L2 never
writes** -- L5's sole-writer process owns every read-write open of the db (§A6);
this module only ever reads.

L5 ships the canonical read surface
(:class:`optionsr.agents.broker.reconciliation_reader.ReconciliationReader`,
opened ``mode=ro``) plus the six-table schema. Rather than re-implement a reader
or assume a schema, :class:`ReconciliationAccountReader` **wraps** that reader,
bound to one ``account_id``, and maps L5's ``AccountState`` into L2's richer
frozen :class:`AccountSnapshot` -- exactly the seam L5 reserved ("L2's richer
``AccountSnapshot`` wraps ... the reader's ``AccountState`` once it lands").

Because L1/L2/L5 were parallel-eligible (§A11), ``state.db`` may be absent when
L2 runs (the file is git-ignored and built by ``scripts/init_state_db.py``); in
that case the reader falls back to a YAML fixture
(``config/runtime/account_state_fixture.yaml``) so L2 stays self-contained and
hermetically testable. The fallback emits a ``broker.sizing.fixture_fallback``
activity event so the substitution is always visible in the durable ledger.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Protocol, runtime_checkable

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel, ConfigDict

from optionsr.agents.broker.errors import AccountStateError
from optionsr.agents.broker.reconciliation_reader import ReconciliationReader
from optionsr.lib.activity_log import log_activity

__all__ = [
    "AccountSnapshot",
    "AccountStateReader",
    "ReconciliationAccountReader",
]

_ACTOR = "account_state_reader"
_DOMAIN = "broker"
_ENV = "deterministic"

# account_state.py -> broker -> agents -> optionsr -> src -> <repo root>
_REPO_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_FIXTURE = _REPO_ROOT / "config" / "runtime" / "account_state_fixture.yaml"
# state.db is co-located with the broker modules (matches L5's canonical path).
_CANONICAL_DB_PATH = Path(__file__).resolve().parent / "state.db"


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


class ReconciliationAccountReader:
    """Wrap L5's read-only ``ReconciliationReader`` into an :class:`AccountSnapshot`.

    Bound to a single ``account_id``. Falls back to a YAML fixture when
    ``state.db`` is absent (pre-L5 / fresh checkout), logging the substitution.
    Never opens the ledger read-write -- the read-only mechanics live entirely in
    L5's reader.
    """

    def __init__(
        self,
        account_id: str,
        *,
        db_path: Path | None = None,
        fixture_path: Path | None = None,
        immutable: bool = False,
        activity_root: Path | None = None,
    ) -> None:
        self._account_id = account_id
        self._db_path = db_path if db_path is not None else _CANONICAL_DB_PATH
        self._fixture_path = fixture_path if fixture_path is not None else _DEFAULT_FIXTURE
        # immutable=False (default): reopen and observe the writer's latest
        # committed state each cycle, like L1/L3. immutable=True is for frozen
        # snapshot reads (copied db / read-only media).
        self._immutable = immutable
        self._activity_root = activity_root

    def snapshot(self) -> AccountSnapshot:
        """Return the current snapshot from ``state.db``, or the fixture fallback."""
        if self._db_path.exists():
            return self._read_db()
        return self._read_fixture()

    def _read_db(self) -> AccountSnapshot:
        reader = ReconciliationReader(self._db_path, immutable=self._immutable)
        try:
            state = reader.snapshot(self._account_id)
        except KeyError as exc:
            # L5 raises KeyError when the account has no balance row; surface it
            # as the domain error rather than leaking a stdlib exception.
            raise AccountStateError(
                f"no balance snapshot for account {self._account_id!r} in {self._db_path}"
            ) from exc
        return AccountSnapshot(
            equity=state.equity,
            cash=state.cash,
            positions=dict(state.positions),
            as_of=state.as_of,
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
            account_id=self._account_id,
        )
        return snapshot
