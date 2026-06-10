"""Durable append-only activity log (OBSERVABILITY_POLICY, LOCK-028).

The broker is the first execution surface in OptionsRR, so it establishes the
durable-logging pattern mandated by ``optionsr_logs/policies/OBSERVABILITY_POLICY.md``
(operator directive 2026-06-08: "log everything so we can keep track").

Each record is one JSON object on its own line in an append-only JSONL file at
``optionsr_logs/activity/<domain>/<YYYY-MM-DD>.jsonl``. Writes are atomic
(``O_APPEND`` + advisory lock) and fsync'd; a line is never mutated once written.
Every record carries ``ts`` (UTC ISO-8601, millisecond precision), ``event``,
``env``, ``actor``, ``correlation_id``, plus caller-supplied domain fields.

Secret material is **redacted before every write** (token / secret / refresh-token /
password / bearer shapes, plus account-number masking to the last 4). A logging
failure is itself logged and surfaced to the structured stream but **never crashes
the caller** -- observability must not take down an execution path.

Canonical activity root convention
-----------------------------------
The module-level constant ``ACTIVITY_ROOT`` is derived from ``__file__`` (the
repository root four parents up from ``src/optionsr/lib/activity_log.py``).
When a process runs inside a **git worktree** (e.g. a swarm Lead spawned by
``launcher.py``), ``__file__`` resolves into the *worktree* tree, so the
default ``ACTIVITY_ROOT`` points at the *disposable* worktree's
``optionsr_logs/activity/`` — which is deleted with it.

To route ledger writes to the **main repository** instead, set the environment
variable ``OPTIONSRR_ACTIVITY_ROOT`` to an absolute path *before* spawning any
process that calls :func:`log_activity`.  The override is resolved at
**write/read time** (not at import time), so ``monkeypatch.setenv`` and
subprocess env-injection both work correctly.  When the variable is unset the
default ``ACTIVITY_ROOT`` is used unchanged.

The swarm launcher (``optionsr.agents.swarm.launcher``) sets
``OPTIONSRR_ACTIVITY_ROOT`` in every Lead subprocess's environment, pointing at
the main repository's ``optionsr_logs/activity/`` (resolved via
``git rev-parse --git-common-dir``).

Built only on ``optionsr.lib.structured_log.emit_event`` (no new dependencies).
Import hygiene (LOCK-007): standard library plus ``optionsr.lib.structured_log`` only;
this module must not import any higher layer.
"""

from __future__ import annotations

import fcntl
import json
import logging
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from optionsr.lib.structured_log import emit_event

__all__ = ["ACTIVITY_ROOT", "log_activity", "read_activity", "redact"]

_logger = logging.getLogger("optionsr.activity")

# Repo root: this file is src/optionsr/lib/activity_log.py
#   parents[0]=lib  parents[1]=optionsr  parents[2]=src  parents[3]=repo root
ACTIVITY_ROOT = Path(__file__).resolve().parents[3] / "optionsr_logs" / "activity"

# Environment-variable name for the canonical-root override (see module docstring).
_ACTIVITY_ROOT_ENV = "OPTIONSRR_ACTIVITY_ROOT"


def _resolve_activity_root(override: Path | None = None) -> Path:
    """Return the effective activity root.

    Priority (highest to lowest):
    1. The *override* argument passed by the caller (e.g. from a module-level
       ``_ACTIVITY_ROOT`` constant or a test fixture).
    2. The ``OPTIONSRR_ACTIVITY_ROOT`` environment variable (set by the swarm
       launcher so worktree Leads write into the main repo's ledger).
    3. The module-level ``ACTIVITY_ROOT`` constant (default, derived from
       ``__file__``).

    Resolved at call time so ``monkeypatch.setenv`` and subprocess
    env-injection both take effect without an import reload.
    """
    if override is not None:
        return override
    env_val = os.environ.get(_ACTIVITY_ROOT_ENV, "").strip()
    if env_val:
        return Path(env_val)
    return ACTIVITY_ROOT


# Keys whose *values* are secrets and must be fully redacted, matched
# case-insensitively as a substring of the field name.
_SECRET_KEY_SUBSTRINGS = (
    "token",
    "secret",
    "password",
    "passwd",
    "refresh",
    "api_key",
    "apikey",
    "authorization",
    "access_key",
    "client_secret",
)

# Keys whose values are account identifiers: keep the last 4 only.
_ACCOUNT_KEY_SUBSTRINGS = ("account_number", "account_id", "account")

_REDACTED = "<redacted>"

