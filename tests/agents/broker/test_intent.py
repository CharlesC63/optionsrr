"""Hermetic tests for the L1 Intent node (LOCK-029 amendment-1 §A3/§A7).

No network, no SDK, no real filesystem outside ``tmp_path``: exits are written
as on-disk ``.json`` files and strategy intents come from an injected fake
loader. The load-bearing properties are (1) exits drain *before* new intents in
the batch, (2) the drain is an atomic ``os.rename`` into ``processed/``, and
(3) a malformed or un-renamable exit is isolated (left in place + ``.error.txt``)
without taking down the rest of the batch.
"""

from __future__ import annotations

import os
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from optionsr.agents.broker import IntentBatch, IntentNode
from optionsr.agents.broker.intent_strategy_loader import Tier
from optionsr.agents.broker.symbology import occ_symbol
from optionsr.contracts import OrderLeg, OrderSpec
from optionsr.lib.activity_log import read_activity

_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")
_FROZEN = datetime(2026, 6, 21, 13, 30, 0, tzinfo=UTC)


def _clock() -> datetime:
    return _FROZEN


def _order(strike: int, *, action: str = "SELL_TO_CLOSE", price: str = "-1.00") -> OrderSpec:
    """A single-leg OrderSpec; ``strike`` makes each spec distinguishable."""
    return OrderSpec(
        legs=[
            OrderLeg(
                occ_symbol=occ_symbol("AAPL", date(2025, 1, 17), "C", strike),
                action=action,  # type: ignore[arg-type]
                quantity=1,
            )
        ],
        limit_price=Decimal(price),
    )


class FakeLoader:
    """Records (strategy_id, tier) calls; returns canned specs. No filesystem."""

    def __init__(self, mapping: dict[str, list[OrderSpec]]) -> None:
        self.calls: list[tuple[str, Tier]] = []
        self._mapping = mapping

    def load_intents(self, strategy_id: str, as_of: datetime, tier: Tier) -> list[OrderSpec]:
        self.calls.append((strategy_id, tier))
        return list(self._mapping.get(strategy_id, []))


def _write_allowlist(path: Path, *, paper: list[str], live: list[str]) -> None:
    paper_block = "\n".join(f"  - {s}" for s in paper) or "[]"
    live_block = "\n".join(f"  - {s}" for s in live) or "[]"
    paper_yaml = "paper: []" if not paper else "paper:\n" + paper_block
    live_yaml = "live: []" if not live else "live:\n" + live_block
    path.write_text(f"schema_version: 1\n{paper_yaml}\n{live_yaml}\n", encoding="utf-8")


def _node(
    tmp: Path,
    *,
    loader: FakeLoader,
    paper: list[str] | None = None,
    live: list[str] | None = None,
) -> tuple[IntentNode, Path]:
    queue = tmp / "exit_queue"
    queue.mkdir(parents=True, exist_ok=True)
    allowlist = tmp / "strategy_allowlist.yaml"
    _write_allowlist(allowlist, paper=paper or [], live=live or [])
    node = IntentNode(
        exit_queue_dir=queue,
        allowlist_path=allowlist,
        strategy_loader=loader,
        clock=_clock,
        activity_root=tmp,
    )
    return node, queue


def _stage_exit(queue: Path, name: str, spec: OrderSpec) -> Path:
    path = queue / name
    path.write_text(spec.model_dump_json(), encoding="utf-8")
    return path


def test_empty_queue_and_empty_allowlist_emits_empty_batch(tmp_path: Path) -> None:
    node, _ = _node(tmp_path, loader=FakeLoader({}))
    batch = node.emit()
    assert isinstance(batch, IntentBatch)
    assert batch.exits == []
    assert batch.new_intents == []
    assert batch.all_orders == []
    assert batch.as_of == _FROZEN


