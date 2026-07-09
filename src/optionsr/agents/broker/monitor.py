"""L6 HARD-tier Monitor -- drift / mismatch -> exit ``OrderSpec`` files (D19; §A7).

L6 is the post-trade kill arm of the runtime trading ladder (LOCK-029 amd-1
§A3). It watches per-position observation streams with deterministic drift
detectors (CUSUM / Page-Hinkley / SPRT) and diffs broker-reported positions
against the read-only L5 ledger. Its ONLY ladder-facing output is the §A7
file-based exit queue: one exit ``OrderSpec`` per ``.json`` file, atomically
written into ``agents/broker/exit_queue/`` as
``<timestamp>_<strategy>_<uuid>.json``. L1 drains the queue FIRST each cycle
and the exit flows L1 -> L2 -> L3 -> L4 like any other order. L6 never submits
to L4 directly and never bypasses L3.

Distinct from the SOFT tier: ``optionsr.agents.monitor`` (top-level ``agents/``)
is the LOCK-006 §3 regime-agreement emitter and is untouched by this module.
SOFT-tier drift/regime/IC alerts route to the operator outside the ladder (D19).

KILL / halt discipline: the monitor READS the operator-supplied kill/halt flag
paths (when configured) and refuses to arm -- and disarms mid-session -- while
either exists. It never creates, writes, clears, or owns a global KILL file;
trading-side KILL-write semantics are deferred to an operator-drafted LOCK-044+
sub-LOCK (LOCK-029 amd-1 §A10: new single-writer artifact).

Market data: observations are caller-pushed values sourced from the broker
adapter's quote stream (§A8) -- never the research lake. The monitor is
stream-agnostic and hermetic: adapters push, it decides. A lake/ledger error
propagates as a refuse-to-arm, mirroring ``query_lake.py``'s inscribed posture.

Deterministic forever (§A2 / LOCK-040 D2 row 1): pure Python + stdlib +
pydantic. No LLM call, no network, no wall-clock read outside the injected
``clock``, no randomness outside the injected ``id_factory`` (filename
uniqueness only -- the uuid never influences a decision). ALL detector
parameters are constructor-injected with NO defaults: numeric thresholds are
operator-only (LOCK-040 §D6.1). Runtime wiring supplies them from operator
config (a future ``config/runtime/monitor_hard.yaml`` -- not created here).

Exit representation is bounded by contract v1.0.0 (LOCK-028): LIMIT + DAY only,
so exits are marketable limits priced at the observed touch (sell -> bid as a
credit, buy-to-cover -> ask as a debit; sign convention preserved). Market
exits would need a contract PR under a new LOCK.
"""

from __future__ import annotations

import math
import os
import re
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from optionsr.agents.broker.errors import BrokerError
from optionsr.contracts import OrderLeg, OrderSpec
from optionsr.lib.activity_log import log_activity

__all__ = [
    "CusumDetector",
    "DriftDetector",
    "HardMonitor",
    "MonitorError",
    "PageHinkleyDetector",
    "SprtDetector",
]

_ACTOR = "hard_monitor"
_DOMAIN = "broker"
_ENV = "deterministic"
# Strategy label used on §A7 filenames for account-level reconciliation exits,
# which have no single owning strategy (L5 positions carry no strategy column).
_RECON_STRATEGY_LABEL = "recon-mismatch"
# §A7 filename field grammar for the <strategy> label. Underscores are allowed
# (repo strategy ids carry them); field parsing therefore anchors on the FIRST
# '_' (end of timestamp) and the LAST '_' (start of uuid). Whitespace,
# newlines, slashes, and anything else path- or grammar-ambiguous is refused.
_LABEL_RE = re.compile(r"[A-Za-z0-9._-]+")


class MonitorError(BrokerError):
    """Raised when L6 cannot arm or cannot safely emit (fail closed, D19).

    Covers every cannot-proceed path: arming while a kill/halt flag is present,
    observing while disarmed, an unreadable L5 ledger, a fractional position or
    non-positive quote that cannot be represented as a LOCK-028 exit, and a
    reconciliation sweep missing a quote for an affected symbol. L6 never
    guesses -- a state it cannot verify is a refusal, not a fallback.
    """


# -- deterministic drift detectors ---------------------------------------------


