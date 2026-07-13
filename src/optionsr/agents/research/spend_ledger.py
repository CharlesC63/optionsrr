"""Durable LLM spend ledger and monthly arming rail (P3.3).

The activity log is an observability stream; this module is the safety ledger.
Every successful LLM turn appends one JSON object to
``optionsr_logs/research/llm_spend_ledger.jsonl`` immediately after the SDK
returns usage.  The file is append-only and never reset; monthly spend is a
calendar-month rolling sum over the ledger's timestamps.
"""

from __future__ import annotations

import fcntl
import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from optionsr.lib.activity_log import redact

__all__ = [
    "DEFAULT_LLM_MONTHLY_CEILING_USD",
    "DEFAULT_SPEND_LEDGER_PATH",
    "LLM_SPEND_LEDGER_ENV",
    "LlmSpendLedger",
    "LlmSpendLedgerError",
    "MonthlySpendStatus",
    "resolve_spend_ledger_path",
    "write_operator_notice",
]

# Repo root: src/optionsr/agents/research/spend_ledger.py
DEFAULT_SPEND_LEDGER_PATH = (
    Path(__file__).resolve().parents[4] / "optionsr_logs" / "research" / "llm_spend_ledger.jsonl"
)
DEFAULT_LLM_MONTHLY_CEILING_USD = 300.0
LLM_SPEND_LEDGER_ENV = "RESEARCH_LLM_SPEND_LEDGER"


class LlmSpendLedgerError(RuntimeError):
    """Raised when the spend ledger cannot be read or written safely."""


@dataclass(frozen=True)
class MonthlySpendStatus:
    """Calendar-month spend rollup for the arming preflight."""

    month: str
    total_usd: float
    ceiling_usd: float
    entries: int
    unknown_cost_entries: int = 0

    @property
    def breached(self) -> bool:
        """Whether no further cycle may arm under the monthly rail."""
        return self.unknown_cost_entries > 0 or self.total_usd >= self.ceiling_usd

    def halt_reason(self) -> str | None:
        """Operator-facing halt line, or ``None`` if the rail is clear."""
        if not self.breached:
            return None
        if self.unknown_cost_entries:
            return (
                "monthly LLM spend rail has unreconciled unknown-cost entries "
                f"({self.month}: {self.unknown_cost_entries} unknown-cost entries; "
                f"${self.total_usd:.2f} known / ${self.ceiling_usd:.2f}). "
                "Refusing to arm until pricing is reconciled."
            )
        return (
            "monthly LLM spend rail breached "
            f"({self.month}: ${self.total_usd:.2f} / ${self.ceiling_usd:.2f}; "
            f"{self.entries} ledger entries). Refusing to arm until the operator "
            "raises the ceiling or the calendar month rolls."
        )


def _utc_now_iso_ms(now: datetime | None = None) -> str:
    stamp = now or datetime.now(UTC)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=UTC)
    stamp = stamp.astimezone(UTC)
    return stamp.strftime("%Y-%m-%dT%H:%M:%S.") + f"{stamp.microsecond // 1000:03d}Z"


def resolve_spend_ledger_path(environ: dict[str, str] | None = None) -> Path:
    """Resolve the active spend ledger path (env override for tests/operators)."""
    src = os.environ if environ is None else environ
    raw = src.get(LLM_SPEND_LEDGER_ENV, "").strip()
    if raw:
        return Path(raw)
    return DEFAULT_SPEND_LEDGER_PATH


