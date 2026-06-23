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
  equity, then the ``fixed_notional`` math. ``mean``/``var`` are read from the
  strategy's pre-registered ``edge_stats.json``; a missing file is a
  :class:`SizingError`, never a silent default. The cap defaults to one-quarter
  Kelly (Lopez de Prado, AFML §10.3).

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
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        activity_root: Path | None = None,
    ) -> None:
        self._reader = account_state_reader
        self._rules_path = rules_path
        self._edge_stats_root = edge_stats_root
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
            outcome, inputs = self._kelly_capped(
                ratios, unsized, is_option, params, snapshot, strategy_id
            )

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
        is_option: bool,
        params: dict[str, Any],
        snapshot: AccountSnapshot,
        strategy_id: str,
    ) -> tuple[SizingOutcome, dict[str, Any]]:
        mean, var = self._load_edge_stats(strategy_id)
        raw = kelly_fraction(mean, var)
        try:
            cap = float(params["kelly_cap"]) if "kelly_cap" in params else float(self._kelly_cap())
        except (TypeError, ValueError) as exc:
            raise SizingError(
                f"params['kelly_cap'] is not a number: {params.get('kelly_cap')!r}"
            ) from exc
        applied = apply_kelly_cap(raw, cap)
        target = Decimal(str(applied)) * snapshot.equity
        spot = _optional_decimal(params, "spot_price")
        outcome = size_fixed_notional(
            ratios,
            target_notional=target,
            is_option=is_option,
            limit_price=unsized.limit_price,
            spot_price=spot,
        )
        inputs: dict[str, Any] = {
            "kelly_fraction": raw,
            "kelly_cap": cap,
            "applied_fraction": applied,
            "equity": snapshot.equity,
            "target_notional": target,
            "is_option": is_option,
        }
        if is_option:
            inputs["limit_price"] = unsized.limit_price
        else:
            inputs["spot_price"] = spot
        return outcome, inputs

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
