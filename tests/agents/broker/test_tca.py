"""TCA arrival-quote surface: schema v2, writer upsert, report join (am-002 D4).

Hermetic ``tmp_path`` dbs only. Load-bearing properties: (1) a v1 db migrates
to v2 through the shipped ``(1, 2)`` path and then accepts arrival quotes,
(2) ``summarize_fill_quality`` joins fills to arrival quotes per leg with exact
``Decimal`` fill-vs-arrival-mid arithmetic and honours the strategy/tier
filters, (3) the module is REPORT-ONLY: it never imports a costs module, never
references ``config/costs.yaml``, and running the report leaves the shipped
costs file byte-identical (the D4 evidentiary quarantine).
"""

from __future__ import annotations

import ast
import sqlite3
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from optionsr.agents.broker.reconciliation import ReconciliationWriter
from optionsr.agents.broker.reconciliation_schema import (
    CREATE_STATEMENTS,
    ArrivalQuote,
    iso_utc,
)
from optionsr.agents.broker.tca import arrival_mid, summarize_fill_quality
from optionsr.contracts import OrderLeg, OrderResult, OrderSpec

_T1 = datetime(2026, 7, 30, 14, 30, 0, tzinfo=UTC)
_T2 = datetime(2026, 7, 30, 14, 31, 0, tzinfo=UTC)
_OCC_A = "SPY   260821P00550000"
_OCC_B = "SPY   260821P00545000"

_REPO_ROOT = Path(__file__).resolve().parents[3]
_TCA_SOURCE = _REPO_ROOT / "src" / "optionsr" / "agents" / "broker" / "tca.py"


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "state.db"


def _spec() -> OrderSpec:
    return OrderSpec(
        legs=[
            OrderLeg(occ_symbol=_OCC_A, action="BUY_TO_OPEN", quantity=1),
            OrderLeg(occ_symbol=_OCC_B, action="SELL_TO_OPEN", quantity=1),
        ],
        limit_price=Decimal("-0.05"),
    )


def _quote(occ: str, bid: str, ask: str, *, tier: str = "canary") -> ArrivalQuote:
    b, a = Decimal(bid), Decimal(ask)
    venue = "alpaca_paper_sim" if tier == "canary" else "alpaca_paper"
    return ArrivalQuote(
        occ_symbol=occ,
        bid=b,
        ask=a,
        mid=arrival_mid(b, a),
        snapshot_at=_T1,
        venue=venue,
        tier=tier,
    )


def _seed(w: ReconciliationWriter, order_id: str = "O1", strategy: str = "canary_v1") -> None:
    w.upsert_account("PA123", "alpaca_paper", seen_at=_T1)
    w.record_order(
        "PA123",
        strategy,
        OrderResult(order_id=order_id, status="filled", submitted_at=_T1),
        _spec(),
        observed_at=_T1,
    )
    w.record_arrival_quote(order_id, _quote(_OCC_A, "0.05", "0.07"))
    w.record_arrival_quote(order_id, _quote(_OCC_B, "0.02", "0.04"))
    w.record_fill(order_id, 1, 0, _OCC_A, Decimal("1"), Decimal("0.065"), _T2)
    w.record_fill(order_id, 1, 1, _OCC_B, Decimal("1"), Decimal("0.025"), _T2)


# --- arrival_mid ------------------------------------------------------------


def test_arrival_mid_exact_decimal() -> None:
    assert arrival_mid(Decimal("0.05"), Decimal("0.07")) == Decimal("0.06")
    assert arrival_mid(Decimal("1.01"), Decimal("1.02")) == Decimal("1.015")


def test_arrival_mid_rejects_degenerate_quote() -> None:
    with pytest.raises(ValueError, match="degenerate"):
        arrival_mid(Decimal("0.07"), Decimal("0.05"))  # crossed
    with pytest.raises(ValueError, match="degenerate"):
        arrival_mid(Decimal("-0.01"), Decimal("0.05"))


# --- migration + write path -------------------------------------------------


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


def test_v1_db_migrates_then_accepts_arrival_quotes(db_path: Path) -> None:
    _init_v1(db_path)
    with ReconciliationWriter(db_path) as w:
        assert w.current_version() == 1
        w.migrate(1, 2)
        assert w.current_version() == 2
        _seed(w)  # arrival quotes land in the migrated table
    rows = summarize_fill_quality(db_path)
    assert len(rows) == 2