@runtime_checkable
class DriftDetector(Protocol):
    """One observation in, one verdict out. Implementations must be pure state
    machines: no I/O, no clock, no randomness."""

    def update(self, value: float) -> bool: ...


class CusumDetector:
    """Two-sided CUSUM (Page 1954): trips when either one-sided cumulative sum
    of drift-corrected deviations exceeds ``threshold``.

    ``drift`` is the per-observation slack subtracted from each deviation (the
    classic k parameter); larger values tolerate more wander before tripping.
    Both parameters are operator-supplied -- no defaults (LOCK-040 §D6.1).
    """

    def __init__(self, *, threshold: float, drift: float) -> None:
        if not (threshold > 0):
            raise ValueError(f"threshold must be > 0, got {threshold!r}")
        if drift < 0:
            raise ValueError(f"drift must be >= 0, got {drift!r}")
        self._threshold = float(threshold)
        self._drift = float(drift)
        self._pos = 0.0
        self._neg = 0.0

    def update(self, value: float) -> bool:
        self._pos = max(0.0, self._pos + value - self._drift)
        self._neg = max(0.0, self._neg - value - self._drift)
        return self._pos > self._threshold or self._neg > self._threshold


class PageHinkleyDetector:
    """Two-sided Page-Hinkley over a running mean.

    Rising side: ``m_t = sum(x_i - mean_i - delta)``; trips when
    ``m_t - min(m)`` exceeds ``threshold``. Falling side is symmetric. ``delta``
    is the magnitude tolerance. Both parameters are operator-supplied.
    """

    def __init__(self, *, threshold: float, delta: float) -> None:
        if not (threshold > 0):
            raise ValueError(f"threshold must be > 0, got {threshold!r}")
        if delta < 0:
            raise ValueError(f"delta must be >= 0, got {delta!r}")
        self._threshold = float(threshold)
        self._delta = float(delta)
        self._count = 0
        self._mean = 0.0
        self._rising = 0.0
        self._rising_min = 0.0
        self._falling = 0.0
        self._falling_max = 0.0

    def update(self, value: float) -> bool:
        self._count += 1
        self._mean += (value - self._mean) / self._count
        self._rising += value - self._mean - self._delta
        self._rising_min = min(self._rising_min, self._rising)
        self._falling += value - self._mean + self._delta
        self._falling_max = max(self._falling_max, self._falling)
        return (
            self._rising - self._rising_min > self._threshold
            or self._falling_max - self._falling > self._threshold
        )


class SprtDetector:
    """Wald SPRT for a Gaussian mean shift ``mu0 -> mu1`` with known ``sigma``.

    Accumulates the log-likelihood ratio; trips (accepts H1 = drift) when it
    crosses ``log((1 - beta) / alpha)`` and restarts the test (accepts H0) at
    ``log(beta / (1 - alpha))``. All five parameters are operator-supplied.
    """

    def __init__(self, *, mu0: float, mu1: float, sigma: float, alpha: float, beta: float) -> None:
        if not (sigma > 0):
            raise ValueError(f"sigma must be > 0, got {sigma!r}")
        if not (0 < alpha < 1) or not (0 < beta < 1):
            raise ValueError(f"alpha/beta must be in (0, 1), got {alpha!r}/{beta!r}")
        if alpha + beta >= 1:
            raise ValueError(
                f"alpha + beta must be < 1 for coherent Wald boundaries, got {alpha!r} + {beta!r}"
            )
        if mu1 == mu0:
            raise ValueError("mu1 must differ from mu0")
        self._mu0 = float(mu0)
        self._mu1 = float(mu1)
        self._sigma = float(sigma)
        self._upper = math.log((1.0 - beta) / alpha)
        self._lower = math.log(beta / (1.0 - alpha))
        self._llr = 0.0

    def update(self, value: float) -> bool:
        self._llr += (
            (self._mu1 - self._mu0) * (value - (self._mu0 + self._mu1) / 2.0) / (self._sigma**2)
        )
        if self._llr >= self._upper:
            return True
        if self._llr <= self._lower:
            self._llr = 0.0  # accept H0; restart the sequential test
        return False


# -- the monitor -----------------------------------------------------------------


@runtime_checkable
class PositionsReader(Protocol):
    """The read-only slice of L5's ``ReconciliationReader`` L6 depends on (§A6)."""

    def positions(self, account_id: str) -> dict[str, Decimal]: ...


