"""L1 Intent node — deterministic entry of the broker ladder (LOCK-029 amd-1).

L1 is the entry node of the execution ladder. Each ``emit()`` cycle it produces
one :class:`IntentBatch` of broker-agnostic ``OrderSpec`` shapes, ready for L2
sizing -> L3 risk -> L4 broker. It reads two on-disk inputs and nothing else:

1. **Drained HARD-tier exits** from ``exit_queue/`` (one ``OrderSpec`` per
   ``.json`` file). Exits are drained *first* and ordered *before* any new
   intent in the batch (§A7): a fresh intent can never starve a pending exit.
2. **Live-allowlisted strategy intents**, sourced through a
   :class:`~optionsr.agents.broker.intent_strategy_loader.StrategyLoader` for
   every strategy id in ``config/runtime/strategy_allowlist.yaml``. L1 only
   *reads* that allowlist; ``scripts/promote.py`` is its sole writer (§A5).

Deterministic only (LOCK-040 D2 row 1): standard library, ``pydantic`` and
``pyyaml`` only. No LLM call, no ``claude_*`` / ``openai`` / ``anthropic``
import, no network, no randomness, no wall-clock read outside the injected
``clock``. Same inputs -> byte-identical :class:`IntentBatch`.

L1 opens no live-order path: it materialises ``OrderSpec`` instances and never
talks to a broker. Sizing, risk and routing live downstream (L2/L3/L4).

Crash-safety / idempotency (§A7). The batch is fully materialised *before* any
exit file is touched: exits are parsed, then strategy intents are loaded, then
the immutable batch is built, and only then are the successfully-parsed exits
drained via :func:`os.rename` into ``exit_queue/processed/`` (atomic on the same
filesystem). A crash — or a strategy loader that raises — mid-cycle leaves every
exit file on disk, so the next cycle reprocesses it exactly once.
"""

from __future__ import annotations

import os
import traceback
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict

from optionsr.agents.broker.errors import BrokerError
from optionsr.agents.broker.intent_strategy_loader import (
    FileStrategyLoader,
    StrategyLoader,
    Tier,
)
from optionsr.contracts import OrderSpec
from optionsr.lib.activity_log import log_activity

__all__ = [
    "FileStrategyLoader",
    "IntentBatch",
    "IntentError",
    "IntentNode",
    "StrategyLoader",
]

_ACTOR = "intent_node"
_DOMAIN = "broker"
# L1 is venue-agnostic: it is pre-routing, so it has no cert/prod/paper env.
# The per-strategy tier is recorded in the activity fields, not this label.
_ENV = "intent"
_ALLOWLIST_SCHEMA_VERSION = 1
_ERROR_SUFFIX = ".error.txt"
_REASON_MAXLEN = 500


class IntentError(BrokerError):
    """Raised when L1 cannot start: a missing or malformed strategy allowlist."""


class IntentBatch(BaseModel):
    """One L1 emission: ordered ``OrderSpec`` shapes, exits before new intents."""

    model_config = ConfigDict(frozen=True)

    as_of: datetime
    exits: list[OrderSpec]
    new_intents: list[OrderSpec]

    @property
    def all_orders(self) -> list[OrderSpec]:
        """Exits first, ALWAYS, then new intents (§A7 drain-before-intents)."""
        return [*self.exits, *self.new_intents]


