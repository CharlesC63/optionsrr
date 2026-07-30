"""Hermetic tests for the L1 canary tier + Intent v2 attribution (am-002 D1/D2).

No network, no SDK, no filesystem outside ``tmp_path``. Load-bearing
properties: (1) every emitted intent carries ``(strategy_id, tier)`` beside its
``OrderSpec`` (the audited v1 flattening defect), (2) each am-002 D2 bound —
underlying, structure, package quantity, expiry — rejects a violating canary
intent AT INTENT TIME with a logged reason and never passes it downstream,
(3) the canary tier schema fails loud on malformed entries, and (4) ONE
unexpired canary fund-wide (D3) is enforced at read time.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from optionsr.agents.broker import AttributedIntent, IntentError, IntentNode
from optionsr.agents.broker.intent_strategy_loader import Tier
from optionsr.agents.broker.symbology import occ_symbol
from optionsr.contracts import OrderLeg, OrderSpec
from optionsr.lib.activity_log import read_activity

_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")
_FROZEN = datetime(2026, 7, 30, 13, 30, 0, tzinfo=UTC)
_EXP = date(2026, 8, 21)


def _clock() -> datetime:
    return _FROZEN


def _leg(root: str, strike: int, action: str, qty: int = 1, right: str = "P") -> OrderLeg:
    return OrderLeg(
        occ_symbol=occ_symbol(root, _EXP, right, strike),
        action=action,  # type: ignore[arg-type]
        quantity=qty,
    )


def _vertical(
    root: str = "SPY",
    qty: int = 1,
    right: str = "P",
    near: int = 550,
    far: int = 545,
) -> OrderSpec:
    """A defined-risk 1-lot-per-leg debit put vertical (canary-shaped)."""
    return OrderSpec(
        legs=[
            _leg(root, near, "BUY_TO_OPEN", qty, right),
            _leg(root, far, "SELL_TO_OPEN", qty, right),
        ],
        limit_price=Decimal("-0.05"),
    )


def _single(root: str = "SPY", qty: int = 1) -> OrderSpec:
    return OrderSpec(legs=[_leg(root, 550, "BUY_TO_OPEN", qty)], limit_price=Decimal("-0.05"))


class FakeLoader:
    """Records (strategy_id, tier) calls; returns canned specs. No filesystem."""

    def __init__(self, mapping: dict[str, list[OrderSpec]]) -> None:
        self.calls: list[tuple[str, Tier]] = []
        self._mapping = mapping

    def load_intents(self, strategy_id: str, as_of: datetime, tier: Tier) -> list[OrderSpec]:
        self.calls.append((strategy_id, tier))
        return list(self._mapping.get(strategy_id, []))


def _canary_yaml(
    strategy_id: str = "canary_v1",
    *,
    max_package_quantity: int = 1,
    underlyings: str = "[SPY]",
    structures: str = "[vertical, single]",
    expires: str = "2026-12-31",
) -> str:
    return (
        "schema_version: 1\n"
        "paper: []\n"
        "live: []\n"
        "canary:\n"
        f"  - strategy_id: {strategy_id}\n"
        "    purpose: one honest paper fill to exercise L1-L5 plumbing\n"
        f"    max_package_quantity: {max_package_quantity}\n"
        f"    underlyings: {underlyings}\n"
        f"    structures: {structures}\n"
        f'    expires: "{expires}"\n'
    )


def _node(tmp: Path, allowlist_text: str, loader: FakeLoader) -> IntentNode:
    queue = tmp / "exit_queue"
    queue.mkdir(parents=True, exist_ok=True)
    allowlist = tmp / "strategy_allowlist.yaml"
    allowlist.write_text(allowlist_text, encoding="utf-8")
    return IntentNode(
        exit_queue_dir=queue,
        allowlist_path=allowlist,
        strategy_loader=loader,
        clock=_clock,
        activity_root=tmp,
    )


# --- attribution (Intent v2) ------------------------------------------------


def test_new_intents_carry_strategy_and_tier_attribution(tmp_path: Path) -> None:
    loader = FakeLoader({"s_paper": [_vertical()], "canary_v1": [_vertical()]})
    text = _canary_yaml().replace("paper: []", "paper:\n  - s_paper")
    node = _node(tmp_path, text, loader)

    batch = node.emit()

    assert [type(i) for i in batch.new_intents] == [AttributedIntent, AttributedIntent]
    assert [(i.strategy_id, i.tier) for i in batch.new_intents] == [
        ("s_paper", "paper"),
        ("canary_v1", "canary"),
    ]
    # all_orders still unwraps to bare OrderSpec shapes, exits first (§A7).
    assert all(isinstance(o, OrderSpec) for o in batch.all_orders)
    assert loader.calls == [("s_paper", "paper"), ("canary_v1", "canary")]


def test_canary_accepted_intent_is_logged_with_canary_tier(tmp_path: Path) -> None:
    loader = FakeLoader({"canary_v1": [_vertical()]})
    node = _node(tmp_path, _canary_yaml(), loader)

    batch = node.emit()

    assert len(batch.new_intents) == 1
    assert batch.canary_rejections == []
    events = read_activity("broker", _TODAY, activity_root=tmp_path)
    per_strategy = [r for r in events if r["event"] == "broker.intent.intent"]
    assert per_strategy[0]["strategy_id"] == "canary_v1"
    assert per_strategy[0]["tier"] == "canary"
    emit = next(r for r in events if r["event"] == "broker.intent.emit")
    assert emit["tier_counts"] == {"paper": 0, "live": 0, "canary": 1}
    assert emit["canary_rejected_count"] == 0


# --- D2 bounds: each violated -> rejected with a logged reason ---------------


def _assert_rejected(tmp_path: Path, batch, reason_fragment: str) -> None:
    assert batch.new_intents == []
    assert len(batch.canary_rejections) == 1
    assert reason_fragment in batch.canary_rejections[0].reason
    events = read_activity("broker", _TODAY, activity_root=tmp_path)
    rejected = [r for r in events if r["event"] == "broker.intent.canary_rejected"]
    assert len(rejected) == 1
    assert rejected[0]["strategy_id"] == "canary_v1"
    assert reason_fragment in rejected[0]["reason"]


def test_underlying_outside_entry_list_is_rejected(tmp_path: Path) -> None:
    # XSP is inside the D2 vocabulary but NOT in this entry's underlyings.
    loader = FakeLoader({"canary_v1": [_vertical(root="XSP")]})
    node = _node(tmp_path, _canary_yaml(underlyings="[SPY]"), loader)
    _assert_rejected(tmp_path, node.emit(), "underlying 'XSP'")


def test_three_leg_order_is_rejected(tmp_path: Path) -> None:
    spec = OrderSpec(
        legs=[
            _leg("SPY", 550, "BUY_TO_OPEN"),
            _leg("SPY", 545, "SELL_TO_OPEN"),
            _leg("SPY", 540, "BUY_TO_OPEN"),
        ],
        limit_price=Decimal("-0.05"),
    )
    node = _node(tmp_path, _canary_yaml(), FakeLoader({"canary_v1": [spec]}))
    _assert_rejected(tmp_path, node.emit(), "3 leg(s)")


def test_two_leg_non_vertical_is_rejected(tmp_path: Path) -> None:
    # Mixed rights: not a defined-risk vertical.
    spec = OrderSpec(
        legs=[
            _leg("SPY", 550, "BUY_TO_OPEN", right="P"),
            _leg("SPY", 545, "SELL_TO_OPEN", right="C"),
        ],
        limit_price=Decimal("-0.05"),
    )
    node = _node(tmp_path, _canary_yaml(), FakeLoader({"canary_v1": [spec]}))
    _assert_rejected(tmp_path, node.emit(), "neither a single leg nor a 2-leg")


def test_structure_not_listed_is_rejected(tmp_path: Path) -> None:
    # A valid single leg, but the entry only lists verticals.
    node = _node(
        tmp_path,
        _canary_yaml(structures="[vertical]"),
        FakeLoader({"canary_v1": [_single()]}),
    )
    _assert_rejected(tmp_path, node.emit(), "structure 'single' not listed")


def test_package_quantity_above_entry_cap_is_rejected(tmp_path: Path) -> None:
    node = _node(tmp_path, _canary_yaml(), FakeLoader({"canary_v1": [_vertical(qty=2)]}))
    _assert_rejected(tmp_path, node.emit(), "package quantity 2 exceeds")


def test_expired_entry_rejects_every_intent(tmp_path: Path) -> None:
    node = _node(
        tmp_path,
        _canary_yaml(expires="2026-07-29"),  # the day before _FROZEN
        FakeLoader({"canary_v1": [_vertical()]}),
    )
    _assert_rejected(tmp_path, node.emit(), "expired 2026-07-29")


def test_entry_expiring_today_is_still_valid(tmp_path: Path) -> None:
    node = _node(
        tmp_path,
        _canary_yaml(expires="2026-07-30"),  # VOID only AFTER this date
        FakeLoader({"canary_v1": [_vertical()]}),
    )
    batch = node.emit()
    assert len(batch.new_intents) == 1
    assert batch.canary_rejections == []


def test_single_leg_accepted_when_listed(tmp_path: Path) -> None:
    node = _node(tmp_path, _canary_yaml(), FakeLoader({"canary_v1": [_single()]}))
    batch = node.emit()
    assert len(batch.new_intents) == 1
    assert batch.new_intents[0].tier == "canary"


# --- allowlist schema (fail loud) -------------------------------------------


def test_missing_canary_key_is_an_empty_tier(tmp_path: Path) -> None:
    node = _node(tmp_path, "schema_version: 1\npaper: []\nlive: []\n", FakeLoader({}))
    batch = node.emit()
    assert batch.new_intents == []


def test_two_unexpired_canary_entries_raise(tmp_path: Path) -> None:
    text = _canary_yaml() + (
        "  - strategy_id: canary_v2\n"
        "    purpose: a second canary that must be refused\n"
        "    max_package_quantity: 1\n"
        "    underlyings: [SPY]\n"
        "    structures: [vertical]\n"
        '    expires: "2026-12-31"\n'
    )
    node = _node(tmp_path, text, FakeLoader({}))
    with pytest.raises(IntentError, match="ONE canary at a time"):
        node.emit()


def test_canary_id_duplicated_in_paper_raises(tmp_path: Path) -> None:
    text = _canary_yaml().replace("paper: []", "paper:\n  - canary_v1")
    node = _node(tmp_path, text, FakeLoader({}))
    with pytest.raises(IntentError, match="exactly one tier"):
        node.emit()


def test_canary_entry_missing_field_raises(tmp_path: Path) -> None:
    text = _canary_yaml().replace(
        "    purpose: one honest paper fill to exercise L1-L5 plumbing\n", ""
    )
    node = _node(tmp_path, text, FakeLoader({}))
    with pytest.raises(IntentError, match="missing required key"):
        node.emit()


def test_canary_underlying_outside_d2_vocabulary_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, _canary_yaml(underlyings="[QQQ]"), FakeLoader({}))
    with pytest.raises(IntentError, match="outside the\\s+am-002 D2 vocabulary|outside the"):
        node.emit()


def test_canary_structure_outside_d2_vocabulary_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, _canary_yaml(structures="[condor]"), FakeLoader({}))
    with pytest.raises(IntentError, match="outside the"):
        node.emit()


def test_canary_non_positive_package_quantity_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, _canary_yaml(max_package_quantity=0), FakeLoader({}))
    with pytest.raises(IntentError, match="max_package_quantity"):
        node.emit()


def test_canary_unknown_key_raises(tmp_path: Path) -> None:
    text = _canary_yaml() + "    extra_key: nope\n"
    node = _node(tmp_path, text, FakeLoader({}))
    with pytest.raises(IntentError, match="unknown key"):
        node.emit()


def test_canary_bad_expires_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, _canary_yaml(expires="soon"), FakeLoader({}))
    with pytest.raises(IntentError, match="expires"):
        node.emit()
