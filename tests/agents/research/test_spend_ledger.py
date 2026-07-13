"""P3.3 durable LLM spend ledger tests."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from optionsr.agents.research.spend_ledger import LlmSpendLedger


def test_append_turn_writes_durable_redacted_jsonl(tmp_path: Path) -> None:
    ledger = LlmSpendLedger(tmp_path / "llm_spend_ledger.jsonl")
    ledger.append_turn(
        role="hypothesis_agent",
        model="claude-fable-5",
        correlation_id="CAMP-ledger",
        usage_input=1000,
        usage_output=200,
        usage_cached_input=0,
        cost_usd_estimate=0.02,
        pricing_known=True,
        prompt_sha256="a" * 64,
        now=dt.datetime(2026, 7, 13, 12, 0, tzinfo=dt.UTC),
    )

    rows = [json.loads(line) for line in ledger.path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    row = rows[0]
    assert row["calendar_month"] == "2026-07"
    assert row["event"] == "research.llm_spend"
    assert row["cost_usd_estimate"] == 0.02
    assert row["pricing_known"] is True
    assert "prompt" not in str(row).lower() or row["prompt_sha256"] == "a" * 64


def test_monthly_status_uses_calendar_month_and_never_resets(tmp_path: Path) -> None:
    ledger = LlmSpendLedger(tmp_path / "llm_spend_ledger.jsonl")
    ledger.append_turn(
        role="hypothesis_agent",
        model="claude-fable-5",
        correlation_id="CAMP-june",
        usage_input=1,
        usage_output=1,
        usage_cached_input=0,
        cost_usd_estimate=299.0,
        pricing_known=True,
        now=dt.datetime(2026, 6, 30, 23, 59, tzinfo=dt.UTC),
    )
    ledger.append_turn(
        role="hypothesis_agent",
        model="claude-fable-5",
        correlation_id="CAMP-july",
        usage_input=1,
        usage_output=1,
        usage_cached_input=0,
        cost_usd_estimate=2.0,
        pricing_known=True,
        now=dt.datetime(2026, 7, 1, 0, 1, tzinfo=dt.UTC),
    )

    status = ledger.monthly_status(ceiling_usd=300.0, now=dt.datetime(2026, 7, 13, tzinfo=dt.UTC))

    assert status.month == "2026-07"
    assert status.total_usd == 2.0
    assert status.entries == 1
    assert status.breached is False
    assert len(ledger.records()) == 2  # ledger retains prior months; no reset.


def test_monthly_status_breaches_at_ceiling(tmp_path: Path) -> None:
    ledger = LlmSpendLedger(tmp_path / "llm_spend_ledger.jsonl")
    ledger.append_turn(
        role="board_reviewer",
        model="claude-fable-5",
        correlation_id="BOARD-test",
        usage_input=1,
        usage_output=1,
        usage_cached_input=0,
        cost_usd_estimate=300.0,
        pricing_known=True,
        now=dt.datetime(2026, 7, 2, tzinfo=dt.UTC),
    )
    status = ledger.monthly_status(ceiling_usd=300.0, now=dt.datetime(2026, 7, 13, tzinfo=dt.UTC))
    assert status.breached is True
    assert "monthly LLM spend rail breached" in (status.halt_reason() or "")
