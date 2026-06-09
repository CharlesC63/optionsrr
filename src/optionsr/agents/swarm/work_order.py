"""The :class:`WorkOrder` — the unit of work a swarm Lead claims and executes.

A WorkOrder is a frozen pydantic v2 model (matching the repo convention in
``src/optionsr/contracts.py``: ``BaseModel`` + ``ConfigDict(frozen=True)``). It is
serialised to ``optionsr_logs/work_orders/<id>.json`` by the queue and carried,
verbatim, into the spawned Lead's system prompt.

``extra="forbid"`` makes :meth:`WorkOrder.from_json` reject any unknown field —
the "strict schema validation" the kickoff asks for, so a malformed or
adversarial record fails loudly rather than silently dropping fields.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = [
    "GUILDS",
    "Guild",
    "WorkOrder",
    "WorkOrderKind",
    "WorkOrderStatus",
]

# The six swarm guild identities. lead-a/b/c are the Quants sub-leads (they share
# the Quants path allow-list, differing only by sleeve ownership); the other three
# are the Devs leads. Mirrored in ``.claude/guild_allowlists.yaml``.
Guild = Literal["lead-a", "lead-b", "lead-c", "lead-platform", "lead-infra", "lead-runtime"]
GUILDS: tuple[Guild, ...] = (
    "lead-a",
    "lead-b",
    "lead-c",
    "lead-platform",
    "lead-infra",
    "lead-runtime",
)

WorkOrderKind = Literal[
    "spec_amend",
    "simulator_fix",
    "data_repair",
    "infra_change",
    "contract_change",
    "promotion_review",
    "bug_report",
]

WorkOrderStatus = Literal["queued", "in_progress", "completed", "cancelled", "failed"]


def _new_id() -> str:
    return str(uuid.uuid4())


def _utc_now_iso() -> str:
    # Second-precision UTC ISO-8601 with a trailing Z (no microseconds), matching
    # the ``2026-06-09T05:00:00Z`` form the kickoff smoke uses.
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class WorkOrder(BaseModel):
    """One unit of swarm work, routed to exactly one guild.

    ``owner_lead`` MUST equal ``guild`` (the lead that owns a guild *is* that
    guild for routing purposes); a mismatch is a construction error. ``result``
    and ``failure_reason`` are lifecycle outputs written by
    :func:`~optionsr.agents.swarm.queue.complete` / ``fail`` — ``None`` until then.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(default_factory=_new_id)
    kind: WorkOrderKind
    payload: dict[str, Any] = Field(default_factory=dict)
    guild: Guild
    owner_lead: str
    source_correlation_id: str
    created_at: str = Field(default_factory=_utc_now_iso)
    status: WorkOrderStatus = "queued"
    # Lifecycle outputs (set by the queue on completion / failure).
    result: dict[str, Any] | None = None
    failure_reason: str | None = None

    @model_validator(mode="after")
    def _owner_matches_guild(self) -> WorkOrder:
        if self.owner_lead != self.guild:
            raise ValueError(
                f"owner_lead {self.owner_lead!r} must match guild {self.guild!r}"
            )
        return self

    def to_json(self) -> str:
        """Canonical on-disk form (2-space indent, stable key order)."""
        return self.model_dump_json(indent=2)

    @classmethod
    def from_json(cls, raw: str) -> WorkOrder:
        """Parse + strictly validate. Raises ``ValidationError`` on any unknown
        field, wrong type, or owner/guild mismatch."""
        return cls.model_validate_json(raw)

    def with_status(self, status: WorkOrderStatus, **updates: Any) -> WorkOrder:
        """A copy with a new status (and optional ``result``/``failure_reason``).

        The model is frozen, so lifecycle transitions return a new instance.
        """
        return self.model_copy(update={"status": status, **updates})