class HardMonitor:
    """Deterministic L6 kill arm: drift or mismatch -> §A7 exit-queue files.

    Ships DISARMED and never self-arms (the research-loop arming discipline):
    ``arm()`` is an explicit call that refuses while a kill/halt flag is
    present or the ledger is unreadable. One drift detector is maintained per
    ``(strategy_id, symbol)`` stream via the injected ``detector_factory``; a
    tripped stream gets a fresh detector so one drift emits one exit.
    """

    def __init__(
        self,
        *,
        exit_queue_dir: Path,
        ledger_reader: PositionsReader,
        account_id: str,
        detector_factory: Callable[[], DriftDetector],
        kill_file: Path | None = None,
        halt_file: Path | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        id_factory: Callable[[], str] = lambda: uuid.uuid4().hex,
        activity_root: Path | None = None,
    ) -> None:
        self._exit_queue_dir = exit_queue_dir
        self._ledger = ledger_reader
        self._account_id = account_id
        self._detector_factory = detector_factory
        self._kill_file = kill_file
        self._halt_file = halt_file
        self._clock = clock
        self._id_factory = id_factory
        self._activity_root = activity_root
        self._armed = False
        self._detectors: dict[tuple[str, str], DriftDetector] = {}
        # Symbols with an exit already queued this session. L5 positions are
        # account-level (no strategy column), so an exit always flattens the
        # whole per-symbol book; without this mark, two streams drifting on the
        # same symbol would each queue a FULL-size exit and over-close (flip)
        # the book. Cleared per symbol once the position reads flat. Scope
        # limit: per-instance only -- §A7's single-L6-writer design is what
        # guards against a second process double-exiting.
        self._pending_exits: set[str] = set()

    # -- arming discipline --------------------------------------------------
    @property
    def armed(self) -> bool:
        return self._armed

    def arm(self) -> None:
        """Arm the monitor, refusing loudly on any unsafe precondition.

        L6 only READS the kill/halt flags; clearing them is operator-only.
        The flag paths are optional per the operator decision of 2026-07-08
        (§3: "read operator-supplied halt/kill state if configured") -- an
        instance wired without them has NO flag watch, so the armed event
        records the configuration state for the durable ledger.
        """
        reason = self._halt_reason()
        if reason is not None:
            self._log("broker.monitor.arm_refused", reason=reason)
            raise MonitorError(f"refusing to arm: {reason}")
        try:
            self._ledger.positions(self._account_id)
        except Exception as exc:
            self._log("broker.monitor.arm_refused", reason=f"ledger unreadable: {exc}")
            raise MonitorError(f"refusing to arm: L5 ledger unreadable: {exc}") from exc
        self._armed = True
        self._log(
            "broker.monitor.armed",
            kill_file_configured=self._kill_file is not None,
            halt_file_configured=self._halt_file is not None,
        )

    def disarm(self) -> None:
        self._armed = False
        self._log("broker.monitor.disarmed")

    def _halt_reason(self) -> str | None:
        if self._kill_file is not None and self._kill_file.exists():
            return f"kill file present: {self._kill_file}"
        if self._halt_file is not None and self._halt_file.exists():
            return f"halt file present: {self._halt_file}"
        return None

    def _preflight(self) -> None:
        """Checked at the top of every entry point (arming is not a latch)."""
        if not self._armed:
            raise MonitorError("monitor is not armed")
        reason = self._halt_reason()
        if reason is not None:
            self._armed = False
            self._log("broker.monitor.disarmed", reason=reason)
            raise MonitorError(f"disarming: {reason}")

    # -- drift path -----------------------------------------------------------
    def observe(
        self,
        *,
        strategy_id: str,
        symbol: str,
        value: float,
        bid: Decimal,
        ask: Decimal,
    ) -> Path | None:
        """Feed one observation into the ``(strategy_id, symbol)`` stream.

        Returns the written §A7 exit file on a detector trip against a live
        position, ``None`` otherwise. Quotes are the caller-pushed broker
        adapter touch (§A8) used to price the exit.
        """
        self._preflight()
        key = (strategy_id, symbol)
        detector = self._detectors.setdefault(key, self._detector_factory())
        if not detector.update(value):
            return None
        positions = self._read_positions()
        self._clear_filled_pending(positions)
        position = positions.get(symbol, Decimal(0))
        if position == 0:
            # Signal intentionally consumed: nothing to exit. Fresh detector.
            self._detectors[key] = self._detector_factory()
            self._log(
                "broker.monitor.drift_flat_position",
                strategy_id=strategy_id,
                symbol=symbol,
            )
            return None
        if symbol in self._pending_exits:
            # An exit for this symbol is already queued; a second full-size
            # exit would over-close and flip the book. Signal consumed.
            self._detectors[key] = self._detector_factory()
            self._log(
                "broker.monitor.drift_exit_suppressed",
                strategy_id=strategy_id,
                symbol=symbol,
            )
            return None
        spec = self._prepare_exit(
            strategy_label=strategy_id,
            symbol=symbol,
            signed_quantity=position,
            bid=bid,
            ask=ask,
        )
        path = self._land_exit(strategy_label=strategy_id, spec=spec)
        # Reset only AFTER the exit is durably on disk: a raise anywhere above
        # keeps the detector's accumulated state, so the kill signal is not
        # lost to a transient write/quote failure.
        self._detectors[key] = self._detector_factory()
        self._pending_exits.add(symbol)
        self._log(
            "broker.monitor.hard_exit_written",
            strategy_id=strategy_id,
            symbol=symbol,
            trigger="drift",
            filename=path.name,
        )
        return path

    # -- reconciliation path -----------------------------------------------------
    def check_reconciliation(
        self,
        broker_positions: Mapping[str, Decimal],
        *,
        quotes: Mapping[str, tuple[Decimal, Decimal]],
    ) -> list[Path]:
        """Diff broker-reported positions against the L5 ledger; exit mismatches.

        ``broker_positions`` is the venue book as the adapter reports it;
        ``quotes`` maps symbol -> (bid, ask) touch for pricing. Any symbol whose
        signed quantity differs between the two books is a break: the broker
        side (what is actually held at the venue) is flattened via a §A7 HARD
        exit. A break where the venue is already flat has nothing to exit and
        is logged only; a symbol with an exit already pending is suppressed
        (over-close guard). All-or-nothing VALIDATION: every exit is fully
        prepared (quotes present and sane, quantities integral, labels safe)
        before ANY file is written, so a validation defect anywhere writes
        nothing. (A filesystem error in the write phase can still land a
        prefix -- those files are valid exits L1 will drain; the raise is loud
        and lists what landed.)
        """
        self._preflight()
        ledger = self._read_positions()
        self._clear_filled_pending(ledger)
        symbols = sorted(set(ledger) | set(broker_positions))
        mismatched = [
            s for s in symbols if ledger.get(s, Decimal(0)) != broker_positions.get(s, Decimal(0))
        ]
        if not mismatched:
            return []
        flattenable = [s for s in mismatched if broker_positions.get(s, Decimal(0)) != 0]
        suppressed = [s for s in flattenable if s in self._pending_exits]
        to_exit = [s for s in flattenable if s not in self._pending_exits]
        # Validation phase: prepare EVERYTHING before touching the filesystem.
        missing_quotes = [s for s in to_exit if s not in quotes]
        if missing_quotes:
            raise MonitorError(
                "reconciliation sweep aborted (no partial writes): missing quotes "
                f"for {missing_quotes}"
            )
        prepared: list[tuple[str, OrderSpec]] = []
        for symbol in to_exit:
            bid, ask = quotes[symbol]
            prepared.append(
                (
                    symbol,
                    self._prepare_exit(
                        strategy_label=_RECON_STRATEGY_LABEL,
                        symbol=symbol,
                        signed_quantity=broker_positions[symbol],
                        bid=bid,
                        ask=ask,
                    ),
                )
            )
        # Write phase: pure I/O over already-validated specs.
        paths: list[Path] = []
        try:
            for symbol, spec in prepared:
                paths.append(self._land_exit(strategy_label=_RECON_STRATEGY_LABEL, spec=spec))
                self._pending_exits.add(symbol)
        except OSError as exc:
            raise MonitorError(
                f"reconciliation sweep interrupted after {len(paths)} of "
                f"{len(prepared)} exits landed ({[p.name for p in paths]}): {exc}"
            ) from exc
        self._log(
            "broker.monitor.recon_mismatch",
            mismatch_count=len(mismatched),
            exit_count=len(paths),
            suppressed_count=len(suppressed),
            symbols=mismatched,
        )
        return paths

    # -- §A7 exit construction (pure) + landing (I/O) --------------------------------
    def _prepare_exit(
        self,
        *,
        strategy_label: str,
        symbol: str,
        signed_quantity: Decimal,
        bid: Decimal,
        ask: Decimal,
    ) -> OrderSpec:
        """Validate and build one closing ``OrderSpec``. Pure -- no I/O, no state.

        Every representability defect raises HERE, before any file exists, so
        multi-exit sweeps can validate everything up front (all-or-nothing).
        """
        if _LABEL_RE.fullmatch(strategy_label) is None:
            raise MonitorError(
                f"unsafe strategy label for a §A7 filename: {strategy_label!r} "
                "(allowed: A-Z a-z 0-9 . _ -)"
            )
        if signed_quantity != signed_quantity.to_integral_value():
            raise MonitorError(
                f"cannot represent fractional position {signed_quantity} for "
                f"{symbol} as a LOCK-028 OrderLeg (integer contracts/shares only)"
            )
        if bid <= 0 or ask <= 0:
            raise MonitorError(
                f"non-positive quote for {symbol} (bid={bid}, ask={ask}); refusing "
                "to price an exit against a broken touch"
            )
        quantity = int(abs(signed_quantity))
        if signed_quantity > 0:
            # Long position: sell to close at the bid -> a credit (positive).
            action, limit_price = "SELL_TO_CLOSE", bid
        else:
            # Short position: buy to close at the ask -> a debit (negative).
            action, limit_price = "BUY_TO_CLOSE", -ask
        return OrderSpec(
            legs=[OrderLeg(occ_symbol=symbol, action=action, quantity=quantity)],
            limit_price=limit_price,
        )

    def _land_exit(self, *, strategy_label: str, spec: OrderSpec) -> Path:
        """Atomically land one prepared exit in the queue (§A7).

        Temp name ends in ``.tmp`` (never ``.json``) so L1's ``*.json`` glob can
        never see a partial write; ``os.rename`` on the same filesystem lands
        the final name. The timestamp prefix is load-bearing: filename sort IS
        L1's drain order. A duplicate final name (a frozen clock plus a
        constant injected ``id_factory`` can produce one) REFUSES rather than
        clobbering the pending exit already queued under that name.
        """
        stamp = self._clock().astimezone(UTC).strftime("%Y%m%dT%H%M%S%f")
        name = f"{stamp}_{strategy_label}_{self._id_factory()}.json"
        self._exit_queue_dir.mkdir(parents=True, exist_ok=True)
        final = self._exit_queue_dir / name
        tmp = self._exit_queue_dir / (name + ".tmp")
        if final.exists():
            raise MonitorError(
                f"duplicate exit filename {name} (clock + id_factory collision); "
                "refusing to clobber a pending exit"
            )
        try:
            with tmp.open("x", encoding="utf-8") as handle:
                handle.write(spec.model_dump_json())
        except FileExistsError as exc:
            raise MonitorError(
                f"stale temp file {tmp.name} already exists (crashed prior write?); "
                "refusing to clobber it"
            ) from exc
        os.rename(tmp, final)
        return final

    # -- helpers -----------------------------------------------------------------
    def _read_positions(self) -> dict[str, Decimal]:
        try:
            return self._ledger.positions(self._account_id)
        except Exception as exc:
            raise MonitorError(f"L5 ledger read failed: {exc}") from exc

    def _clear_filled_pending(self, positions: Mapping[str, Decimal]) -> None:
        """Drop pending-exit marks for symbols whose position now reads flat."""
        self._pending_exits = {s for s in self._pending_exits if positions.get(s, Decimal(0)) != 0}

    def _log(self, event: str, **fields: Any) -> None:
        # Counts, names and filenames only -- no dollar figures in the durable
        # ledger (prices live in the exit OrderSpec files themselves).
        log_activity(
            event,
            domain=_DOMAIN,
            env=_ENV,
            actor=_ACTOR,
            correlation_id=self._account_id,
            activity_root=self._activity_root,
            **fields,
        )
