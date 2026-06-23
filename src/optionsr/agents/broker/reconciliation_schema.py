"""Reconciliation ledger schema (LOCK-029 amendment-1 §A6).

Pure, side-effect-free schema surface for ``state.db``: the v1 DDL strings, the
canonical schema version, the ``Decimal``-as-``TEXT`` codec, and the small
value objects the writer/reader exchange. No sqlite handle is opened here -- the
writer (:mod:`optionsr.agents.broker.reconciliation`) is the *sole* process that
opens the file read-write (§A6); readers go through
:mod:`optionsr.agents.broker.reconciliation_reader`.

Why ``TEXT`` for money: sqlite has no native ``Decimal`` and its ``REAL`` is an
IEEE-754 double, which cannot represent values like ``Decimal("0.000001")``
exactly. Storing the canonical ``str(Decimal)`` form and reparsing with
``Decimal(text)`` round-trips bit-for-bit (``Decimal(str(d)) == d`` for every
finite ``Decimal``). Every monetary/quantity column in the schema is ``TEXT`` and
flows through :func:`decimal_to_text` / :func:`text_to_decimal`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

__all__ = [
    "BALANCE_VENUES",
    "BalanceSnapshot",
    "CREATE_STATEMENTS",
    "ORDER_STATUSES",
    "SCHEMA_VERSION",
    "decimal_to_text",
    "iso_utc",
    "text_to_decimal",
]

# Current schema version. Bumped only by a migration (and, per §A6, a sub-LOCK
# that changes the schema's shape). v1 is the shipped baseline.
SCHEMA_VERSION = 1

# The two venues the ladder knows about (LOCK-029 amendment-1): Alpaca paper and
# the tastytrade cert sandbox. Kept in sync with the ``accounts.venue`` CHECK.
BALANCE_VENUES: tuple[str, ...] = ("alpaca_paper", "tastytrade_cert")

# The order statuses the ledger accepts. Identical to the ``OrderResult.status``
# contract Literal (LOCK-028) and to the ``orders.status`` CHECK below; a single
# source of truth so the writer can validate before touching sqlite.
ORDER_STATUSES: tuple[str, ...] = (
    "dry_run",
    "received",
    "live",
    "filled",
    "cancelled",
    "rejected",
)


# ---------------------------------------------------------------------------
# Decimal <-> TEXT codec (exact round-trip; no float ever touches the db).
# ---------------------------------------------------------------------------
def decimal_to_text(value: Decimal) -> str:
    """Render a ``Decimal`` as the canonical ``str`` form for ``TEXT`` storage.

    ``str(Decimal)`` preserves every significant digit and the exponent, so
    ``Decimal(decimal_to_text(d)) == d`` for any finite ``Decimal`` -- no float
    coercion, no precision loss.
    """
    if not isinstance(value, Decimal):  # defensive: a float here would lose precision
        raise TypeError(f"expected Decimal, got {type(value).__name__}")
    return str(value)


def text_to_decimal(text: str) -> Decimal:
    """Parse a ``TEXT`` money column back into an exact ``Decimal``."""
    return Decimal(text)


def iso_utc(moment: datetime) -> str:
    """Normalise a datetime to a fixed-width ISO-8601 UTC string.

    Naive datetimes are assumed UTC; aware ones are converted. ``timespec`` is
    pinned to microseconds so every stored timestamp has identical width, which
    makes lexical string ordering match chronological ordering -- the
    ``as_of DESC`` index and the ``since`` window filters rely on this.
    """
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC).isoformat(timespec="microseconds")


# ---------------------------------------------------------------------------
# Value objects exchanged with the writer/reader. These are L5-local (the
# Wave-alpha charter forbids an upstream dependency on L1/L2); L2's richer
# ``AccountSnapshot`` wraps :class:`BalanceSnapshot`/the reader's ``AccountState``
# once it lands, rather than L5 importing from L2.
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class BalanceSnapshot:
    """One balance observation for one account at one instant (writer input)."""

    account_id: str
    as_of: datetime
    equity: Decimal
    cash: Decimal
    buying_power: Decimal


# ---------------------------------------------------------------------------
# Schema v1 DDL. Six tables + three hot-path indexes. Natural keys explicit on
# every row; all money/quantity columns are TEXT (see module docstring).
# REFERENCES clauses are enforced -- the writer opens with PRAGMA foreign_keys=ON
# so an orphan fill/balance/position/order is rejected at write time.
# ---------------------------------------------------------------------------
_SCHEMA_VERSION_DDL = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);
"""

_ACCOUNTS_DDL = """
CREATE TABLE IF NOT EXISTS accounts (
    account_id TEXT PRIMARY KEY,
    venue TEXT NOT NULL CHECK (venue IN ('alpaca_paper','tastytrade_cert')),
    created_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);
"""

_BALANCES_DDL = """
CREATE TABLE IF NOT EXISTS balances (
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    as_of TEXT NOT NULL,
    equity TEXT NOT NULL,
    cash TEXT NOT NULL,
    buying_power TEXT NOT NULL,
    PRIMARY KEY (account_id, as_of)
);
"""

_POSITIONS_DDL = """
CREATE TABLE IF NOT EXISTS positions (
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    symbol TEXT NOT NULL,
    quantity TEXT NOT NULL,
    avg_cost TEXT NOT NULL,
    as_of TEXT NOT NULL,
    PRIMARY KEY (account_id, symbol)
);
"""

_ORDERS_DDL = """
CREATE TABLE IF NOT EXISTS orders (
    broker_order_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    strategy_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('dry_run','received','live','filled','cancelled','rejected')
    ),
    submitted_at TEXT NOT NULL,
    last_updated_at TEXT NOT NULL,
    spec_json TEXT NOT NULL,
    message TEXT
);
"""

_FILLS_DDL = """
CREATE TABLE IF NOT EXISTS fills (
    broker_order_id TEXT NOT NULL REFERENCES orders(broker_order_id),
    fill_seq INTEGER NOT NULL,
    leg_index INTEGER NOT NULL,
    occ_symbol TEXT NOT NULL,
    quantity TEXT NOT NULL,
    price TEXT NOT NULL,
    filled_at TEXT NOT NULL,
    PRIMARY KEY (broker_order_id, fill_seq, leg_index)
);
"""

_INDEX_DDL = (
    "CREATE INDEX IF NOT EXISTS idx_orders_strategy ON orders(strategy_id);",
    "CREATE INDEX IF NOT EXISTS idx_orders_account_status ON orders(account_id, status);",
    "CREATE INDEX IF NOT EXISTS idx_balances_account_as_of " "ON balances(account_id, as_of DESC);",
)

# Ordered: parents (accounts) before children (balances/positions/orders) before
# grandchildren (fills), so a single pass satisfies the REFERENCES graph; indexes
# last. ``CREATE ... IF NOT EXISTS`` makes the whole sequence idempotent.
CREATE_STATEMENTS: tuple[str, ...] = (
    _SCHEMA_VERSION_DDL,
    _ACCOUNTS_DDL,
    _BALANCES_DDL,
    _POSITIONS_DDL,
    _ORDERS_DDL,
    _FILLS_DDL,
    *_INDEX_DDL,
)

# Mypy: make the Literal venue type importable without widening at call sites.
VenueLiteral = Literal["alpaca_paper", "tastytrade_cert"]
