"""Read-only reader + sole-writer source-scan guards (LOCK-029 amendment-1 §A6).

Covers: the reader observes the writer's committed state, cannot itself write
(``mode=ro``), the snapshot/positions/open-orders/paper-evidence queries, and two
CI source-scans that enforce the sole-writer boundary (mirrors the L4 adapter's
``no-live-host`` source scan):

  1. no ``src`` module besides ``reconciliation.py`` opens the db read-write
  2. no ``src``/``scripts`` module imports ``ReconciliationWriter`` outside the
     allowlist (the writer module, the package ``__init__`` re-export, the CLI)

Hermetic ``tmp_path`` dbs; the source-scans read tracked files only.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from optionsr.agents.broker.reconciliation import ReconciliationWriter
from optionsr.agents.broker.reconciliation_reader import ReconciliationReader
from optionsr.agents.broker.reconciliation_schema import BalanceSnapshot
from optionsr.contracts import OrderLeg, OrderResult, OrderSpec

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SRC_ROOT = _REPO_ROOT / "src" / "optionsr"
_SCRIPTS_ROOT = _REPO_ROOT / "scripts"

_T1 = datetime(2026, 6, 21, 0, 0, 0, tzinfo=UTC)
_T2 = datetime(2026, 6, 21, 0, 5, 0, tzinfo=UTC)
_OCC = "AAPL  260116C00150000"


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "state.db"


def _spec() -> OrderSpec:
    return OrderSpec(
        legs=[OrderLeg(occ_symbol=_OCC, action="BUY_TO_OPEN", quantity=1)],
        limit_price=Decimal("-1.50"),
    )


def _result(order_id: str, status: str, at: datetime) -> OrderResult:
    return OrderResult(order_id=order_id, status=status, submitted_at=at, message=None)  # type: ignore[arg-type]


# --- reader sees committed writes (concurrent; WAL) ------------------------


def test_reader_sees_writer_commits_concurrently(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.record_balance(
            BalanceSnapshot("ACC1", _T1, Decimal("100"), Decimal("50"), Decimal("200"))
        )
        # Reader opened while the writer is still holding the db (WAL concurrency).
        snap = ReconciliationReader(db_path).snapshot("ACC1")
    assert snap.equity == Decimal("100")
    assert snap.cash == Decimal("50")
    assert snap.buying_power == Decimal("200")


def test_reader_cannot_write(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
    reader = ReconciliationReader(db_path)
    with reader._connect() as conn, pytest.raises(sqlite3.OperationalError):
        conn.execute(
            "INSERT INTO accounts (account_id, venue, created_at, last_seen_at) "
            "VALUES ('X','alpaca_paper','t','t');"
        )


def test_immutable_reader_reads_frozen_snapshot(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.record_balance(
            BalanceSnapshot("ACC1", _T1, Decimal("100"), Decimal("50"), Decimal("200"))
        )
    # immutable=1 ignores the WAL; checkpoint so the main db file carries the data.
    chk = sqlite3.connect(str(db_path))
    chk.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    chk.close()
    snap = ReconciliationReader(db_path, immutable=True).snapshot("ACC1")
    assert snap.equity == Decimal("100")


# --- snapshot --------------------------------------------------------------


def test_snapshot_returns_latest_balance_with_positions(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.record_balance(
            BalanceSnapshot("ACC1", _T1, Decimal("100"), Decimal("50"), Decimal("200"))
        )
        w.record_balance(
            BalanceSnapshot("ACC1", _T2, Decimal("111"), Decimal("60"), Decimal("222"))
        )
        w.upsert_position("ACC1", "AAPL", Decimal("10"), Decimal("150"), _T2)
    snap = ReconciliationReader(db_path).snapshot("ACC1")
    assert snap.as_of == _T2  # latest
    assert snap.equity == Decimal("111")
    assert snap.positions == {"AAPL": Decimal("10")}


def test_snapshot_raises_for_unknown_account(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
    with pytest.raises(KeyError):
        ReconciliationReader(db_path).snapshot("NOPE")


def test_positions_excludes_flat(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.upsert_position("ACC1", "AAPL", Decimal("10"), Decimal("150"), _T1)
        w.upsert_position("ACC1", "TSLA", Decimal("0"), Decimal("0"), _T1)  # flat
    positions = ReconciliationReader(db_path).positions("ACC1")
    assert positions == {"AAPL": Decimal("10")}


# --- open_orders -----------------------------------------------------------


def test_open_orders_filters_terminal_and_by_strategy(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        w.record_order("ACC1", "S1", _result("O1", "received", _T1), _spec(), observed_at=_T1)
        w.record_order("ACC1", "S1", _result("O2", "filled", _T1), _spec(), observed_at=_T1)
        w.record_order("ACC1", "S2", _result("O3", "live", _T1), _spec(), observed_at=_T1)
    reader = ReconciliationReader(db_path)
    assert {o["broker_order_id"] for o in reader.open_orders("ACC1")} == {"O1", "O3"}
    assert {o["broker_order_id"] for o in reader.open_orders("ACC1", "S1")} == {"O1"}


# --- orders_missing_fills (fill-evidence backfill candidates) ---------------


def test_orders_missing_fills_selects_backfill_candidates(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        # O1: reached the venue, zero fill rows -> candidate.
        w.record_order("ACC1", "S1", _result("O1", "received", _T1), _spec(), observed_at=_T1)
        # O2: already carries a fill row -> not a candidate.
        w.record_order("ACC1", "S1", _result("O2", "filled", _T1), _spec(), observed_at=_T1)
        w.record_fill("O2", 1, 0, _OCC, Decimal("1"), Decimal("1.10"), _T1)
        # O3: cancelled orders MAY carry partial fills at the venue -> candidate.
        w.record_order("ACC1", "S1", _result("O3", "cancelled", _T1), _spec(), observed_at=_T1)
        # O4/O5: by definition never executed at the venue -> excluded.
        w.record_order("ACC1", "S1", _result("O4", "rejected", _T1), _spec(), observed_at=_T1)
        w.record_order("ACC1", "S1", _result("O5", "dry_run", _T1), _spec(), observed_at=_T1)
        # Another account's order is not this account's business.
        w.upsert_account("ACC2", "alpaca_paper", seen_at=_T1)
        w.record_order("ACC2", "S1", _result("O6", "received", _T1), _spec(), observed_at=_T1)
    reader = ReconciliationReader(db_path)
    assert [o["broker_order_id"] for o in reader.orders_missing_fills("ACC1")] == ["O1", "O3"]


# --- paper_evidence --------------------------------------------------------


def test_paper_evidence_windowed_bundle(db_path: Path) -> None:
    since = datetime(2026, 6, 21, 0, 2, 0, tzinfo=UTC)
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("ACC1", "alpaca_paper", seen_at=_T1)
        # before window -> excluded
        w.record_order("ACC1", "S1", _result("OLD", "filled", _T1), _spec(), observed_at=_T1)
        w.record_fill("OLD", 1, 0, _OCC, Decimal("1"), Decimal("9.99"), _T1)
        # in window
        w.record_order("ACC1", "S1", _result("O1", "filled", _T2), _spec(), observed_at=_T2)
        w.record_order("ACC1", "S1", _result("O2", "filled", _T2), _spec(), observed_at=_T2)
        w.record_fill("O1", 1, 0, _OCC, Decimal("1"), Decimal("2.00"), _T2)
        w.record_fill("O2", 1, 0, _OCC, Decimal("-1"), Decimal("3.00"), _T2)
    ev = ReconciliationReader(db_path).paper_evidence("S1", since)
    assert ev["order_count"] == 2  # OLD excluded
    assert ev["fill_count"] == 2  # only O1/O2 fills
    assert ev["gross_pnl"] == Decimal("1.00")  # -(2.00*1) + -(3.00*-1)
    assert ev["first_order_at"] is not None
    assert ev["last_order_at"] is not None


def test_paper_evidence_empty_window(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
    ev = ReconciliationReader(db_path).paper_evidence("S1", _T1)
    assert ev["order_count"] == 0
    assert ev["fill_count"] == 0
    assert ev["gross_pnl"] == Decimal("0")
    assert ev["first_order_at"] is None
    assert ev["last_order_at"] is None


# --- sole-writer source-scan guards (CI) -----------------------------------


def test_only_reconciliation_opens_db_read_write() -> None:
    """Only reconciliation.py opens the ledger ``state.db`` read-write (§A6).

    A module "touches the ledger" if it both calls ``sqlite3.connect`` and names
    the ledger (the ``state.db`` literal or the ``CANONICAL_DB_PATH`` constant);
    such a module must open ``mode=ro`` (the URI may be built by a helper, so the
    token is accepted anywhere in the file). Unrelated sqlite usage on some other
    db is out of scope.
    """
    offenders: list[str] = []
    for path in sorted(_SRC_ROOT.rglob("*.py")):
        if path.name == "reconciliation.py":
            continue  # the sole writer
        text = path.read_text(encoding="utf-8")
        if "sqlite3.connect" not in text:
            continue
        touches_ledger = "state.db" in text or "CANONICAL_DB_PATH" in text
        if touches_ledger and "mode=ro" not in text:
            offenders.append(str(path.relative_to(_SRC_ROOT)))
    assert offenders == [], (
        "sole-writer violation (§A6): only reconciliation.py may open state.db "
        f"read-write; these modules open the ledger without mode=ro: {offenders}"
    )


def test_no_module_imports_reconciliation_writer_outside_allowlist() -> None:
    """``ReconciliationWriter`` is referenced only by the writer, the package
    ``__init__`` re-export, and the init CLI -- never by an arbitrary consumer."""
    allow = {
        "src/optionsr/agents/broker/reconciliation.py",
        "src/optionsr/agents/broker/__init__.py",
        "scripts/init_state_db.py",
        # The reconciliation/paper-cycle driver (LOCK-029 am-002): the one
        # process that polls the adapter and records orders/fills/arrival
        # quotes -- exactly the follow-up consumer §A6 reserved the writer for.
        "scripts/broker/run_paper_cycle.py",
    }
    offenders: list[str] = []
    for root in (_SRC_ROOT, _SCRIPTS_ROOT):
        for path in sorted(root.rglob("*.py")):
            rel = path.relative_to(_REPO_ROOT).as_posix()
            if rel in allow:
                continue
            if "ReconciliationWriter" in path.read_text(encoding="utf-8"):
                offenders.append(rel)
    assert (
        offenders == []
    ), f"ReconciliationWriter referenced outside the sole-writer allowlist: {offenders}"
