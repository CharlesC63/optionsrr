"""Hermetic tests for the Quant Runner + six-tool harness (B-4/B-5, rails R4/R7).

A scripted fake `messages_create_fn` replaces the Anthropic client; a tiny
inventory + tmp cemetery replace the lake. No network anywhere.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from optionsr.agents.research import generated_hypothesis as gh
from optionsr.agents.research.quant_runner import (
    ACTIVE_BOOKS,
    LlmBudget,
    LlmBudgetExceededError,
    PrebuiltHypothesisAgent,
    QuantRunner,
)
from optionsr.agents.research.quant_tools import (
    QuantToolHarness,
    ToolBudget,
    ToolBudgetExceededError,
    ToolRefusedError,
)
from optionsr.lib.redaction import redact

_NOW = dt.datetime(2026, 7, 10, 12, 0, tzinfo=dt.UTC)
_DISCOVERY = (dt.date(2023, 1, 1), dt.date(2024, 6, 30))
_OOS = (dt.date(2024, 7, 1), dt.date(2025, 6, 30))

_GOOD_MECH = (
    "Mandate-constrained hedgers bid downside protection regardless of price; the marginal "
    "premium seller harvests that overpayment. It persists because the hedgers are "
    "price-insensitive and dealer capacity is bounded. Falsifiable: forward 5-day excess "
    "returns are positive relative to the drift null after the trigger fires."
)


@pytest.fixture(autouse=True)
def _tmp_spend_ledger(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", str(tmp_path / "llm_spend_ledger.jsonl"))


def _stats() -> gh.ColumnStats:
    return gh.ColumnStats(min=0.5, p5=0.8, p50=1.0, p95=1.3, max=1.5, n=1000)


def _inventory() -> gh.Inventory:
    return gh.Inventory(
        columns=(gh.InventoryColumn("iv_surface", "gen_test_col", _stats(), False),),
        chain_universe=("SPY", "QQQ", "IWM", "DIA"),
    )


def _payload(**over: object) -> dict:
    base: dict = {
        "edge_id": "GEN-ivsurf-armytest-h3",
        "title": "Army harness proposal",
        "family": "vol_pricing",
        "mechanism": _GOOD_MECH,
        "dataset": "iv_surface",
        "trigger_column": "gen_test_col",
        "trigger_op": ">",
        "trigger_threshold_grid": [1.0, 1.1, 1.2],
        "structure": "iron_condor",
        "universe": ["SPY", "QQQ"],
        "sample_target": 25,
        "expected_events_per_year": [20, 80],
    }
    base.update(over)
    return base


def _harness(
    tmp_path: Path, *, book: str = "H3", budget: ToolBudget | None = None
) -> QuantToolHarness:
    cemetery = tmp_path / "cemetery.parquet"
    pd.DataFrame(
        [
            {
                "trace_id": "t1",
                "schema_version": "v1",
                "emitted_at": "2026-06-01",
                "signal_id": "EDGE-01-ivfcst-revert-short",
                "sleeve_id": "EDGE-01-ivfcst-revert-short",
                "retirement_date": "2026-05-27",
                "retirement_reason": "gate FAIL — short IV forecast reversion premium",
                "moratorium_until_date": "2027-05-27",
                "triggering_detector": "research_loop",
                "s3_certificate_path": "s3://none",
            }
        ]
    ).to_parquet(cemetery, index=False)
    return QuantToolHarness(
        scratchpad=tmp_path / "scratch",
        book=book,
        cemetery_path=cemetery,
        retest_queue_path=None,
        discovery_window=_DISCOVERY,
        oos_window=_OOS,
        inventory_fn=_inventory,
        backlog=[],
        generated_registry_path=tmp_path / "generated_edges.json",
        backlog_append_path=None,
        budget=budget,
        now_fn=lambda: _NOW,
    )


# --------------------------------------------------------------------------
# B-5: allowlist, dedup gate, budgets, redaction
# --------------------------------------------------------------------------


def test_fifth_tool_is_refused(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    with pytest.raises(ToolRefusedError, match="six-tool contract"):
        harness.execute("bash", {"command": "curl http://evil"})
    with pytest.raises(ToolRefusedError):
        harness.execute("web_fetch", {"url": "http://example.com"})
    # the refusal itself is logged
    log = (tmp_path / "scratch" / "tool_log.jsonl").read_text()
    entries = [json.loads(line) for line in log.splitlines()]
    assert [e["tool"] for e in entries] == ["bash", "web_fetch"]
    assert all(e["ok"] is False for e in entries)


def test_memo_submit_hard_rejects_without_dedup_consult(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    out = json.loads(harness.execute("memo_submit", _payload()))
    assert out["accepted"] is False
    assert out["reasons"] == ["dedup_gate_not_consulted"]


def test_query_lake_inventory_returns_structured_columns(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    out = json.loads(harness.execute("query_lake", {"symbols": []}))

    assert out["column_count"] == 1
    assert out["datasets"] == {"iv_surface": 1}
    assert out["chain_universe_count"] == 4
    assert out["inventory"]["columns"] == [
        {
            "dataset": "iv_surface",
            "column": "gen_test_col",
            "open_gap": False,
            "stats": {"min": 0.5, "p5": 0.8, "p50": 1.0, "p95": 1.3, "max": 1.5, "n": 1000},
        }
    ]
    # Regression for P2.3: no dataclass repr truncation.
    assert "Inventory(" not in json.dumps(out)


def test_memo_submit_rejects_unacknowledged_collision(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    harness.execute("cemetery_search", {"hypothesis_sketch": "short IV forecast reversion"})
    harness.execute("retest_queue_check", {"hypothesis_sketch": "short IV forecast reversion"})
    # title collides with the buried id's tokens? Craft a direct collision:
    out = json.loads(
        harness.execute("memo_submit", _payload(edge_id="EDGE-01-ivfcst-revert-short"))
    )
    assert out["accepted"] is False
    assert out["reasons"] == ["unacknowledged_cemetery_collision"]
    # acknowledging the burial lets the proposal proceed to the validator,
    # which then rejects the MORATORIUM id occupancy or admits — either way
    # the dedup gate itself is satisfied.
    out2 = json.loads(
        harness.execute(
            "memo_submit",
            {
                **_payload(edge_id="EDGE-01-ivfcst-revert-short"),
                "cemetery_ack": ["EDGE-01-ivfcst-revert-short"],
            },
        )
    )
    assert "unacknowledged_cemetery_collision" not in out2.get("reasons", [])


def test_memo_submit_admits_clean_proposal_and_builds_hypothesis(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    harness.execute("cemetery_search", {"hypothesis_sketch": "totally new premium mechanism"})
    harness.execute("retest_queue_check", {"hypothesis_sketch": "totally new premium mechanism"})
    out = json.loads(harness.execute("memo_submit", _payload()))
    assert out["accepted"] is True, out
    hyp = harness.accepted_hypothesis
    assert hyp is not None
    assert hyp.edge_id == "GEN-ivsurf-armytest-h3"
    assert hyp.params["book"] == "H3"
    assert hyp.params["generated"] is True
    # admitted edge landed in the generated registry (same pipeline as legacy)
    registry = gh.read_generated_registry(tmp_path / "generated_edges.json")
    assert any(e.get("edge_id") == "GEN-ivsurf-armytest-h3" for e in registry)


def test_tool_budget_ceiling_halts(tmp_path: Path) -> None:
    harness = _harness(tmp_path, budget=ToolBudget(max_calls=2))
    harness.execute("cemetery_search", {"hypothesis_sketch": "x"})
    harness.execute("retest_queue_check", {"hypothesis_sketch": "x"})
    with pytest.raises(ToolBudgetExceededError, match="R4"):
        harness.execute("cite", {"query": "vrp"})


def test_llm_budget_ceiling() -> None:
    budget = LlmBudget(max_calls=100, max_tokens=1000)
    budget.charge(input_tokens=400, output_tokens=500)
    with pytest.raises(LlmBudgetExceededError, match="HALTED"):
        budget.charge(input_tokens=200, output_tokens=0)


def test_redaction_strips_credentials(tmp_path: Path) -> None:
    dotfile = tmp_path / ".env"
    dotfile.write_text("MY_API_KEY=sk-super-secret-value-123\nAWS_PROFILE=optionsrr\n")
    from optionsr.lib import redaction

    redaction.secret_values.cache_clear()
    out = redact("auth: sk-super-secret-value-123 profile optionsrr", dotfile=str(dotfile))
    assert "sk-super-secret-value-123" not in out
    assert "[REDACTED:MY_API_KEY]" in out
    assert "optionsrr" in out  # identifiers are NOT redacted (G-1 finding)
    redaction.secret_values.cache_clear()


# --------------------------------------------------------------------------
# B-4: the runner arc with a scripted fake model
# --------------------------------------------------------------------------


@dataclass
class _ToolUse:
    type: str
    name: str
    input: dict
    id: str


@dataclass
class _Text:
    text: str
    type: str = "text"


@dataclass
class _Usage:
    input_tokens: int = 100
    output_tokens: int = 50


@dataclass
class _Resp:
    content: list
    usage: _Usage = field(default_factory=_Usage)
    stop_reason: str = "tool_use"


class _ScriptedCreate:
    """Plays a fixed sequence of responses regardless of the messages sent."""

    def __init__(self, script: list[_Resp]) -> None:
        self._script = list(script)
        self.calls = 0

    def __call__(self, **_kwargs: Any) -> tuple[_Resp, str]:
        self.calls += 1
        return self._script.pop(0), "claude-fable-5"


class _StatefulCreate:
    """Derives the next scripted step from the CONVERSATION (concurrency-safe:
    three quants share one instance; each conversation carries its own state)."""

    def __call__(self, **kwargs: Any) -> tuple[_Resp, str]:
        messages = kwargs["messages"]
        n_results = sum(
            1
            for m in messages
            if isinstance(m.get("content"), list)
            and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in m["content"])
        )
        steps = [
            _Resp([_ToolUse("tool_use", "cemetery_search", {"hypothesis_sketch": "vrp"}, "t1")]),
            _Resp([_ToolUse("tool_use", "retest_queue_check", {"hypothesis_sketch": "vrp"}, "t2")]),
            _Resp([_ToolUse("tool_use", "memo_submit", _payload(), "t3")]),
            _Resp([_Text("submitted.")], stop_reason="end_turn"),
        ]
        return steps[min(n_results, len(steps) - 1)], "claude-fable-5"


def test_runner_spawns_n_quants_round_robin_and_admits(tmp_path: Path) -> None:
    scripted = _StatefulCreate()
    runner = QuantRunner(
        charters_dir=Path("docs/charters"),
        harness_factory=lambda book, sp: _harness(sp, book=book, budget=ToolBudget()),
        model="stub-model",
        n=3,
        llm_budget=LlmBudget(),
        scratchpad_root=tmp_path / "spawns",
        now_fn=lambda: _NOW,
        messages_create_fn=scripted,
    )
    spawns = runner.spawn_cycle()
    assert [s.stamp.book for s in spawns] == list(ACTIVE_BOOKS)
    admitted = [s for s in spawns if s.hypothesis is not None]
    # Each quant has an isolated registry (its own tmp harness), so all 3 admit.
    assert len(admitted) == 3
    for s in spawns:
        stamp_file = Path(s.stamp.scratchpad_uri) / "spawn_stamp.json"
        assert stamp_file.exists()
        stamp = json.loads(stamp_file.read_text())
        assert stamp["harness_version"] and stamp["charter_sha256"]
        assert s.hypothesis.params["book"] == s.stamp.book


def test_runner_records_no_mechanism_halt(tmp_path: Path) -> None:
    scripted = _ScriptedCreate([_Resp([_Text("NO MECHANISM")], stop_reason="end_turn")])
    runner = QuantRunner(
        charters_dir=Path("docs/charters"),
        harness_factory=lambda book, sp: _harness(sp, book=book, budget=ToolBudget()),
        model="stub-model",
        n=1,
        llm_budget=LlmBudget(),
        scratchpad_root=tmp_path / "spawns",
        now_fn=lambda: _NOW,
        messages_create_fn=scripted,
    )
    spawns = runner.spawn_cycle()
    assert spawns[0].hypothesis is None
    assert spawns[0].halt_reason == "no_mechanism"


def test_prebuilt_agent_yields_once(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    harness.execute("cemetery_search", {"hypothesis_sketch": "x"})
    harness.execute("retest_queue_check", {"hypothesis_sketch": "x"})
    json.loads(harness.execute("memo_submit", _payload()))
    hyp = harness.accepted_hypothesis
    agent = PrebuiltHypothesisAgent(hyp)
    assert agent.propose(backlog=[], cemetery_signal_ids=[]) is hyp
    assert agent.propose(backlog=[], cemetery_signal_ids=[]) is None


def test_llm_budget_weights_cache_reads_at_a_tenth() -> None:
    budget = LlmBudget(max_calls=10, max_tokens=1000)
    budget.charge(input_tokens=100, output_tokens=100, cache_read_tokens=5000)
    assert budget.tokens == 100 + 100 + 500  # cache reads at 10% billed weight


def test_runner_requests_prompt_caching(tmp_path: Path) -> None:
    captured: dict[str, Any] = {}

    class _Capture(_StatefulCreate):
        def __call__(self, **kwargs: Any):  # type: ignore[override]
            captured.update(kwargs)
            return super().__call__(**kwargs)

    runner = QuantRunner(
        charters_dir=Path("docs/charters"),
        harness_factory=lambda book, sp: _harness(sp, book=book, budget=ToolBudget()),
        model="stub-model",
        n=1,
        llm_budget=LlmBudget(),
        scratchpad_root=tmp_path / "spawns",
        now_fn=lambda: _NOW,
        messages_create_fn=_Capture(),
    )
    spawns = runner.spawn_cycle()
    assert spawns[0].hypothesis is not None
    assert captured["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert captured["tools"][-1]["cache_control"] == {"type": "ephemeral"}


def test_tool_log_carries_result_preview(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    out = json.loads(harness.execute("memo_submit", _payload()))
    assert out["accepted"] is False  # dedup gate
    entries = [
        json.loads(line)
        for line in (tmp_path / "scratch" / "tool_log.jsonl").read_text().splitlines()
    ]
    assert "dedup_gate_not_consulted" in entries[-1]["result_preview"]


# --------------------------------------------------------------------------
# F3 (FIFTY_DOLLAR_POSTMORTEM FIX 1): the submission contract stated ONCE in
# the system prompt, derived from the validator's constants (drift-pinned),
# and the occupation map / open-cell complement exposed BEFORE proposals by
# the same code path the validator applies at submit time.
# --------------------------------------------------------------------------


def test_system_prompt_carries_the_validator_contract_verbatim(tmp_path: Path) -> None:
    """F3a drift test: the prompt's contract section is pinned to the ACTUAL
    validator constants — a constant changed without the prompt fails here.

    Cost context: every one of the nine 2026-08-06 quants paid its first
    submit to learn the [low, high] band rule alone ($3.05 across the army),
    and 41.4% of all spend ($18.71) was schema trial-and-error.
    """
    from optionsr.agents.research.campaign_runner import _STRUCTURES_WITH_ENGINE
    from optionsr.agents.research.quant_tools import memo_submit_contract_text

    contract = memo_submit_contract_text()
    # Derived from constants, never prose: each fragment below is built FROM
    # the validator's own values at test time.
    assert gh.GEN_ID_RE.pattern in contract
    for family in sorted(gh._FAMILIES):
        assert family in contract
    for op in sorted(gh._GRID_OPS):
        assert f"'{op}'" in contract or op in contract
    assert str(gh._MECHANISM_MIN_CHARS) in contract
    for structure in sorted(_STRUCTURES_WITH_ENGINE):
        assert structure in contract
    assert "[low, high]" in contract
    assert "strictly ascending" in contract.lower()
    # Required-fields single source: the tool schema's required list IS the
    # contract's required list.
    harness = _harness(tmp_path)
    memo_tool = next(t for t in harness.anthropic_tools() if t["name"] == "memo_submit")
    for field_name in memo_tool["input_schema"]["required"]:
        assert field_name in contract

    # The runner embeds the contract verbatim in every quant's system prompt.
    runner = QuantRunner(
        charters_dir=Path("docs/charters"),
        harness_factory=lambda book, sp: _harness(sp, book=book),
        model="stub-model",
        llm_budget=LlmBudget(),
        scratchpad_root=tmp_path / "spawns",
        now_fn=lambda: _NOW,
        messages_create_fn=lambda **_kw: (_ for _ in ()).throw(AssertionError("no LLM")),
    )
    prompt = runner._system_prompt("CHARTER-TEXT", "H1")
    assert contract in prompt


def _occupying_registry(tmp_path: Path) -> Path:
    """A generated registry occupying the fixture inventory's only column."""
    registry = tmp_path / "generated_edges.json"
    registry.write_text(
        json.dumps(
            {
                "entries": [
                    {
                        "edge_id": "GEN-occupier-01",
                        "dataset": "iv_surface",
                        "trigger_column": "gen_test_col",
                        "trigger_op": ">=",
                        "trigger_threshold_grid": [1.0],
                        "structure": "iron_condor",
                        "universe": ["SPY"],
                        "admitted_at": "2026-06-17T11:38:37Z",
                        "correlation_id": "GEN-test",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    return registry


def test_retest_queue_check_exposes_the_validator_occupation_map(tmp_path: Path) -> None:
    """F3b: the mandatory pre-submit consult now returns the exact occupied
    (dataset, column, op-direction) map + the open-cell complement — computed
    by the SAME code path memo_submit's validator applies, so a quant can see
    the fence for $0 instead of buying one rejection per fenced cell."""
    harness = _harness(tmp_path)
    # Occupy the sole inventory column via the registry (the harness fixture's
    # registry path), then add a free column + a gap-flagged column.
    _occupying_registry(tmp_path)
    free_col = gh.InventoryColumn("iv_surface", "atm_iv_60d", _stats(), False)
    gapped_col = gh.InventoryColumn("hvs", "hv_5d", _stats(), True)
    occupied_col = gh.InventoryColumn("iv_surface", "gen_test_col", _stats(), False)
    inv = gh.Inventory(columns=(occupied_col, free_col, gapped_col), chain_universe=("SPY", "QQQ"))
    harness._inventory_cache = inv

    out = json.loads(harness.execute("retest_queue_check", {"hypothesis_sketch": "vrp"}))
    assert out["pending_ids"] == []
    occupied_keys = {
        (k["dataset"], k["column"], k["op_direction"]) for k in out["occupied_trigger_keys"]
    }
    assert ("iv_surface", "gen_test_col", "gt") in occupied_keys
    open_cells = {(k["dataset"], k["column"], k["op_direction"]) for k in out["open_trigger_cells"]}
    assert open_cells == {("iv_surface", "atm_iv_60d", "gt")}  # gap + occupied excluded
    assert out["open_cell_count"] == 1

    # Self-consistency: the key the map reports occupied is EXACTLY what
    # memo_submit rejects as moratorium_overlap (same code path, no drift).
    harness.execute("cemetery_search", {"hypothesis_sketch": "vrp"})
    rejected = json.loads(
        harness.execute("memo_submit", _payload(edge_id="GEN-fresh-id-01", trigger_op=">"))
    )
    assert rejected["accepted"] is False
    assert "moratorium_overlap" in rejected["reasons"]


def test_open_trigger_cells_direction_and_occupancy_semantics() -> None:
    """F3 core: open cells = inventory minus gap-flagged minus occupied, in the
    expressible op directions only (gt-only grammar today)."""
    inv = gh.Inventory(
        columns=(
            gh.InventoryColumn("iv_surface", "atm_iv_60d", _stats(), False),
            gh.InventoryColumn("iv_surface", "skew_30d", _stats(), False),
            gh.InventoryColumn("hvs", "hv_5d", _stats(), True),  # open gap
        ),
        chain_universe=("SPY",),
    )
    occupied = {gh.canonical_column_key("iv_surface", "skew_30d", ">")}
    cells = gh.open_trigger_cells(inv, occupied)
    assert cells == [("iv_surface", "atm_iv_60d", "gt")]
    # Occupying the last free key empties the surface — the F3c precheck's
    # park condition.
    occupied.add(gh.canonical_column_key("iv_surface", "atm_iv_60d", ">="))
    assert gh.open_trigger_cells(inv, occupied) == []
