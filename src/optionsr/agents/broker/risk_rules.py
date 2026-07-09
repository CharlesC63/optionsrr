"""Pure pre-trade risk-check math for the L3 Risk node (LOCK-029 amd-1 §A3, D17).

These exercise no node, no I/O, no clock -- the mirror of ``sizing_rules.py``.
Every function is a total, deterministic mapping from explicit inputs to a
verdict payload; orchestration (config loading, ledger reads, raising) lives in
``risk.py``. The math is the contract.

Position exposure is checked WORST-CASE: the order under review is assumed to
fill in full (we are approving it), and any subset of already-working orders
may fill, so the reachable extremes per symbol are ``current + pending_buys``
and ``current + pending_sells`` shifted by this order's delta. An order only
breaches when it WORSENS the worst case beyond the cap -- an order that
reduces (or leaves unchanged) an already-over-cap exposure is never blocked,
because the kill arm's exits route through this same check and trapping the
risk-reducing direction would be worse than the overweight.

Notional estimation is deliberately conservative and order-local: LOCK-028's
``limit_price`` is the net price per package (negative = debit, positive =
credit), v1 legs are ratio-1 (see ``sizing.py``), so package count = the largest
leg quantity and the options multiplier applies when any leg is an OCC-21
symbol. No mark, Greek, or portfolio data exists in the L5 v1 schema; checks
requiring those stay out of this module until a data source lands.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from optionsr.contracts import OrderLeg, OrderSpec

__all__ = [
    "Breach",
    "order_deltas",
    "order_notional_estimate",
    "order_package_count",
    "pending_exposure",
    "position_limit_breaches",
    "resulting_positions",
]

_OPTION_MULTIPLIER = Decimal(100)


@dataclass(frozen=True, slots=True)
class Breach:
    """One limit breach: which scope tripped, what was observed, what the cap is."""

    scope: str
    observed: str
    limit: str


def order_deltas(legs: Iterable[OrderLeg]) -> dict[str, Decimal]:
    """Net signed quantity delta per symbol contributed by one order's legs.

    ``BUY_*`` actions add ``quantity``; ``SELL_*`` actions subtract -- matching
    the L5 ledger's signed-quantity convention. Legs of one order net together
    because an order's legs fill as a package.
    """
    out: dict[str, Decimal] = {}
    for leg in legs:
        delta = Decimal(leg.quantity)
        if leg.action.startswith("SELL"):
            delta = -delta
        out[leg.occ_symbol] = out.get(leg.occ_symbol, Decimal(0)) + delta
    return out


def resulting_positions(
    current: Mapping[str, Decimal], legs: Iterable[OrderLeg]
) -> dict[str, Decimal]:
    """Signed post-fill quantities per symbol if every leg filled completely.

    Symbols the order does not touch pass through unchanged.
    """
    out: dict[str, Decimal] = dict(current)
    for symbol, delta in order_deltas(legs).items():
        out[symbol] = out.get(symbol, Decimal(0)) + delta
    return out


def pending_exposure(
    working: Iterable[OrderSpec],
) -> dict[str, tuple[Decimal, Decimal]]:
    """Aggregate working-order deltas per symbol into ``(buy_sum, sell_sum)``.

    ``buy_sum >= 0`` and ``sell_sum <= 0`` bound the reachable pending
    contribution per symbol: any subset of working orders may fill, so the
    contribution lies in ``[sell_sum, buy_sum]``. Approving an order against
    only the filled-positions table would let sequential approvals stack past
    the cap (each blind to the others' unfilled quantity); folding these bounds
    closes that window.
    """
    out: dict[str, tuple[Decimal, Decimal]] = {}
    for spec in working:
        for symbol, delta in order_deltas(spec.legs).items():
            buys, sells = out.get(symbol, (Decimal(0), Decimal(0)))
            if delta > 0:
                buys += delta
            else:
                sells += delta
            out[symbol] = (buys, sells)
    return out


def position_limit_breaches(
    current: Mapping[str, Decimal],
    pending: Mapping[str, tuple[Decimal, Decimal]],
    legs: Iterable[OrderLeg],
    *,
    max_position_quantity: int,
) -> list[Breach]:
    """Worst-case per-symbol ``|exposure| > cap`` breaches THIS order introduces.

    Per touched symbol the worst-case |exposure| with the order is
    ``max(|current + buys + delta|, |current + sells + delta|)`` (this order
    counted in full, working orders at their directional bounds). A breach
    requires BOTH ``with_order > cap`` AND ``with_order > without_order``: an
    order that does not worsen the worst case -- a partial or full close of an
    already-over-cap position -- is never blocked, and untouched symbols are
    never examined (a pre-existing overweight the order does not trade is not
    this order's breach).
    """
    limit = Decimal(max_position_quantity)
    deltas = order_deltas(legs)
    breaches: list[Breach] = []
    for symbol in sorted(deltas):
        cur = current.get(symbol, Decimal(0))
        buys, sells = pending.get(symbol, (Decimal(0), Decimal(0)))
        delta = deltas[symbol]
        without_order = max(abs(cur + buys), abs(cur + sells))
        with_order = max(abs(cur + buys + delta), abs(cur + sells + delta))
        if with_order > limit and with_order > without_order:
            breaches.append(Breach(scope=symbol, observed=str(with_order), limit=str(limit)))
    return breaches


def order_package_count(legs: Iterable[OrderLeg]) -> int:
    """Package count of an order: the largest leg quantity (v1 legs are ratio-1)."""
    return max(leg.quantity for leg in legs)


def order_notional_estimate(
    limit_price: Decimal,
    legs: list[OrderLeg],
    *,
    is_option_leg: Callable[[str], bool],
) -> Decimal:
    """Conservative order notional: ``|net price| x packages x multiplier``.

    ``limit_price`` is net per package (LOCK-028 sign convention -- magnitude
    only matters here); the multiplier is 100 when any leg is an option (OCC-21
    per the injected predicate, normally :func:`symbology.is_occ21`) and 1 for
    pure-equity orders.
    """
    multiplier = (
        _OPTION_MULTIPLIER if any(is_option_leg(leg.occ_symbol) for leg in legs) else Decimal(1)
    )
    return abs(limit_price) * Decimal(order_package_count(legs)) * multiplier
