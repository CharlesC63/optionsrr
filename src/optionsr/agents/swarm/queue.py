"""Append-only file queue for :class:`WorkOrder`s.

Each WorkOrder is one JSON file at ``optionsr_logs/work_orders/<id>.json``; every
write (enqueue and each lifecycle transition) appends a
``sha256(content)  <id>.json`` line to ``HASHLOG.txt`` in the same directory —
mirroring the AUTO-PROMO hash log in ``agents/research/board.py`` so swarm audits
compose with the promotion audit trail.

Claims are atomic: ``claim`` creates ``_locks/wo-<id>.lock`` with ``O_CREAT |
O_EXCL``, so two Leads peeking the same queued order cannot both win it — the
loser gets :class:`AlreadyClaimedError`. Routing is enforced too: only the owning
guild may claim its order.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

from optionsr.agents.swarm.work_order import Guild, WorkOrder

__all__ = [
    "AlreadyClaimedError",
    "DEFAULT_QUEUE_DIR",
    "GuildMismatchError",
    "InvalidTransitionError",
    "WorkOrderNotFoundError",
    "WorkOrderQueue",
    "claim",
    "complete",
    "enqueue",
    "fail",
    "peek",
]

DEFAULT_QUEUE_DIR = Path("optionsr_logs/work_orders")


class WorkOrderNotFoundError(KeyError):
    """No record file for the given WorkOrder id."""


class AlreadyClaimedError(RuntimeError):
    """The WorkOrder is already claimed (its lock exists)."""


class GuildMismatchError(RuntimeError):
    """A guild tried to claim a WorkOrder routed to a different guild."""


class InvalidTransitionError(RuntimeError):
    """A lifecycle transition was attempted from an incompatible status."""


class WorkOrderQueue:
    """A directory-backed WorkOrder queue (one JSON file per order)."""

    def __init__(self, root: Path | str = DEFAULT_QUEUE_DIR) -> None:
        self.root = Path(root)
        self._locks = self.root / "_locks"
        self._hashlog = self.root / "HASHLOG.txt"

    # -- paths ---------------------------------------------------------------
    def record_path(self, work_order_id: str) -> Path:
        return self.root / f"{work_order_id}.json"

    def _lock_path(self, work_order_id: str) -> Path:
        return self._locks / f"wo-{work_order_id}.lock"

    # -- io ------------------------------------------------------------------
    def _write(self, wo: WorkOrder) -> Path:
        """Write the record atomically and append its digest to ``HASHLOG.txt``."""
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.record_path(wo.id)
        content = wo.to_json()
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, path)  # atomic on POSIX
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        with self._hashlog.open("a", encoding="utf-8") as fh:
            fh.write(f"{digest}  {wo.id}.json\n")
        return path

    def get(self, work_order_id: str) -> WorkOrder:
        path = self.record_path(work_order_id)
        if not path.is_file():
            raise WorkOrderNotFoundError(work_order_id)
        return WorkOrder.from_json(path.read_text(encoding="utf-8"))

    # -- queue api -----------------------------------------------------------
    def enqueue(self, wo: WorkOrder) -> Path:
        """Persist a (re-validated) WorkOrder. Idempotent: re-enqueuing an id
        that already exists is a no-op that returns the existing path, so a
        crashed dispatcher can replay safely."""
        existing = self.record_path(wo.id)
        if existing.is_file():
            return existing
        return self._write(wo)

    def peek(self, guild: Guild | None = None) -> WorkOrder | None:
        """The oldest still-``queued`` order (optionally for one guild), or None.

        Order is by ``(created_at, id)`` — deterministic and independent of
        filesystem listing order.
        """
        if not self.root.is_dir():
            return None
        candidates: list[WorkOrder] = []
        for path in self.root.glob("*.json"):
            wo = WorkOrder.from_json(path.read_text(encoding="utf-8"))
            if wo.status != "queued":
                continue
            if guild is not None and wo.guild != guild:
                continue
            candidates.append(wo)
        if not candidates:
            return None
        candidates.sort(key=lambda w: (w.created_at, w.id))
        return candidates[0]

    def claim(self, work_order_id: str, owner: str) -> WorkOrder:
        """Atomically claim a queued order for ``owner`` (its guild).

        Raises :class:`GuildMismatchError` if ``owner`` is not the order's guild,
        :class:`AlreadyClaimedError` if it is already claimed, and
        :class:`InvalidTransitionError` if it is not ``queued``.
        """
        wo = self.get(work_order_id)
        if owner != wo.guild:
            raise GuildMismatchError(
                f"{owner!r} may not claim WorkOrder {work_order_id} routed to {wo.guild!r}"
            )
        if wo.status != "queued":
            raise InvalidTransitionError(
                f"WorkOrder {work_order_id} is {wo.status!r}, cannot claim (must be 'queued')"
            )
        self._locks.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(self._lock_path(work_order_id), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError as exc:  # lost the race
            raise AlreadyClaimedError(f"WorkOrder {work_order_id} already claimed") from exc
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(owner)
        claimed = wo.with_status("in_progress")
        self._write(claimed)
        return claimed

    def complete(self, work_order_id: str, result: dict[str, object]) -> WorkOrder:
        """Mark an in-progress order completed, recording ``result``."""
        wo = self.get(work_order_id)
        if wo.status != "in_progress":
            raise InvalidTransitionError(
                f"WorkOrder {work_order_id} is {wo.status!r}, cannot complete (must be 'in_progress')"
            )
        done = wo.with_status("completed", result=dict(result))
        self._write(done)
        return done

    def fail(self, work_order_id: str, reason: str) -> WorkOrder:
        """Mark an order failed with a human-readable ``reason``.

        A guild that hits an allow-list wall self-reports here with a
        ``requires_other_guild`` reason rather than touching foreign paths.
        """
        wo = self.get(work_order_id)
        if wo.status not in ("queued", "in_progress"):
            raise InvalidTransitionError(
                f"WorkOrder {work_order_id} is {wo.status!r}, cannot fail"
            )
        failed = wo.with_status("failed", failure_reason=reason)
        self._write(failed)
        return failed


# -- module-level convenience over the default on-disk queue -----------------
_DEFAULT = WorkOrderQueue()


def enqueue(wo: WorkOrder) -> Path:
    return _DEFAULT.enqueue(wo)


def peek(guild: Guild | None = None) -> WorkOrder | None:
    return _DEFAULT.peek(guild)


def claim(work_order_id: str, owner: str) -> WorkOrder:
    return _DEFAULT.claim(work_order_id, owner)


def complete(work_order_id: str, result: dict[str, object]) -> WorkOrder:
    return _DEFAULT.complete(work_order_id, result)


def fail(work_order_id: str, reason: str) -> WorkOrder:
    return _DEFAULT.fail(work_order_id, reason)
