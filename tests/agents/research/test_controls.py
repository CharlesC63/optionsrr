"""Tests for the standing safety controls (LOCK-030 D4)."""

from __future__ import annotations

import json
from pathlib import Path

from optionsr.agents.research.controls import AnomalyMonitor, SafetyControls
from optionsr.agents.research.spend_ledger import LlmSpendLedger, MonthlySpendStatus


def _controls(tmp_path: Path, **kw: object) -> SafetyControls:
    defaults = dict(
        enabled=True,
        kill_file=tmp_path / "KILL",
        promotion_cap=2,
        cap_state_file=tmp_path / "cap.json",
        monthly_spend_status_fn=lambda: MonthlySpendStatus(
            month="2026-07", total_usd=0.0, ceiling_usd=300.0, entries=0
        ),
    )
    defaults.update(kw)
    return SafetyControls(**defaults)  # type: ignore[arg-type]


def test_disabled_by_default() -> None:
    assert SafetyControls().enabled is False  # safe default: scheduler ships disabled


def test_disabled_halts() -> None:
    c = _controls(Path("/tmp"), enabled=False)
    assert c.preflight_halt_reason() is not None
    assert "disabled" in c.preflight_halt_reason()  # type: ignore[operator]


def test_kill_file(tmp_path: Path) -> None:
    c = _controls(tmp_path)
    assert c.kill_requested() is False
    (tmp_path / "KILL").write_text("x", encoding="utf-8")
    assert c.kill_requested() is True
    assert "kill file" in c.preflight_halt_reason()  # type: ignore[operator]


def test_promotion_cap_per_period(tmp_path: Path) -> None:
    c = _controls(tmp_path, promotion_cap=2)
    assert c.cap_reached() is False
    c.record_promotion()
    assert c.promotions_this_period() == 1
    assert c.cap_reached() is False
    c.record_promotion()
    assert c.cap_reached() is True
    assert "cap" in c.preflight_halt_reason()  # type: ignore[operator]


def test_promotion_cap_resets_on_new_period(tmp_path: Path) -> None:
    state = tmp_path / "cap.json"
    state.write_text(json.dumps({"period": "1999-01-01", "count": 99}), encoding="utf-8")
    c = _controls(tmp_path, promotion_cap=2)
    # stale period -> count reads as 0
    assert c.promotions_this_period() == 0
    assert c.cap_reached() is False


def test_monthly_llm_budget_halts_before_promotion_cap(tmp_path: Path) -> None:
    c = _controls(
        tmp_path,
        promotion_cap=0,
        monthly_spend_status_fn=lambda: MonthlySpendStatus(
            month="2026-07", total_usd=300.0, ceiling_usd=300.0, entries=7
        ),
    )
    reason = c.preflight_halt_reason()
    assert reason is not None
    assert "monthly LLM spend rail breached" in reason
    assert "promotion cap" not in reason


def test_monthly_llm_budget_halts_on_unknown_cost_entries(tmp_path: Path) -> None:
    c = _controls(
        tmp_path,
        monthly_spend_status_fn=lambda: MonthlySpendStatus(
            month="2026-07",
            total_usd=12.0,
            ceiling_usd=300.0,
            entries=3,
            unknown_cost_entries=1,
        ),
    )
    reason = c.preflight_halt_reason()
    assert reason is not None
    assert "unknown-cost" in reason


def test_unreadable_monthly_llm_ledger_halts(tmp_path: Path) -> None:
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("{not-json}\n", encoding="utf-8")
    c = _controls(tmp_path, llm_spend_ledger=LlmSpendLedger(ledger), monthly_spend_status_fn=None)
    reason = c.preflight_halt_reason()
    assert reason is not None
    assert "monthly LLM spend rail unreadable" in reason


def test_anomaly_halts_on_critical() -> None:
    a = AnomalyMonitor()
    assert a.should_halt() is False
    a.record("registry_drift", "unexpected key", critical=True)
    assert a.should_halt() is True
    assert "registry_drift" in a.halt_reason()


def test_anomaly_halts_on_repeated_dissent() -> None:
    a = AnomalyMonitor(dissent_halt_threshold=2)
    a.record("board_dissent", "tester:CONCERNS")
    assert a.should_halt() is False
    a.record("board_dissent", "risk:FAIL")
    assert a.should_halt() is True
    # a promotion resets the dissent streak
    a.record("promotion", "A")
    assert a.should_halt() is False
