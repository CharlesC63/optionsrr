"""L3 Risk node -- sized ``OrderSpec`` -> approve-or-reject, never rewrite (D17).

L3 is the third node of the runtime trading ladder (LOCK-029 amd-1 §A3). It
takes the sized ``OrderSpec`` produced by L2, evaluates the operator-configured
pre-trade checks (MASTER_PLAN_v2 §2 L3 row: position limits, sleeve cap, Greeks
budget, portfolio VaR, kill-file state, halt state, regulatory limits) against
the read-only L5 ledger, and either returns a :class:`RiskDecision` wrapping the
SAME ``OrderSpec`` byte-identical (approve) or raises (reject / cannot
evaluate). It never resizes, rewrites, or mutates an order (D17: "approves or
rejects; never rewrites").

Fail closed. Every path that cannot POSITIVELY approve raises:

* :class:`RiskRejected` -- a configured check rejected the order.
* :class:`RiskError` -- the node cannot evaluate: a missing or malformed
  ``risk_limits.yaml``, an unconfigured (null) cap or kill/halt path, an
  unreadable ledger, or a check enabled without a data source (Greeks budget /
  portfolio VaR have none in the L5 v1 schema -- no Greeks, marks, or
  portfolio aggregates exist there yet).

The shipped ``config/runtime/risk_limits.yaml`` is a NULL SCAFFOLD: the node
approves nothing until the operator supplies every required value. Numeric
thresholds are operator-only (LOCK-040 §D6.1); no agent fills them in.

Deterministic forever (LOCK-029 amd-1 §A2 / LOCK-040 D2 row 1): pure Python +
stdlib + pydantic + yaml, on-disk inputs only (the limits yaml + L5
``state.db`` through the read-only reader). No LLM call, no network, no
randomness, no wall-clock read outside the injected ``clock``. Same inputs ->
byte-identical :class:`RiskDecision`.

Scope guards: L3 READS the operator-supplied kill/halt flag paths and never
creates, writes, or clears them (operator-only -- MASTER_PLAN_v2 operator
cadence: "Clear KILL file by hand ... no code or LLM may do this"); venue
gating stays at L4 (``LiveTradingNotEnabled``); advancement-gate constants live
in ``lib/afml/gates.py`` and are neither imported nor duplicated here.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import yaml
from pydantic import BaseModel, ConfigDict, Field

from optionsr.agents.broker.account_state import AccountStateReader
from optionsr.agents.broker.errors import BrokerError, SizingError
from optionsr.agents.broker.max_loss import (
    LadderMode,
    package_max_loss,
    parse_ladder,
    resolve_cap_pct,
)
from optionsr.agents.broker.risk_rules import (
    order_notional_estimate,
    order_package_count,
    pending_exposure,
    position_limit_breaches,
)
from optionsr.agents.broker.symbology import is_occ21
from optionsr.contracts import OrderSpec
from optionsr.lib.activity_log import log_activity

__all__ = ["RiskDecision", "RiskError", "RiskNode", "RiskRejected"]

_ACTOR = "risk_node"
_DOMAIN = "broker"
_ENV = "deterministic"
_LIMITS_SCHEMA_VERSION = 1

# risk.py -> broker -> agents -> optionsr -> src -> <repo root>
_REPO_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_LIMITS_PATH = Path("config/runtime/risk_limits.yaml")

# The full MASTER_PLAN_v2 §2 L3 check roster, in deterministic evaluation order.
# kill/halt are file-state checks configured at the top level of the yaml; the
# other five live under ``checks:``.
_CHECKS = (
    "position_limits",
    "sleeve_cap",
    "greeks_budget",
    "portfolio_var",
    "regulatory_limits",
)
# Declared checks with NO data source in the L5 v1 schema (no Greeks, marks, or
# portfolio aggregates). Enabling one is a configuration error, not a silent
# skip: fail closed until a data source lands (options marks = Phase D).
_NO_DATA_SOURCE = frozenset({"greeks_budget", "portfolio_var"})
# OPTIONAL checks staged 2026-07-30 with the operator's risk ladder
# (risk_limits.yaml header, commit 8f18c12). Optional = a limits file that
# predates the ladder block (test fixtures, historical configs) is still valid
# and behaves exactly as before; when a block IS present it is validated and
# evaluated like any roster check. per_trade_max_loss is the L3 backstop of
# the L2 sizing ceiling; total_heat / buying_power_allocation are STAGED
# transcriptions with no L5 v1 data source (no open-position max-loss or
# committed-buying-power surface) -- enabling either fails closed, mirroring
# greeks_budget.
_OPTIONAL_CHECKS = (
    "per_trade_max_loss",
    "total_heat",
    "buying_power_allocation",
)
_OPTIONAL_NO_DATA_SOURCE = frozenset({"total_heat", "buying_power_allocation"})


class RiskError(BrokerError):
    """Raised when L3 cannot evaluate an order -- fail closed (LOCK-029 amd-1 §A3).

    Covers every cannot-evaluate path: a missing/malformed/mis-versioned
    ``risk_limits.yaml``, a null (operator-unsupplied) cap or kill/halt path, an
    unreadable L5 ledger, and a check enabled without a data source. A check
    that cannot run does not pass -- an order L3 cannot positively approve
    never proceeds.
    """


class RiskRejected(RiskError):  # noqa: N818 -- a verdict, not a malfunction (cf. LiveTradingNotEnabled)
    """A configured pre-trade check rejected the order (D17 reject arm).

    Subclasses :class:`RiskError` so ``except RiskError`` fail-closed handling
    catches both arms; carries the structured verdict for the caller's log.
    """

    def __init__(self, *, check: str, reason: str, observed: str, limit: str) -> None:
        super().__init__(f"{check}: {reason} (observed {observed}, limit {limit})")
        self.check = check
        self.reason = reason
        self.observed = observed
        self.limit = limit


@runtime_checkable
class LedgerReader(Protocol):
    """The read-only L5 seam L3 depends on (LOCK-029 amd-1 §A6).

    ``ReconciliationReader`` satisfies it; any reader implementing it is
    injectable. L3 never opens the ledger read-write.
    """

    def positions(self, account_id: str) -> dict[str, Decimal]: ...

    def open_orders(
        self, account_id: str, strategy_id: str | None = None
    ) -> list[dict[str, Any]]: ...


class RiskDecision(BaseModel):
    """Immutable record of one APPROVAL (LOCK-029 amd-1 §A3, D17).

    Only approvals materialise -- a rejection raises :class:`RiskRejected`.
    ``approved_order`` is the input ``OrderSpec`` passed through unmodified
    (D17 never-rewrite); ``checks`` maps every check to ``"pass"`` or
    ``"skipped-disabled"``; ``inputs`` echoes the caps and observed figures
    used, for audit. No credential material is carried.
    """

    model_config = ConfigDict(frozen=True)

    as_of: datetime
    approved_order: OrderSpec
    checks: dict[str, str]
    inputs: dict[str, Any]
    warnings: list[str] = Field(default_factory=list)


class RiskNode:
    """Deterministic risk node: sized ``OrderSpec`` -> approve-or-reject."""

    def __init__(
        self,
        *,
        ledger_reader: LedgerReader,
        account_id: str,
        limits_path: Path = _DEFAULT_LIMITS_PATH,
        mode: LadderMode | None = None,
        account_state_reader: AccountStateReader | None = None,
        live_fill_stats: Callable[[], tuple[int, Decimal]] | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        activity_root: Path | None = None,
    ) -> None:
        # The three ladder inputs back the OPTIONAL per_trade_max_loss check:
        # ``mode`` is the explicit paper/live rung selector (the node cannot
        # infer the venue -- LedgerReader carries none); ``account_state_reader``
        # supplies the equity the %-of-equity cap needs; ``live_fill_stats`` is
        # the READ-ONLY (fill_count, cumulative_net) counter the live rung's
        # escalation requires. Each is demanded only when the check is enabled;
        # a missing one then fails closed (RiskError), never a silent skip.
        self._ledger = ledger_reader
        self._account_id = account_id
        self._limits_path = limits_path
        self._mode = mode
        self._account_state = account_state_reader
        self._live_fill_stats = live_fill_stats
        self._clock = clock
        self._activity_root = activity_root

    # -- public API ---------------------------------------------------------
    def review(self, sized: OrderSpec, *, strategy_id: str) -> RiskDecision:
        """Evaluate every configured check; approve or raise. Never rewrite.

        Raises :class:`RiskRejected` when a check rejects the order and
        :class:`RiskError` when a check cannot be evaluated (fail closed).
        On approval the returned ``RiskDecision.approved_order`` is the input
        ``sized`` object itself -- byte-identical, no field touched.
        """
        as_of = self._clock()
        limits = self._load_limits()
        checks: dict[str, str] = {}
        inputs: dict[str, Any] = {}
        warnings: list[str] = []

        try:
            self._check_flag_file(limits, "kill_file")
            checks["kill_file"] = "pass"
            self._check_flag_file(limits, "halt_file")
            checks["halt_file"] = "pass"

            for name in _CHECKS:
                cfg = limits["checks"][name]
                if not cfg["enabled"]:
                    checks[name] = "skipped-disabled"
                    warnings.append(f"{name} disabled by operator config")
                    continue
                if name in _NO_DATA_SOURCE:
                    raise RiskError(
                        f"{name} is enabled but has no data source in the L5 v1 "
                        "schema (no Greeks/marks/portfolio aggregates); fail closed. "
                        "Disable it or land a data source first."
                    )
                evaluator = getattr(self, f"_check_{name}")
                evaluator(sized, strategy_id=strategy_id, cfg=cfg, inputs=inputs)
                checks[name] = "pass"

            # Optional ladder checks (staged 2026-07-30): evaluated only when
            # present in the yaml so pre-ladder limits files keep today's
            # semantics; absence is recorded, never silently dropped.
            for name in _OPTIONAL_CHECKS:
                cfg = limits["checks"].get(name)
                if cfg is None:
                    checks[name] = "absent-not-staged"
                    warnings.append(f"{name} not staged in risk_limits.yaml (pre-ladder file)")
                    continue
                if not cfg["enabled"]:
                    checks[name] = "skipped-disabled"
                    warnings.append(f"{name} disabled by operator config")
                    continue
                if name in _OPTIONAL_NO_DATA_SOURCE:
                    raise RiskError(
                        f"{name} is enabled but has no data source: the L5 v1 schema "
                        "has no open-position max-loss surface to aggregate heat or "
                        "committed buying power from; fail closed. Disable it or "
                        "land a data source first."
                    )
                self._check_per_trade_max_loss(sized, cfg=cfg, limits=limits, inputs=inputs)
                checks[name] = "pass"
        except RiskRejected as rejected:
            self._log(
                "broker.risk.rejected",
                strategy_id=strategy_id,
                check=rejected.check,
                reason=rejected.reason,
            )
            raise

        decision = RiskDecision(
            as_of=as_of,
            approved_order=sized,
            checks=checks,
            inputs=inputs,
            warnings=warnings,
        )
        self._log(
            "broker.risk.approved",
            strategy_id=strategy_id,
            check_count=len(checks),
            leg_count=len(sized.legs),
            package_count=order_package_count(sized.legs),
        )
        return decision

    # -- kill / halt flag files ----------------------------------------------
    def _check_flag_file(self, limits: dict[str, Any], key: str) -> None:
        """File PRESENT -> reject. Null / relative / unstat-able -> RiskError.

        Tri-state, never two: only a clean ``FileNotFoundError`` counts as
        "absent". Any other stat failure (unsearchable parent, not-a-directory,
        symlink loop) is CANNOT-EVALUATE and fails closed -- a kill switch that
        cannot be read must never read as "off". Paths must be absolute after
        ``~``-expansion: a relative path resolves differently across worktrees
        and installs, silently detaching the operator's flag.
        """
        raw = limits[key]
        if raw is None:
            raise RiskError(
                f"risk_limits.yaml {key} is not configured (null); the operator "
                "must supply the path before any order can be approved (fail closed)"
            )
        if not isinstance(raw, str) or not raw.strip():
            raise RiskError(f"risk_limits.yaml {key} must be a non-empty path string")
        path = Path(raw).expanduser()
        if not path.is_absolute():
            raise RiskError(
                f"risk_limits.yaml {key} must be an absolute path (after ~ expansion), "
                f"got {raw!r} -- relative paths resolve differently across "
                "worktrees/installs (fail closed)"
            )
        try:
            path.stat()
            present = True
        except FileNotFoundError:
            present = False
        except OSError as exc:
            raise RiskError(
                f"cannot evaluate {key} at {path}: {exc} (fail closed -- an "
                "unreadable kill switch never reads as 'off')"
            ) from exc
        if present:
            raise RiskRejected(
                check=key,
                reason=f"{key.replace('_', ' ')} present at {path}",
                observed="present",
                limit="absent",
            )

    # -- per-check evaluators -------------------------------------------------
    def _check_position_limits(
        self,
        sized: OrderSpec,
        *,
        strategy_id: str,
        cfg: dict[str, Any],
        inputs: dict[str, Any],
    ) -> None:
        cap = self._require_int(cfg, "position_limits", "max_position_quantity")
        # Symbol space: positions-table symbols are assumed to share
        # OrderLeg.occ_symbol's space (OCC-21 / plain ticker); the adapter
        # writers own that normalization (LOCK-028 symbology). Known-debt flag
        # in the PR body until the reconciliation driver pins it.
        current = self._read_ledger("positions", lambda: self._ledger.positions(self._account_id))
        # Fold ALL account working orders at their directional bounds: without
        # this, sequential approvals against the same stale positions table
        # stack past the cap (each blind to the others' unfilled quantity).
        working = self._read_ledger(
            "open_orders", lambda: self._ledger.open_orders(self._account_id)
        )
        pending = pending_exposure(self._parse_working_spec(row) for row in working)
        inputs["max_position_quantity"] = cap
        inputs["working_orders_folded"] = len(working)
        breaches = position_limit_breaches(current, pending, sized.legs, max_position_quantity=cap)
        if breaches:
            first = breaches[0]
            raise RiskRejected(
                check="position_limits",
                reason=f"worst-case position for {first.scope} exceeds cap",
                observed=first.observed,
                limit=first.limit,
            )

    def _check_sleeve_cap(
        self,
        sized: OrderSpec,
        *,
        strategy_id: str,
        cfg: dict[str, Any],
        inputs: dict[str, Any],
    ) -> None:
        max_orders = self._require_int(cfg, "sleeve_cap", "max_open_orders_per_strategy")
        max_packages = self._require_int(cfg, "sleeve_cap", "max_package_quantity")
        working = self._read_ledger(
            "open_orders",
            lambda: self._ledger.open_orders(self._account_id, strategy_id),
        )
        inputs["strategy_working_orders"] = len(working)
        inputs["max_open_orders_per_strategy"] = max_orders
        if len(working) + 1 > max_orders:
            raise RiskRejected(
                check="sleeve_cap",
                reason=f"strategy {strategy_id} working-order count would exceed cap",
                observed=str(len(working) + 1),
                limit=str(max_orders),
            )
        packages = order_package_count(sized.legs)
        inputs["package_count"] = packages
        inputs["max_package_quantity"] = max_packages
        if packages > max_packages:
            raise RiskRejected(
                check="sleeve_cap",
                reason="order package count exceeds cap",
                observed=str(packages),
                limit=str(max_packages),
            )

    def _check_regulatory_limits(
        self,
        sized: OrderSpec,
        *,
        strategy_id: str,
        cfg: dict[str, Any],
        inputs: dict[str, Any],
    ) -> None:
        max_notional = self._require_decimal(cfg, "regulatory_limits", "max_order_notional")
        max_working = self._require_int(cfg, "regulatory_limits", "max_working_orders_account")
        notional = order_notional_estimate(sized.limit_price, sized.legs, is_option_leg=is_occ21)
        inputs["order_notional_estimate"] = str(notional)
        inputs["max_order_notional"] = str(max_notional)
        if notional > max_notional:
            raise RiskRejected(
                check="regulatory_limits",
                reason="order notional estimate exceeds cap",
                observed=str(notional),
                limit=str(max_notional),
            )
        working = self._read_ledger(
            "open_orders", lambda: self._ledger.open_orders(self._account_id)
        )
        inputs["account_working_orders"] = len(working)
        inputs["max_working_orders_account"] = max_working
        if len(working) + 1 > max_working:
            raise RiskRejected(
                check="regulatory_limits",
                reason="account working-order count would exceed cap",
                observed=str(len(working) + 1),
                limit=str(max_working),
            )

    def _check_per_trade_max_loss(
        self,
        sized: OrderSpec,
        *,
        cfg: dict[str, Any],
        limits: dict[str, Any],
        inputs: dict[str, Any],
    ) -> None:
        """BACKSTOP for the operator's per-trade max-loss ladder (D17 reject arm).

        L2 is the ENFORCING layer (the ladder is a package-count ceiling
        there); this check re-derives the same bound independently and rejects
        any order whose per-package max loss x package count exceeds the
        active rung's % of equity -- so a mis-wired or bypassed L2 can never
        route past the operator's pre-committed loss. Risk-reducing orders
        (every leg ``*_TO_CLOSE``) are exempt: the kill arm's exits route
        through this node and trapping the risk-reducing direction would be
        worse than the overweight (same doctrine as position_limits).
        Everything the check cannot POSITIVELY evaluate fails closed.
        """
        try:
            ladder = parse_ladder(limits)
        except SizingError as exc:
            raise RiskError(f"per_trade_max_loss: malformed ladder block: {exc}") from exc
        if ladder is None:
            raise RiskError(
                "per_trade_max_loss is enabled but risk_limits.yaml stages no "
                "per_trade_max_loss_ladder block (fail closed)"
            )
        if all(leg.action.endswith("_TO_CLOSE") for leg in sized.legs):
            inputs["per_trade_max_loss"] = "exempt-risk-reducing"
            return
        if self._mode is None:
            raise RiskError(
                "per_trade_max_loss is enabled but the risk node was given no "
                "paper/live mode -- the node cannot know the venue on its own "
                "and refuses to guess a ladder rung (fail closed)"
            )
        fill_count: int | None = None
        cumulative_net: Decimal | None = None
        if self._mode == "live":
            if self._live_fill_stats is None:
                raise RiskError(
                    "per_trade_max_loss live rung requires the read-only fills "
                    "counter and none was wired (fail closed)"
                )
            try:
                fill_count, cumulative_net = self._live_fill_stats()
            except Exception as exc:
                raise RiskError(f"live fills counter read failed: {exc} (fail closed)") from exc
        try:
            pct = resolve_cap_pct(
                ladder,
                self._mode,
                live_fill_count=fill_count,
                live_cumulative_net=cumulative_net,
            )
        except SizingError as exc:
            raise RiskError(f"per_trade_max_loss: {exc}") from exc
        if self._account_state is None:
            raise RiskError(
                "per_trade_max_loss is enabled but no account-state reader was "
                "wired; the cap is a % of equity and cannot be evaluated "
                "(fail closed)"
            )
        try:
            equity = self._account_state.snapshot().equity
        except Exception as exc:
            raise RiskError(f"per_trade_max_loss: equity read failed: {exc} (fail closed)") from exc
        if equity <= 0:
            raise RiskError(f"per_trade_max_loss needs positive equity, got {equity} (fail closed)")
        try:
            per_package = package_max_loss(sized)
        except SizingError as exc:
            raise RiskError(
                f"per_trade_max_loss cannot bound this structure: {exc} (fail closed)"
            ) from exc
        packages = order_package_count(sized.legs)
        total = per_package * Decimal(packages)
        cap = pct * equity
        inputs["per_trade_max_loss_mode"] = self._mode
        inputs["per_trade_max_loss_cap"] = str(cap)
        inputs["per_trade_max_loss_observed"] = str(total)
        if fill_count is not None:
            inputs["per_trade_max_loss_live_fills"] = fill_count
        if total > cap:
            raise RiskRejected(
                check="per_trade_max_loss",
                reason=f"order max loss exceeds the {self._mode} ladder rung ({pct} x equity)",
                observed=str(total),
                limit=str(cap),
            )

    # -- on-disk config -------------------------------------------------------
    def _load_limits(self) -> dict[str, Any]:
        """Parse + validate ``risk_limits.yaml``. Every defect is a RiskError."""
        path = (
            self._limits_path if self._limits_path.is_absolute() else _REPO_ROOT / self._limits_path
        )
        if not path.is_file():
            raise RiskError(f"risk_limits.yaml not found at {path}")
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise RiskError(f"risk_limits.yaml at {path} is not valid YAML") from exc
        if not isinstance(raw, dict):
            raise RiskError(f"risk_limits.yaml at {path} is not a mapping")
        if raw.get("schema_version") != _LIMITS_SCHEMA_VERSION:
            raise RiskError(
                "risk_limits.yaml schema_version mismatch: expected "
                f"{_LIMITS_SCHEMA_VERSION}, got {raw.get('schema_version')!r}"
            )
        for key in ("kill_file", "halt_file"):
            if key not in raw:
                raise RiskError(f"risk_limits.yaml missing required '{key}:' key")
            # H1 (machine portability, PROGRESS addendum 55): a ``repo:``-
            # prefixed value resolves against the CODE's repo root AT LOAD
            # TIME, so one committed config yields the correct machine-local
            # absolute path on every checkout (laptop, mini, any future host).
            # The checker's absolute-only doctrine below is untouched — it
            # receives an absolute path; bare relative values keep failing
            # closed. Corner disclosed at review: a broker process running
            # FROM a worktree would resolve to THAT worktree's flags; no
            # broker path legitimately runs from a worktree (launchd runs the
            # main checkout; the mini runs its clone).
            value = raw[key]
            if isinstance(value, str) and value.startswith("repo:"):
                remainder = value.removeprefix("repo:")
                # Review fix (2026-08-09, executed repro): every malformed
                # remainder must fail CLOSED at load. The leading-slash case
                # is the killer — pathlib's absolute-operand-wins join
                # silently DISCARDS the repo root ('repo:/x' -> '/x', a
                # SIP-sealed path that can never exist -> 'flag absent' ->
                # approve forever): the exact detachment class this feature
                # exists to eliminate. '~' is never expanded after a join;
                # whitespace survives it; '..' escapes the repo.
                if (
                    not remainder
                    or remainder != remainder.strip()
                    or remainder.startswith(("/", "~"))
                    or ".." in Path(remainder).parts
                ):
                    raise RiskError(
                        f"risk_limits.yaml {key} has a malformed 'repo:' remainder "
                        f"{remainder!r}: it must be a plain repo-relative path — "
                        "non-empty, no leading '/' or '~', no whitespace edges, "
                        "no '..' segments (a malformed kill-switch path must "
                        "never resolve somewhere that reads as 'flag absent')"
                    )
                raw[key] = str(_REPO_ROOT / remainder)
        checks = raw.get("checks")
        if not isinstance(checks, dict):
            raise RiskError("risk_limits.yaml missing required 'checks:' mapping")
        unknown = sorted(set(checks) - set(_CHECKS) - set(_OPTIONAL_CHECKS))
        if unknown:
            raise RiskError(
                f"risk_limits.yaml has unknown check(s) {unknown} -- a typo'd check "
                "name would otherwise silently never run (fail closed)"
            )
        for name in _CHECKS:
            block = checks.get(name)
            if not isinstance(block, dict):
                raise RiskError(f"risk_limits.yaml checks.{name} must be a mapping")
            if not isinstance(block.get("enabled"), bool):
                raise RiskError(f"risk_limits.yaml checks.{name}.enabled must be a boolean")
        # Optional (ladder-era) checks: may be absent from pre-ladder files,
        # but a PRESENT block must be well-formed.
        for name in _OPTIONAL_CHECKS:
            block = checks.get(name)
            if block is None:
                continue
            if not isinstance(block, dict):
                raise RiskError(f"risk_limits.yaml checks.{name} must be a mapping")
            if not isinstance(block.get("enabled"), bool):
                raise RiskError(f"risk_limits.yaml checks.{name}.enabled must be a boolean")
        return raw

    # -- helpers --------------------------------------------------------------
    @staticmethod
    def _require_int(cfg: dict[str, Any], check: str, key: str) -> int:
        value = cfg.get(key)
        if value is None:
            raise RiskError(
                f"risk_limits.yaml checks.{check}.{key} is not configured (null); "
                "the operator must supply it (fail closed)"
            )
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise RiskError(f"risk_limits.yaml checks.{check}.{key} must be a positive integer")
        return value

    @staticmethod
    def _require_decimal(cfg: dict[str, Any], check: str, key: str) -> Decimal:
        value = cfg.get(key)
        if value is None:
            raise RiskError(
                f"risk_limits.yaml checks.{check}.{key} is not configured (null); "
                "the operator must supply it (fail closed)"
            )
        try:
            result = Decimal(str(value))
        except (ArithmeticError, ValueError) as exc:
            raise RiskError(
                f"risk_limits.yaml checks.{check}.{key} is not a valid decimal: {value!r}"
            ) from exc
        if not result.is_finite() or result <= 0:
            raise RiskError(
                f"risk_limits.yaml checks.{check}.{key} must be a finite positive number"
            )
        return result

    @staticmethod
    def _parse_working_spec(row: dict[str, Any]) -> OrderSpec:
        """``spec_json`` of a working-order row -> ``OrderSpec``; defects fail closed."""
        raw = row.get("spec_json")
        if not isinstance(raw, str):
            raise RiskError(
                "L5 working-order row is missing spec_json; cannot bound pending "
                "exposure (fail closed)"
            )
        try:
            return OrderSpec.model_validate_json(raw)
        except Exception as exc:
            raise RiskError(f"L5 working-order spec_json failed to parse: {exc}") from exc

    def _read_ledger(self, what: str, read: Callable[[], Any]) -> Any:
        """Wrap any ledger read failure as RiskError (fail closed, never pass)."""
        try:
            return read()
        except Exception as exc:
            raise RiskError(f"L5 ledger read failed ({what}): {exc}") from exc

    # -- activity log ----------------------------------------------------------
    def _log(self, event: str, *, strategy_id: str, **fields: Any) -> None:
        # Counts and check names only -- no notional dollar amounts in the
        # durable ledger (the figures live in RiskDecision.inputs).
        log_activity(
            event,
            domain=_DOMAIN,
            env=_ENV,
            actor=_ACTOR,
            correlation_id=strategy_id,
            activity_root=self._activity_root,
            strategy_id=strategy_id,
            **fields,
        )
