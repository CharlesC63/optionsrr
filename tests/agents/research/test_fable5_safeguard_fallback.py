"""Fable 5 safeguard-classifier fallback + cost-tracked ledger (handoff §4.2/§4.3).

Mocks the Anthropic SDK surface (``client.messages.create``): the first call
raises a safeguard-class 4xx, the second succeeds. Asserts:

- the activity ledger received ``research.fable5_safeguard_hit`` with the role
  and a REDACTED prompt hash (never the prompt text);
- the response came from the fallback model id, after EXACTLY ONE retry;
- the ``research.llm_call`` record carries a non-zero ``cost_usd_estimate``
  computed from the registry-declared rates (the new ledger field);
- a non-safeguard error is NOT swallowed (no silent fallback).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from optionsr.agents.research.auth import messages_create_with_fallback
from optionsr.lib.activity_log import read_activity

_REGISTRY_FIXTURE = """
claude_models:
  hypothesis_agent:
    primary: claude-fable-5
    fallback: claude-opus-4-8
    feature_flag: FABLE5_HYPOTHESIS
    feature_flag_default: false
  pricing:
    claude-fable-5:
      input_usd_per_mtok: 10.0
      output_usd_per_mtok: 50.0
    claude-opus-4-8:
      input_usd_per_mtok: 5.0
      output_usd_per_mtok: 25.0
"""

_PROMPT = "short VRP via iron condor when iv_30d / iv_forecast > 1.15"


class _SafeguardError(Exception):
    """Shape-compatible with the SDK's 4xx safeguard response."""

    status_code = 403

    def __str__(self) -> str:
        return "request blocked by safeguard classifier (cybersecurity)"


class _UnrelatedError(Exception):
    status_code = 500

    def __str__(self) -> str:
        return "overloaded"


@dataclass
class _Usage:
    input_tokens: int = 10_000
    output_tokens: int = 3_000
    cache_read_input_tokens: int = 0


@dataclass
class _Resp:
    model: str
    usage: _Usage = field(default_factory=_Usage)
    content: tuple = ()


class _Messages:
    def __init__(self, errors: list[BaseException]) -> None:
        self._errors = list(errors)
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> _Resp:
        self.calls.append(kwargs)
        if self._errors:
            raise self._errors.pop(0)
        return _Resp(model=kwargs["model"])


class _Client:
    def __init__(self, errors: list[BaseException]) -> None:
        self.messages = _Messages(errors)


@pytest.fixture
def registry(tmp_path: Path) -> Path:
    path = tmp_path / "registry.yaml"
    path.write_text(_REGISTRY_FIXTURE, encoding="utf-8")
    return path


def test_safeguard_hit_falls_back_once_and_logs(tmp_path: Path, registry: Path) -> None:
    activity_root = tmp_path / "activity"
    spend_ledger = tmp_path / "llm_spend_ledger.jsonl"
    client = _Client(errors=[_SafeguardError()])

    resp, used = messages_create_with_fallback(
        client,
        role="hypothesis_agent",
        primary="claude-fable-5",
        fallback="claude-opus-4-8",
        correlation_id="CAMP-test",
        activity_root=activity_root,
        registry_path=registry,
        spend_ledger_path=spend_ledger,
        max_tokens=1200,
        messages=[{"role": "user", "content": _PROMPT}],
    )

    # The response came from the fallback model id, after exactly 2 calls.
    assert used == "claude-opus-4-8"
    assert resp.model == "claude-opus-4-8"
    assert [c["model"] for c in client.messages.calls] == [
        "claude-fable-5",
        "claude-opus-4-8",
    ]

    days = sorted(p.stem for p in (activity_root / "research").glob("*.jsonl"))
    assert days, "ledger day-file missing"
    records = read_activity("research", days[-1], activity_root=activity_root)
    hits = [r for r in records if r["event"] == "research.fable5_safeguard_hit"]
    assert len(hits) == 1
    hit = hits[0]
    assert hit["role"] == "hypothesis_agent"
    assert hit["fallback_model"] == "claude-opus-4-8"
    assert hit["status_code"] == 403
    # Redacted prompt hash only -- the prompt text must never reach the ledger.
    assert len(hit["prompt_sha256"]) == 64
    assert _PROMPT not in str(hit)
    spend_rows = [
        json.loads(line) for line in spend_ledger.read_text(encoding="utf-8").splitlines()
    ]
    assert len(spend_rows) == 1
    assert spend_rows[0]["event"] == "research.llm_spend"
    assert spend_rows[0]["model"] == "claude-opus-4-8"
    assert spend_rows[0]["cost_usd_estimate"] == pytest.approx(0.125)
    assert _PROMPT not in str(spend_rows[0])


