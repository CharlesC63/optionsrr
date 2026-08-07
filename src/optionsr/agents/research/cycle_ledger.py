"""Durable markdown cycle ledger (P3.2).

``optionsr_logs/research/CYCLES_LEDGER.md`` is the operator-readable audit
surface for the standing research loop.  P3.2 requires one row for every
scheduler tick (including SKIPPED / SKIPPED_LOCKED / SKIPPED_DRY and CRASHED
ticks) with cid, admits, halts, budget, and disposition.  P3.5 crash-recovery
cleanup rows use the same sink.

P3.1 mine-until-dry additions (SESSION-9 amendment 2; backward-compatible):
:class:`CycleLedgerRow` gains two optional fields — ``coverage_asof`` (the
coverage-registry fingerprint the tick ran against) and ``novel_admits`` (the
count of admitted hypotheses that survived dedup/cemetery/alias).  When set,
they are serialized as trailing ``key=value`` tokens INSIDE the existing
8-column ``detail`` cell, so the on-disk table shape and every existing row
stay untouched; ``optionsr.agents.research.dry_guard`` parses them back.

F2 stalled-attempt addition (FIFTY_DOLLAR_POSTMORTEM_2026-08-06 FIX 4 /
RETEST_DISPATCH_PACKET §2 mechanism A; same backward-compatible token style):
``coverage_attempt`` records the coverage fingerprint an ARMY tick ATTEMPTED,
on EVERY army row including HALTED ones — deliberately DISTINCT from
``coverage_asof`` so the completed-cycle record semantics (HALTED rows stay
token-less for the dry streak, conservative toward RUN) are untouched.  The
dry guard's stalled-attempt counter reads it back to park a tick that keeps
re-buying the identical zero-yield evaluation (three ~$15.7 armies mined one
coverage advance to credit death on 2026-08-06).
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
    "SKIPPED / SKIPPED_LOCKED / SKIPPED_DRY and CRASHED ticks) with cid, "
    "admits, halts, budget, and disposition. P3.5 crash-recovery cleanup rows "
    "use the same ledger. Completed-cycle rows carry coverage_asof= and "
    "novel_admits= tokens in the detail cell (P3.1 mine-until-dry guard).\n\n"
    "| ts_utc | cid | admits | halts | budget | disposition | event | detail |\n"
    "|---|---:|---:|---:|---|---|---|---|\n"
)


@dataclass(frozen=True)
class CycleLedgerRow:
    """One append-only row in ``CYCLES_LEDGER.md``.

    ``coverage_asof`` / ``novel_admits`` are the P3.1 mine-until-dry fields
    (SESSION-9 amendment 2).  They are OPTIONAL and, when set, render as
    ``key=value`` tokens appended to the ``detail`` cell — the markdown table
    keeps its original 8 columns, so rows written before this field existed
    remain valid (and are simply never counted by the dry guard).
    ``coverage_attempt`` is the F2 stalled-attempt token (same rendering):
    the fingerprint an army tick ATTEMPTED regardless of how it ended.
    """

    cid: str
    disposition: str
    event: str = "cycle_tick"
    admits: int | str = ""
    halts: int | str = ""
    budget: str = ""
    detail: str = ""
    coverage_asof: str = ""
    novel_admits: int | str = ""
    coverage_attempt: str = ""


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
    # P3.1 (amendment 2): optional row fields render as detail-cell tokens so
    # the table keeps its 8 columns (backward compatible with existing rows).
    detail_parts = [row.detail] if row.detail else []
    if row.coverage_asof:
        detail_parts.append(f"coverage_asof={row.coverage_asof}")
    if row.novel_admits != "":
        detail_parts.append(f"novel_admits={row.novel_admits}")
    if row.coverage_attempt:
        detail_parts.append(f"coverage_attempt={row.coverage_attempt}")
    detail = "; ".join(detail_parts)
    line = (
        f"| {_utc_stamp()} | {_escape(row.cid)} | {_escape(row.admits)} | "
        f"{_escape(row.halts)} | {_escape(row.budget)} | {_escape(row.disposition)} | "
        f"{_escape(row.event)} | {_escape(detail)} |\n"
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
