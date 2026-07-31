"""Pure per-package max-loss math + the operator's risk-ladder config.

Two coherent halves of one enforcement surface (risk_limits.yaml header,
operator commit 8f18c12; staged 2026-07-30):

* :func:`package_max_loss` -- the structure-aware dollar bound on what ONE
  package of a defined-risk ``OrderSpec`` can lose. It is the denominator of
  max-loss-basis sizing (the header's NOTE named the old premium-notional
  kelly basis a defect) and the multiplicand of the L3 ladder backstop.
* :class:`LadderConfig` / :func:`parse_ladder` / :func:`resolve_cap_pct` --
  the machine-readable ``per_trade_max_loss_ladder`` block of
  ``config/runtime/risk_limits.yaml`` (a verbatim transcription of the
  operator's header prose; every number is the operator's, LOCK-040 §D6.1)
  and the pure rung resolution: paper runs the full 5% profile from day one;
  live starts at 3% and escalates to 5% only after 50 fills with positive
  cumulative net, counted READ-ONLY from the L5 fills surface.

Mirror of ``sizing_rules.py``/``risk_rules.py``: no I/O, no logging, no clock.
Every reject path is a :class:`SizingError` (L3 wraps it into ``RiskError``).
Money is ``Decimal`` end-to-end. Fail loud is the contract: a structure this
module cannot bound, a malformed ladder block, or an unresolvable rung is an
error -- never a silent pass-through, because an unbounded loss cannot honour
the operator's pre-committed one.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from optionsr.agents.broker.errors import SizingError
from optionsr.agents.broker.symbology import is_occ21, parse_occ
from optionsr.contracts import OrderSpec

__all__ = [
    "LadderConfig",
    "LadderMode",
    "package_max_loss",
    "parse_ladder",
    "resolve_cap_pct",
]

# Which rung of the ladder applies. The nodes CANNOT infer this on their own
# (neither AccountSnapshot nor the LedgerReader protocol carries a venue), so
# the mode is an explicit constructor input: the paper-cycle driver supplies
# "paper" (it routes exclusively to the Alpaca paper venue); any future live
# driver must supply "live". A wired ladder with no mode fails closed.
LadderMode = Literal["paper", "live"]

# An equity-options package delivers 100 shares per contract (cf. the same
# constant in sizing_rules.py / risk_rules.py).
_OPTION_MULTIPLIER = Decimal(100)

_LADDER_KEY = "per_trade_max_loss_ladder"


# ---------------------------------------------------------------------------
# Per-package max loss
# ---------------------------------------------------------------------------
def package_max_loss(spec: OrderSpec) -> Decimal:
    """Dollar max loss of ONE package of a defined-risk option ``OrderSpec``.

    Recognised structures (LOCK-028 sign convention: ``limit_price`` negative
    = debit, positive = credit; the net price is per package, so the bound is
    quantity-independent):

    * **long-only package** (every leg ``BUY_*``, net debit): the debit paid,
      ``|limit_price| * 100``. Covers long singles and long strangles.
    * **vertical** (two option legs, one bought one sold, same root /
      expiration / right, equal leg quantities):
      debit -> ``|limit_price| * 100`` (the debit paid);
      credit -> ``width * 100 - credit * 100`` derived from the legs' OCC
      strikes, rejected if the credit >= the width (degenerate pricing).

    Everything else FAILS LOUD (:class:`SizingError`): equity legs, naked or
    net-short packages, calendars/diagonals, ratio structures, a zero net
    price. An order whose loss this function cannot bound must never be sized
    or approved against a max-loss cap.
    """
    legs = spec.legs
    if not all(is_occ21(leg.occ_symbol) for leg in legs):
        raise SizingError(
            "max loss is only computable for all-option structures (OCC-21 "
            "legs); an equity leg has no defined-risk bound here"
        )
    price = spec.limit_price
    if price == 0:
        raise SizingError("max loss undefined for a zero net limit price")

    buys = [leg for leg in legs if leg.action.startswith("BUY")]
    sells = [leg for leg in legs if leg.action.startswith("SELL")]

    if not sells:
        # Long-only package: the debit paid is the whole loss bound.
        if price >= 0:
            raise SizingError(
                f"a long-only package must be a net debit (negative limit_price), got {price}"
            )
        return abs(price) * _OPTION_MULTIPLIER

    if len(legs) == 2 and len(buys) == 1 and len(sells) == 1:
        bought = parse_occ(buys[0].occ_symbol)
        sold = parse_occ(sells[0].occ_symbol)
        is_vertical = (
            bought.root == sold.root
            and bought.expiration == sold.expiration
            and bought.right == sold.right
            and buys[0].quantity == sells[0].quantity
        )
        if is_vertical:
            if price < 0:
                # Debit vertical: max loss = the debit paid.
                return abs(price) * _OPTION_MULTIPLIER
            # Credit vertical: max loss = (width - credit) per share, x100.
            width = abs(bought.strike - sold.strike)
            loss = (width - price) * _OPTION_MULTIPLIER
            if loss <= 0:
                raise SizingError(
                    f"credit {price} >= width {width}: degenerate vertical pricing; "
                    "refusing to call this zero-risk"
                )
            return loss

    raise SizingError(
        "cannot bound max loss for this structure "
        f"({len(legs)} leg(s), {len(buys)} buy / {len(sells)} sell); only "
        "long-only packages and equal-quantity same-expiry verticals are "
        "recognised -- fail loud, never a silent bound"
    )


# ---------------------------------------------------------------------------
# Ladder config (machine-readable transcription of the operator's prose)
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class LadderConfig:
    """The operator's per-trade max-loss ladder, parsed from risk_limits.yaml.

    Field-for-field the header prose (all values operator-supplied):
    paper 5% from day one; live 3% base escalating to 5% after 50 fills with
    positive cumulative net; the 4-6 concurrent-position band's enforceable
    maximum. ``max_concurrent_positions`` is carried but not yet consumed by
    any check (no structure-level open-position surface exists in L5 v1).
    """

    paper_pct: Decimal
    live_base_pct: Decimal
    live_escalated_pct: Decimal
    live_escalation_min_fills: int
    live_escalation_requires_positive_cumulative_net: bool
    max_concurrent_positions: int


def _require_pct(block: dict[str, Any], key: str) -> Decimal:
    value = block.get(key)
    if value is None:
        raise SizingError(f"{_LADDER_KEY}.{key} is missing/null (fail closed)")
    try:
        pct = Decimal(str(value))
    except (ArithmeticError, ValueError, InvalidOperation) as exc:
        raise SizingError(f"{_LADDER_KEY}.{key} is not a valid decimal: {value!r}") from exc
    if not pct.is_finite() or not Decimal(0) < pct <= Decimal(1):
        raise SizingError(f"{_LADDER_KEY}.{key} must be a fraction in (0, 1], got {value!r}")
    return pct


def _require_positive_int(block: dict[str, Any], key: str) -> int:
    value = block.get(key)
    if value is None:
        raise SizingError(f"{_LADDER_KEY}.{key} is missing/null (fail closed)")
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise SizingError(f"{_LADDER_KEY}.{key} must be a positive integer, got {value!r}")
    return value


def parse_ladder(limits_doc: dict[str, Any]) -> LadderConfig | None:
    """Parse ``per_trade_max_loss_ladder`` out of a loaded risk_limits mapping.

    Returns ``None`` when the block is ABSENT (a pre-ladder limits file: the
    ceiling and backstop simply do not exist there, exactly as before this
    block shipped). A PRESENT-but-defective block fails loud -- a half-staged
    ladder must never resolve to a permissive rung.
    """
    block = limits_doc.get(_LADDER_KEY)
    if block is None:
        return None
    if not isinstance(block, dict):
        raise SizingError(f"{_LADDER_KEY} must be a mapping")
    requires = block.get("live_escalation_requires_positive_cumulative_net")
    if not isinstance(requires, bool):
        raise SizingError(
            f"{_LADDER_KEY}.live_escalation_requires_positive_cumulative_net "
            f"must be a boolean, got {requires!r}"
        )
    return LadderConfig(
        paper_pct=_require_pct(block, "paper_max_loss_pct_of_equity"),
        live_base_pct=_require_pct(block, "live_base_max_loss_pct_of_equity"),
        live_escalated_pct=_require_pct(block, "live_escalated_max_loss_pct_of_equity"),
        live_escalation_min_fills=_require_positive_int(block, "live_escalation_min_fills"),
        live_escalation_requires_positive_cumulative_net=requires,
        max_concurrent_positions=_require_positive_int(block, "max_concurrent_positions"),
    )


def resolve_cap_pct(
    ladder: LadderConfig,
    mode: LadderMode,
    *,
    live_fill_count: int | None = None,
    live_cumulative_net: Decimal | None = None,
) -> Decimal:
    """Resolve the active rung: which % of equity one trade may put at risk.

    * ``paper`` -> the full paper profile from day one (fills irrelevant).
    * ``live`` -> the base rung, escalating ONLY when the read-only fills
      counter shows ``>= live_escalation_min_fills`` real fills AND (when the
      operator requires it) a positive cumulative net. Zero fills -> base.
      Missing counter figures fail loud: the escalation must be EARNED on
      evidence, never defaulted into.

    The counter values are inputs here -- this function never touches the
    ledger, so the "never writes" property of the fills counter is inherited
    from the read-only reader that produced them.
    """
    if mode == "paper":
        return ladder.paper_pct
    if mode != "live":
        raise SizingError(f"unknown ladder mode {mode!r}; expected 'paper' or 'live'")
    if live_fill_count is None or live_cumulative_net is None:
        raise SizingError(
            "live ladder rung requires the fills counter (fill_count, "
            "cumulative_net); refusing to resolve without it (fail closed)"
        )
    escalated = live_fill_count >= ladder.live_escalation_min_fills and (
        live_cumulative_net > 0 if ladder.live_escalation_requires_positive_cumulative_net else True
    )
    return ladder.live_escalated_pct if escalated else ladder.live_base_pct
