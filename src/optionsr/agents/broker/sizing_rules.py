"""Pure sizing-rule math for the L2 Sizing node (LOCK-029 amendment-1 §A3).

Each function here is a **pure** deterministic transform: no I/O, no logging, no
clock, no randomness. The orchestration (loading the account snapshot, the
pre-registered edge stats and the per-rule defaults, building the sized
``OrderSpec`` and emitting the activity event) lives in
:mod:`optionsr.agents.broker.sizing`; this module is just the arithmetic so it
can be unit-tested in isolation and reused by ``kelly_capped`` (which reduces to
``fixed_notional`` once the target notional is known).

Money is ``Decimal`` end-to-end (equity, cash, limit/spot prices, target
notional). Contract/share counts and per-leg ratios are ``int``. The only place
``float`` appears is the Kelly fraction itself (``mean / var`` and the cap
compare), and it is converted back to ``Decimal`` via ``str()`` before it ever
multiplies money, so no binary-float artifact reaches the notional math.

Sign convention (LOCK-028): ``OrderSpec.limit_price`` is negative for a debit
and positive for a credit. Sizing reads only ``abs(limit_price)`` (the per-
package cash magnitude) and never mutates the price -- buying N packages of a
debit spread costs N x |limit_price| x 100, but the limit_price field is
unchanged.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from optionsr.agents.broker.errors import SizingError

__all__ = [
    "SizingOutcome",
    "apply_kelly_cap",
    "kelly_fraction",
    "size_fixed_contracts",
    "size_fixed_notional",
]

# An equity-options package is 100 shares of deliverable per contract; the cash
# cost of one package at a given net price is ``abs(limit_price) * 100``.
_CONTRACT_MULTIPLIER = Decimal(100)


@dataclass(frozen=True)
class SizingOutcome:
    """Result of a pure sizing computation, aligned to the order's legs.

    ``quantities`` is one strictly-positive contract/share count per leg, in leg
    order. ``package_count`` is the base unit count the per-leg quantities are
    derived from (packages for options, shares for equities, the contract count
    for ``fixed_contracts``); it is the only size figure echoed to the activity
    log. ``warnings`` carries non-fatal notes (e.g. a floor-to-one).
    """

    quantities: tuple[int, ...]
    package_count: int
    warnings: tuple[str, ...]


def _ratios_or_raise(ratios: Sequence[int]) -> tuple[int, ...]:
    """Validate per-leg ratios: at least one leg, every ratio strictly positive.

    Today ``OrderLeg`` has no ``ratio`` field so the node passes ``1`` per leg;
    keeping the check here makes the function honest once ratio-based sizing for
    asymmetric spreads lands (a LOCK-028 contract bump, out of scope for v1).
    """
    out = tuple(int(r) for r in ratios)
    if not out:
        raise SizingError("sizing requires at least one leg")
    if any(r <= 0 for r in out):
        raise SizingError("per-leg ratio must be strictly positive")
    return out


def size_fixed_contracts(ratios: Sequence[int], *, contracts: int) -> SizingOutcome:
    """``fixed_contracts``: every leg gets ``contracts`` packages (x its ratio).

    Used for sanity strategies and as the trivial default. Rejects a non-positive
    contract count outright (never silently clamps to a default size).
    """
    legs = _ratios_or_raise(ratios)
    if contracts <= 0:
        raise SizingError(f"fixed_contracts requires contracts > 0, got {contracts}")
    quantities = tuple(contracts * r for r in legs)
    return SizingOutcome(quantities=quantities, package_count=contracts, warnings=())


def size_fixed_notional(
    ratios: Sequence[int],
    *,
    target_notional: Decimal,
    is_option: bool,
    limit_price: Decimal | None,
    spot_price: Decimal | None,
) -> SizingOutcome:
    """``fixed_notional``: size to a dollar exposure ``target_notional``.

    Options path (``is_option``): one package costs ``abs(limit_price) * 100``;
    ``package_count = floor(target_notional / package_cost)``.

    Equity path: ``share_count = floor(target_notional / spot_price)``.

    In both branches a floor of zero with a positive target floors the base
    count to one (with a warning) rather than silently dropping the order to an
    invalid zero-quantity leg. A non-positive target, or a non-positive /
    missing price, is a :class:`SizingError` -- never a silent default.
    """
    legs = _ratios_or_raise(ratios)
    if target_notional <= 0:
        raise SizingError(f"fixed_notional requires target_notional > 0, got {target_notional}")

    warnings: list[str] = []
    if is_option:
        if limit_price is None:
            raise SizingError("fixed_notional option sizing requires the order's limit_price")
        package_cost = abs(limit_price) * _CONTRACT_MULTIPLIER
        if package_cost <= 0:
            raise SizingError("limit_price must be non-zero for notional sizing")
        base = int(target_notional // package_cost)
    else:
        if spot_price is None:
            raise SizingError("fixed_notional equity sizing requires params['spot_price']")
        if spot_price <= 0:
            raise SizingError(f"spot_price must be positive, got {spot_price}")
        base = int(target_notional // spot_price)

    if base == 0:
        base = 1
        warnings.append(
            "fixed_notional: target notional too small for one unit at the given "
            "price; floored base count to 1 to avoid dropping the order"
        )

    quantities = tuple(base * r for r in legs)
    return SizingOutcome(quantities=quantities, package_count=base, warnings=tuple(warnings))


def kelly_fraction(mean: float, var: float) -> float:
    """Optimal Kelly fraction for a per-trade edge: ``mean / var`` (AFML §10.3).

    ``mean``/``var`` come from the strategy's pre-registered ``edge_stats.json``.
    A non-positive variance is degenerate (an edge with no dispersion) and is
    rejected rather than producing an infinity or a divide-by-zero.
    """
    if var <= 0:
        raise SizingError(f"edge_stats var must be positive, got {var}")
    return mean / var


def apply_kelly_cap(fraction: float, cap: float) -> float:
    """Clamp a Kelly fraction to the conservative hard cap: ``min(fraction, cap)``.

    The cap (default one-quarter Kelly, ``sizing_defaults.yaml``) is a *ceiling*,
    never a floor: a negative-edge fraction stays negative and the downstream
    ``target_notional <= 0`` guard turns it into a :class:`SizingError`, because
    sizing a negative-edge strategy is a defect, not a zero-size no-op.
    """
    if cap <= 0:
        raise SizingError(f"kelly_cap must be positive, got {cap}")
    return min(fraction, cap)
