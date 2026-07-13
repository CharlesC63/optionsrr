"""Standing safety controls for the autonomous loop (LOCK-030 D4).

Under full autonomy there is no per-cycle human checkpoint, so these controls ARE
the operative safety boundary -- hard requirements, hermetically tested, present
before the scheduler is ever armed:

- a global **enable flag** (the scheduler ships DISABLED; the loop never self-arms);
- a **kill file** checked at the top of every cycle (present -> halt immediately);
- a **per-period promotion cap** (halt when hit, awaiting operator review);
- **halt-on-anomaly**: a Board-agent error (a reviewer that raised / could not run)
  is recorded as a CRITICAL anomaly -> immediate halt; repeated (cumulative) Board
  dissent halts at a threshold. Metric/data/registry-drift detectors record via
  ``AnomalyMonitor.record(..., critical=True)`` and are a documented future extension.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.spend_ledger import (
    DEFAULT_LLM_MONTHLY_CEILING_USD,
    LlmSpendLedger,
    LlmSpendLedgerError,
    MonthlySpendStatus,
    resolve_spend_ledger_path,
)

__all__ = ["AnomalyMonitor", "SafetyControls"]


@dataclass
class AnomalyMonitor:
    """Accumulates anomalies; halts on any critical anomaly or repeated dissent."""

    dissent_halt_threshold: int = 2
    _events: list[dict[str, str]] = field(default_factory=list)
    _dissent_streak: int = 0

    def record(self, kind: str, detail: str, *, critical: bool = False) -> None:
        self._events.append({"kind": kind, "detail": detail, "critical": str(critical)})
        if kind == "board_dissent":
            self._dissent_streak += 1
        elif kind == "promotion":
            self._dissent_streak = 0

    @property
    def events(self) -> list[dict[str, str]]:
        return list(self._events)

    def should_halt(self) -> bool:
        if any(e["critical"] == "True" for e in self._events):
            return True
        return self._dissent_streak >= self.dissent_halt_threshold

    def halt_reason(self) -> str:
        crit = [e for e in self._events if e["critical"] == "True"]
        if crit:
            return f"critical anomaly: {crit[-1]['kind']} ({crit[-1]['detail']})"
        if self._dissent_streak >= self.dissent_halt_threshold:
            return (
                f"repeated Board dissent ({self._dissent_streak} cumulative; resets on a promotion)"
            )
        return ""


@dataclass
class SafetyControls:
    """The arming/kill/cap boundary. Defaults are SAFE (disabled, capped)."""

    enabled: bool = False
    kill_file: Path | None = None
    promotion_cap: int = 1
    cap_state_file: Path | None = None
    llm_spend_ledger: LlmSpendLedger | None = None
    llm_monthly_ceiling_usd: float = DEFAULT_LLM_MONTHLY_CEILING_USD
    monthly_spend_status_fn: Callable[[], MonthlySpendStatus] | None = None
    anomaly: AnomalyMonitor = field(default_factory=AnomalyMonitor)

    # -- kill switch ----------------------------------------------------------
    def kill_requested(self) -> bool:
        return self.kill_file is not None and self.kill_file.exists()

    # -- promotion cap (per-period, persisted) --------------------------------
    @staticmethod
    def _period_key() -> str:
        return datetime.now(UTC).strftime("%Y-%m-%d")

    def _read_cap_state(self) -> dict[str, object]:
        if self.cap_state_file is None or not self.cap_state_file.is_file():
            return {"period": self._period_key(), "count": 0}
        try:
            data = json.loads(self.cap_state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"period": self._period_key(), "count": 0}
        if data.get("period") != self._period_key():
            return {"period": self._period_key(), "count": 0}
        return data

    def promotions_this_period(self) -> int:
        return int(self._read_cap_state().get("count", 0))

    def cap_reached(self) -> bool:
        return self.promotions_this_period() >= self.promotion_cap

    def record_promotion(self) -> None:
        if self.cap_state_file is None:
            return
        state = self._read_cap_state()
        state["count"] = int(state.get("count", 0)) + 1
        self.cap_state_file.parent.mkdir(parents=True, exist_ok=True)
        self.cap_state_file.write_text(json.dumps(state), encoding="utf-8")

    # -- monthly LLM rail ------------------------------------------------------
    def llm_monthly_spend_status(self) -> MonthlySpendStatus:
        """Read the durable LLM spend ledger for the current calendar month."""
        if self.monthly_spend_status_fn is not None:
            return self.monthly_spend_status_fn()
        ledger = self.llm_spend_ledger or LlmSpendLedger(resolve_spend_ledger_path())
        return ledger.monthly_status(ceiling_usd=self.llm_monthly_ceiling_usd)

    def monthly_llm_halt_reason(self) -> str | None:
        """Return the P3.3 monthly budget halt reason, if any."""
        try:
            return self.llm_monthly_spend_status().halt_reason()
        except LlmSpendLedgerError as exc:
            return f"monthly LLM spend rail unreadable ({exc}); refusing to arm"

    # -- combined preflight ---------------------------------------------------
    def preflight_halt_reason(self) -> str | None:
        """Return a halt reason if the loop must not proceed, else None."""
        if not self.enabled:
            return "loop disabled (global enable flag is off; scheduler ships disabled)"
        if self.kill_requested():
            return f"kill file present: {self.kill_file}"
        monthly_halt = self.monthly_llm_halt_reason()
        if monthly_halt:
            return monthly_halt
        if self.cap_reached():
            return f"per-period promotion cap reached ({self.promotion_cap})"
        if self.anomaly.should_halt():
            return self.anomaly.halt_reason()
        return None
