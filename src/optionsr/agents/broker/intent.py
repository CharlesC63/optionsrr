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
   *reads* that allowlist; ``scripts/promote.py`` is its sole writer (§A5,
   extended to the ``canary:`` tier by LOCK-029 am-002 D3).

Intent v2 — per-order attribution. Each emitted new intent is an
:class:`AttributedIntent` carrying ``(strategy_id, tier)`` beside its
``OrderSpec``, so downstream nodes (L2 sizing, L3 risk, L4 routing, TCA) never
lose the strategy attribution the flattened v1 batch dropped. The tier is
still never carried ON the ``OrderSpec`` itself (contracts.py untouched).

Canary tier (LOCK-029 am-002). The allowlist may carry a third ``canary:``
tier of bounded plumbing-canary entries, intent-eligible for the PAPER venue
only. L1 enforces the am-002 D2 bounds AT INTENT TIME — underlying within the
entry's ``underlyings``, structure a single leg or 2-leg defined-risk vertical
listed in ``structures``, package quantity <= ``max_package_quantity``, entry
unexpired — and a violating intent is rejected with a logged reason
(``broker.intent.canary_rejected`` + a :class:`CanaryRejection` row on the
batch), never passed downstream.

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
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from optionsr.agents.broker.errors import BrokerError
from optionsr.agents.broker.intent_strategy_loader import (
    FileStrategyLoader,
    StrategyLoader,
    Tier,
)
from optionsr.agents.broker.symbology import is_occ21, parse_occ
from optionsr.contracts import OrderSpec
from optionsr.lib.activity_log import log_activity

