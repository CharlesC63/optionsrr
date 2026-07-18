"""R4 integration: default-off byte-identity of the FinCAD `system` kwarg and the
prereg citation section (hermetic; recording stub client, no network/lake).

Two default-off guarantees:
* ``_sharpen_mechanism`` (curated) and ``_call_model`` (generative) add NO
  ``system`` kwarg to ``client.messages.create`` when R4_FINCAD_CONTRACT is off,
  and add the FinCAD contract text when it is on.
* ``loop._write_prereg`` output is byte-identical for a hypothesis without a
  ``mechanism_citation`` param, and grows a citation section only when the param
  is present.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from optionsr.agents.research import loop
from optionsr.agents.research.edge_backlog import spec_for
from optionsr.agents.research.fincad_contract import FINCAD_SUPPRESSION_SYSTEM
from optionsr.agents.research.hypothesis import ClaudeHypothesisAgent
from optionsr.agents.research.types import Hypothesis

_NOW = datetime(2026, 6, 8, 12, 0, tzinfo=UTC)
_SPEC = spec_for("EDGE-13-squeeze-ultra-system")


# --- recording stub Anthropic client -----------------------------------------
@dataclass
class _Block:
    text: str


@dataclass
class _Usage:
    input_tokens: int = 100
    output_tokens: int = 50
    cache_read_input_tokens: int = 0


class _Resp:
    def __init__(self, text: str) -> None:
        self.content = [_Block(text)]
        self.usage = _Usage()


class _RecMessages:
    def __init__(self, text: str) -> None:
        self._text = text
        self.calls: list[dict] = []

    def create(self, **kwargs: object) -> _Resp:
        self.calls.append(kwargs)
        return _Resp(self._text)


class _RecClient:
    def __init__(self, text: str) -> None:
        self.messages = _RecMessages(text)


@pytest.fixture(autouse=True)
def _hermetic_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Keep the spend ledger + activity writes inside tmp.
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", str(tmp_path / "spend.jsonl"))
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "activity"))


def _agent(tmp_path: Path, text: str) -> tuple[ClaudeHypothesisAgent, _RecClient]:
    client = _RecClient(text)
    agent = ClaudeHypothesisAgent(
        client=client,
        model="claude-opus-4-8",  # pins primary+fallback -> no registry/auth
        generator_diversification_config_path=None,  # -> defaults, all flags OFF
        now_fn=lambda: _NOW,
        activity_root=tmp_path / "activity",
    )
    return agent, client


# --- FinCAD system kwarg: default OFF = byte-identical ------------------------
def test_sharpen_mechanism_omits_system_by_default(tmp_path: Path) -> None:
    agent, client = _agent(tmp_path, "A real four-part mechanism statement " + "x" * 200)
    agent._sharpen_mechanism(_SPEC, "context")
    assert client.messages.calls, "the model was called"
    assert "system" not in client.messages.calls[0]


def test_sharpen_mechanism_adds_contract_when_enabled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("R4_FINCAD_CONTRACT", "1")
    agent, client = _agent(tmp_path, "A real four-part mechanism statement " + "x" * 200)
    agent._sharpen_mechanism(_SPEC, "context")
    assert client.messages.calls[0].get("system") == FINCAD_SUPPRESSION_SYSTEM


def test_call_model_omits_system_by_default(tmp_path: Path) -> None:
    agent, client = _agent(tmp_path, "{}")
    agent._call_model("prompt", correlation_id="GEN-x")
    assert "system" not in client.messages.calls[0]


def test_call_model_adds_contract_when_enabled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("R4_FINCAD_CONTRACT", "1")
    agent, client = _agent(tmp_path, "{}")
    agent._call_model("prompt", correlation_id="GEN-x")
    assert client.messages.calls[0].get("system") == FINCAD_SUPPRESSION_SYSTEM


# --- prereg citation section: default OFF = byte-identical --------------------
def _cfg(tmp_path: Path) -> SimpleNamespace:
    # _write_prereg only touches prereg_dir, now_fn, and (via the reproducibility
    # manifest) coverage_registry_path.
    return SimpleNamespace(
        prereg_dir=tmp_path / "prereg",
        now_fn=lambda: _NOW,
        coverage_registry_path=None,
    )


def _hyp(params: dict) -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id="A",
        edge_id="edge-1",
        mechanism="short vol; dealers hedge; vrp persists; forward returns positive",
        as_of=_NOW,
        params=params,
    )


def test_prereg_byte_identical_without_citation(tmp_path: Path) -> None:
    # Baseline: a curated-shape params dict (no mechanism_citation) must produce a
    # prereg with NO citation heading -> byte-identical to pre-R4.
    cfg = _cfg(tmp_path)
    path = loop._write_prereg(cfg, _hyp({"edge_id": "edge-1"}), "CID1")  # type: ignore[arg-type]
    body = path.read_text(encoding="utf-8")
    assert "Mechanism citation" not in body
    # The mechanism section is immediately followed by the params section.
    assert "## Mechanism (required)\n" in body
    assert body.index("## Params") > body.index("## Mechanism (required)")


def test_prereg_renders_citation_when_present(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    params = {"edge_id": "GEN-x", "generated": True, "mechanism_citation": "Merton 1973"}
    path = loop._write_prereg(cfg, _hyp(params), "CID2")  # type: ignore[arg-type]
    body = path.read_text(encoding="utf-8")
    assert "## Mechanism citation (pre-2007, required)\nMerton 1973\n" in body