# Value-shape scrubbers: applied to EVERY free-form string value, regardless of
# its key, so a secret embedded in an exception message / URL / note (e.g. an
# httpx auth error) cannot reach the durable log just because its key was not
# secret-shaped. Order matters: Bearer/token-value first, then header keys.
_VALUE_SCRUBBERS: tuple[tuple[Any, str], ...] = (
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]+"), "Bearer <redacted>"),
    (
        re.compile(
            r"(?i)\b(token|secret|client[_-]?secret|refresh[_-]?token|refresh|password|"
            r"api[_-]?key|access[_-]?key|authorization)\b(\s*[=:]\s*)([^\s\"',&}]+)"
        ),
        r"\1\2<redacted>",
    ),
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{6,}"), _REDACTED),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}"), _REDACTED),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), _REDACTED),
)


def _looks_secret(key: str) -> bool:
    k = key.lower()
    return any(sub in k for sub in _SECRET_KEY_SUBSTRINGS)


def _is_account_key(key: str) -> bool:
    k = key.lower()
    return any(sub in k for sub in _ACCOUNT_KEY_SUBSTRINGS)


def _mask_account(value: Any) -> Any:
    # Account numbers may arrive as ints from SDK model_dump() payloads.
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str) or len(value) <= 4:
        return value
    return "****" + value[-4:]


def _scrub_text(value: str) -> str:
    out = value
    for pattern, repl in _VALUE_SCRUBBERS:
        out = pattern.sub(repl, out)
    return out


def redact(value: Any, *, _key: str | None = None) -> Any:
    """Recursively redact secret material from an arbitrary JSON-ish value.

    - A value under a secret-shaped key is fully replaced with ``"<redacted>"``.
    - A scalar under an account-shaped key is masked to the last 4.
    - dict/list recurse (lists propagate the enclosing key so account lists mask).
    - Every other string is value-scrubbed for secret-shaped substrings
      (Bearer/token=/secret=/refresh=/sk-/AKIA), so redaction never depends
      solely on the caller choosing a secret-looking key name.
    """
    if _key is not None and _looks_secret(_key):
        return _REDACTED
    if (
        _key is not None
        and _is_account_key(_key)
        and isinstance(value, str | int)
        and not isinstance(value, bool)
    ):
        return _mask_account(value)
    if isinstance(value, dict):
        return {str(k): redact(v, _key=str(k)) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [redact(v, _key=_key) for v in value]
    if isinstance(value, str):
        return _scrub_text(value)
    return value


def _utc_now_iso_ms() -> str:
    """UTC ISO-8601 timestamp at millisecond precision, suffixed 'Z'."""
    now = datetime.now(UTC)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


def _day_file(activity_root: Path, domain: str, day: str) -> Path:
    return activity_root / domain / f"{day}.jsonl"


def log_activity(
    event: str,
    *,
    domain: str,
    env: str,
    actor: str,
    correlation_id: str,
    activity_root: Path | None = None,
    **fields: Any,
) -> None:
    """Append one redacted, fsync'd JSON line to the activity log.

    Also mirrors the record to the ephemeral structured stream via
    ``emit_event`` so the in-memory trace and the durable JSONL stay in sync.

    Never raises: a write failure is logged to the structured stream and
    swallowed so the calling execution path is never taken down by logging.

    The effective activity root is resolved at call time via
    :func:`_resolve_activity_root` so the ``OPTIONSRR_ACTIVITY_ROOT``
    environment variable is honoured even when it was set after import.
    """
    root = _resolve_activity_root(activity_root)
    ts = _utc_now_iso_ms()
    redacted = redact(dict(fields))
    safe_fields: dict[str, Any] = redacted if isinstance(redacted, dict) else {}
    record: dict[str, Any] = {
        "ts": ts,
        "event": event,
        "env": env,
        "actor": actor,
        "correlation_id": correlation_id,
        **safe_fields,
    }

    # Ephemeral structured stream (best-effort, never the source of truth).
    try:
        emit_event(_logger, event, **record)
    except Exception as exc:  # pragma: no cover - defensive
        _logger.warning("activity_log: emit_event failed for %s: %s", event, exc)

    # Durable JSONL sink.
    try:
        line = json.dumps(record, default=str, ensure_ascii=False) + "\n"
        day = ts[:10]  # YYYY-MM-DD
        path = _day_file(root, domain, day)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            os.write(fd, line.encode("utf-8"))
            os.fsync(fd)
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)
    except Exception as exc:  # never crash the caller
        emit_event(
            _logger,
            "activity_log.write_failed",
            event=event,
            correlation_id=correlation_id,
            error=str(exc),
        )


def read_activity(
    domain: str,
    day: str,
    *,
    activity_root: Path | None = None,
) -> list[dict[str, Any]]:
    """Read back the JSONL records for one ``domain``/``day`` (for replay/tests).

    The effective activity root is resolved at call time via
    :func:`_resolve_activity_root` so ``OPTIONSRR_ACTIVITY_ROOT`` is honoured.
    """
    root = _resolve_activity_root(activity_root)
    path = _day_file(root, domain, day)
    if not path.is_file():
        return []
    records: list[dict[str, Any]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line:
            records.append(json.loads(line))
    return records
