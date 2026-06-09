"""CLI: spawn a single Lead for a WorkOrder.

    python -m optionsr.agents.swarm.spawn --work-order <id> [--dry-run]

Idempotent: re-running for an already in-progress/completed/failed WorkOrder is a
no-op (exit 0). ``--dry-run`` prints the exact ``claude`` command + confirms
``ACTIVE_GUILD`` in the env, without creating a worktree or spawning anything.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from optionsr.agents.swarm.launcher import LeadInvocation, spawn_lead
from optionsr.agents.swarm.queue import WorkOrderQueue

_TERMINAL = {"in_progress", "completed", "cancelled", "failed"}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="optionsr.agents.swarm.spawn")
    p.add_argument("--work-order", required=True, help="WorkOrder id to dispatch")
    p.add_argument("--worktree-root", default="worktrees", type=Path)
    p.add_argument("--base", default="origin/main")
    p.add_argument("--dry-run", action="store_true", help="print the command; do not spawn")
    p.add_argument("--claude-bin", default="claude")
    p.add_argument("--model", default=None)
    p.add_argument("--permission-mode", default="bypassPermissions")
    p.add_argument("--queue-root", default=None, help="override the queue dir (tests)")
    args = p.parse_args(argv)

    queue = WorkOrderQueue(args.queue_root) if args.queue_root else WorkOrderQueue()
    wo = queue.get(args.work_order)

    if not args.dry_run and wo.status in _TERMINAL:
        print(f"no-op: WorkOrder {wo.id} is already {wo.status}")
        return 0

    result = spawn_lead(
        wo.guild,
        wo.id,
        worktree_root=args.worktree_root,
        queue=queue,
        base=args.base,
        dry_run=args.dry_run,
        claude_bin=args.claude_bin,
        permission_mode=args.permission_mode,
        model=args.model,
    )

    if isinstance(result, LeadInvocation):
        print(result.command_preview())
        print(f"# worktree: {result.worktree}")
        print(f"# branch:   {result.branch}")
        print(f"# env ACTIVE_GUILD={result.env.get('ACTIVE_GUILD')}")
        return 0

    # Real spawn: claim the order and report the pid.
    queue.claim(wo.id, wo.guild)
    print(f"spawned {wo.guild} Lead for {wo.id} (pid {result.pid})")
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI entrypoint
    sys.exit(main())
