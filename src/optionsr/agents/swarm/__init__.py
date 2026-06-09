"""Group A build-swarm orchestration (Phase A1 bootstrap).

The swarm lets each Devs/Quants *Lead* be spawned as an autonomous Claude Code
subprocess that claims a :class:`~optionsr.agents.swarm.work_order.WorkOrder`,
works inside its own git worktree under a per-guild path allow-list (enforced by
``.claude/hooks/guild-check.sh``), and opens a PR — **never** self-merging.

This package is bootstrap-only: it provides the schema, the file queue, the
launcher, and the guild-allow-list checker. Wiring the research loop to *emit*
WorkOrders and the Group B runtime agents are later phases
(``docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md``).
"""

from __future__ import annotations

from optionsr.agents.swarm.queue import (
    WorkOrderQueue,
    claim,
    complete,
    enqueue,
    fail,
    peek,
)
from optionsr.agents.swarm.work_order import GUILDS, WorkOrder

__all__ = [
    "GUILDS",
    "WorkOrder",
    "WorkOrderQueue",
    "claim",
    "complete",
    "enqueue",
    "fail",
    "peek",
]