def test_exits_drain_first_then_intents_in_allowlist_order(tmp_path: Path) -> None:
    loader = FakeLoader(
        {
            "s_alpha": [_order(500, action="BUY_TO_OPEN", price="-2.00")],
            "s_beta": [_order(600, action="BUY_TO_OPEN", price="-3.00")],
        }
    )
    node, queue = _node(tmp_path, loader=loader, paper=["s_alpha"], live=["s_beta"])
    # Stage 3 exits OUT of filename order; the batch must sort by filename.
    _stage_exit(queue, "002_aaa.json", _order(102))
    _stage_exit(queue, "001_aaa.json", _order(101))
    _stage_exit(queue, "003_aaa.json", _order(103))

    batch = node.emit()

    assert len(batch.exits) == 3
    assert len(batch.new_intents) == 2
    # Exits filename-sorted: 101, 102, 103 by strike.
    exit_strikes = [int(o.legs[0].occ_symbol[-8:]) // 1000 for o in batch.exits]
    assert exit_strikes == [101, 102, 103]
    # all_orders = exits first (sorted), then intents in allowlist order.
    all_strikes = [int(o.legs[0].occ_symbol[-8:]) // 1000 for o in batch.all_orders]
    assert all_strikes == [101, 102, 103, 500, 600]
    # Tier dispatch: alpha is paper, beta is live.
    assert loader.calls == [("s_alpha", "paper"), ("s_beta", "live")]


def test_parsed_exits_move_to_processed_and_queue_is_drained(tmp_path: Path) -> None:
    node, queue = _node(tmp_path, loader=FakeLoader({}))
    for i in (1, 2, 3):
        _stage_exit(queue, f"00{i}_x.json", _order(100 + i))
    assert not (queue / "processed").exists()  # created on demand

    node.emit()

    assert sorted(p.name for p in queue.glob("*.json")) == []  # none remain
    processed = queue / "processed"
    assert processed.is_dir()
    assert sorted(p.name for p in processed.glob("*.json")) == [
        "001_x.json",
        "002_x.json",
        "003_x.json",
    ]


def test_malformed_exit_is_isolated_and_batch_still_emits(tmp_path: Path) -> None:
    node, queue = _node(tmp_path, loader=FakeLoader({}))
    good = _stage_exit(queue, "001_good.json", _order(150))
    bad = queue / "002_bad.json"
    bad.write_text("{not valid json", encoding="utf-8")

    batch = node.emit()

    # The good exit parsed and was drained; the bad one stayed put.
    assert len(batch.exits) == 1
    assert not good.exists()
    assert (queue / "processed" / "001_good.json").is_file()
    assert bad.is_file()  # NOT moved
    sibling = queue / "002_bad.json.error.txt"
    assert sibling.is_file()
    text = sibling.read_text(encoding="utf-8")
    assert "exit parse failed" in text
    assert "Traceback" in text  # root cause + traceback

    events = [r for r in read_activity("broker", _TODAY, activity_root=tmp_path)]
    parse_errors = [r for r in events if r["event"] == "broker.intent.exit_parse_error"]
    assert len(parse_errors) == 1
    assert parse_errors[0]["filename"] == "002_bad.json"
    assert {r["event"] for r in events} >= {"broker.intent.emit"}


def test_tmp_dotfiles_and_non_json_are_ignored(tmp_path: Path) -> None:
    node, queue = _node(tmp_path, loader=FakeLoader({}))
    _stage_exit(queue, "001_real.json", _order(150))
    (queue / ".hidden.json").write_text("{not parsed", encoding="utf-8")
    (queue / "partial.json.tmp").write_text("{not parsed", encoding="utf-8")
    (queue / "notes.txt").write_text("not parsed", encoding="utf-8")

    batch = node.emit()

    assert len(batch.exits) == 1
    # None of the ignored files were parsed, moved, or errored.
    assert (queue / ".hidden.json").is_file()
    assert (queue / "partial.json.tmp").is_file()
    assert (queue / "notes.txt").is_file()
    assert not (queue / ".hidden.json.error.txt").exists()
    assert not (queue / "partial.json.tmp.error.txt").exists()
    assert not (queue / "notes.txt.error.txt").exists()


def test_rename_failure_leaves_file_in_place_with_error_sibling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    node, queue = _node(tmp_path, loader=FakeLoader({}))
    _stage_exit(queue, "001_x.json", _order(101))
    _stage_exit(queue, "002_x.json", _order(102))

    def boom(src: object, dst: object) -> None:
        raise OSError("simulated cross-device rename")

    monkeypatch.setattr(os, "rename", boom)
    batch = node.emit()

    # Both parsed fine, so both are in the batch...
    assert len(batch.exits) == 2
    # ...but neither could be moved: they stay put, each with an error sibling.
    assert (queue / "001_x.json").is_file()
    assert (queue / "002_x.json").is_file()
    assert (queue / "001_x.json.error.txt").is_file()
    assert "exit rename failed" in (queue / "001_x.json.error.txt").read_text()

    events = [r for r in read_activity("broker", _TODAY, activity_root=tmp_path)]
    rename_errs = [
        r
        for r in events
        if r["event"] == "broker.intent.exit_parse_error" and "rename failed" in r["reason"]
    ]
    assert len(rename_errs) == 2


def test_emit_logs_aggregate_and_per_strategy_tier(tmp_path: Path) -> None:
    loader = FakeLoader(
        {
            "s_alpha": [_order(500, action="BUY_TO_OPEN")],
            "s_beta": [_order(600, action="BUY_TO_OPEN"), _order(601, action="BUY_TO_OPEN")],
        }
    )
    node, queue = _node(tmp_path, loader=loader, paper=["s_alpha"], live=["s_beta"])
    _stage_exit(queue, "001_x.json", _order(101))

    node.emit()

    events = [r for r in read_activity("broker", _TODAY, activity_root=tmp_path)]
    emit = [r for r in events if r["event"] == "broker.intent.emit"]
    assert len(emit) == 1
    assert emit[0]["exit_count"] == 1
    assert emit[0]["intent_count"] == 3
    assert emit[0]["tier_counts"] == {"paper": 1, "live": 2, "canary": 0}

    per_strategy = {r["strategy_id"]: r for r in events if r["event"] == "broker.intent.intent"}
    assert per_strategy["s_alpha"]["tier"] == "paper"
    assert per_strategy["s_alpha"]["intent_count"] == 1
    assert per_strategy["s_beta"]["tier"] == "live"
    assert per_strategy["s_beta"]["intent_count"] == 2


def test_deterministic_batch_for_identical_inputs(tmp_path: Path) -> None:
    def build(root: Path) -> str:
        loader = FakeLoader({"s_alpha": [_order(500, action="BUY_TO_OPEN")]})
        node, queue = _node(root, loader=loader, paper=["s_alpha"])
        _stage_exit(queue, "001_x.json", _order(101))
        _stage_exit(queue, "002_x.json", _order(102))
        return node.emit().model_dump_json()

    first = build(tmp_path / "run_a")
    second = build(tmp_path / "run_b")
    assert first == second


def test_file_strategy_loader_reads_jsonl(tmp_path: Path) -> None:
    from optionsr.agents.broker import FileStrategyLoader

    strat_dir = tmp_path / "s_alpha" / "intents"
    strat_dir.mkdir(parents=True)
    day = _FROZEN.strftime("%Y-%m-%d")
    specs = [_order(700, action="BUY_TO_OPEN"), _order(701, action="BUY_TO_OPEN")]
    (strat_dir / f"{day}.jsonl").write_text(
        "\n".join(s.model_dump_json() for s in specs) + "\n", encoding="utf-8"
    )

    loader = FileStrategyLoader(strategies_root=tmp_path)
    loaded = loader.load_intents("s_alpha", _FROZEN, "paper")
    assert loaded == specs
    # A strategy with no file this cycle is normal -> [].
    assert loader.load_intents("s_missing", _FROZEN, "live") == []