def test_llm_call_records_nonzero_cost(tmp_path: Path, registry: Path) -> None:
    """The new ledger field: cost_usd_estimate from registry-declared rates."""
    activity_root = tmp_path / "activity"
    spend_ledger = tmp_path / "llm_spend_ledger.jsonl"
    client = _Client(errors=[])

    _resp, used = messages_create_with_fallback(
        client,
        role="hypothesis_agent",
        primary="claude-fable-5",
        fallback="claude-opus-4-8",
        correlation_id="CAMP-test",
        activity_root=activity_root,
        registry_path=registry,
        spend_ledger_path=spend_ledger,
        max_tokens=1200,
        messages=[{"role": "user", "content": _PROMPT}],
    )

    assert used == "claude-fable-5"
    days = sorted(p.stem for p in (activity_root / "research").glob("*.jsonl"))
    records = read_activity("research", days[-1], activity_root=activity_root)
    calls = [r for r in records if r["event"] == "research.llm_call"]
    assert len(calls) == 1
    rec = calls[0]
    assert rec["model"] == "claude-fable-5"
    # Field names avoid the substring "token" (the ledger redactor blanks those).
    assert rec["usage_input"] == 10_000
    assert rec["usage_output"] == 3_000
    # 10k x $10/Mtok + 3k x $50/Mtok = $0.25 -- non-zero, exact.
    assert rec["cost_usd_estimate"] == pytest.approx(0.25)
    assert _PROMPT not in str(rec)
    spend_rows = [
        json.loads(line) for line in spend_ledger.read_text(encoding="utf-8").splitlines()
    ]
    assert len(spend_rows) == 1
    spend = spend_rows[0]
    assert spend["calendar_month"]
    assert spend["cost_usd_estimate"] == pytest.approx(0.25)
    assert spend["pricing_known"] is True
    assert _PROMPT not in str(spend)


def test_double_safeguard_surfaces_error(tmp_path: Path, registry: Path) -> None:
    """One fallback attempt only -- a second safeguard hit surfaces, no loop."""
    client = _Client(errors=[_SafeguardError(), _SafeguardError()])
    with pytest.raises(_SafeguardError):
        messages_create_with_fallback(
            client,
            role="hypothesis_agent",
            primary="claude-fable-5",
            fallback="claude-opus-4-8",
            correlation_id="CAMP-test",
            activity_root=tmp_path / "activity",
            registry_path=registry,
            spend_ledger_path=tmp_path / "llm_spend_ledger.jsonl",
            messages=[{"role": "user", "content": _PROMPT}],
        )
    assert len(client.messages.calls) == 2  # never a third attempt


def test_non_safeguard_error_not_swallowed(tmp_path: Path, registry: Path) -> None:
    client = _Client(errors=[_UnrelatedError()])
    with pytest.raises(_UnrelatedError):
        messages_create_with_fallback(
            client,
            role="hypothesis_agent",
            primary="claude-fable-5",
            fallback="claude-opus-4-8",
            correlation_id="CAMP-test",
            activity_root=tmp_path / "activity",
            registry_path=registry,
            spend_ledger_path=tmp_path / "llm_spend_ledger.jsonl",
            messages=[{"role": "user", "content": _PROMPT}],
        )
    assert len(client.messages.calls) == 1  # 5xx is not a safeguard hit -> no fallback
