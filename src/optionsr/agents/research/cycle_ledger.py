"""Durable markdown cycle ledger (P3.2).

``optionsr_logs/research/CYCLES_LEDGER.md`` is the operator-readable audit
surface for the standing research loop.  P3.2 requires one row for every
scheduler tick (including SKIPPED and CRASHED ticks) with cid, admits, halts,
budget, and disposition.  P3.5 crash-recovery cleanup rows use the same sink.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    _fcntl = None  # type: ignore[assignment]

__all__ = ["CYCLE_LEDGER_HEADER", "CycleLedgerRow", "append_cycle_ledger_row"]

CYCLE_LEDGER_HEADER = (
    "# OptionsRR Research Cycle Ledger\n\n"
    "P3.2 appends one row for every scheduled research-loop tick (including "
    "SKIPPED and CRASHED ticks) with cid, admits, halts, budget, and "
    "disposition. P3.5 crash-recovery cleanup rows use the same ledger.\n\n"
    "| ts_utc | cid | admits | halts | budget | disposition | event | detail |\n"
    "|---|---:|---:|---:|---|---|---|---|\n"
)


@dataclass(frozen=True)
class CycleLedgerRow:
    """One append-only row in ``CYCLES_LEDGER.md``."""

    cid: str
    disposition: str
    event: str = "cycle_tick"
    admits: int | str = ""
    halts: int | str = ""
    budget: str = ""
    detail: str = ""


def _utc_stamp() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _escape(value: object) -> str:
    return str(value).replace("\n", " ").replace("|", "\\|")


def append_cycle_ledger_row(path: Path | str, row: CycleLedgerRow) -> None:
    """Append ``row`` to the cycle ledger, creating the markdown header if needed.

    Writes are lock-serialized and fsync'd.  Callers intentionally let OSError
    propagate only when they need fail-closed behavior; scheduler call sites wrap
    this helper so ledger failures never hide the original cycle outcome.
    """
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    line = (
        f"| {_utc_stamp()} | {_escape(row.cid)} | {_escape(row.admits)} | "
        f"{_escape(row.halts)} | {_escape(row.budget)} | {_escape(row.disposition)} | "
        f"{_escape(row.event)} | {_escape(row.detail)} |\n"
    )
    with p.open("a+", encoding="utf-8") as fh:
        if _fcntl is not None:
            _fcntl.flock(fh.fileno(), _fcntl.LOCK_EX)
        fh.seek(0, os.SEEK_END)
        if fh.tell() == 0:
            fh.write(CYCLE_LEDGER_HEADER)
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())
        if _fcntl is not None:
            _fcntl.flock(fh.fileno(), _fcntl.LOCK_UN)
