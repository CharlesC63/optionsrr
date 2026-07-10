"""Code-enforced S3 request/byte ceiling for bulk transcode jobs (rail R4).

The 2026-07-10 red-team mandated a HARD, code-enforced cap on S3 request count
and bytes moved per transcode run: a mis-parameterised backfill (e.g. day-major
per-day PUTs across a 5,800-name universe) can silently issue tens of millions
of requests. Exceeding the ceiling HALTS the run with
:class:`S3BudgetExceededError` — it never degrades to best-effort — and the
caller's resume machinery (sidecars) makes the halt safe to continue after an
operator ``proceed``.

Thread-safe: publish phases upload with a thread pool, so ``charge`` takes a
lock. Counters are per-run (per R4's "per transcode run" scope); the driver
prints the final snapshot so actual-vs-estimate is auditable (GATE 2's >50%
overrun rule re-pauses for re-confirmation).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

__all__ = ["S3Budget", "S3BudgetExceededError"]


class S3BudgetExceededError(RuntimeError):
    """The run hit its S3 request/byte ceiling — HALT for operator proceed."""


@dataclass
class S3Budget:
    """Hard per-run ceiling on S3 requests and bytes moved (up + down).

    Every LIST/GET/PUT/HEAD counts one request; ``nbytes`` is the payload size
    (downloaded body bytes for GETs, uploaded body bytes for PUTs). The charge
    happens BEFORE the S3 call so a run can never exceed the cap by one giant
    object.
    """

    max_requests: int
    max_bytes: int
    requests: int = 0
    bytes_moved: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def charge(self, *, requests: int = 1, nbytes: int = 0) -> None:
        with self._lock:
            new_requests = self.requests + requests
            new_bytes = self.bytes_moved + nbytes
            if new_requests > self.max_requests or new_bytes > self.max_bytes:
                raise S3BudgetExceededError(
                    f"S3 budget ceiling hit: requests {new_requests}/{self.max_requests}, "
                    f"bytes {new_bytes}/{self.max_bytes}. HALTED (rail R4) — resume "
                    "requires an explicit operator proceed with a raised ceiling."
                )
            self.requests = new_requests
            self.bytes_moved = new_bytes

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return {
                "requests": self.requests,
                "max_requests": self.max_requests,
                "bytes_moved": self.bytes_moved,
                "max_bytes": self.max_bytes,
            }
