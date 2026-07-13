"""Hermetic tests for the literature agent (PR-REPORT-UPGRADE-036).

No network: an injected fake client drives ``summarize``, and ``parse_literature_note``
is exercised directly. The never-fabricate guarantee is the property under test.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from optionsr.agents.research.memo.literature import (
    LiteratureAgent,
    LiteratureNote,
    parse_literature_note,
    weak_empty_note,
)
from optionsr.agents.research.types import Hypothesis

_NOW = datetime(2026, 6, 9, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _tmp_spend_ledger(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", str(tmp_path / "llm_spend_ledger.jsonl"))


def _hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-lit",
        sleeve_id="EDGE-01-ivfcst-revert-short",
        edge_id="EDGE-01-ivfcst-revert-short",
        mechanism="variance risk premium harvest via short iron condors",
        as_of=_NOW,
    )


class _FakeContentBlock:
    def __init__(self, text: str) -> None:
        self.text = text


class _FakeResponse:
    def __init__(self, text: str) -> None:
        self.content = [_FakeContentBlock(text)]
        self.usage = type(
            "Usage",
            (),
            {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 0},
        )()


class _FakeMessages:
    def __init__(self, text: str) -> None:
        self._text = text
        self.calls = 0

    def create(self, **_kwargs: object) -> _FakeResponse:
        self.calls += 1
        return _FakeResponse(self._text)


class _FakeClient:
    def __init__(self, text: str) -> None:
        self.messages = _FakeMessages(text)


def test_parse_valid_json() -> None:
    text = (
        "Here is the analysis.\n"
        + json.dumps(
            {
                "prior_strength": "moderate",
                "supporting_refs": ["Bakshi 2003 — variance risk premium is negative"],
                "contradicting_refs": [],
                "analogs": ["short straddle carry"],
                "ex_ante_summary": "VRP is a documented premium.",
            }
        )
        + "\nDone."
    )
    note = parse_literature_note(text)
    assert note.prior_strength == "moderate"
    assert note.supporting_refs == ["Bakshi 2003 — variance risk premium is negative"]
    assert note.analogs == ["short straddle carry"]


def test_parse_garbage_returns_weak_empty() -> None:
    note = parse_literature_note("no json here at all")
    assert note.prior_strength == "weak"
    assert note.supporting_refs == [] and note.contradicting_refs == []


def test_parse_invalid_prior_coerced_to_weak() -> None:
    note = parse_literature_note(json.dumps({"prior_strength": "galaxy-brained"}))
    assert note.prior_strength == "weak"


def test_summarize_uses_injected_client_no_network() -> None:
    payload = json.dumps(
        {"prior_strength": "strong", "supporting_refs": ["X 2020"], "ex_ante_summary": "ok"}
    )
    fake = _FakeClient(payload)
    agent = LiteratureAgent(client_factory=lambda: fake)
    note = agent.summarize(_hyp())
    assert isinstance(note, LiteratureNote)
    assert note.prior_strength == "strong"
    assert note.supporting_refs == ["X 2020"]
    assert fake.messages.calls == 1  # exactly one call, to the injected client


def test_summarize_writes_injected_spend_ledger(tmp_path: Path) -> None:
    payload = json.dumps(
        {"prior_strength": "strong", "supporting_refs": ["X 2020"], "ex_ante_summary": "ok"}
    )
    fake = _FakeClient(payload)
    ledger = tmp_path / "llm_spend_ledger.jsonl"
    agent = LiteratureAgent(client_factory=lambda: fake, spend_ledger_path=ledger)
    assert agent.summarize(_hyp()).prior_strength == "strong"
    assert ledger.is_file()


def test_summarize_on_client_failure_returns_weak_never_fabricates() -> None:
    def _boom() -> object:
        raise RuntimeError("no key")

    agent = LiteratureAgent(client_factory=_boom)
    note = agent.summarize(_hyp())
    assert note == weak_empty_note()
    assert note.supporting_refs == []