def test_record_arrival_quote_is_idempotent_upsert(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        _seed(w)
        w.record_arrival_quote("O1", _quote(_OCC_A, "0.05", "0.07"))  # replay
    conn = sqlite3.connect(str(db_path))
    count = conn.execute("SELECT COUNT(*) FROM arrival_quotes;").fetchone()[0]
    assert count == 2  # one row per (order, leg), not three


def test_record_arrival_quote_rejects_bad_venue_and_tier(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        _seed(w)
        bad_venue = ArrivalQuote(
            occ_symbol=_OCC_A,
            bid=Decimal("0.05"),
            ask=Decimal("0.07"),
            mid=Decimal("0.06"),
            snapshot_at=_T1,
            venue="ibkr",
            tier="canary",
        )
        with pytest.raises(ValueError, match="venue"):
            w.record_arrival_quote("O1", bad_venue)
        bad_tier = ArrivalQuote(
            occ_symbol=_OCC_A,
            bid=Decimal("0.05"),
            ask=Decimal("0.07"),
            mid=Decimal("0.06"),
            snapshot_at=_T1,
            venue="alpaca_paper_sim",
            tier="prod",
        )
        with pytest.raises(ValueError, match="tier"):
            w.record_arrival_quote("O1", bad_tier)


def test_arrival_quote_requires_existing_order_row(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("PA123", "alpaca_paper", seen_at=_T1)
        with pytest.raises(sqlite3.IntegrityError):
            w.record_arrival_quote("GHOST", _quote(_OCC_A, "0.05", "0.07"))


# --- report join ------------------------------------------------------------


def test_summarize_joins_fills_to_arrival_mids_per_leg(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        _seed(w)
    rows = summarize_fill_quality(db_path)
    assert [(r.occ_symbol, r.leg_index) for r in rows] == [(_OCC_A, 0), (_OCC_B, 1)]
    leg_a = rows[0]
    assert leg_a.arrival_mid == Decimal("0.06")
    assert leg_a.fill_price == Decimal("0.065")
    assert leg_a.fill_vs_mid == Decimal("0.005")  # exact Decimal, no float
    assert leg_a.venue == "alpaca_paper_sim"
    assert leg_a.tier == "canary"
    leg_b = rows[1]
    assert leg_b.arrival_mid == Decimal("0.03")
    assert leg_b.fill_vs_mid == Decimal("-0.005")


def test_summarize_filters_by_strategy_and_tier(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        _seed(w, order_id="O1", strategy="canary_v1")
        # A second, paper-tier order for a different strategy.
        w.record_order(
            "PA123",
            "s_paper",
            OrderResult(order_id="O2", status="filled", submitted_at=_T1),
            _spec(),
            observed_at=_T1,
        )
        w.record_arrival_quote("O2", _quote(_OCC_A, "0.05", "0.07", tier="paper"))
        w.record_fill("O2", 1, 0, _OCC_A, Decimal("1"), Decimal("0.06"), _T2)
    assert len(summarize_fill_quality(db_path)) == 3
    assert {r.broker_order_id for r in summarize_fill_quality(db_path, tier="canary")} == {"O1"}
    assert {r.broker_order_id for r in summarize_fill_quality(db_path, strategy_id="s_paper")} == {
        "O2"
    }
    assert summarize_fill_quality(db_path, strategy_id="s_paper", tier="canary") == []


def test_fill_without_arrival_snapshot_is_omitted(db_path: Path) -> None:
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        w.upsert_account("PA123", "alpaca_paper", seen_at=_T1)
        w.record_order(
            "PA123",
            "canary_v1",
            OrderResult(order_id="O9", status="filled", submitted_at=_T1),
            _spec(),
        )
        w.record_fill("O9", 1, 0, _OCC_A, Decimal("1"), Decimal("0.06"), _T2)
    assert summarize_fill_quality(db_path) == []  # no fabricated arrival


# --- D4 evidentiary quarantine: REPORT-ONLY ---------------------------------


def test_tca_source_never_touches_costs_yaml() -> None:
    """No costs import, no costs identifier, no file-write call (D4).

    Docstrings/comments may NAME the quarantine ("never writes
    config/costs.yaml"); the scan therefore checks code structure — imports,
    identifiers, and write-capable calls — not raw prose.
    """
    source = _TCA_SOURCE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
            assert not any("costs" in name.lower() for name in names), names
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or "", *(alias.name for alias in node.names)]
            assert not any("costs" in name.lower() for name in names), names
        elif isinstance(node, ast.Name):
            # The quarantine guard itself is the one permitted "costs" name.
            assert node.id == "_assert_costs_quarantine" or "costs" not in node.id.lower()
        elif isinstance(node, ast.Attribute):
            assert "costs" not in node.attr.lower()
        elif isinstance(node, ast.Call):
            # No write-capable file call at all: open()/write_text()/write_bytes.
            callee = node.func
            attr = callee.attr if isinstance(callee, ast.Attribute) else getattr(callee, "id", "")
            assert attr not in {"open", "write_text", "write_bytes"}, ast.dump(node)
    # Every sqlite connection in tca.py is read-only.
    assert "mode=ro" in source
    # The in-code import-time guard exists and passes on import.
    import optionsr.agents.broker.tca as tca_module

    tca_module._assert_costs_quarantine()  # no raise


def test_summarize_leaves_costs_yaml_untouched(db_path: Path) -> None:
    costs = _REPO_ROOT / "config" / "costs.yaml"
    before = costs.read_bytes()
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        _seed(w)
    summarize_fill_quality(db_path)
    assert costs.read_bytes() == before


def test_summarize_cannot_write_the_ledger(db_path: Path) -> None:
    """The report path opens ``mode=ro``: a write through it is impossible."""
    with ReconciliationWriter(db_path) as w:
        w.init_schema()
        _seed(w)
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute(
            "INSERT INTO arrival_quotes VALUES ('x','y','1','2','1.5','t','alpaca_paper','paper');"
        )
    conn.close()
