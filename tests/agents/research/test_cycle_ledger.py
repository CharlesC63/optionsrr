"""P3.2 cycle-ledger tests."""

from __future__ import annotations

from pathlib import Path

from optionsr.agents.research.cycle_ledger import CycleLedgerRow, append_cycle_ledger_row


def test_append_cycle_ledger_row_creates_p32_header_and_row(tmp_path: Path) -> None:
    ledger = tmp_path / "CYCLES_LEDGER.md"

    append_cycle_ledger_row(
        ledger,
        CycleLedgerRow(
            cid="CAMP-row",
            admits=1,
            halts=0,
            budget="month=2026-07; known_usd=1.23; ceiling_usd=300.00",
            disposition="FAIL",
            event="cycle_tick",
            detail="stage=gate_fail",
        ),
    )

    text = ledger.read_text(encoding="utf-8")
    assert "| ts_utc | cid | admits | halts | budget | disposition | event | detail |" in text
    assert (
        "| CAMP-row | 1 | 0 | month=2026-07; known_usd=1.23; ceiling_usd=300.00 | FAIL | cycle_tick | stage=gate_fail |"
        in text
    )


def test_append_cycle_ledger_escapes_markdown_pipes_and_newlines(tmp_path: Path) -> None:
    ledger = tmp_path / "CYCLES_LEDGER.md"

    append_cycle_ledger_row(
        ledger,
        CycleLedgerRow(
            cid="CAMP|pipe",
            admits="unknown",
            halts=1,
            budget="x|y",
            disposition="CRASHED",
            event="cycle_tick",
            detail="boom\nnext|field",
        ),
    )

    text = ledger.read_text(encoding="utf-8")
    assert "CAMP\\|pipe" in text
    assert "x\\|y" in text
    assert "boom next\\|field" in text