class LlmSpendLedger:
    """Append-only JSONL ledger used by the monthly LLM budget rail."""

    schema_version = 1

    def __init__(self, path: Path | str = DEFAULT_SPEND_LEDGER_PATH) -> None:
        self.path = Path(path)

    def append_turn(
        self,
        *,
        role: str,
        model: str,
        correlation_id: str,
        usage_input: int,
        usage_output: int,
        usage_cached_input: int,
        cost_usd_estimate: float,
        pricing_known: bool,
        prompt_sha256: str | None = None,
        now: datetime | None = None,
        pricing_error: str | None = None,
    ) -> None:
        """Append one LLM-turn spend row and fsync it.

        The row intentionally contains no prompt text.  Failures raise: once an
        LLM turn has been paid for, continuing without a durable spend row would
        violate the P3.3 rail.
        """
        ts = _utc_now_iso_ms(now)
        record: dict[str, Any] = {
            "schema_version": self.schema_version,
            "ts": ts,
            "calendar_month": ts[:7],
            "event": "research.llm_spend",
            "role": role,
            "model": model,
            "correlation_id": correlation_id,
            "usage_input": int(usage_input),
            "usage_output": int(usage_output),
            "usage_cached_input": int(usage_cached_input),
            "cost_usd_estimate": round(float(cost_usd_estimate), 6),
            "pricing_known": bool(pricing_known),
        }
        if prompt_sha256:
            record["prompt_sha256"] = prompt_sha256
        if pricing_error:
            record["pricing_error"] = pricing_error[:300]

        safe = redact(record)
        try:
            line = json.dumps(safe, default=str, sort_keys=True, ensure_ascii=False) + "\n"
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
                os.write(fd, line.encode("utf-8"))
                os.fsync(fd)
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
                os.close(fd)
        except OSError as exc:
            raise LlmSpendLedgerError(f"cannot append LLM spend ledger {self.path}: {exc}") from exc

    def records(self) -> list[dict[str, Any]]:
        """Read all ledger rows; malformed rows fail closed."""
        if not self.path.exists():
            return []
        out: list[dict[str, Any]] = []
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            raise LlmSpendLedgerError(f"cannot read LLM spend ledger {self.path}: {exc}") from exc
        for idx, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise LlmSpendLedgerError(
                    f"malformed LLM spend ledger row {idx} in {self.path}: {exc}"
                ) from exc
            if not isinstance(row, dict):
                raise LlmSpendLedgerError(
                    f"malformed LLM spend ledger row {idx} in {self.path}: not an object"
                )
            out.append(row)
        return out

    def monthly_status(
        self,
        *,
        ceiling_usd: float = DEFAULT_LLM_MONTHLY_CEILING_USD,
        now: datetime | None = None,
    ) -> MonthlySpendStatus:
        """Return the current calendar-month spend rollup."""
        ts = _utc_now_iso_ms(now)
        month = ts[:7]
        total = 0.0
        entries = 0
        unknown = 0
        for row in self.records():
            row_month = str(row.get("calendar_month") or str(row.get("ts", ""))[:7])
            if row_month != month:
                continue
            entries += 1
            if row.get("pricing_known") is False:
                unknown += 1
            try:
                total += float(row.get("cost_usd_estimate", 0.0) or 0.0)
            except (TypeError, ValueError) as exc:
                raise LlmSpendLedgerError(
                    f"invalid cost_usd_estimate in {self.path}: {row!r}"
                ) from exc
        return MonthlySpendStatus(
            month=month,
            total_usd=round(total, 6),
            ceiling_usd=float(ceiling_usd),
            entries=entries,
            unknown_cost_entries=unknown,
        )


def write_operator_notice(path: Path | str, status: MonthlySpendStatus, reason: str) -> None:
    """Write/update the operator-facing notice for a breached monthly rail."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    unknown = ""
    if status.unknown_cost_entries:
        unknown = (
            f"\n\nUnknown-cost entries in this month: {status.unknown_cost_entries}. "
            "They are listed in the ledger and should be reconciled before arming."
        )
    p.write_text(
        "# LLM monthly spend rail notice\n\n"
        f"Written: {_utc_now_iso_ms()}\n\n"
        f"{reason}\n\n"
        f"Month: {status.month}\n"
        f"Known spend: ${status.total_usd:.2f}\n"
        f"Ceiling: ${status.ceiling_usd:.2f}\n"
        f"Ledger entries: {status.entries}\n"
        f"Ledger: `{DEFAULT_SPEND_LEDGER_PATH}`\n"
        f"{unknown}\n",
        encoding="utf-8",
    )
