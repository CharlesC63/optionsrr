"""R1 CORE — the managed-exit pricing engine (SESSION-27 add.18 §2, ratified).

Prices a PRE-REGISTERED exit policy over one entered position, EOD mark by
EOD mark, so the campaign runner can price each system's taught management
instead of hold-to-settlement. The engine sets NO parameter value (LOCK-040
§D6.1): policies arrive fully specified — the operator ruled every number at
the 2026-08-13 post-fill sitting (PROGRESS.md SESSION-27 addendum 18) — and
the prereg registers each policy verbatim + sha256 (B2) before any campaign
prices it.

Rule taxonomy (design §1; every taught exit decomposes into these):

* **P — profit-target rules** (:class:`ProfitTargetRule`): SIGNED fraction of
  max profit (add.14 correction: stop-loss AND target). Fires off the EOD
  structure mark. Requires marks during the hold.
* **T — time rules** (:class:`ExitAtDteRule`): Exit-at-N-DTE in CALENDAR
  days (the ruled canonical translation of "out by Wednesday of expiry
  week" for Friday expiries is N=2). Requires only the calendar + a marked
  chain on the exit day.
* **S — underlying-state rules** (:class:`AtrTargetRule`,
  :class:`EmaCrossStopRule`, :class:`EmaCloseStopRule`): bars-derived;
  support fractional tranches as INTEGER LOTS at the policy's
  ``reference_lots`` (add.18: squeeze_ultra prices at a 3-LOT reference so
  the thirds ladder is literal). ATR is the entry-day Wilder ATR from the
  audited clean-room primitive (single source); the EMA cross-stop is
  STATE-based: it fires on the first post-entry close with the fast EMA
  below the slow EMA (the stack-break per the recorded stack=ordering
  usage).

Marking honesty (design §2, the load-bearing section — all ratified):

1. EOD marks only; intraday GTC semantics are approximated at EOD
   (pessimistic for profit-taking). Every result carries the
   PRICED-AT-EOD-MARKS disclosure (:data:`EOD_MARKS_DISCLOSURE`).
2. Exits price at the B4 mid convention per leg (``mid_fill_price``) +
   ``CostModel.leg_cost`` at the EXIT chain snapshot, closing sides
   reversed from entry. (B4 landed first, as the design required.)
3. Fail-honest ladder: a chain absent/unusable on a non-fire day means
   P-rules simply cannot observe a mark that day (no false trigger; S/T
   still evaluate from bars/calendar); a FIRE day without usable marks
   DEFERS the exit to the next marked day, with ``deferral_days`` counted
   per tranche; a fire with no marked day left through expiry CENSORS the
   event into its own population bucket — never silently blended.
4. Delisting / missing settlement inherits the R-8 pinned convention: a
   missing settlement print censors the event with its own reason.

The engine walks the bars' trading calendar strictly AFTER the entry date
and BEFORE the expiry date; the unexited remainder settles at expiry
intrinsic against ``settlement_close`` (the sims' convention — intrinsic
expiry charges no exit transaction).
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pandas as pd

from optionsr.indicators.tos._primitives import atr as _wilder_atr
from optionsr.indicators.tos._primitives import ema as _ema
from optionsr.sleeves._common.sim_helpers import (
    CONTRACT_MULTIPLIER,
    CostModel,
    OptionSimSkip,
    mid_fill_price,
)

__all__ = [
    "EOD_MARKS_DISCLOSURE",
    "AtrTargetRule",
    "EmaCloseStopRule",
    "EmaCrossStopRule",
    "ExitAtDteRule",
    "ExitPolicy",
    "ExitTranche",
    "ManagedExitResult",
    "ProfitTargetRule",
    "price_managed_exits",
]

EOD_MARKS_DISCLOSURE = (
    "PRICED-AT-EOD-MARKS: ORATS SMV marks are end-of-day; intraday GTC "
    "semantics are approximated at EOD (a touch-and-fade day shows as "
    "not-exited — fewer/later exits than live GTC, pessimistic for "
    "profit-taking rules). Ruled acceptance: SESSION-27 addendum 18 §2."
)


# --- rule families (frozen; policies arrive fully specified) ------------------


@dataclass(frozen=True)
class ProfitTargetRule:
    """P family — SIGNED fraction of max profit (add.14: stop-loss AND target).

    ``fraction`` > 0: fire when unrealized profit >= fraction x max profit.
    ``fraction`` < 0: fire when unrealized profit <= fraction x max profit
    (a stop-loss on the same basis). ``lots`` None exits every remaining lot.
    """

    fraction: float
    lots: int | None = None


@dataclass(frozen=True)
class ExitAtDteRule:
    """T family — exit on the first marked day with CALENDAR DTE <= dte_days."""

    dte_days: int
    lots: int | None = None


@dataclass(frozen=True)
class AtrTargetRule:
    """S family — scale out ``lots`` when the close moves ``atr_multiple`` x
    entry-day Wilder ATR(``atr_period``) in the position's favor.

    Direction follows the position: bullish (long-underlying-exposure)
    structures fire on a rise; the engine derives direction from
    ``favorable_direction`` on the policy (default +1, the squeeze_ultra
    bullish-debit case).
    """

    atr_period: int
    atr_multiple: float
    lots: int


@dataclass(frozen=True)
class EmaCrossStopRule:
    """S family conditions-stop — the PRIMARY ruled form: fires on the first
    post-entry close with EMA(fast) below EMA(slow) (state-based stack-break).
    Exits every remaining lot."""

    fast_ema: int
    slow_ema: int


@dataclass(frozen=True)
class EmaCloseStopRule:
    """S family conditions-stop — the ruled SENSITIVITY form: fires on the
    Nth consecutive close below EMA(``ema``). Exits every remaining lot."""

    ema: int
    consecutive_closes: int


Rule = ProfitTargetRule | ExitAtDteRule | AtrTargetRule | EmaCrossStopRule | EmaCloseStopRule


@dataclass(frozen=True)
class ExitPolicy:
    """An ordered set of rules with lot-denominated tranches.

    ``rules`` evaluate in order each day; EVERY rule that becomes eligible
    on a given day fires its tranche that day, in policy order, until lots
    exhaust — the GTC-faithful semantics (review-round correction: a gap
    day through BOTH ATR rungs fills both resting GTC orders; the earlier
    "first eligible rule per day" text misdescribed the code and the taught
    ladder). A fired rule never re-fires. ``reference_lots`` is the
    position size the policy prices at (add.18: 3 for squeeze_ultra so the
    thirds ladder is literal; 1 otherwise). ``favorable_direction``
    (+1 rise / -1 fall) orients AtrTargetRule.
    """

    rules: tuple[Rule, ...]
    reference_lots: int = 1
    favorable_direction: int = 1


@dataclass(frozen=True)
class ExitTranche:
    """One priced exit tranche (B3's per-event exit reason/date substrate)."""

    exit_date: dt.date
    reason: str
    lots: int
    exit_value: float  # net per-spread close value at the B4 mids (cost to close for credit)
    exit_cost: float  # CostModel legs cost per spread at the exit snapshot
    pnl_per_spread: float  # realized $ per spread for this tranche (incl. exit cost)
    # CALENDAR days between the rule's fire date and the marked day that
    # priced it (0 = priced on the fire day; a Friday fire priced Monday
    # records 3). Population note per the verifier: calendar days, NOT a
    # count of marked-day deferrals. Disclosure-only (ladder §2.3(b)).
    deferral_days: int


@dataclass(frozen=True)
class ManagedExitResult:
    tranches: tuple[ExitTranche, ...]
    remainder_lots: int
    settlement_pnl_per_spread: float  # intrinsic at expiry, $ per spread (0.0 if no remainder)
    net_managed_total: float  # $ across all lots at reference size
    censored: bool
    censored_reason: str
    eod_marks_disclosure: str


# --- internals ----------------------------------------------------------------

_LEG_FIELDS = {"P": ("putBidPrice", "putAskPrice"), "C": ("callBidPrice", "callAskPrice")}


def _leg_row(chain: pd.DataFrame, *, expiry: dt.date, strike: float) -> pd.Series | None:
    if chain is None or len(chain) == 0:
        return None
    expiries = pd.to_datetime(chain["expirDate"]).dt.date
    rows = chain[(expiries == expiry) & (chain["strike"] == strike)]
    return rows.iloc[0] if len(rows) else None


def _close_marks(
    chain: pd.DataFrame | None,
    legs: list[dict[str, Any]],
    *,
    expiry: dt.date,
) -> dict[int, float] | None:
    """Per-leg B4 mids for closing, or None when ANY leg is unmarkable.

    A leg missing from the chain, missing either quote side, or crossed
    means the STRUCTURE has no honest EOD mark that day (never a one-sided
    invention) — the caller's ladder decides what that implies.
    """
    if chain is None or len(chain) == 0:
        return None
    mids: dict[int, float] = {}
    for i, leg in enumerate(legs):
        row = _leg_row(chain, expiry=expiry, strike=float(leg["strike"]))
        if row is None:
            return None
        bid_field, ask_field = _LEG_FIELDS[str(leg["type"])]
        try:
            mids[i] = mid_fill_price(row, bid_field, ask_field, leg=f"exit_leg_{i}")
        except OptionSimSkip:
            return None
    return mids


def _close_cost_and_value(
    mids: dict[int, float],
    legs: list[dict[str, Any]],
    *,
    ticker: str,
    cost_model: CostModel,
) -> tuple[float, float]:
    """(net_close_value, exit_leg_cost) per spread at the B4 mids.

    ``net_close_value`` is the signed cash to CLOSE: buying back sold legs
    pays their mid, selling bought legs receives theirs — positive means the
    close COSTS money (the credit-structure buyback), negative means it
    RETURNS money (the debit-structure sale).
    """
    value = 0.0
    cost = 0.0
    for i, leg in enumerate(legs):
        mid = mids[i]
        if str(leg["side"]) == "sell":  # entered short -> buy to close
            value += mid
            cost += cost_model.leg_cost(ticker=ticker, price=mid, side="buy")
        else:  # entered long -> sell to close
            value -= mid
            cost += cost_model.leg_cost(ticker=ticker, price=mid, side="sell")
    return value, cost


def _vertical_width(legs: list[dict[str, Any]]) -> float:
    strikes = sorted(float(leg["strike"]) for leg in legs)
    return abs(strikes[-1] - strikes[0])


def _intrinsic_settlement(
    legs: list[dict[str, Any]], *, close: float, entry_net: float, is_credit: bool
) -> float:
    """$ per spread at expiry intrinsic (the sims' convention; no exit cost).

    One formula for BOTH structures (review-round BLOCKING fix: the old
    debit branch computed ``-liability - entry_net`` which, with entry_net
    negative, ADDED the debit back — a max-loss expiry booked as a gain):
    the position's expiry cash flow is ``-liability`` (sold legs owe their
    intrinsic, bought legs pay theirs) and the entry cash flow is
    ``entry_net`` (signed: +credit received, -debit paid), so
    P&L = entry_net - liability for credit AND debit alike — verified
    against both sims' own settlement arithmetic.
    """
    del is_credit  # one signed formula covers both structures
    liability = 0.0
    for leg in legs:
        strike = float(leg["strike"])
        intrinsic = max(strike - close, 0.0) if leg["type"] == "P" else max(close - strike, 0.0)
        liability += intrinsic if leg["side"] == "sell" else -intrinsic
    return (entry_net - liability) * CONTRACT_MULTIPLIER


def price_managed_exits(
    *,
    ticker: str,
    entry_date: dt.date,
    expiry: dt.date,
    legs: list[dict[str, Any]],
    entry_net: float,
    is_credit: bool,
    policy: ExitPolicy,
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_bars: pd.DataFrame,
    cost_model: CostModel,
    settlement_close: float | None,
) -> ManagedExitResult:
    """Price ``policy`` over one entered position, EOD by EOD.

    ``entry_net`` is signed per the OrderSpec convention (positive = credit
    received, negative = debit paid) per spread; ``legs`` carry
    type ('P'/'C') / side ('sell'/'buy' AT ENTRY) / strike.

    Warmup (review-round correction — the clean-room EMA/ATR primitives
    seed from the first bar with ``min_periods=1``, so an "undefined"
    censor can never trigger): an S-rule policy CENSORS any entry with
    fewer pre-entry bars than the policy's LONGEST rule period (derived
    from the operator-set periods themselves — no invented margin). Beyond
    that floor, indicator seasoning matches whatever span the caller
    loads — the runner loads the campaign window, the same span the
    system's own score EMAs see (signal-side consistency). A larger
    pre-window margin is an operator blank (D6.1), recorded in the R1
    journal.
    """
    bars = underlying_bars.copy()
    bars["trade_date"] = pd.to_datetime(bars["trade_date"]).dt.date
    bars = bars.sort_values("trade_date").reset_index(drop=True)
    closes = pd.Series(bars["close"].to_numpy(dtype=float))

    # Pre-computed S-rule series over the FULL bars frame (recursions need
    # the warmup; values are read only at post-entry dates).
    entry_positions = bars.index[bars["trade_date"] == entry_date]
    entry_idx = int(entry_positions[0]) if len(entry_positions) else None
    entry_close = float(closes.iloc[entry_idx]) if entry_idx is not None else None

    ema_cache: dict[int, pd.Series] = {}

    def _ema_at(length: int, idx: int) -> float | None:
        if length not in ema_cache:
            ema_cache[length] = _ema(closes, length)
        v = ema_cache[length].iloc[idx]
        return None if pd.isna(v) else float(v)

    atr_cache: dict[int, float | None] = {}

    def _entry_atr(period: int) -> float | None:
        if period not in atr_cache:
            if entry_idx is None:
                atr_cache[period] = None
            else:
                series = _wilder_atr(
                    pd.Series(bars["high"].to_numpy(dtype=float)),
                    pd.Series(bars["close"].to_numpy(dtype=float)),
                    pd.Series(bars["low"].to_numpy(dtype=float)),
                    period,
                )
                v = series.iloc[entry_idx]
                atr_cache[period] = None if pd.isna(v) or float(v) <= 0 else float(v)
        return atr_cache[period]

    hold = bars[(bars["trade_date"] > entry_date) & (bars["trade_date"] < expiry)]
    # The never-hold-to-expiration backstop date (the decks' own etched
    # clause): the LAST pre-expiry trading day. A weekend-gapped expiry
    # (e.g. Monday) can have NO trading day with calendar DTE <= N — the T
    # rule fires here instead of silently riding to settlement.
    last_hold_date: dt.date | None = hold["trade_date"].iloc[-1] if len(hold) else None

    max_profit_dollars = (
        entry_net * CONTRACT_MULTIPLIER
        if is_credit
        else (_vertical_width(legs) + entry_net) * CONTRACT_MULTIPLIER
    )

    remaining = policy.reference_lots
    fired: set[int] = set()
    tranches: list[ExitTranche] = []
    pending: list[tuple[int, str, int, dt.date]] = []  # (rule_idx, reason, lots, fire_date)
    consecutive_below: dict[int, int] = {}

    def _censored(reason: str) -> ManagedExitResult:
        return ManagedExitResult(
            tranches=tuple(tranches),
            remainder_lots=remaining,
            settlement_pnl_per_spread=0.0,
            net_managed_total=0.0,
            censored=True,
            censored_reason=reason,
            eod_marks_disclosure=EOD_MARKS_DISCLOSURE,
        )

    # Policy needing an entry-day anchor (ATR rules) without one -> censored
    # honestly: the taught ladder is unpriceable for this event.
    needs_atr = any(isinstance(r, AtrTargetRule) for r in policy.rules)
    if needs_atr and (entry_close is None or entry_idx is None):
        return _censored("entry bar absent from underlying_bars (ATR anchor unpriceable)")
    if needs_atr:
        for rule in policy.rules:
            if isinstance(rule, AtrTargetRule) and _entry_atr(rule.atr_period) is None:
                return _censored(
                    f"entry-day ATR({rule.atr_period}) undefined (warmup/zero) — the "
                    "taught ladder is unpriceable for this event"
                )

    # Warmup floor (review-round fix): the primitives seed from bar 1
    # (min_periods=1), so a 3-bar "EMA(21)" is a defined-but-unseasoned
    # number. An S-rule policy requires at least its LONGEST rule period of
    # pre-entry bars — the floor derives from the operator-set periods, no
    # invented margin (a larger margin is a recorded operator blank).
    s_rule_periods = [
        p
        for rule in policy.rules
        for p in (
            (rule.atr_period,)
            if isinstance(rule, AtrTargetRule)
            else (rule.fast_ema, rule.slow_ema)
            if isinstance(rule, EmaCrossStopRule)
            else (rule.ema,)
            if isinstance(rule, EmaCloseStopRule)
            else ()
        )
    ]
    if s_rule_periods and entry_idx is not None and entry_idx < max(s_rule_periods):
        return _censored(
            f"only {entry_idx} pre-entry bars for a policy whose longest S-rule "
            f"period is {max(s_rule_periods)} — unseasoned EMA/ATR would fire "
            "blind (warmup floor; the primitives seed from bar 1)"
        )
    if (
        s_rule_periods
        and entry_idx is None
        and any(isinstance(r, EmaCrossStopRule | EmaCloseStopRule) for r in policy.rules)
    ):
        return _censored("entry bar absent from underlying_bars (EMA warmup floor unverifiable)")

    # Review-round fix (pre-walk, so a markless hold cannot bypass it): a
    # degenerate max-profit basis (e.g. a debit >= width) makes the SIGNED
    # P-rule — including a declared STOP-LOSS — unpriceable; riding silently
    # to settlement would ignore a registered stop. Censor.
    if any(isinstance(r, ProfitTargetRule) for r in policy.rules) and max_profit_dollars <= 0:
        return _censored(
            f"max-profit basis {max_profit_dollars:.2f} <= 0 — the signed P-rule "
            "(incl. any stop-loss) is unpriceable for this event"
        )

    def _rule_lots(rule_lots: int | None) -> int:
        return remaining if rule_lots is None else min(rule_lots, remaining)

    def _price_tranche(
        mids: dict[int, float], reason: str, lots: int, day: dt.date, deferral_days: int
    ) -> None:
        nonlocal remaining
        close_value, exit_cost = _close_cost_and_value(
            mids, legs, ticker=ticker, cost_model=cost_model
        )
        if is_credit:
            pnl = (entry_net - close_value) * CONTRACT_MULTIPLIER - exit_cost
        else:
            # entry_net is negative (debit paid); closing a debit structure
            # RETURNS -close_value per spread -> P&L = proceeds - debit.
            pnl = ((-close_value) - (-entry_net)) * CONTRACT_MULTIPLIER - exit_cost
        tranches.append(
            ExitTranche(
                exit_date=day,
                reason=reason,
                lots=lots,
                exit_value=close_value,
                exit_cost=exit_cost,
                pnl_per_spread=pnl,
                deferral_days=deferral_days,
            )
        )
        remaining -= lots

    for _, bar in hold.iterrows():
        if remaining <= 0:
            break
        day: dt.date = bar["trade_date"]
        idx = int(bar.name)
        close = float(bar["close"])
        chain = chain_loader(ticker, day)
        mids = _close_marks(chain, legs, expiry=expiry)

        # 1. deferred fires price on the FIRST marked day (ladder §2.3(b)).
        if pending and mids is not None:
            for rule_idx, reason, lots, fire_date in pending:
                if remaining <= 0:
                    break
                lots_now = min(lots, remaining)
                deferral = (day - fire_date).days
                _price_tranche(mids, reason, lots_now, day, deferral)
                fired.add(rule_idx)
            pending = [p for p in pending if p[0] not in fired]

        # 2. evaluate rules in policy order; EVERY newly-eligible rule fires
        # its tranche today (GTC-faithful: a gap day fills every resting
        # order it gaps through), until lots exhaust.
        for rule_idx, rule in enumerate(policy.rules):
            if remaining <= 0 or rule_idx in fired or any(p[0] == rule_idx for p in pending):
                continue
            fire = False
            reason = ""
            if isinstance(rule, ProfitTargetRule):
                if mids is None:
                    continue  # unmarked day: P cannot observe (no false trigger)
                close_value, _cost = _close_cost_and_value(
                    mids, legs, ticker=ticker, cost_model=cost_model
                )
                if is_credit:
                    unrealized = (entry_net - close_value) * CONTRACT_MULTIPLIER
                else:
                    unrealized = ((-close_value) - (-entry_net)) * CONTRACT_MULTIPLIER
                frac = unrealized / max_profit_dollars
                if rule.fraction >= 0 and frac >= rule.fraction:
                    fire, reason = True, "profit_target"
                elif rule.fraction < 0 and frac <= rule.fraction:
                    fire, reason = True, "stop_loss"
            elif isinstance(rule, ExitAtDteRule):
                # Calendar-DTE threshold, OR the never-hold-to-expiration
                # backstop (last pre-expiry trading day) for weekend-gapped
                # expiries where no trading day satisfies the threshold.
                if (expiry - day).days <= rule.dte_days or day == last_hold_date:
                    fire, reason = True, "exit_at_dte"
            elif isinstance(rule, AtrTargetRule):
                anchor_atr = _entry_atr(rule.atr_period)
                assert anchor_atr is not None and entry_close is not None  # censored above
                move = (close - entry_close) * policy.favorable_direction
                if move >= rule.atr_multiple * anchor_atr:
                    fire, reason = True, "atr_target"
            elif isinstance(rule, EmaCrossStopRule):
                fast = _ema_at(rule.fast_ema, idx)
                slow = _ema_at(rule.slow_ema, idx)
                if fast is not None and slow is not None and fast < slow:
                    fire, reason = True, "ema_cross_stop"
            elif isinstance(rule, EmaCloseStopRule):
                slow = _ema_at(rule.ema, idx)
                if slow is not None and close < slow:
                    consecutive_below[rule_idx] = consecutive_below.get(rule_idx, 0) + 1
                else:
                    consecutive_below[rule_idx] = 0
                if consecutive_below.get(rule_idx, 0) >= rule.consecutive_closes:
                    fire, reason = True, "ema_close_stop"

            if not fire:
                continue
            lots = _rule_lots(getattr(rule, "lots", None))
            if lots <= 0:
                continue
            if mids is None:
                pending.append((rule_idx, reason, lots, day))  # defer to next marked day
            else:
                _price_tranche(mids, reason, lots, day, 0)
                fired.add(rule_idx)

    # A fire deferred past the last marked pre-expiry day: no honest exit
    # price ever existed -> censored bucket (ladder §2.3(c)).
    if pending and remaining > 0:
        return _censored(
            "exit fired but no marked chain day remained before expiry "
            "(unmarked-through-expiry; DDS-class censoring)"
        )

    settlement_pnl = 0.0
    if remaining > 0:
        if settlement_close is None:
            return _censored("missing settlement print at expiry (R-8 pinned convention)")
        settlement_pnl = _intrinsic_settlement(
            legs, close=settlement_close, entry_net=entry_net, is_credit=is_credit
        )

    total = sum(t.pnl_per_spread * t.lots for t in tranches) + settlement_pnl * remaining
    return ManagedExitResult(
        tranches=tuple(tranches),
        remainder_lots=remaining,
        settlement_pnl_per_spread=settlement_pnl,
        net_managed_total=total,
        censored=False,
        censored_reason="",
        eod_marks_disclosure=EOD_MARKS_DISCLOSURE,
    )
