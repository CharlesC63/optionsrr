"""Integration: HardMonitor-written exits drain through the REAL L1 IntentNode.

The §A7 contract has two halves -- L6 writes, L1 drains -- built in separate
PRs against the same file format. This test wires the real ``HardMonitor``
(writer) to the real ``IntentNode`` (reader) over a tmp queue and pins the
whole handshake: exits drain first, in filename order, into ``processed/``,
and the drained specs round-trip byte-identically.

Hermetic: tmp_path only, injected clocks/ids, fake ledger, empty allowlist.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import count
from pathlib import Path

from optionsr.agents.broker.intent import IntentNode
from optionsr.agents.broker.monitor import HardMonitor
from optionsr.contracts import OrderSpec

_FROZEN = datetime(2026, 7, 8, 15, 0, 0, tzinfo=UTC)
_OCC = "AAPL  260117C00150000"
_EQUITY = "MSFT"


class FakeLedger:
    def __init__(self, positions: dict[str, Decimal]) -> None:
        self._positions = positions

    def positions(self, account_id: str) -> dict[str, Decimal]:
        return dict(self._positions)


class AlwaysTrip:
    def update(self, value: float) -> bool:
        return True


class EmptyLoader:
    """Satisfies StrategyLoader; never consulted (the allowlist is empty)."""

    def load_intents(self, strategy_id: str, as_of: datetime, tier: str) -> list[OrderSpec]:
        raise AssertionError("loader must not be called with an empty allowlist")


def _allowlist(tmp_path: Path) -> Path:
    path = tmp_path / "strategy_allowlist.yaml"
    path.write_text("schema_version: 1\npaper: []\nlive: []\n", encoding="utf-8")
    return path


def test_monitor_exits_drain_first_through_the_real_intent_node(tmp_path: Path) -> None:
    queue = tmp_path / "exit_queue"
    ticks = count()

    def clock() -> datetime:
        return _FROZEN + timedelta(seconds=next(ticks))

    ids = count()
    monitor = HardMonitor(
        exit_queue_dir=queue,
        ledger_reader=FakeLedger({_OCC: Decimal(2), _EQUITY: Decimal(-4)}),
        account_id="acct-test",
        detector_factory=AlwaysTrip,
        clock=clock,
        id_factory=lambda: f"{next(ids):08x}",
        activity_root=tmp_path / "activity",
    )
    monitor.arm()

    first = monitor.observe(
        strategy_id="strat-a",
        symbol=_OCC,
        value=9.9,
        bid=Decimal("1.20"),
        ask=Decimal("1.40"),
    )
    second = monitor.observe(
        strategy_id="strat-b",
        symbol=_EQUITY,
        value=9.9,
        bid=Decimal("410.00"),
        ask=Decimal("410.20"),
    )
    assert first is not None and second is not None
    written = {p.name: OrderSpec.model_validate_json(p.read_bytes()) for p in (first, second)}

    node = IntentNode(
        exit_queue_dir=queue,
        allowlist_path=_allowlist(tmp_path),
        strategy_loader=EmptyLoader(),
        clock=lambda: _FROZEN,
        activity_root=tmp_path / "activity",
    )
    batch = node.emit()

    # Exits drain first (§A7): the batch carries both, in filename order.
    assert batch.new_intents == []
    assert len(batch.exits) == 2
    ordered_names = sorted(written)
    assert [s.model_dump_json() for s in batch.exits] == [
        written[name].model_dump_json() for name in ordered_names
    ]
    assert batch.all_orders == batch.exits  # exits first, ALWAYS

    # The queue is drained into processed/ for audit; nothing is left behind.
    assert sorted(p.name for p in (queue / "processed").glob("*.json")) == ordered_names
    assert list(queue.glob("*.json")) == []
    assert list(queue.glob("*.tmp")) == []


def test_second_emit_cycle_is_a_no_op_after_the_drain(tmp_path: Path) -> None:
    queue = tmp_path / "exit_queue"
    monitor = HardMonitor(
        exit_queue_dir=queue,
        ledger_reader=FakeLedger({_OCC: Decimal(1)}),
        account_id="acct-test",
        detector_factory=AlwaysTrip,
        clock=lambda: _FROZEN,
        id_factory=lambda: "deadbeef",
        activity_root=tmp_path / "activity",
    )
    monitor.arm()
    assert (
        monitor.observe(strategy_id="s", symbol=_OCC, value=1.0, bid=Decimal("1"), ask=Decimal("2"))
        is not None
    )

    node = IntentNode(
        exit_queue_dir=queue,
        allowlist_path=_allowlist(tmp_path),
        strategy_loader=EmptyLoader(),
        clock=lambda: _FROZEN,
        activity_root=tmp_path / "activity",
    )
    assert len(node.emit().exits) == 1
    assert node.emit().exits == []  # drained exactly once; idempotent thereafter