class IntentNode:
    """Deterministic L1 ladder entry. Reads on-disk inputs, emits an IntentBatch."""

    def __init__(
        self,
        *,
        exit_queue_dir: Path,
        allowlist_path: Path,
        strategy_loader: StrategyLoader,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        activity_root: Path | None = None,
    ) -> None:
        self._exit_queue_dir = exit_queue_dir
        self._allowlist_path = allowlist_path
        self._strategy_loader = strategy_loader
        self._clock = clock
        self._activity_root = activity_root

    # -- public surface -------------------------------------------------------

    def emit(self) -> IntentBatch:
        """Drain exits, load allowlisted intents, emit one ordered batch.

        Filesystem mutations (exit renames + ``.error.txt`` siblings) happen only
        after the immutable batch is materialised, so a raise anywhere upstream
        leaves the exit queue untouched for idempotent reprocessing.
        """
        as_of = self._clock()
        cid = f"intent-{as_of:%Y%m%dT%H%M%S.%f}"

        # Phase 1: parse exits (filename-sorted), NO filesystem mutation yet.
        parsed: list[tuple[Path, OrderSpec]] = []
        parse_errors: list[tuple[Path, Exception]] = []
        for path in sorted(self._exit_queue_dir.glob("*.json")):
            # Ignore dotfiles and anything that is not a plain file (e.g. the
            # processed/ subdir). .tmp partial-writes and .error.txt siblings
            # never end in .json, so the glob already excludes them.
            if path.name.startswith(".") or not path.is_file():
                continue
            try:
                spec = OrderSpec.model_validate_json(path.read_bytes())
            except Exception as exc:  # malformed JSON / failed OrderSpec validation
                parse_errors.append((path, exc))
                continue
            parsed.append((path, spec))

        # Phase 2: load allowlisted strategy intents. A raise here (bad allowlist
        # or a loader error) happens BEFORE any exit is drained -> idempotent.
        paper_ids, live_ids = self._load_allowlist()
        new_intents: list[OrderSpec] = []
        tier_counts: dict[str, int] = {"paper": 0, "live": 0}
        per_strategy: list[tuple[str, Tier, int]] = []
        ordered: list[tuple[str, Tier]] = [
            *((sid, "paper") for sid in paper_ids),
            *((sid, "live") for sid in live_ids),
        ]
        for strategy_id, tier in ordered:
            specs = self._strategy_loader.load_intents(strategy_id, as_of, tier)
            if not specs:
                continue
            new_intents.extend(specs)
            tier_counts[tier] += len(specs)
            per_strategy.append((strategy_id, tier, len(specs)))

        # Phase 3: materialise the immutable batch (exits first, then intents).
        batch = IntentBatch(
            as_of=as_of,
            exits=[spec for _, spec in parsed],
            new_intents=new_intents,
        )

        # Phase 4: drain parsed exits atomically; flag rename + parse failures.
        processed_dir = self._exit_queue_dir / "processed"
        for path, _spec in parsed:
            try:
                processed_dir.mkdir(parents=True, exist_ok=True)
                os.rename(path, processed_dir / path.name)
            except OSError as exc:
                # A parsed exit that cannot be moved is left in place with an
                # .error.txt sibling; processing continues (§A7). The next cycle
                # re-parses it; broker-layer idempotency dedupes the re-emit.
                self._write_error_sibling(path, "exit rename failed", exc)
                self._log_exit_error(path, f"rename failed: {exc}", cid)
        for path, err in parse_errors:
            self._write_error_sibling(path, "exit parse failed", err)
            self._log_exit_error(path, f"{type(err).__name__}: {err}", cid)

        # Phase 5: observability. One per-strategy line records each emitted
        # intent's tier; one emit line records the cycle's aggregate counts.
        for strategy_id, tier, count in per_strategy:
            self._log(
                "broker.intent.intent",
                correlation_id=cid,
                strategy_id=strategy_id,
                tier=tier,
                intent_count=count,
            )
        self._log(
            "broker.intent.emit",
            correlation_id=cid,
            exit_count=len(batch.exits),
            intent_count=len(batch.new_intents),
            tier_counts=tier_counts,
        )
        return batch

    # -- internal -------------------------------------------------------------

    def _load_allowlist(self) -> tuple[list[str], list[str]]:
        """Parse + validate the live allowlist into (paper_ids, live_ids).

        ``scripts/promote.py`` is the sole writer (§A5); L1 only reads. A
        malformed allowlist fails loud rather than silently degrading.
        """
        path = self._allowlist_path
        if not path.is_file():
            raise IntentError(f"strategy_allowlist.yaml not found at {path}")
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise IntentError(f"strategy_allowlist.yaml at {path} is not a mapping")
        if raw.get("schema_version") != _ALLOWLIST_SCHEMA_VERSION:
            raise IntentError(
                "schema_version mismatch: expected "
                f"{_ALLOWLIST_SCHEMA_VERSION}, got {raw.get('schema_version')!r}"
            )
        for key in ("paper", "live"):
            if key not in raw:
                raise IntentError(f"strategy_allowlist.yaml missing required '{key}:' key")
        paper = _coerce_id_list(raw["paper"], "paper")
        live = _coerce_id_list(raw["live"], "live")
        _assert_no_duplicates(paper, "paper")
        _assert_no_duplicates(live, "live")
        both = set(paper) & set(live)
        if both:
            sid = sorted(both)[0]
            raise IntentError(
                f"strategy {sid} in both paper: and live: "
                "(a strategy can be in exactly one tier)"
            )
        return paper, live

    def _write_error_sibling(self, path: Path, header: str, exc: BaseException) -> None:
        """Write ``<filename>.error.txt`` next to a failed exit (root + traceback)."""
        sibling = path.with_name(path.name + _ERROR_SUFFIX)
        tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        sibling.write_text(f"{header}: {type(exc).__name__}: {exc}\n\n{tb}", encoding="utf-8")

    def _log_exit_error(self, path: Path, reason: str, correlation_id: str) -> None:
        self._log(
            "broker.intent.exit_parse_error",
            correlation_id=correlation_id,
            filename=path.name,
            reason=reason[:_REASON_MAXLEN],
        )

    def _log(self, event: str, *, correlation_id: str, **fields: Any) -> None:
        log_activity(
            event,
            domain=_DOMAIN,
            env=_ENV,
            actor=_ACTOR,
            correlation_id=correlation_id,
            activity_root=self._activity_root,
            **fields,
        )


def _coerce_id_list(value: Any, key: str) -> list[str]:
    """A present-but-empty tier (``paper:`` with no value) reads as an empty list."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise IntentError(f"'{key}:' must be a list of strategy ids, got {type(value).__name__}")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise IntentError(f"'{key}:' entries must be strings, got {item!r}")
        out.append(item)
    return out


def _assert_no_duplicates(ids: list[str], key: str) -> None:
    seen: set[str] = set()
    for sid in ids:
        if sid in seen:
            raise IntentError(f"duplicate strategy id {sid!r} in '{key}:'")
        seen.add(sid)
