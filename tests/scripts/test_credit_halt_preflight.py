"""CREDIT_HALT machinery in ``run_loop_cycle.py`` (Phase-0 item 3).

Tests the EXTRACTED helpers, never ``main()``: ``_credit_halt_reason`` (the
preflight short-circuit — ``None`` only when the marker is genuinely absent;
present or unreadable halts, fail closed) and ``_handle_credit_exhausted``
(marker + operator notice + rate-limited notification + a HALTED-CREDIT tick
row instead of CRASHED; non-credit exceptions are untouched). All module-level
paths are repointed at tmp so nothing touches the real
``optionsr_logs/research/`` state — in particular NOTHING here ever writes or
deletes the real KILL/ENABLED/CREDIT_HALT flags.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

from optionsr.agents.research.auth import AnthropicCreditExhaustedError
from optionsr.agents.research.spend_ledger import MonthlySpendStatus

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "research" / "run_loop_cycle.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("run_loop_cycle_credit_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _FakeControls:
    """The 2026-07 shape: internal rail NOT breached while the vendor is dead."""

    def llm_monthly_spend_status(self) -> MonthlySpendStatus:
        return MonthlySpendStatus(
            month="2026-07",
            total_usd=51.66,
            ceiling_usd=55.0,
            entries=415,
            unknown_cost_entries=0,
        )


@pytest.fixture
def mod(tmp_path: Path, monkeypatch) -> ModuleType:
    m = _load()
    monkeypatch.setattr(m, "_CREDIT_HALT", tmp_path / "CREDIT_HALT")
    monkeypatch.setattr(m, "_CREDIT_HALT_NOTICE", tmp_path / "CREDIT_HALT_NOTICE.md")
    monkeypatch.setattr(m, "_CYCLE_LEDGER", tmp_path / "CYCLES_LEDGER.md")
    monkeypatch.setattr(m, "_mirror_after_cycle", lambda cid: None)
    return m


class TestCreditHaltReason:
    def test_absent_marker_proceeds(self, mod, tmp_path: Path) -> None:
        assert mod._credit_halt_reason(tmp_path / "CREDIT_HALT") is None

    def test_present_marker_halts_with_first_line(self, mod, tmp_path: Path) -> None:
        marker = tmp_path / "CREDIT_HALT"
        marker.write_text(
            "2026-07-29T12:00:00+00:00 Anthropic credit balance exhausted: 400\n"
            "Cleared ONLY by the operator deleting this file.\n",
            encoding="utf-8",
        )
        reason = mod._credit_halt_reason(marker)
        assert reason is not None
        assert "2026-07-29" in reason
        assert "operator" in reason

    def test_empty_marker_still_halts(self, mod, tmp_path: Path) -> None:
        marker = tmp_path / "CREDIT_HALT"
        marker.write_text("", encoding="utf-8")
        assert mod._credit_halt_reason(marker) is not None  # fail closed


class TestHandleCreditExhausted:
    def test_credit_error_writes_marker_notice_row_and_notifies(
        self, mod, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        import optionsr.lib.notify as notify_mod

        sent: list[tuple[str, str]] = []
        monkeypatch.setattr(notify_mod, "notify", lambda t, m: sent.append((t, m)) or True)
        exc = AnthropicCreditExhaustedError(
            "Anthropic credit balance exhausted (status 400): credit balance is too low"
        )

        assert mod._handle_credit_exhausted(exc, "CID-TEST", _FakeControls()) is True

        marker = tmp_path / "CREDIT_HALT"
        assert marker.is_file()
        marker_text = marker.read_text(encoding="utf-8")
        assert "credit balance" in marker_text
        assert "operator deleting this file" in marker_text

        notice = (tmp_path / "CREDIT_HALT_NOTICE.md").read_text(encoding="utf-8")
        assert "NOT breached" in notice
        assert "$51.66" in notice

        ledger = (tmp_path / "CYCLES_LEDGER.md").read_text(encoding="utf-8")
        assert "| HALTED-CREDIT |" in ledger
        # The file's descriptive header mentions CRASHED; assert no DATA ROW is.
        assert "| CRASHED |" not in ledger

        assert sent and sent[0][0] == "credit-halt"
        assert "CREDIT HALT" in capsys.readouterr().err

    def test_non_credit_exception_untouched(self, mod, tmp_path: Path) -> None:
        assert mod._handle_credit_exhausted(RuntimeError("boom"), "CID", _FakeControls()) is False
        assert not (tmp_path / "CREDIT_HALT").exists()
        assert not (tmp_path / "CYCLES_LEDGER.md").exists()

    def test_no_code_path_clears_the_marker(self, mod, tmp_path: Path, monkeypatch) -> None:
        """Handling a SECOND credit death rewrites the marker; nothing deletes it."""
        import optionsr.lib.notify as notify_mod

        monkeypatch.setattr(notify_mod, "notify", lambda t, m: True)
        exc = AnthropicCreditExhaustedError("credit balance is too low")
        assert mod._handle_credit_exhausted(exc, "CID-1", _FakeControls()) is True
        assert mod._handle_credit_exhausted(exc, "CID-2", _FakeControls()) is True
        assert (tmp_path / "CREDIT_HALT").is_file()
        # And the preflight now refuses the tick off that marker.
        assert mod._credit_halt_reason(tmp_path / "CREDIT_HALT") is not None
