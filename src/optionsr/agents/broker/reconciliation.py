"""Reconciliation ledger writer + migration framework (LOCK-029 amendment-1 §A6).

``ReconciliationWriter`` is the **sole** module that opens ``state.db`` read-write
(§A6). Every other consumer (L1 intent, L3 risk, L6 monitor, Reporting,
advancement-gate evidence) reads through
:class:`optionsr.agents.broker.reconciliation_reader.ReconciliationReader`, which
opens the file ``mode=ro``. Two CI source-scans enforce the boundary
(``tests/agents/broker/test_reconciliation_reader.py``): no other ``src`` module
opens the db read-write, and no other ``src`` module imports
``ReconciliationWriter``.

Invariants (all asserted by the acceptance suite):

* **WAL** -- ``PRAGMA journal_mode=WAL`` runs at every writer open so read-only
  readers can run concurrently without blocking the writer.
* **Idempotent** -- every write is ``INSERT ... ON CONFLICT DO UPDATE`` or
  ``INSERT OR IGNORE`` keyed on the natural key, so replaying the same broker
  event stream converges to identical db state. Bookkeeping timestamps are
  event-derived (not wall-clock) so replay is bit-identical.
* **Versioned** -- a ``schema_version`` row carries the current version; the
  :meth:`ReconciliationWriter.migrate` framework advances it via functions keyed
  on ``(from_version, to_version)``.

The reconciliation *driver* -- the cycle that polls a broker adapter and calls
these methods -- is ``scripts/broker/run_paper_cycle.py`` (LOCK-029 am-002),
the one consumer outside this module allowed to hold the writer.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import TracebackType
from typing import Any, Final

from optionsr.agents.broker.errors import BrokerError
from optionsr.agents.broker.reconciliation_schema import (
    CREATE_STATEMENTS,
    SCHEMA_VERSION,
    TCA_TIERS,
    TCA_VENUES,
    ArrivalQuote,
    BalanceSnapshot,
    VenueLiteral,
    decimal_to_text,
    iso_utc,
    migrate_v1_to_v2,
)
from optionsr.contracts import OrderResult, OrderSpec

__all__ = [
    "CANONICAL_DB_PATH",
    "MIGRATIONS",
    "ReconciliationError",
    "ReconciliationWriter",
    "init_state_db",
    "register_migration",
]

# state.db lives beside this module (src/optionsr/agents/broker/state.db). The
# file is git-ignored and reproduced by scripts/init_state_db.py on a fresh
# checkout. ``__file__``-relative resolution keeps it correct from any cwd and in
# any worktree (mirrors config.py's repo-root resolve, but anchored to this dir).
_CANONICAL_PATH: Final[Path] = Path(__file__).resolve().parent / "state.db"
# Public alias for consumers (the init CLI) that need the resolved location.
CANONICAL_DB_PATH: Final[Path] = _CANONICAL_PATH

# Migration registry: (from_version, to_version) -> callable that mutates an open
# connection in place. v1 is the baseline; v2 adds the TCA ``arrival_quotes``
# table (LOCK-029 am-002 D4) — the body lives in reconciliation_schema.py and is
# registered below so every writer carries the path by default.
MigrationFn = Callable[[sqlite3.Connection], None]
MIGRATIONS: dict[tuple[int, int], MigrationFn] = {}


class ReconciliationError(BrokerError):
    """Raised on a schema-version mismatch or an absent migration path."""


def register_migration(from_version: int, to_version: int, fn: MigrationFn) -> None:
    """Register a migration in the process-global registry (idempotent overwrite)."""
    MIGRATIONS[(from_version, to_version)] = fn


register_migration(1, 2, migrate_v1_to_v2)


def _connect_rw(db_path: Path) -> sqlite3.Connection:
    """Open the db read-write with the writer pragmas applied.

    WAL (concurrent readers), foreign-key enforcement (no orphan rows), and a
    row factory so the writer's internal reads are name-addressable.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), isolation_level=None)
    conn.row_factory = sqlite3.Row
    journal_mode = conn.execute("PRAGMA journal_mode=WAL;").fetchone()[0]
    if str(journal_mode).lower() != "wal":  # WAL needs a real file, never :memory:
        raise ReconciliationError(
            f"state.db must run in WAL mode; got journal_mode={journal_mode!r}. "
            "WAL is required for concurrent read-only readers (§A6)."
        )
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


