"""Hermetic tests for the L1 strategy-allowlist parsing (LOCK-029 amd-1 §A5).

The allowlist (``config/runtime/strategy_allowlist.yaml``) is operator-written by
``scripts/promote.py``; L1 only reads it and must fail loud — never silently
degrade — on a malformed allowlist. These tests exercise the schema guards, the
tier dispatch, and the duplicate / both-tiers rejections.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from optionsr.agents.broker import IntentError, IntentNode
from optionsr.agents.broker.intent_strategy_loader import Tier
from optionsr.contracts import OrderLeg, OrderSpec

_FROZEN = datetime(2026, 6, 21, 13, 30, 0, tzinfo=UTC)


def _clock() -> datetime:
    return _FROZEN


class RecordingLoader:
    """Records the tier each strategy is asked for; returns one canned spec."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, Tier]] = []

    def load_intents(self, strategy_id: str, as_of: datetime, tier: Tier) -> list[OrderSpec]:
        self.calls.append((strategy_id, tier))
        return [
            OrderSpec(
                legs=[
                    OrderLeg(
                        occ_symbol="AAPL  250117C00150000",
                        action="BUY_TO_OPEN",
                        quantity=1,
                    )
                ],
                limit_price="-1.00",  # type: ignore[arg-type]
            )
        ]


def _node(tmp: Path, allowlist_text: str | None) -> IntentNode:
    queue = tmp / "exit_queue"
    queue.mkdir(parents=True, exist_ok=True)
    allowlist = tmp / "strategy_allowlist.yaml"
    if allowlist_text is not None:
        allowlist.write_text(allowlist_text, encoding="utf-8")
    return IntentNode(
        exit_queue_dir=queue,
        allowlist_path=allowlist,
        strategy_loader=RecordingLoader(),
        clock=_clock,
        activity_root=tmp,
    )


def test_missing_allowlist_file_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, None)
    with pytest.raises(IntentError, match="not found"):
        node.emit()


def test_schema_version_mismatch_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, "schema_version: 2\npaper: []\nlive: []\n")
    with pytest.raises(IntentError, match="schema_version mismatch"):
        node.emit()


def test_missing_schema_version_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, "paper: []\nlive: []\n")
    with pytest.raises(IntentError, match="schema_version mismatch"):
        node.emit()


def test_missing_paper_key_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, "schema_version: 1\nlive: []\n")
    with pytest.raises(IntentError, match="paper"):
        node.emit()


def test_missing_live_key_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, "schema_version: 1\npaper: []\n")
    with pytest.raises(IntentError, match="live"):
        node.emit()


def test_same_strategy_in_both_tiers_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, "schema_version: 1\npaper:\n  - s_dup\nlive:\n  - s_dup\n")
    with pytest.raises(IntentError, match="in both paper: and live:"):
        node.emit()


def test_duplicate_within_one_tier_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, "schema_version: 1\npaper:\n  - s_a\n  - s_a\nlive: []\n")
    with pytest.raises(IntentError, match="duplicate strategy id"):
        node.emit()


def test_non_mapping_allowlist_raises(tmp_path: Path) -> None:
    node = _node(tmp_path, "- just\n- a\n- list\n")
    with pytest.raises(IntentError, match="not a mapping"):
        node.emit()


def test_tier_propagation_paper_and_live(tmp_path: Path) -> None:
    queue = tmp_path / "exit_queue"
    queue.mkdir(parents=True)
    allowlist = tmp_path / "strategy_allowlist.yaml"
    allowlist.write_text(
        "schema_version: 1\npaper:\n  - s_paper\nlive:\n  - s_live\n", encoding="utf-8"
    )
    loader = RecordingLoader()
    node = IntentNode(
        exit_queue_dir=queue,
        allowlist_path=allowlist,
        strategy_loader=loader,
        clock=_clock,
        activity_root=tmp_path,
    )
    batch = node.emit()
    assert loader.calls == [("s_paper", "paper"), ("s_live", "live")]
    assert len(batch.new_intents) == 2


def test_null_tier_reads_as_empty_list(tmp_path: Path) -> None:
    # `paper:` with no value (YAML null) is treated as an empty tier, not an error.
    node = _node(tmp_path, "schema_version: 1\npaper:\nlive: []\n")
    batch = node.emit()
    assert batch.new_intents == []
