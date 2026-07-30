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
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:  # typing only — no sqlite handle is ever opened here (§A6)
    import sqlite3

__all__ = [
    "BALANCE_VENUES",
    "ArrivalQuote",
    "BalanceSnapshot",
    "CREATE_STATEMENTS",
    "ORDER_STATUSES",
    "SCHEMA_VERSION",
    "TCA_TIERS",
    "TCA_VENUES",
    "decimal_to_text",
    "iso_utc",
    "migrate_v1_to_v2",
    "text_to_decimal",
]

# Current schema version. Bumped only by a migration (and, per §A6, a sub-LOCK
# that changes the schema's shape). v1 is the shipped baseline; v2 adds the TCA
# ``arrival_quotes`` table (LOCK-029 am-002 D4 fill-quality evidence).
SCHEMA_VERSION = 2

# The two venues the ladder knows about (LOCK-029 amendment-1): Alpaca paper and
# the tastytrade cert sandbox. Kept in sync with the ``accounts.venue`` CHECK.
BALANCE_VENUES: tuple[str, ...] = ("alpaca_paper", "tastytrade_cert")

# TCA row tags (LOCK-029 am-002 D4): canary rows carry venue=alpaca_paper_sim /
# tier=canary — the evidentiary quarantine label — while ordinary paper-tier
# rows carry the real venue name. Kept in sync with the ``arrival_quotes`` CHECKs.
TCA_VENUES: tuple[str, ...] = ("alpaca_paper", "alpaca_paper_sim", "tastytrade_cert")
TCA_TIERS: tuple[str, ...] = ("canary", "paper", "live", "exit")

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


@dataclass(frozen=True, slots=True)
class ArrivalQuote:
    """One per-leg arrival quote snapshotted at submit time (writer input).

    ``mid`` is stored explicitly (rather than derived at read time) so the
    fill-quality report reproduces exactly the arrival benchmark the driver
    observed — :func:`optionsr.agents.broker.tca.arrival_mid` computes it.
    ``venue``/``tier`` carry the am-002 D4 quarantine tags
    (``alpaca_paper_sim``/``canary`` for canary plumbing rows).
    """

    occ_symbol: str
    bid: Decimal
    ask: Decimal
    mid: Decimal
    snapshot_at: datetime
    venue: str  # one of TCA_VENUES
    tier: str  # one of TCA_TIERS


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

# v2 (LOCK-029 am-002 D4): per-leg arrival quotes snapshotted at submit time,
# keyed to the order they benchmark. Report-only consumers join fills on
# (broker_order_id, occ_symbol); nothing here ever feeds config/costs.yaml.
_ARRIVAL_QUOTES_DDL = """
CREATE TABLE IF NOT EXISTS arrival_quotes (
    broker_order_id TEXT NOT NULL REFERENCES orders(broker_order_id),
    occ_symbol TEXT NOT NULL,
    bid TEXT NOT NULL,
    ask TEXT NOT NULL,
    mid TEXT NOT NULL,
    snapshot_at TEXT NOT NULL,
    venue TEXT NOT NULL CHECK (
        venue IN ('alpaca_paper','alpaca_paper_sim','tastytrade_cert')
    ),
    tier TEXT NOT NULL CHECK (tier IN ('canary','paper','live','exit')),
    PRIMARY KEY (broker_order_id, occ_symbol)
);
"""

_INDEX_DDL = (
    "CREATE INDEX IF NOT EXISTS idx_orders_strategy ON orders(strategy_id);",
    "CREATE INDEX IF NOT EXISTS idx_orders_account_status ON orders(account_id, status);",
    "CREATE INDEX IF NOT EXISTS idx_balances_account_as_of " "ON balances(account_id, as_of DESC);",
)

_ARRIVAL_QUOTES_INDEX_DDL = (
    "CREATE INDEX IF NOT EXISTS idx_arrival_quotes_tier ON arrival_quotes(tier);",
)

# Ordered: parents (accounts) before children (balances/positions/orders) before
# grandchildren (fills, arrival_quotes), so a single pass satisfies the
# REFERENCES graph; indexes last. ``CREATE ... IF NOT EXISTS`` makes the whole
# sequence idempotent — running it over a v1 db adds the v2 table in place.
CREATE_STATEMENTS: tuple[str, ...] = (
    _SCHEMA_VERSION_DDL,
    _ACCOUNTS_DDL,
    _BALANCES_DDL,
    _POSITIONS_DDL,
    _ORDERS_DDL,
    _FILLS_DDL,
    _ARRIVAL_QUOTES_DDL,
    *_INDEX_DDL,
    *_ARRIVAL_QUOTES_INDEX_DDL,
)

# v1 -> v2 migration body (registered with the framework in reconciliation.py).
# Additive only: creates ``arrival_quotes`` + its index; no existing table or
# row is touched. The version stamp is the framework's job, not this body's.
MIGRATION_V1_TO_V2_STATEMENTS: tuple[str, ...] = (
    _ARRIVAL_QUOTES_DDL,
    *_ARRIVAL_QUOTES_INDEX_DDL,
)


def migrate_v1_to_v2(conn: sqlite3.Connection) -> None:
    """Apply the v1 -> v2 DDL on an open connection (framework-invoked)."""
    for statement in MIGRATION_V1_TO_V2_STATEMENTS:
        conn.execute(statement)


# Mypy: make the Literal venue type importable without widening at call sites.
VenueLiteral = Literal["alpaca_paper", "tastytrade_cert"]