__all__ = [
    "AttributedIntent",
    "CanaryEntry",
    "CanaryRejection",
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

# LOCK-029 am-002 D2 closed vocabularies. A canary entry may only NARROW these;
# an entry naming anything outside them is a malformed allowlist (fail loud).
_CANARY_UNDERLYINGS = frozenset({"SPY", "XSP"})
_CANARY_STRUCTURES = frozenset({"vertical", "single"})
_CANARY_REQUIRED_KEYS = (
    "strategy_id",
    "purpose",
    "max_package_quantity",
    "underlyings",
    "structures",
    "expires",
)


class IntentError(BrokerError):
    """Raised when L1 cannot start: a missing or malformed strategy allowlist."""


class AttributedIntent(BaseModel):
    """One emitted order with its end-to-end attribution (Intent v2).

    The audited v1 defect was that :class:`IntentBatch` flattened to bare
    ``OrderSpec`` lists, so downstream nodes lost per-order strategy
    attribution. ``strategy_id``/``tier`` ride BESIDE the spec (broker-internal;
    the ``OrderSpec`` contract itself is unchanged) and flow L2 -> L3 -> L4/TCA.
    """

    model_config = ConfigDict(frozen=True)

    spec: OrderSpec
    strategy_id: str
    tier: Tier


class CanaryRejection(BaseModel):
    """One canary intent rejected at L1 (am-002 D2): never passed downstream."""

    model_config = ConfigDict(frozen=True)

    strategy_id: str
    reason: str
    spec: OrderSpec


class CanaryEntry(BaseModel):
    """One parsed ``canary:`` allowlist entry with its inscribed D2 bounds."""

    model_config = ConfigDict(frozen=True)

    strategy_id: str
    purpose: str
    max_package_quantity: int
    underlyings: tuple[str, ...]
    structures: tuple[str, ...]
    expires: date


class IntentBatch(BaseModel):
    """One L1 emission: ordered, attributed orders — exits before new intents.

    ``exits`` stay bare ``OrderSpec`` shapes (exit-queue files carry no strategy
    attribution); ``new_intents`` are :class:`AttributedIntent` rows carrying
    ``(strategy_id, tier)`` per order. ``canary_rejections`` records intents the
    am-002 D2 bounds rejected — observability only, never routed.
    """

    model_config = ConfigDict(frozen=True)

    as_of: datetime
    exits: list[OrderSpec]
    new_intents: list[AttributedIntent]
    canary_rejections: list[CanaryRejection] = Field(default_factory=list)

    @property
    def all_orders(self) -> list[OrderSpec]:
        """Exits first, ALWAYS, then new intents (§A7 drain-before-intents)."""
        return [*self.exits, *(intent.spec for intent in self.new_intents)]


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
        paper_ids, live_ids, canary_entries = self._load_allowlist()
        unexpired = [entry for entry in canary_entries if as_of.date() <= entry.expires]
        if len(unexpired) > 1:
            ids = sorted(entry.strategy_id for entry in unexpired)
            raise IntentError(
                f"canary: tier holds {len(unexpired)} unexpired entries {ids}; "
                "ONE canary at a time, fund-wide (LOCK-029 am-002 D3)"
            )
        new_intents: list[AttributedIntent] = []
        canary_rejections: list[CanaryRejection] = []
        tier_counts: dict[str, int] = {"paper": 0, "live": 0, "canary": 0}
        per_strategy: list[tuple[str, Tier, int]] = []
        ordered: list[tuple[str, Tier, CanaryEntry | None]] = [
            *((sid, "paper", None) for sid in paper_ids),
            *((sid, "live", None) for sid in live_ids),
            *((entry.strategy_id, "canary", entry) for entry in canary_entries),
        ]
        for strategy_id, tier, canary_entry in ordered:
            specs = self._strategy_loader.load_intents(strategy_id, as_of, tier)
            accepted = 0
            for spec in specs:
                if canary_entry is not None:
                    # am-002 D2 bounds, enforced AT INTENT TIME: a violating
                    # intent is rejected with a logged reason, never passed
                    # downstream.
                    reason = _canary_violation(spec, canary_entry, as_of)
                    if reason is not None:
                        canary_rejections.append(
                            CanaryRejection(strategy_id=strategy_id, reason=reason, spec=spec)
                        )
                        continue
                new_intents.append(AttributedIntent(spec=spec, strategy_id=strategy_id, tier=tier))
                accepted += 1
            if accepted:
                tier_counts[tier] += accepted
                per_strategy.append((strategy_id, tier, accepted))

        # Phase 3: materialise the immutable batch (exits first, then intents).
        batch = IntentBatch(
            as_of=as_of,
            exits=[spec for _, spec in parsed],
            new_intents=new_intents,
            canary_rejections=canary_rejections,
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
        # intent's tier; one line per canary rejection records the D2 verdict;
        # one emit line records the cycle's aggregate counts.
        for strategy_id, tier, count in per_strategy:
            self._log(
                "broker.intent.intent",
                correlation_id=cid,
                strategy_id=strategy_id,
                tier=tier,
                intent_count=count,
            )
        for rejection in canary_rejections:
            self._log(
                "broker.intent.canary_rejected",
                correlation_id=cid,
                strategy_id=rejection.strategy_id,
                reason=rejection.reason[:_REASON_MAXLEN],
            )
        self._log(
            "broker.intent.emit",
            correlation_id=cid,
            exit_count=len(batch.exits),
            intent_count=len(batch.new_intents),
            canary_rejected_count=len(canary_rejections),
            tier_counts=tier_counts,
        )
        return batch

    # -- internal -------------------------------------------------------------

    def _load_allowlist(self) -> tuple[list[str], list[str], list[CanaryEntry]]:
        """Parse + validate the allowlist into (paper_ids, live_ids, canary_entries).

        ``scripts/promote.py`` is the sole writer (§A5; am-002 D3 for the
        ``canary:`` tier); L1 only reads. A malformed allowlist fails loud
        rather than silently degrading. The ``canary:`` key is optional (absent
        reads as an empty tier — the pre-am-002 shape stays valid).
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
        canary = _coerce_canary_entries(raw.get("canary"))
        _assert_no_duplicates(paper, "paper")
        _assert_no_duplicates(live, "live")
        _assert_no_duplicates([entry.strategy_id for entry in canary], "canary")
        for a, b in (("paper", paper), ("live", live)):
            both = set(b) & {entry.strategy_id for entry in canary}
            if both:
                sid = sorted(both)[0]
                raise IntentError(
                    f"strategy {sid} in both {a}: and canary: "
                    "(a strategy can be in exactly one tier)"
                )
        both = set(paper) & set(live)
        if both:
            sid = sorted(both)[0]
            raise IntentError(
                f"strategy {sid} in both paper: and live: "
                "(a strategy can be in exactly one tier)"
            )
        return paper, live, canary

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


# -- canary tier (LOCK-029 am-002) -------------------------------------------


def _coerce_canary_entries(value: Any) -> list[CanaryEntry]:
    """Parse the optional ``canary:`` tier; every defect is an IntentError."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise IntentError(f"'canary:' must be a list of entries, got {type(value).__name__}")
    out: list[CanaryEntry] = []
    for item in value:
        if not isinstance(item, dict):
            raise IntentError(f"'canary:' entries must be mappings, got {item!r}")
        missing = [key for key in _CANARY_REQUIRED_KEYS if key not in item]
        if missing:
            raise IntentError(f"'canary:' entry missing required key(s) {missing}: {item!r}")
        unknown = sorted(set(item) - set(_CANARY_REQUIRED_KEYS))
        if unknown:
            raise IntentError(f"'canary:' entry has unknown key(s) {unknown} (fail loud)")
        sid = item["strategy_id"]
        if not isinstance(sid, str) or not sid:
            raise IntentError(f"'canary:' strategy_id must be a non-empty string, got {sid!r}")
        purpose = item["purpose"]
        if not isinstance(purpose, str) or not purpose.strip():
            raise IntentError(f"'canary:' entry {sid} purpose must be a non-empty sentence")
        max_pkg = item["max_package_quantity"]
        if isinstance(max_pkg, bool) or not isinstance(max_pkg, int) or max_pkg != 1:
            # LOCK-029 am-002 D2 inscribes "1-lot only" — L1 pins the parse to
            # exactly 1 so a hand-edited allowlist can never widen a canary even
            # though promote.py (the sole writer) already refuses qty != 1.
            raise IntentError(
                f"'canary:' entry {sid} max_package_quantity must be exactly 1 "
                f"(LOCK-029 am-002 D2), got {max_pkg!r}"
            )
        underlyings = _canary_vocab(sid, item["underlyings"], "underlyings", _CANARY_UNDERLYINGS)
        structures = _canary_vocab(sid, item["structures"], "structures", _CANARY_STRUCTURES)
        expires = item["expires"]
        if isinstance(expires, str):
            try:
                expires = date.fromisoformat(expires)
            except ValueError as exc:
                raise IntentError(
                    f"'canary:' entry {sid} expires must be YYYY-MM-DD, got {item['expires']!r}"
                ) from exc
        if not isinstance(expires, date):
            raise IntentError(
                f"'canary:' entry {sid} expires must be a YYYY-MM-DD date, got {expires!r}"
            )
        out.append(
            CanaryEntry(
                strategy_id=sid,
                purpose=purpose,
                max_package_quantity=max_pkg,
                underlyings=underlyings,
                structures=structures,
                expires=expires,
            )
        )
    return out


def _canary_vocab(sid: str, value: Any, key: str, allowed: frozenset[str]) -> tuple[str, ...]:
    """A canary list field must be a non-empty subset of its D2 vocabulary."""
    if not isinstance(value, list) or not value:
        raise IntentError(f"'canary:' entry {sid} {key} must be a non-empty list")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str) or item not in allowed:
            raise IntentError(
                f"'canary:' entry {sid} {key} entry {item!r} is outside the "
                f"am-002 D2 vocabulary {sorted(allowed)}"
            )
        if item in out:
            raise IntentError(f"'canary:' entry {sid} {key} lists {item!r} twice")
        out.append(item)
    return tuple(out)


def _leg_underlying(occ_symbol: str) -> str:
    """Underlying root of a leg: the OCC root for options, the ticker otherwise."""
    if is_occ21(occ_symbol):
        return parse_occ(occ_symbol).root.upper()
    return occ_symbol.strip().upper()


def _canary_structure(spec: OrderSpec) -> str | None:
    """Classify an order into the am-002 D2 structure vocabulary.

    ``"single"`` — one leg. ``"vertical"`` — exactly two option legs on the
    same root, expiration and right, equal quantities, one bought and one sold
    (2-leg defined-risk). Anything else is ``None`` (not a canary structure).
    """
    legs = spec.legs
    if len(legs) == 1:
        return "single"
    if len(legs) != 2:
        return None
    a, b = legs
    if not (is_occ21(a.occ_symbol) and is_occ21(b.occ_symbol)):
        return None
    pa, pb = parse_occ(a.occ_symbol), parse_occ(b.occ_symbol)
    if pa.root != pb.root or pa.expiration != pb.expiration or pa.right != pb.right:
        return None
    if pa.strike == pb.strike:
        # Same-contract BUY+SELL is not a vertical — a defined-risk vertical
        # requires two distinct strikes.
        return None
    if a.quantity != b.quantity:
        return None
    sides = {leg.action.split("_", 1)[0] for leg in legs}
    if sides != {"BUY", "SELL"}:
        return None
    return "vertical"


def _canary_violation(spec: OrderSpec, entry: CanaryEntry, as_of: datetime) -> str | None:
    """First am-002 D2 bound the intent violates, or None if it clears all four.

    Deterministic evaluation order: expiry, structure, underlyings, package
    quantity. The reason string names the bound for the activity ledger.
    """
    if as_of.date() > entry.expires:
        return (
            f"canary entry expired {entry.expires.isoformat()} "
            "(am-002 D2: the entry is VOID after its expiry date)"
        )
    structure = _canary_structure(spec)
    if structure is None:
        return (
            f"order with {len(spec.legs)} leg(s) is neither a single leg nor a "
            "2-leg defined-risk vertical (am-002 D2 structures bound)"
        )
    if structure not in entry.structures:
        return (
            f"structure {structure!r} not listed in canary structures "
            f"{list(entry.structures)} (am-002 D2)"
        )
    for leg in spec.legs:
        underlying = _leg_underlying(leg.occ_symbol)
        if underlying not in entry.underlyings:
            return (
                f"underlying {underlying!r} not listed in canary underlyings "
                f"{list(entry.underlyings)} (am-002 D2)"
            )
    packages = max(leg.quantity for leg in spec.legs)
    if packages > entry.max_package_quantity:
        return (
            f"package quantity {packages} exceeds canary max_package_quantity "
            f"{entry.max_package_quantity} (am-002 D2)"
        )
    return None
