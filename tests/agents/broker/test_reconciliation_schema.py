"""Schema invariants for the reconciliation ledger (LOCK-029 amendment-1 §A6).

Covers: idempotent ``init_schema``, WAL pragma, the seven tables (v2 adds the
TCA ``arrival_quotes`` table, LOCK-029 am-002 D4) + their exact columns, the
``CHECK`` constraints, and the ``Decimal``<->``TEXT`` codec. Hermetic -- every
db is a fresh ``tmp_path`` file; no network, no canonical db.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from optionsr.agents.broker.reconciliation import ReconciliationWriter
from optionsr.agents.broker.reconciliation_schema import (
    SCHEMA_VERSION,
    decimal_to_text,
    iso_utc,
    text_to_decimal,
)

_EXPECTED_COLUMNS: dict[str, list[str]] = {
    "schema_version": ["version", "applied_at"],
    "accounts": ["account_id", "venue", "created_at", "last_seen_at"],
    "balances": ["account_id", "as_of", "equity", "cash", "buying_power"],
    "positions": ["account_id", "symbol", "quantity", "avg_cost", "as_of"],
    "orders": [
        "broker_order_id",
        "account_id",
        "strategy_id",
        "status",
        "submitted_at",
        "last_updated_at",
        "spec_json",
        "message",
    ],
    "fills": [
        "broker_order_id",
        "fill_seq",
        "leg_index",
        "occ_symbol",
        "quantity",
        "price",
        "filled_at",
    ],
    "arrival_quotes": [
        "broker_order_id",
        "occ_symbol",
        "bid",
        "ask",
        "mid",
        "snapshot_at",
        "venue",
        "tier",
    ],
}


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "state.db"


def _init(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as writer:
        writer.init_schema()


# --- idempotency + version -------------------------------------------------


def test_init_schema_idempotent_single_version_row(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as writer:
        writer.init_schema()
        writer.init_schema()  # second call must not error
        assert writer.current_version() == SCHEMA_VERSION
    rows = sqlite3.connect(str(db_path)).execute("SELECT COUNT(*) FROM schema_version;").fetchone()
    assert rows[0] == 1


def test_current_version_zero_before_init_then_current_after(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as writer:
        assert writer.current_version() == 0  # no schema_version table yet
        writer.init_schema()
        assert writer.current_version() == SCHEMA_VERSION


# --- WAL -------------------------------------------------------------------


def test_wal_mode_active_after_init(db_path: Path) -> None:
    _init(db_path)
    # WAL is persisted in the db header; a fresh connection reports it.
    mode = sqlite3.connect(str(db_path)).execute("PRAGMA journal_mode;").fetchone()[0]
    assert str(mode).lower() == "wal"


# --- table + column shape --------------------------------------------------


def test_all_seven_tables_present(db_path: Path) -> None:
    _init(db_path)
    conn = sqlite3.connect(str(db_path))
    names = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
    }
    assert set(_EXPECTED_COLUMNS) <= names


@pytest.mark.parametrize("table", sorted(_EXPECTED_COLUMNS))
def test_table_columns_exact(db_path: Path, table: str) -> None:
    _init(db_path)
    conn = sqlite3.connect(str(db_path))
    cols = [row[1] for row in conn.execute(f"PRAGMA table_info({table});").fetchall()]
    assert cols == _EXPECTED_COLUMNS[table]


def test_hot_path_indexes_present(db_path: Path) -> None:
    _init(db_path)
    conn = sqlite3.connect(str(db_path))
    idx = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index';").fetchall()
    }
    assert {
        "idx_orders_strategy",
        "idx_orders_account_status",
        "idx_balances_account_as_of",
    } <= idx


# --- CHECK constraints -----------------------------------------------------


def test_accounts_venue_check_rejects_invalid(db_path: Path) -> None:
    _init(db_path)
    with ReconciliationWriter(db_path) as writer, pytest.raises(sqlite3.IntegrityError):
        writer.upsert_account("ACC1", "ibkr")  # type: ignore[arg-type]


def test_orders_status_check_rejects_invalid(db_path: Path) -> None:
    _init(db_path)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON;")
    ts = iso_utc(datetime(2026, 6, 21, tzinfo=UTC))
    conn.execute(
        "INSERT INTO accounts (account_id, venue, created_at, last_seen_at) "
        "VALUES ('ACC1','alpaca_paper',?,?);",
        (ts, ts),
    )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO orders (broker_order_id, account_id, strategy_id, status, "
            "submitted_at, last_updated_at, spec_json, message) "
            "VALUES ('O1','ACC1','S1','working',?,?,'{}',NULL);",
            (ts, ts),
        )


def test_foreign_key_rejects_orphan_balance(db_path: Path) -> None:
    _init(db_path)
    # Balance for an account that was never upserted -> FK violation (writer opens
    # with PRAGMA foreign_keys=ON).
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON;")
    ts = iso_utc(datetime(2026, 6, 21, tzinfo=UTC))
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO balances (account_id, as_of, equity, cash, buying_power) "
            "VALUES ('GHOST',?,'1','1','1');",
            (ts,),
        )


# --- Decimal codec ---------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        Decimal("0.000001"),
        Decimal("123456789.987654"),
        Decimal("-1.50"),
        Decimal("0"),
        Decimal("-0.000000000001"),
    ],
)
def test_decimal_codec_roundtrip_exact(value: Decimal) -> None:
    assert text_to_decimal(decimal_to_text(value)) == value


def test_decimal_to_text_rejects_float() -> None:
    # A float here would silently lose precision -- reject it loudly.
    with pytest.raises(TypeError):
        decimal_to_text(1.5)  # type: ignore[arg-type]


# --- iso_utc ---------------------------------------------------------------


def test_iso_utc_fixed_width_and_utc() -> None:
    naive = iso_utc(datetime(2026, 6, 21, 0, 0, 0))
    aware = iso_utc(datetime(2026, 6, 21, 0, 0, 0, tzinfo=UTC))
    assert naive == aware == "2026-06-21T00:00:00.000000+00:00"
    # Microsecond timespec is fixed-width so lexical order == chronological order.
    earlier = iso_utc(datetime(2026, 6, 21, 0, 0, 0, tzinfo=UTC))
    later = iso_utc(datetime(2026, 6, 21, 0, 0, 1, tzinfo=UTC))
    assert earlier < later
