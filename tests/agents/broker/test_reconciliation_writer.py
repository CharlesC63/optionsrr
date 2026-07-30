"""Writer API + migration framework (LOCK-029 amendment-1 §A6).

Covers ON CONFLICT upsert semantics, fill idempotency, exact Decimal round-trip,
non-empty validation, the post-close ``ProgrammingError``, and the migration
framework (no-op, run+replay, missing-path). Hermetic ``tmp_path`` dbs only.
"""

from __future__ import annotations

import sqlite3
import subprocess
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from optionsr.agents.broker.reconciliation import (
    MIGRATIONS,
    ReconciliationError,
    ReconciliationWriter,
    init_state_db,
    register_migration,
)
from optionsr.agents.broker.reconciliation_schema import (
    CREATE_STATEMENTS,
    SCHEMA_VERSION,
    BalanceSnapshot,
    iso_utc,
    text_to_decimal,
)
from optionsr.contracts import OrderLeg, OrderResult, OrderSpec

_T1 = datetime(2026, 6, 21, 0, 0, 0, tzinfo=UTC)
_T2 = datetime(2026, 6, 21, 0, 5, 0, tzinfo=UTC)
_OCC = "AAPL  260116C00150000"


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "state.db"


def _raw(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _spec(limit: str = "-1.50") -> OrderSpec:
    return OrderSpec(
        legs=[OrderLeg(occ_symbol=_OCC, action="BUY_TO_OPEN", quantity=1)],
        limit_price=Decimal(limit),
    )


def _result(
    order_id: str = "O1",
    status: str = "received",
    at: datetime = _T1,
    message: str | None = None,
) -> OrderResult:
    return OrderResult(order_id=order_id, status=status, submitted_at=at, message=message)  # type: ignore[arg-type]


# --- order upsert ----------------------------------------------------------


def test_record_order_upserts_status_and_advances_last_updated(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.record_order("ACC1", "S1", _result("O1", "received", _T1), _spec(), observed_at=_T1)
        first = (
            _raw(db_path)
            .execute("SELECT status, last_updated_at FROM orders WHERE broker_order_id='O1';")
            .fetchone()
        )
        w.record_order("ACC1", "S1", _result("O1", "filled", _T1), _spec(), observed_at=_T2)

    rows = (
        _raw(db_path)
        .execute("SELECT broker_order_id, status, submitted_at, last_updated_at FROM orders;")
        .fetchall()
    )
    assert len(rows) == 1  # upsert, not duplicate
    assert rows[0]["status"] == "filled"
    assert rows[0]["last_updated_at"] > first["last_updated_at"]  # advanced
    assert rows[0]["last_updated_at"] > rows[0]["submitted_at"]


def test_record_order_persists_spec_json_and_message(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.record_order("ACC1", "S1", _result("O1", "rejected", _T1, message="halt"), _spec("-1.50"))
    row = (
        _raw(db_path)
        .execute("SELECT spec_json, message FROM orders WHERE broker_order_id='O1';")
        .fetchone()
    )
    assert row["message"] == "halt"
    # limit_price serialised as a string (no float coercion) inside spec_json.
    assert '"limit_price":"-1.50"' in row["spec_json"]


def test_record_order_rejects_empty_strategy_id(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        with pytest.raises(ValueError, match="strategy_id"):
            w.record_order("ACC1", "", _result(), _spec())


# --- fill idempotency ------------------------------------------------------


def test_record_fill_idempotent(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.record_order("ACC1", "S1", _result("O1", "filled", _T1), _spec())
        for _ in range(2):
            w.record_fill("O1", 1, 0, _OCC, Decimal("1"), Decimal("2.00"), _T1)
    count = _raw(db_path).execute("SELECT COUNT(*) FROM fills;").fetchone()[0]
    assert count == 1


# --- position upsert -------------------------------------------------------


def test_upsert_position_updates_in_place(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.upsert_position("ACC1", "AAPL", Decimal("10"), Decimal("150.00"), _T1)
        w.upsert_position("ACC1", "AAPL", Decimal("-5"), Decimal("148.25"), _T2)
    rows = (
        _raw(db_path)
        .execute("SELECT quantity, avg_cost, as_of FROM positions WHERE account_id='ACC1';")
        .fetchall()
    )
    assert len(rows) == 1
    assert text_to_decimal(rows[0]["quantity"]) == Decimal("-5")
    assert text_to_decimal(rows[0]["avg_cost"]) == Decimal("148.25")


# --- account upsert --------------------------------------------------------


def test_upsert_account_preserves_created_advances_last_seen(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T2)
    row = (
        _raw(db_path)
        .execute("SELECT created_at, last_seen_at FROM accounts WHERE account_id='ACC1';")
        .fetchone()
    )
    assert row["created_at"] < row["last_seen_at"]  # created_at frozen at first sight


# --- exact Decimal round-trip ----------------------------------------------


def test_decimal_fields_roundtrip_exactly(db_path: Path) -> None:
    equity = Decimal("123456789.987654")
    cash = Decimal("0.000001")
    bp = Decimal("1000000.500000")
    qty = Decimal("-0.000000000001")
    price = Decimal("0.000001")
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.record_balance(BalanceSnapshot("ACC1", _T1, equity, cash, bp))
        w.upsert_position("ACC1", "AAPL", qty, price, _T1)
        w.record_order("ACC1", "S1", _result("O1", "filled", _T1), _spec())
        w.record_fill("O1", 1, 0, _OCC, qty, price, _T1)
    conn = _raw(db_path)
    bal = conn.execute("SELECT equity, cash, buying_power FROM balances;").fetchone()
    assert text_to_decimal(bal["equity"]) == equity
    assert text_to_decimal(bal["cash"]) == cash
    assert text_to_decimal(bal["buying_power"]) == bp
    fill = conn.execute("SELECT quantity, price FROM fills;").fetchone()
    assert text_to_decimal(fill["quantity"]) == qty
    assert text_to_decimal(fill["price"]) == price


# --- replay idempotency (identical db state) -------------------------------


def test_full_replay_converges_to_identical_state(db_path: Path) -> None:
    def feed(w: ReconciliationWriter) -> None:
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.record_balance(
            BalanceSnapshot("ACC1", _T1, Decimal("100"), Decimal("50"), Decimal("200"))
        )
        w.upsert_position("ACC1", "AAPL", Decimal("10"), Decimal("150"), _T1)
        w.record_order("ACC1", "S1", _result("O1", "filled", _T1), _spec(), observed_at=_T1)
        w.record_fill("O1", 1, 0, _OCC, Decimal("10"), Decimal("2.00"), _T1)

    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        feed(w)
    dump1 = _dump(db_path)
    with ReconciliationWriter(db_path) as w:
        feed(w)  # replay the same event stream
    dump2 = _dump(db_path)
    assert dump1 == dump2


def _dump(db_path: Path) -> dict[str, list[tuple]]:
    conn = sqlite3.connect(str(db_path))
    out: dict[str, list[tuple]] = {}
    for table in ("accounts", "balances", "positions", "orders", "fills"):
        out[table] = sorted(conn.execute(f"SELECT * FROM {table};").fetchall())
    return out


# --- post-close terminal ---------------------------------------------------


def test_write_after_close_raises_programming_error(db_path: Path) -> None:
    w = ReconciliationWriter(db_path)
    w.init_schema()
    w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
    w.close()
    with pytest.raises(sqlite3.ProgrammingError):
        w.upsert_account("ACC2", "alpaca_paper", seen_at=_T2)


def test_close_is_idempotent(db_path: Path) -> None:
    w = ReconciliationWriter(db_path)
    w.init_schema()
    w.close()
    w.close()  # no error


# --- migration framework ---------------------------------------------------


def _init_v1(db_path: Path) -> None:
    """Build a faithful schema-v1 db (pre-``arrival_quotes``), stamped v1."""
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL;")
    for statement in CREATE_STATEMENTS:
        if "arrival_quotes" in statement:
            continue
        conn.execute(statement)
    conn.execute(
        "INSERT INTO schema_version (version, applied_at) VALUES (1, ?);",
        (iso_utc(_T1),),
    )
    conn.commit()
    conn.close()


def test_migrate_noop_same_version(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.migrate(SCHEMA_VERSION, SCHEMA_VERSION)  # no-op, no error
        assert w.current_version() == SCHEMA_VERSION


def test_migrate_runs_then_replays_idempotently(db_path: Path) -> None:
    def fake(conn: sqlite3.Connection) -> None:
        conn.execute("CREATE TABLE IF NOT EXISTS migration_marker (id INTEGER);")

    _init_v1(db_path)
    with ReconciliationWriter(db_path, migrations={(1, 2): fake}) as w:
        w.migrate(1, 2)
        assert w.current_version() == 2
        tables = {r[0] for r in w._c.execute("SELECT name FROM sqlite_master WHERE type='table';")}
        assert "migration_marker" in tables
        w.migrate(1, 2)  # replay -> no-op
        assert w.current_version() == 2


def test_migrate_missing_path_raises(db_path: Path) -> None:
    _init_v1(db_path)
    with ReconciliationWriter(db_path, migrations={}) as w:  # empty registry
        with pytest.raises(ReconciliationError, match="no migration path from 1 to 2"):
            w.migrate(1, 2)


def test_default_registry_migrates_v1_to_v2_arrival_quotes(db_path: Path) -> None:
    """The shipped (1, 2) migration adds ``arrival_quotes`` and stamps v2."""
    _init_v1(db_path)
    with ReconciliationWriter(db_path) as w:  # default (global) registry
        assert w.current_version() == 1
        w.migrate(1, 2)
        assert w.current_version() == 2
    tables = {
        r[0] for r in _raw(db_path).execute("SELECT name FROM sqlite_master WHERE type='table';")
    }
    assert "arrival_quotes" in tables


def test_register_migration_populates_global_registry() -> None:
    def fake(conn: sqlite3.Connection) -> None:
        return None

    register_migration(9, 10, fake)
    try:
        assert MIGRATIONS[(9, 10)] is fake
    finally:
        MIGRATIONS.pop((9, 10), None)


# --- init_state_db (function + CLI) ----------------------------------------

_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "init_state_db.py"


def test_init_state_db_function_creates_current_version_wal(db_path: Path) -> None:
    assert init_state_db(db_path) == SCHEMA_VERSION
    assert init_state_db(db_path) == SCHEMA_VERSION  # idempotent
    conn = sqlite3.connect(str(db_path))
    assert str(conn.execute("PRAGMA journal_mode;").fetchone()[0]).lower() == "wal"
    assert conn.execute("SELECT MAX(version) FROM schema_version;").fetchone()[0] == SCHEMA_VERSION


def test_cli_creates_db_and_is_idempotent(tmp_path: Path) -> None:
    target = tmp_path / "cli.db"
    first = subprocess.run(
        [sys.executable, str(_SCRIPT), "--db-path", str(target)],
        capture_output=True,
        text=True,
    )
    assert first.returncode == 0, first.stderr
    assert target.is_file()
    # Second run must also succeed (idempotent) and exit 0.
    second = subprocess.run(
        [sys.executable, str(_SCRIPT), "--db-path", str(target)],
        capture_output=True,
        text=True,
    )
    assert second.returncode == 0, second.stderr
    conn = sqlite3.connect(str(target))
    assert conn.execute("SELECT MAX(version) FROM schema_version;").fetchone()[0] == SCHEMA_VERSION


def test_cli_exit_1_on_error(tmp_path: Path) -> None:
    # A path whose parent is a regular file cannot be created -> error -> exit 1.
    not_a_dir = tmp_path / "afile"
    not_a_dir.write_text("x", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(_SCRIPT), "--db-path", str(not_a_dir / "nested.db")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "error:" in result.stderr