class ReconciliationWriter:
    """Sole writer of ``state.db`` (§A6). Opens RW once; readers go elsewhere.

    Use as a context manager (``with ReconciliationWriter() as w: ...``) so the
    handle is closed deterministically. ``db_path`` defaults to the canonical
    location and is overridden in tests.
    """

    def __init__(
        self,
        db_path: Path = _CANONICAL_PATH,
        *,
        migrations: Mapping[tuple[int, int], MigrationFn] | None = None,
    ) -> None:
        self._db_path = db_path
        # Snapshot the registry (or an injected one for hermetic migration tests)
        # so a writer's migration map is stable for its lifetime.
        self._migrations: dict[tuple[int, int], MigrationFn] = dict(
            MIGRATIONS if migrations is None else migrations
        )
        self._conn: sqlite3.Connection | None = None
        self._closed = False

    # -- lifecycle ------------------------------------------------------------

    @property
    def _c(self) -> sqlite3.Connection:
        if self._closed:
            # close() is terminal -- a write after it must fail, not silently
            # reopen a second writer handle (the sole-writer invariant, §A6).
            raise sqlite3.ProgrammingError("ReconciliationWriter is closed")
        if self._conn is None:
            self._conn = _connect_rw(self._db_path)
        return self._conn

    def close(self) -> None:
        """Close the writer handle. Terminal: subsequent writes raise."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None
        self._closed = True

    def __enter__(self) -> ReconciliationWriter:
        # Eagerly open so WAL/pragmas (and any open error) surface at entry.
        _ = self._c
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    # -- schema ---------------------------------------------------------------

    def init_schema(self) -> None:
        """Create every table/index and stamp ``schema_version`` = current.

        Idempotent: ``CREATE ... IF NOT EXISTS`` and an ``INSERT OR IGNORE`` of
        the version row mean repeated calls leave a single ``schema_version`` row
        and do not error.
        """
        conn = self._c
        with conn:  # one transaction for the whole DDL pass
            for statement in CREATE_STATEMENTS:
                conn.execute(statement)
            conn.execute(
                "INSERT OR IGNORE INTO schema_version (version, applied_at) VALUES (?, ?);",
                (SCHEMA_VERSION, iso_utc(datetime.now(UTC))),
            )

    def current_version(self) -> int:
        """Return the highest applied schema version (0 if uninitialised)."""
        try:
            row = self._c.execute("SELECT MAX(version) AS v FROM schema_version;").fetchone()
        except sqlite3.OperationalError:
            return 0  # schema_version table does not exist yet
        version = None if row is None else row["v"]
        return 0 if version is None else int(version)

    def migrate(self, from_version: int, to_version: int) -> None:
        """Advance the schema from ``from_version`` to ``to_version``.

        * ``from == to`` -> no-op.
        * Already at ``to_version`` -> no-op (idempotent replay).
        * No registered ``(from, to)`` migration -> :class:`ReconciliationError`
          (``"no migration path from N to M"``).
        * db not at ``from_version`` -> :class:`ReconciliationError`.
        """
        if from_version == to_version:
            return
        current = self.current_version()
        if current == to_version:
            return
        fn = self._migrations.get((from_version, to_version))
        if fn is None:
            raise ReconciliationError(f"no migration path from {from_version} to {to_version}")
        if current != from_version:
            raise ReconciliationError(
                f"db is at schema version {current}, cannot apply migration "
                f"from {from_version} to {to_version}"
            )
        # The migration body and the version stamp must commit atomically, so an
        # interrupted migration never leaves a half-migrated db at the new
        # version. An explicit transaction (the connection is autocommit) does it.
        conn = self._c
        conn.execute("BEGIN;")
        try:
            fn(conn)
            conn.execute(
                "INSERT OR IGNORE INTO schema_version (version, applied_at) VALUES (?, ?);",
                (to_version, iso_utc(datetime.now(UTC))),
            )
        except BaseException:
            conn.execute("ROLLBACK;")
            raise
        conn.execute("COMMIT;")

    # -- writes (all idempotent; bookkeeping timestamps are event-derived) ----

    def upsert_account(
        self,
        account_id: str,
        venue: VenueLiteral,
        *,
        seen_at: datetime | None = None,
    ) -> None:
        """Insert or refresh an account. ``created_at`` is set once; every call
        advances ``last_seen_at`` to ``seen_at`` (defaults to now)."""
        self._require_nonempty(account_id, "account_id")
        ts = iso_utc(seen_at if seen_at is not None else datetime.now(UTC))
        with self._c as conn:
            conn.execute(
                """
                INSERT INTO accounts (account_id, venue, created_at, last_seen_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(account_id) DO UPDATE SET
                    venue = excluded.venue,
                    last_seen_at = excluded.last_seen_at;
                """,
                (account_id, venue, ts, ts),
            )

    def record_balance(self, snap: BalanceSnapshot) -> None:
        """Upsert a balance snapshot keyed on ``(account_id, as_of)``."""
        self._require_nonempty(snap.account_id, "account_id")
        with self._c as conn:
            conn.execute(
                """
                INSERT INTO balances (account_id, as_of, equity, cash, buying_power)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(account_id, as_of) DO UPDATE SET
                    equity = excluded.equity,
                    cash = excluded.cash,
                    buying_power = excluded.buying_power;
                """,
                (
                    snap.account_id,
                    iso_utc(snap.as_of),
                    decimal_to_text(snap.equity),
                    decimal_to_text(snap.cash),
                    decimal_to_text(snap.buying_power),
                ),
            )

    def upsert_position(
        self,
        account_id: str,
        symbol: str,
        quantity: Decimal,
        avg_cost: Decimal,
        as_of: datetime,
    ) -> None:
        """Upsert the current position for ``(account_id, symbol)``."""
        self._require_nonempty(account_id, "account_id")
        self._require_nonempty(symbol, "symbol")
        with self._c as conn:
            conn.execute(
                """
                INSERT INTO positions (account_id, symbol, quantity, avg_cost, as_of)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(account_id, symbol) DO UPDATE SET
                    quantity = excluded.quantity,
                    avg_cost = excluded.avg_cost,
                    as_of = excluded.as_of;
                """,
                (
                    account_id,
                    symbol,
                    decimal_to_text(quantity),
                    decimal_to_text(avg_cost),
                    iso_utc(as_of),
                ),
            )

    def record_order(
        self,
        account_id: str,
        strategy_id: str,
        order_result: OrderResult,
        order_spec: OrderSpec,
        *,
        observed_at: datetime | None = None,
    ) -> None:
        """Upsert an order keyed on ``broker_order_id``.

        ``submitted_at`` comes from the order result; ``last_updated_at`` is the
        observation time (``observed_at``, defaulting to ``submitted_at``) so a
        later status observation advances it while a replay of the same
        observation is idempotent. The full ``OrderSpec`` JSON is stored verbatim
        for audit (credential-free by LOCK-028).
        """
        self._require_nonempty(account_id, "account_id")
        self._require_nonempty(strategy_id, "strategy_id")
        self._require_nonempty(order_result.order_id, "broker_order_id")
        submitted = iso_utc(order_result.submitted_at)
        updated = iso_utc(observed_at) if observed_at is not None else submitted
        with self._c as conn:
            conn.execute(
                """
                INSERT INTO orders (
                    broker_order_id, account_id, strategy_id, status,
                    submitted_at, last_updated_at, spec_json, message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(broker_order_id) DO UPDATE SET
                    account_id = excluded.account_id,
                    strategy_id = excluded.strategy_id,
                    status = excluded.status,
                    last_updated_at = excluded.last_updated_at,
                    spec_json = excluded.spec_json,
                    message = excluded.message;
                """,
                (
                    order_result.order_id,
                    account_id,
                    strategy_id,
                    order_result.status,
                    submitted,
                    updated,
                    order_spec.model_dump_json(),
                    order_result.message,
                ),
            )

    def record_fill(
        self,
        broker_order_id: str,
        fill_seq: int,
        leg_index: int,
        occ_symbol: str,
        quantity: Decimal,
        price: Decimal,
        filled_at: datetime,
    ) -> None:
        """Insert one fill keyed on ``(broker_order_id, fill_seq, leg_index)``.

        ``INSERT OR IGNORE`` -- a fill is immutable once observed, so replaying it
        is a no-op (no error, no duplicate).
        """
        self._require_nonempty(broker_order_id, "broker_order_id")
        self._require_nonempty(occ_symbol, "occ_symbol")
        with self._c as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO fills (
                    broker_order_id, fill_seq, leg_index, occ_symbol,
                    quantity, price, filled_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    broker_order_id,
                    int(fill_seq),
                    int(leg_index),
                    occ_symbol,
                    decimal_to_text(quantity),
                    decimal_to_text(price),
                    iso_utc(filled_at),
                ),
            )

    def record_arrival_quote(self, broker_order_id: str, quote: ArrivalQuote) -> None:
        """Upsert one per-leg arrival quote keyed on ``(broker_order_id, occ_symbol)``.

        TCA evidence only (LOCK-029 am-002 D4): the snapshot is taken BEFORE
        submit and persisted after :meth:`record_order` (the FK needs the order
        row). Canary rows carry ``venue='alpaca_paper_sim', tier='canary'``;
        nothing downstream of this table ever writes ``config/costs.yaml``.
        """
        self._require_nonempty(broker_order_id, "broker_order_id")
        self._require_nonempty(quote.occ_symbol, "occ_symbol")
        if quote.venue not in TCA_VENUES:
            raise ValueError(f"venue must be one of {TCA_VENUES}, got {quote.venue!r}")
        if quote.tier not in TCA_TIERS:
            raise ValueError(f"tier must be one of {TCA_TIERS}, got {quote.tier!r}")
        with self._c as conn:
            conn.execute(
                """
                INSERT INTO arrival_quotes (
                    broker_order_id, occ_symbol, bid, ask, mid,
                    snapshot_at, venue, tier
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(broker_order_id, occ_symbol) DO UPDATE SET
                    bid = excluded.bid,
                    ask = excluded.ask,
                    mid = excluded.mid,
                    snapshot_at = excluded.snapshot_at,
                    venue = excluded.venue,
                    tier = excluded.tier;
                """,
                (
                    broker_order_id,
                    quote.occ_symbol,
                    decimal_to_text(quote.bid),
                    decimal_to_text(quote.ask),
                    decimal_to_text(quote.mid),
                    iso_utc(quote.snapshot_at),
                    quote.venue,
                    quote.tier,
                ),
            )

    # -- internal -------------------------------------------------------------

    @staticmethod
    def _require_nonempty(value: Any, field: str) -> None:
        if not isinstance(value, str) or value == "":
            raise ValueError(f"{field} must be a non-empty string, got {value!r}")


def init_state_db(db_path: Path = _CANONICAL_PATH) -> int:
    """Create (or no-op refresh) ``state.db`` at ``db_path``; return its version.

    Idempotent: opens the sole writer, runs the ``IF NOT EXISTS`` DDL, stamps
    ``schema_version`` = current, and returns the applied schema version. Safe to
    run on a fresh checkout or over an existing db.
    """
    with ReconciliationWriter(db_path) as writer:
        writer.init_schema()
        return writer.current_version()
