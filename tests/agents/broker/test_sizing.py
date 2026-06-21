"""Hermetic tests for the L2 Sizing node (LOCK-029 amendment-1 §A3).

No network, no SDK, no real filesystem outside ``tmp_path``. A fake account
reader is injected for the node tests; the ``account_state`` section builds a
schema-versioned sqlite db inline under ``tmp_path``. Determinism, contract
preservation (LOCK-028 limit_price sign convention) and counts-only activity
logging are the load-bearing checks.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from optionsr.agents.broker import (
    AccountSnapshot,
    AccountStateError,
    SizingError,
    SizingNode,
    SizingResult,
    SqliteAccountStateReader,
)
from optionsr.agents.broker.account_state import SCHEMA_VERSION, readonly_connect
from optionsr.agents.broker.symbology import occ_symbol
from optionsr.contracts import OrderLeg, OrderSpec
from optionsr.lib.activity_log import read_activity

_FIXED_CLOCK = datetime(2026, 6, 21, 12, 0, 0, tzinfo=UTC)


def _read_recent(activity_root: Path) -> list[dict[str, object]]:
    """Read the broker activity ledger for the current + previous UTC day.

    The durable ledger partitions by real wall-clock day (OBSERVABILITY_POLICY),
    which is independent of the node's injected clock. Reading both days makes
    the lookup immune to a UTC-midnight rollover landing between the write and
    this read.
    """
    now = datetime.now(UTC)
    days = {now.strftime("%Y-%m-%d"), (now - timedelta(days=1)).strftime("%Y-%m-%d")}
    out: list[dict[str, object]] = []
    for day in sorted(days):
        out.extend(read_activity("broker", day, activity_root=activity_root))
    return out


# OCC-21 option symbols (root space-padded to 6 chars).
_CALL_5000 = occ_symbol("SPXW", date(2026, 6, 18), "C", 5000)
_CALL_5100 = occ_symbol("SPXW", date(2026, 6, 18), "C", 5100)


def _snapshot(equity: str = "100000.00") -> AccountSnapshot:
    return AccountSnapshot(
        equity=Decimal(equity),
        cash=Decimal("100000.00"),
        positions={},
        as_of=_FIXED_CLOCK,
    )


class FakeReader:
    """Injected account reader returning a fixed snapshot (no I/O)."""

    def __init__(self, snapshot: AccountSnapshot | None = None) -> None:
        self._snapshot = snapshot if snapshot is not None else _snapshot()

    def snapshot(self) -> AccountSnapshot:
        return self._snapshot


def _node(
    tmp_path: Path, *, equity: str = "100000.00", edge_root: Path | None = None
) -> SizingNode:
    return SizingNode(
        account_state_reader=FakeReader(_snapshot(equity)),
        edge_stats_root=edge_root if edge_root is not None else tmp_path / "strategies",
        clock=lambda: _FIXED_CLOCK,
        activity_root=tmp_path / "activity",
    )


def _vertical(limit: str = "-2.00") -> OrderSpec:
    """A two-leg debit call vertical with placeholder quantities."""
    return OrderSpec(
        legs=[
            OrderLeg(occ_symbol=_CALL_5000, action="BUY_TO_OPEN", quantity=1),
            OrderLeg(occ_symbol=_CALL_5100, action="SELL_TO_OPEN", quantity=1),
        ],
        limit_price=Decimal(limit),
    )


def _equity_order(limit: str = "-150.00") -> OrderSpec:
    """A single equity leg (occ_symbol is a bare ticker, not an OCC-21 symbol)."""
    return OrderSpec(
        legs=[OrderLeg(occ_symbol="AAPL", action="BUY_TO_OPEN", quantity=1)],
        limit_price=Decimal(limit),
    )


def _write_edge_stats(root: Path, strategy_id: str, *, mean: float, var: float) -> None:
    d = root / strategy_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "edge_stats.json").write_text(json.dumps({"mean": mean, "var": var}), encoding="utf-8")


# ---------------------------------------------------------------------------
# per-rule correctness
# ---------------------------------------------------------------------------


def test_fixed_contracts_all_legs_get_count(tmp_path: Path) -> None:
    node = _node(tmp_path)
    result = node.size(
        _vertical(), strategy_id="s", rule="fixed_contracts", params={"contracts": 4}
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [4, 4]
    assert result.rule == "fixed_contracts"
    assert result.inputs == {"contracts": 4}


def test_fixed_contracts_rejects_non_positive(tmp_path: Path) -> None:
    node = _node(tmp_path)
    with pytest.raises(SizingError, match="contracts > 0"):
        node.size(_vertical(), strategy_id="s", rule="fixed_contracts", params={"contracts": 0})


def test_fixed_contracts_requires_param(tmp_path: Path) -> None:
    node = _node(tmp_path)
    with pytest.raises(SizingError, match=r"params\['contracts'\]"):
        node.size(_vertical(), strategy_id="s", rule="fixed_contracts", params={})


def test_fixed_notional_equity(tmp_path: Path) -> None:
    node = _node(tmp_path)
    result = node.size(
        _equity_order(),
        strategy_id="s",
        rule="fixed_notional",
        params={"target_notional": "10000", "spot_price": "150"},
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [66]
    assert result.inputs["is_option"] is False


def test_fixed_notional_equity_zero_floor_warns(tmp_path: Path) -> None:
    node = _node(tmp_path)
    result = node.size(
        _equity_order(),
        strategy_id="s",
        rule="fixed_notional",
        params={"target_notional": "10", "spot_price": "150"},
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [1]
    assert len(result.warnings) == 1


def test_fixed_notional_option_vertical(tmp_path: Path) -> None:
    node = _node(tmp_path)
    result = node.size(
        _vertical("-2.00"),
        strategy_id="s",
        rule="fixed_notional",
        params={"target_notional": "10000"},
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [50, 50]
    assert result.inputs["is_option"] is True


def test_fixed_notional_requires_target(tmp_path: Path) -> None:
    node = _node(tmp_path)
    with pytest.raises(SizingError, match=r"params\['target_notional'\]"):
        node.size(_vertical(), strategy_id="s", rule="fixed_notional", params={})


def test_kelly_capped_caps_and_sizes(tmp_path: Path) -> None:
    edge_root = tmp_path / "strategies"
    _write_edge_stats(edge_root, "strat1", mean=0.01, var=0.02)  # kelly = 0.5
    node = _node(tmp_path, equity="100000.00", edge_root=edge_root)
    # min(0.5, 0.25) * 100000 = 25000; one $5.00 package costs 500 -> 50 packages.
    result = node.size(
        _vertical("-5.00"),
        strategy_id="strat1",
        rule="kelly_capped",
        params={"kelly_cap": 0.25},
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [50, 50]
    assert result.inputs["applied_fraction"] == 0.25
    assert result.inputs["target_notional"] == Decimal("25000")


def test_kelly_capped_uses_default_cap_from_yaml(tmp_path: Path) -> None:
    # No kelly_cap in params -> falls back to sizing_defaults.yaml (0.25).
    edge_root = tmp_path / "strategies"
    _write_edge_stats(edge_root, "strat1", mean=0.01, var=0.02)
    node = _node(tmp_path, equity="100000.00", edge_root=edge_root)
    result = node.size(_vertical("-5.00"), strategy_id="strat1", rule="kelly_capped", params={})
    assert result.inputs["applied_fraction"] == 0.25
    assert [leg.quantity for leg in result.sized_order.legs] == [50, 50]


def test_kelly_capped_missing_edge_stats_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, edge_root=tmp_path / "empty")
    with pytest.raises(SizingError, match="edge_stats.json required"):
        node.size(_vertical(), strategy_id="strat1", rule="kelly_capped", params={})


def test_unknown_rule_raises(tmp_path: Path) -> None:
    node = _node(tmp_path)
    with pytest.raises(SizingError, match="unknown sizing rule"):
        node.size(_vertical(), strategy_id="s", rule="vol_target", params={})


# ---------------------------------------------------------------------------
# malformed-input rejection -- every reject path is a SizingError, never a
# leaked stdlib exception (ValueError/TypeError/OverflowError/JSONDecodeError)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad", ["two", None, [1]])
def test_non_numeric_contracts_raises_sizing_error(tmp_path: Path, bad: object) -> None:
    node = _node(tmp_path)
    with pytest.raises(SizingError, match=r"params\['contracts'\] is not an integer"):
        node.size(_vertical(), strategy_id="s", rule="fixed_contracts", params={"contracts": bad})


@pytest.mark.parametrize("bad", ["abc", None, [0.1]])
def test_non_numeric_kelly_cap_raises_sizing_error(tmp_path: Path, bad: object) -> None:
    edge_root = tmp_path / "strategies"
    _write_edge_stats(edge_root, "strat1", mean=0.01, var=0.02)
    node = _node(tmp_path, edge_root=edge_root)
    with pytest.raises(SizingError, match=r"params\['kelly_cap'\] is not a number"):
        node.size(_vertical(), strategy_id="strat1", rule="kelly_capped", params={"kelly_cap": bad})


@pytest.mark.parametrize("bad", [float("inf"), float("nan"), "not-a-number"])
def test_non_finite_or_garbage_target_notional_raises(tmp_path: Path, bad: object) -> None:
    node = _node(tmp_path)
    with pytest.raises(SizingError):
        node.size(
            _vertical(),
            strategy_id="s",
            rule="fixed_notional",
            params={"target_notional": bad},
        )


def test_malformed_edge_stats_json_raises_sizing_error(tmp_path: Path) -> None:
    edge_root = tmp_path / "strategies"
    d = edge_root / "strat1"
    d.mkdir(parents=True)
    (d / "edge_stats.json").write_text("{not valid json", encoding="utf-8")
    node = _node(tmp_path, edge_root=edge_root)
    with pytest.raises(SizingError, match="not valid JSON"):
        node.size(_vertical(), strategy_id="strat1", rule="kelly_capped", params={})


def test_edge_stats_not_an_object_raises_sizing_error(tmp_path: Path) -> None:
    edge_root = tmp_path / "strategies"
    d = edge_root / "strat1"
    d.mkdir(parents=True)
    (d / "edge_stats.json").write_text("[1, 2, 3]", encoding="utf-8")
    node = _node(tmp_path, edge_root=edge_root)
    with pytest.raises(SizingError, match="must be an object"):
        node.size(_vertical(), strategy_id="strat1", rule="kelly_capped", params={})


def test_non_numeric_edge_stats_values_raise_sizing_error(tmp_path: Path) -> None:
    edge_root = tmp_path / "strategies"
    d = edge_root / "strat1"
    d.mkdir(parents=True)
    (d / "edge_stats.json").write_text('{"mean": "n/a", "var": 0.02}', encoding="utf-8")
    node = _node(tmp_path, edge_root=edge_root)
    with pytest.raises(SizingError, match="must be numeric"):
        node.size(_vertical(), strategy_id="strat1", rule="kelly_capped", params={})


# ---------------------------------------------------------------------------
# contract preservation (LOCK-028)
# ---------------------------------------------------------------------------


def test_limit_price_unchanged_sign_and_magnitude(tmp_path: Path) -> None:
    node = _node(tmp_path)
    for limit in ("-2.00", "2.00", "-0.05"):
        unsized = _vertical(limit)
        result = node.size(
            unsized, strategy_id="s", rule="fixed_notional", params={"target_notional": "10000"}
        )
        assert result.sized_order.limit_price == unsized.limit_price
        assert result.sized_order.order_type == unsized.order_type
        assert result.sized_order.time_in_force == unsized.time_in_force


def test_leg_action_and_symbol_preserved(tmp_path: Path) -> None:
    node = _node(tmp_path)
    unsized = _vertical()
    result = node.size(
        unsized, strategy_id="s", rule="fixed_notional", params={"target_notional": "10000"}
    )
    for sized_leg, orig_leg in zip(result.sized_order.legs, unsized.legs, strict=True):
        assert sized_leg.action == orig_leg.action
        assert sized_leg.occ_symbol == orig_leg.occ_symbol
        assert sized_leg.quantity > 0


def test_sizing_result_is_frozen(tmp_path: Path) -> None:
    node = _node(tmp_path)
    result = node.size(
        _vertical(), strategy_id="s", rule="fixed_notional", params={"target_notional": "10000"}
    )
    with pytest.raises(ValidationError):
        result.rule = "fixed_contracts"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        result.sized_order.legs[0].quantity = 999  # type: ignore[misc]


# ---------------------------------------------------------------------------
# determinism
# ---------------------------------------------------------------------------


def test_size_is_byte_identical_for_same_inputs(tmp_path: Path) -> None:
    node = _node(tmp_path)
    args = dict(strategy_id="s", rule="fixed_notional", params={"target_notional": "10000"})
    a = node.size(_vertical(), **args)  # type: ignore[arg-type]
    b = node.size(_vertical(), **args)  # type: ignore[arg-type]
    assert a.model_dump_json() == b.model_dump_json()


def test_size_returns_sizing_result_type(tmp_path: Path) -> None:
    node = _node(tmp_path)
    result = node.size(
        _vertical(), strategy_id="s", rule="fixed_contracts", params={"contracts": 1}
    )
    assert isinstance(result, SizingResult)
    assert result.as_of == _FIXED_CLOCK


# ---------------------------------------------------------------------------
# activity logging -- counts only
# ---------------------------------------------------------------------------


def test_activity_event_is_counts_only(tmp_path: Path) -> None:
    node = _node(tmp_path)
    node.size(
        _vertical(),
        strategy_id="strat1",
        rule="fixed_notional",
        params={"target_notional": "10000"},
    )
    records = _read_recent(tmp_path / "activity")
    applied = [r for r in records if r["event"] == "broker.sizing.applied"]
    assert len(applied) == 1
    rec = applied[0]
    assert rec["strategy_id"] == "strat1"
    assert rec["rule"] == "fixed_notional"
    assert rec["package_count"] == 50
    assert rec["leg_count"] == 2
    # Counts only: no notional dollar amount or equity reaches the durable log.
    for forbidden in ("target_notional", "notional", "equity", "limit_price", "cash"):
        assert forbidden not in rec


# ---------------------------------------------------------------------------
# account_state.py
# ---------------------------------------------------------------------------

_DB_SCHEMA = f"""
CREATE TABLE schema_version (version INTEGER NOT NULL);
INSERT INTO schema_version (version) VALUES ({SCHEMA_VERSION});
CREATE TABLE account (equity TEXT NOT NULL, cash TEXT NOT NULL, as_of TEXT NOT NULL);
CREATE TABLE positions (symbol TEXT PRIMARY KEY, quantity TEXT NOT NULL);
"""


def _make_state_db(path: Path, *, equity: str, cash: str, positions: dict[str, str]) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.executescript(_DB_SCHEMA)
        conn.execute(
            "INSERT INTO account (equity, cash, as_of) VALUES (?, ?, ?)",
            (equity, cash, "2026-06-21T00:00:00+00:00"),
        )
        conn.executemany(
            "INSERT INTO positions (symbol, quantity) VALUES (?, ?)", list(positions.items())
        )
        conn.commit()
    finally:
        conn.close()


def test_reader_reads_state_db(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    _make_state_db(
        db, equity="250000.50", cash="100000.00", positions={"AAPL": "100", _CALL_5000: "-3"}
    )
    reader = SqliteAccountStateReader(db, activity_root=tmp_path / "activity")
    snap = reader.snapshot()
    assert snap.equity == Decimal("250000.50")
    assert snap.cash == Decimal("100000.00")
    assert snap.positions == {"AAPL": Decimal("100"), _CALL_5000: Decimal("-3")}
    assert snap.as_of == datetime(2026, 6, 21, tzinfo=UTC)


def test_reader_falls_back_to_fixture_and_logs(tmp_path: Path) -> None:
    fixture = tmp_path / "fixture.yaml"
    fixture.write_text(
        'equity: "123456.78"\ncash: "1000.00"\nas_of: "2026-06-21T00:00:00+00:00"\npositions: {}\n',
        encoding="utf-8",
    )
    reader = SqliteAccountStateReader(
        tmp_path / "missing.db", fixture_path=fixture, activity_root=tmp_path / "activity"
    )
    snap = reader.snapshot()
    assert snap.equity == Decimal("123456.78")
    events = {r["event"] for r in _read_recent(tmp_path / "activity")}
    assert "broker.sizing.fixture_fallback" in events


def test_reader_uses_packaged_fixture_by_default(tmp_path: Path) -> None:
    # No fixture_path injected -> the shipped config/runtime fixture is used.
    reader = SqliteAccountStateReader(tmp_path / "missing.db", activity_root=tmp_path / "activity")
    snap = reader.snapshot()
    assert snap.equity == Decimal("100000.00")


def test_read_only_mode_blocks_writes(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    _make_state_db(db, equity="100000.00", cash="100000.00", positions={})
    conn = readonly_connect(db)
    try:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("INSERT INTO positions (symbol, quantity) VALUES ('X', '1')")
    finally:
        conn.close()


def test_reader_rejects_schema_mismatch(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    conn = sqlite3.connect(db)
    conn.executescript(
        "CREATE TABLE schema_version (version INTEGER NOT NULL);"
        "INSERT INTO schema_version (version) VALUES (999);"
        "CREATE TABLE account (equity TEXT, cash TEXT, as_of TEXT);"
        "CREATE TABLE positions (symbol TEXT PRIMARY KEY, quantity TEXT);"
    )
    conn.commit()
    conn.close()
    reader = SqliteAccountStateReader(db, activity_root=tmp_path / "activity")
    with pytest.raises(AccountStateError, match="schema version"):
        reader.snapshot()


def test_reader_empty_schema_version_table_raises(tmp_path: Path) -> None:
    # A partially-initialised db (table created, version row not yet inserted)
    # must surface AccountStateError, not a raw tuple-unpack TypeError.
    db = tmp_path / "state.db"
    conn = sqlite3.connect(db)
    conn.executescript(
        "CREATE TABLE schema_version (version INTEGER NOT NULL);"
        "CREATE TABLE account (equity TEXT, cash TEXT, as_of TEXT);"
        "CREATE TABLE positions (symbol TEXT PRIMARY KEY, quantity TEXT);"
    )
    conn.commit()
    conn.close()
    reader = SqliteAccountStateReader(db, activity_root=tmp_path / "activity")
    with pytest.raises(AccountStateError, match="no schema_version row"):
        reader.snapshot()


def test_reader_no_db_no_fixture_raises(tmp_path: Path) -> None:
    reader = SqliteAccountStateReader(
        tmp_path / "missing.db",
        fixture_path=tmp_path / "also_missing.yaml",
        activity_root=tmp_path / "activity",
    )
    with pytest.raises(AccountStateError, match="account state unavailable"):
        reader.snapshot()


# ---------------------------------------------------------------------------
# end-to-end: reader -> node
# ---------------------------------------------------------------------------


def test_node_with_sqlite_reader_end_to_end(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    _make_state_db(db, equity="100000.00", cash="100000.00", positions={})
    edge_root = tmp_path / "strategies"
    _write_edge_stats(edge_root, "strat1", mean=0.01, var=0.02)
    node = SizingNode(
        account_state_reader=SqliteAccountStateReader(db, activity_root=tmp_path / "activity"),
        edge_stats_root=edge_root,
        clock=lambda: _FIXED_CLOCK,
        activity_root=tmp_path / "activity",
    )
    result = node.size(_vertical("-5.00"), strategy_id="strat1", rule="kelly_capped", params={})
    assert [leg.quantity for leg in result.sized_order.legs] == [50, 50]
