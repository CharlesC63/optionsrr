"""L2 Sizing node -- unsized ``OrderSpec`` -> sized ``OrderSpec`` (LOCK-029 §A3).

L2 is the second node of the runtime trading ladder. It takes the unsized
``OrderSpec`` produced by L1 (legs present, ``OrderLeg.quantity`` a placeholder),
applies the strategy's sizing rule against a read-only account snapshot, and
returns a ``SizingResult`` wrapping a sized ``OrderSpec`` whose only changed
field is each ``OrderLeg.quantity``. Its output is the input to L3 Risk.

Deterministic forever (LOCK-040 D2 row 1): pure Python + stdlib + pydantic +
yaml, on-disk inputs only. No LLM call, no network, no randomness, no wall-clock
read outside the injected ``clock``. Given the same ``(unsized, strategy_id,
rule, params)`` and the same account snapshot / edge stats / defaults on disk,
``size`` returns a byte-identical ``SizingResult``.

Three canonical rules ship in v1 (``HypothesisSpec.params.sizing_rule``):

* ``fixed_contracts`` -- every leg gets ``params['contracts']`` packages.
* ``fixed_notional``  -- size to ``params['target_notional']`` dollars (equity
  path uses ``params['spot_price']``; options path uses ``abs(limit_price)*100``).
* ``kelly_capped``    -- ``fraction = min(mean/var, kelly_cap)`` against current
  equity as a per-trade RISK budget, sized on the MAX-LOSS basis: packages =
  ``budget // package_max_loss`` (``max_loss.package_max_loss``), never premium
  notional -- the premium basis understated credit-spread risk by width/credit
  (the defect named in the risk_limits.yaml header NOTE, closed 2026-07-30).
  ``mean``/``var`` are read from the strategy's pre-registered
  ``edge_stats.json``; a missing file is a :class:`SizingError`, never a silent
  default. The cap defaults to one-quarter Kelly (Lopez de Prado, AFML §10.3).

When constructed with ``limits_path`` (the paper-cycle driver wires the
operator's ``risk_limits.yaml``), the operator's per-trade max-loss ladder is
applied AFTER the rule sizes, as a CEILING on package count: ladder-% x
snapshot equity, the % resolved by explicit paper/live ``mode`` (the node has
no venue knowledge of its own -- a staged ladder with no mode fails closed,
and the live rung additionally requires a read-only fills counter). The
``fixed_contracts`` / ``fixed_notional`` rule maths are untouched (canary
invariant); the ceiling only ever clamps DOWN or fails closed.

Out of scope for v1 (named so reviewers don't ask): vol-targeting,
drawdown-throttled sizing, gamma-budgeting -- each its own future PR/sub-LOCK.

The ``limit_price`` sign convention (LOCK-028: negative=debit, positive=credit)
is preserved exactly -- ``limit_price`` is copied through untouched; only
``OrderLeg.quantity`` changes.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal, cast

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel, ConfigDict, Field

from optionsr.agents.broker.account_state import AccountSnapshot, AccountStateReader
from optionsr.agents.broker.errors import SizingError
from optionsr.agents.broker.max_loss import (
    LadderConfig,
    LadderMode,
    package_max_loss,
    parse_ladder,
    resolve_cap_pct,
)
from optionsr.agents.broker.sizing_rules import (
    SizingOutcome,
    apply_kelly_cap,
    kelly_fraction,
    size_fixed_contracts,
    size_fixed_notional,
)
from optionsr.agents.broker.symbology import is_occ21
from optionsr.contracts import OrderLeg, OrderSpec
from optionsr.lib.activity_log import log_activity

__all__ = ["SizingNode", "SizingResult"]

SizingRule = Literal["fixed_contracts", "fixed_notional", "kelly_capped"]
_RULES: frozenset[str] = frozenset({"fixed_contracts", "fixed_notional", "kelly_capped"})

_ACTOR = "sizing_node"
_DOMAIN = "broker"
_ENV = "deterministic"

_DEFAULT_KELLY_CAP = Decimal("0.25")  # one-quarter Kelly (AFML §10.3)

# sizing.py -> broker -> agents -> optionsr -> src -> <repo root>
_REPO_ROOT = Path(__file__).resolve().parents[4]
# Pre-registered edge stats live alongside each strategy. The handoff names the
# canonical location ``agents/strategies/<id>/edge_stats.json``; strategies
# currently live at ``src/optionsr/strategies/<id>/``, so the default resolves
# there. The root is injectable, so the path moves without a code change when
# the canonical relocation lands.
_DEFAULT_EDGE_STATS_ROOT = _REPO_ROOT / "src" / "optionsr" / "strategies"
_DEFAULT_RULES_PATH = Path("config/runtime/sizing_defaults.yaml")


class SizingResult(BaseModel):
    """Immutable record of one sizing decision (LOCK-029 §A3).

    ``inputs`` echoes the rule-specific figures used (target notional, applied
    Kelly fraction, prices) for audit; it carries no credential material.
    ``warnings`` surfaces non-fatal notes (e.g. a floor-to-one).
    """

    model_config = ConfigDict(frozen=True)

    as_of: datetime
    sized_order: OrderSpec
    rule: SizingRule
    inputs: dict[str, Any]
    warnings: list[str] = Field(default_factory=list)


class SizingNode:
    """Deterministic sizing node: unsized ``OrderSpec`` -> sized ``OrderSpec``."""

    def __init__(
        self,
        *,
        account_state_reader: AccountStateReader,
        rules_path: Path = _DEFAULT_RULES_PATH,
        edge_stats_root: Path = _DEFAULT_EDGE_STATS_ROOT,
        limits_path: Path | None = None,
        mode: LadderMode | None = None,
        live_fill_stats: Callable[[], tuple[int, Decimal]] | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        activity_root: Path | None = None,
    ) -> None:
        # limits_path wires the operator's per-trade max-loss ladder
        # (risk_limits.yaml ``per_trade_max_loss_ladder``) as a post-rule
        # package-count ceiling; None (the default) leaves the rules exactly
        # as shipped. ``mode`` is the explicit paper/live rung selector -- the
        # node cannot infer the venue (AccountSnapshot carries none), so a
        # staged ladder with mode=None fails closed. ``live_fill_stats`` is
        # the READ-ONLY (fill_count, cumulative_net) counter the live rung's
        # 50-fill escalation requires; it is never consulted in paper mode.
        self._reader = account_state_reader
        self._rules_path = rules_path
        self._edge_stats_root = edge_stats_root
        self._limits_path = limits_path
        self._mode = mode
        self._live_fill_stats = live_fill_stats
        self._clock = clock
        self._activity_root = activity_root

    # -- public API ---------------------------------------------------------
    def size(
        self,
        unsized: OrderSpec,
        *,
        strategy_id: str,
        rule: str,
        params: dict[str, Any],
    ) -> SizingResult:
        """Apply ``rule`` to ``unsized`` and return a sized ``SizingResult``.

        Raises :class:`SizingError` for an unknown rule, missing/invalid params,
        a missing ``edge_stats.json`` (``kelly_capped``), or any math-domain
        violation. Never silently substitutes a default size.
        """
        if rule not in _RULES:
            raise SizingError(f"unknown sizing rule: {rule!r}")

        as_of = self._clock()
        snapshot = self._reader.snapshot()
        # v1: OrderLeg has no ratio field; treat every leg as ratio 1. When a
        # LOCK-028 contract bump adds OrderLeg.ratio, read it here instead.
        ratios = tuple(1 for _ in unsized.legs)
        is_option = any(is_occ21(leg.occ_symbol) for leg in unsized.legs)

        if rule == "fixed_contracts":
            outcome, inputs = self._fixed_contracts(ratios, params)
        elif rule == "fixed_notional":
            outcome, inputs = self._fixed_notional(ratios, unsized, is_option, params)
        else:  # kelly_capped
            outcome, inputs = self._kelly_capped(ratios, unsized, params, snapshot, strategy_id)

        # Operator per-trade max-loss ladder: a post-rule CEILING, wired only
        # when the caller supplies limits_path (the paper-cycle driver does).
        if self._limits_path is not None:
            outcome, ladder_inputs = self._apply_ladder_cap(unsized, ratios, outcome, snapshot)
            inputs["ladder"] = ladder_inputs

        sized_order = self._rebuild(unsized, outcome.quantities)
        result = SizingResult(
            as_of=as_of,
            sized_order=sized_order,
            rule=cast(SizingRule, rule),
            inputs=inputs,
            warnings=list(outcome.warnings),
        )
        self._log_applied(
            strategy_id=strategy_id,
            rule=rule,
            package_count=outcome.package_count,
            leg_count=len(sized_order.legs),
        )
        return result

    # -- per-rule orchestration --------------------------------------------
    def _fixed_contracts(
        self, ratios: tuple[int, ...], params: dict[str, Any]
    ) -> tuple[SizingOutcome, dict[str, Any]]:
        contracts = _to_int(params, "contracts", requirer="fixed_contracts")
        outcome = size_fixed_contracts(ratios, contracts=contracts)
        return outcome, {"contracts": contracts}

    def _fixed_notional(
        self,
        ratios: tuple[int, ...],
        unsized: OrderSpec,
        is_option: bool,
        params: dict[str, Any],
    ) -> tuple[SizingOutcome, dict[str, Any]]:
        target = _require_decimal(params, "target_notional")
        spot = _optional_decimal(params, "spot_price")
        outcome = size_fixed_notional(
            ratios,
            target_notional=target,
            is_option=is_option,
            limit_price=unsized.limit_price,
            spot_price=spot,
        )
        inputs: dict[str, Any] = {"target_notional": target, "is_option": is_option}
        if is_option:
            inputs["limit_price"] = unsized.limit_price
        else:
            inputs["spot_price"] = spot
        return outcome, inputs

    def _kelly_capped(
        self,
        ratios: tuple[int, ...],
        unsized: OrderSpec,
        params: dict[str, Any],
        snapshot: AccountSnapshot,
        strategy_id: str,
    ) -> tuple[SizingOutcome, dict[str, Any]]:
        """Kelly sizing on the MAX-LOSS basis (risk_limits.yaml header NOTE).

        ``fraction x equity`` is a per-trade RISK budget, so it divides by the
        package's max loss, not its premium notional. The premium basis
        understated defined-risk credit spreads by width/credit (a $2.00
        credit on a $100-wide vertical risks $9,800/package, not $200 -- a
        49x understatement); structures :func:`package_max_loss` cannot bound
        (equity legs, net-short packages) now fail loud instead of sizing on
        a fictional exposure. The floor-to-one-with-warning behaviour mirrors
        ``size_fixed_notional`` (the ladder ceiling, when wired, still bounds
        the floored package).
        """
        mean, var = self._load_edge_stats(strategy_id)
        raw = kelly_fraction(mean, var)
        try:
            cap = float(params["kelly_cap"]) if "kelly_cap" in params else float(self._kelly_cap())
        except (TypeError, ValueError) as exc:
            raise SizingError(
                f"params['kelly_cap'] is not a number: {params.get('kelly_cap')!r}"
            ) from exc
        applied = apply_kelly_cap(raw, cap)
        budget = Decimal(str(applied)) * snapshot.equity
        if budget <= 0:
            raise SizingError(f"kelly_capped requires a positive risk budget, got {budget}")
        per_package = package_max_loss(unsized)
        base = int(budget // per_package)
        warnings: list[str] = []
        if base == 0:
            base = 1
            warnings.append(
                "kelly_capped: risk budget below one package's max loss; floored "
                "base count to 1 to avoid dropping the order"
            )
        outcome = SizingOutcome(
            quantities=tuple(base * r for r in ratios),
            package_count=base,
            warnings=tuple(warnings),
        )
        inputs: dict[str, Any] = {
            "kelly_fraction": raw,
            "kelly_cap": cap,
            "applied_fraction": applied,
            "equity": snapshot.equity,
            "target_notional": budget,  # the risk budget (max-loss basis)
            "basis": "max_loss_per_package",
            "package_max_loss": per_package,
        }
        return outcome, inputs

    # -- operator per-trade max-loss ladder (risk_limits.yaml) ---------------
    def _apply_ladder_cap(
        self,
        unsized: OrderSpec,
        ratios: tuple[int, ...],
        outcome: SizingOutcome,
        snapshot: AccountSnapshot,
    ) -> tuple[SizingOutcome, dict[str, Any]]:
        """Clamp package count to the operator's per-trade max-loss cap.

        The cap is ladder-% x snapshot equity, the % resolved by explicit
        paper/live mode (paper runs the full profile from day one; the live
        rung escalates only on the read-only fills counter's evidence). A
        limits file staging no ladder block is a pre-ladder config: no ceiling
        exists there, exactly as before the block shipped. Every ambiguity
        with a staged ladder fails closed: no mode, a live rung without a
        counter, an unboundable structure, non-positive equity, or a single
        package whose max loss already exceeds the cap. Risk-reducing orders
        (every leg ``*_TO_CLOSE``) are exempt -- capping the exit direction
        would trap positions (cf. the risk_rules worst-case doctrine).
        """
        ladder = self._load_ladder()
        if ladder is None:
            return outcome, {"status": "absent-not-staged"}
        if all(leg.action.endswith("_TO_CLOSE") for leg in unsized.legs):
            return outcome, {"status": "exempt-risk-reducing"}
        if self._mode is None:
            raise SizingError(
                "per_trade_max_loss_ladder is staged but the sizing node was "
                "given no paper/live mode; the node cannot know the venue on "
                "its own and refuses to guess a rung (fail closed)"
            )
        fill_count: int | None = None
        cumulative_net: Decimal | None = None
        if self._mode == "live":
            if self._live_fill_stats is None:
                raise SizingError(
                    "live ladder rung requires the read-only fills counter and "
                    "none was wired (fail closed)"
                )
            try:
                fill_count, cumulative_net = self._live_fill_stats()
            except Exception as exc:
                raise SizingError(f"live fills counter read failed: {exc} (fail closed)") from exc
        pct = resolve_cap_pct(
            ladder,
            self._mode,
            live_fill_count=fill_count,
            live_cumulative_net=cumulative_net,
        )
        if snapshot.equity <= 0:
            raise SizingError(
                f"ladder cap needs positive equity, got {snapshot.equity} (fail closed)"
            )
        cap_dollars = pct * snapshot.equity
        per_package = package_max_loss(unsized)
        ceiling = int(cap_dollars // per_package)
        if ceiling < 1:
            raise SizingError(
                f"one package's max loss {per_package} exceeds the per-trade "
                f"ladder cap {cap_dollars} ({pct} x equity {snapshot.equity}); "
                "cannot size this order within the operator's pre-committed loss"
            )
        ladder_inputs: dict[str, Any] = {
            "status": "applied",
            "mode": self._mode,
            "cap_pct": pct,
            "cap_dollars": cap_dollars,
            "package_max_loss": per_package,
            "package_ceiling": ceiling,
        }
        if fill_count is not None:
            ladder_inputs["live_fill_count"] = fill_count
            ladder_inputs["live_cumulative_net"] = cumulative_net
        if outcome.package_count <= ceiling:
            return outcome, ladder_inputs
        clamped = SizingOutcome(
            quantities=tuple(ceiling * r for r in ratios),
            package_count=ceiling,
            warnings=(
                *outcome.warnings,
                "per-trade max-loss ladder clamped package count "
                f"{outcome.package_count} -> {ceiling}",
            ),
        )
        return clamped, ladder_inputs

    def _load_ladder(self) -> LadderConfig | None:
        """Load + parse the ladder block; wired-but-unreadable fails closed."""
        assert self._limits_path is not None  # guarded by the caller
        path = (
            self._limits_path if self._limits_path.is_absolute() else _REPO_ROOT / self._limits_path
        )
        if not path.is_file():
            raise SizingError(f"risk_limits.yaml not found at {path} (ladder wired; fail closed)")
        try:
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise SizingError(f"risk_limits.yaml at {path} is not valid YAML") from exc
        if not isinstance(doc, dict):
            raise SizingError(f"risk_limits.yaml at {path} is not a mapping")
        return parse_ladder(doc)

    # -- on-disk inputs -----------------------------------------------------
    def _load_edge_stats(self, strategy_id: str) -> tuple[float, float]:
        path = self._edge_stats_root / strategy_id / "edge_stats.json"
        if not path.is_file():
            raise SizingError("edge_stats.json required for kelly_capped sizing")
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SizingError(f"edge_stats.json is not valid JSON: {path}") from exc
        if not isinstance(doc, dict) or "mean" not in doc or "var" not in doc:
            raise SizingError("edge_stats.json must be an object with 'mean' and 'var'")
        try:
            return float(doc["mean"]), float(doc["var"])
        except (TypeError, ValueError) as exc:
            raise SizingError("edge_stats.json 'mean'/'var' must be numeric") from exc

    def _kelly_cap(self) -> Decimal:
        path = self._rules_path if self._rules_path.is_absolute() else _REPO_ROOT / self._rules_path
        if not path.is_file():
            return _DEFAULT_KELLY_CAP
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        kelly = doc.get("kelly_capped") or {}
        raw = kelly.get("kelly_cap")
        if raw is None:
            return _DEFAULT_KELLY_CAP
        try:
            return Decimal(str(raw))
        except (ArithmeticError, ValueError) as exc:
            raise SizingError(
                f"sizing_defaults.yaml kelly_cap is not a valid decimal: {raw!r}"
            ) from exc

    # -- order rebuild ------------------------------------------------------
    @staticmethod
    def _rebuild(unsized: OrderSpec, quantities: tuple[int, ...]) -> OrderSpec:
        """Return a copy of ``unsized`` with only ``OrderLeg.quantity`` filled in.

        Legs are rebuilt through ``OrderLeg(...)`` so the ``quantity > 0``
        invariant is re-validated; ``model_copy`` carries ``order_type``,
        ``time_in_force`` and ``limit_price`` (sign and magnitude) through
        untouched.
        """
        sized_legs = [
            OrderLeg(occ_symbol=leg.occ_symbol, action=leg.action, quantity=qty)
            for leg, qty in zip(unsized.legs, quantities, strict=True)
        ]
        return unsized.model_copy(update={"legs": sized_legs})

    # -- activity log -------------------------------------------------------
    def _log_applied(
        self, *, strategy_id: str, rule: str, package_count: int, leg_count: int
    ) -> None:
        # Counts only -- no notional dollar amount in the durable ledger
        # (regulated-logging posture: the size figures live in SizingResult.inputs).
        log_activity(
            "broker.sizing.applied",
            domain=_DOMAIN,
            env=_ENV,
            actor=_ACTOR,
            correlation_id=strategy_id,
            activity_root=self._activity_root,
            strategy_id=strategy_id,
            rule=rule,
            package_count=package_count,
            leg_count=leg_count,
        )


def _require_decimal(params: dict[str, Any], key: str) -> Decimal:
    if key not in params:
        raise SizingError(f"fixed_notional requires params['{key}']")
    return _to_decimal(params[key], key)


def _optional_decimal(params: dict[str, Any], key: str) -> Decimal | None:
    if key not in params or params[key] is None:
        return None
    return _to_decimal(params[key], key)


def _to_decimal(value: Any, key: str) -> Decimal:
    # Route through str() so a float param never carries a binary artifact into
    # the Decimal notional math.
    try:
        result = Decimal(str(value))
    except (ArithmeticError, ValueError) as exc:
        raise SizingError(f"params['{key}'] is not a valid decimal: {value!r}") from exc
    # Decimal(str(...)) happily builds Infinity/NaN from float('inf')/float('nan');
    # those slip past the >0/<=0 guards and detonate as a raw OverflowError /
    # InvalidOperation downstream. Reject them here so a malformed numeric param
    # stays inside the SizingError contract.
    if not result.is_finite():
        raise SizingError(f"params['{key}'] must be a finite number, got {value!r}")
    return result


def _to_int(params: dict[str, Any], key: str, *, requirer: str) -> int:
    if key not in params:
        raise SizingError(f"{requirer} requires params['{key}']")
    try:
        return int(params[key])
    except (TypeError, ValueError) as exc:
        raise SizingError(f"params['{key}'] is not an integer: {params[key]!r}") from exc
