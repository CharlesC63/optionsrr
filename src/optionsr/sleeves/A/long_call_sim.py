"""Single long-call PnL simulator — Sleeve A (PR-SIM-01).

One long call per trigger event, held to the chosen expiry and settled at
intrinsic against the underlying close (``max(S_exp - K, 0)``). Mirrors the
``debit_vertical_sim`` template but self-determines the hold (the campaign runner
supplies only ``ticker``/``trade_date``), reusing the shared
``sleeves/_common/sim_helpers`` primitives. Read-only: no lake/S3 writes.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable
from typing import Any

import pandas as pd

from optionsr.sleeves._common.sim_helpers import (
    CONTRACT_MULTIPLIER,
    PNL_COLUMNS,
    SKIP_COLUMNS,
    CostModel,
    OptionSimSkip,
    load_entry_chain,
    mid_fill_price,
    pick_call_by_delta,
    pnl_row,
    r5_leg_liquidity_gate,
    run_event_panel,
    settle_underlying_close,
)

__all__ = [
    "PNL_COLUMNS",
    "SKIP_COLUMNS",
    "LongCallSimSkip",
    "simulate_long_call_pnl",
]

LOGGER = logging.getLogger("sleeve_A.long_call_sim")

DEFAULT_LONG_DELTA = 0.30  # call delta of the single long call (~30Δ)

# PR-SIM-DV-FIX convention, extended by the P0 fix package (D2 audit C2d):
# the frozen expiry-selection defaults, unchanged in value. ``None`` params
# resolve here, so the campaign runner can forward an EdgeSpec's declared
# expiry policy verbatim (None -> these defaults, byte-identical pricing).
DEFAULT_TARGET_DTE_LOW = 25
DEFAULT_TARGET_DTE_HIGH = 45
DEFAULT_TARGET_DTE = 35


class LongCallSimSkip(OptionSimSkip):
    """Raised internally to short-circuit a single long-call event."""


def simulate_long_call_pnl(
    triggers: pd.DataFrame,
    *,
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    cost_model: CostModel | None = None,
    long_delta: float | None = None,
    short_delta: float | None = None,  # accepted for uniform dispatch; unused (single leg)
    target_dte_low: int | None = None,
    target_dte_high: int | None = None,
    target_dte: int | None = None,
    min_leg_oi: int = 1,
    min_leg_volume: int = 1,
    max_leg_rel_spread: float = 0.60,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Simulate single long-call PnL on a ``ticker``/``trade_date`` trigger panel.

    ``long_delta`` (call delta, default 0.30) selects the strike; ``short_delta``
    is accepted for a uniform dispatch signature but unused (single leg).
    ``min_leg_oi`` / ``min_leg_volume`` / ``max_leg_rel_spread`` drive the shared
    fail-closed R5 per-leg liquidity gate on the traded leg (defaults carried
    VERBATIM from the iron-condor sim; BACKTEST_WFV_AUDIT_2026-08-04 G3).
    Returns ``(pnl_df, skips_df)`` with :data:`PNL_COLUMNS` / :data:`SKIP_COLUMNS`.
    """
    ld = DEFAULT_LONG_DELTA if long_delta is None else float(long_delta)

    dte_low = DEFAULT_TARGET_DTE_LOW if target_dte_low is None else int(target_dte_low)
    dte_high = DEFAULT_TARGET_DTE_HIGH if target_dte_high is None else int(target_dte_high)
    dte_target = DEFAULT_TARGET_DTE if target_dte is None else int(target_dte)

    def price_one(
        *,
        ticker: str,
        trade_date: dt.date,
        chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
        underlying_loader: Callable[[str, dt.date], float | None],
        cost_model: CostModel,
    ) -> dict[str, Any]:
        exp_chain, expiry, dte = load_entry_chain(
            chain_loader,
            ticker=ticker,
            trade_date=trade_date,
            low=dte_low,
            high=dte_high,
            target=dte_target,
        )
        leg = pick_call_by_delta(exp_chain, target_delta=ld)
        strike = float(leg["strike"])
        # R5 per-leg liquidity gate (shared, fail-closed) — same placement as
        # the iron-condor sim: after leg selection, before quote validation.
        r5_leg_liquidity_gate(
            [(leg, "long_call", "call")],
            min_leg_oi=min_leg_oi,
            min_leg_volume=min_leg_volume,
            max_leg_rel_spread=max_leg_rel_spread,
            skip_exc=LongCallSimSkip,
        )
        # B4 mid-fill convention (SESSION-27 add.18): mid + leg_cost on top.
        debit = mid_fill_price(leg, "callBidPrice", "callAskPrice", leg="long_call")
        if debit <= 0:
            # Defensive only: a both-sides-positive mid is strictly positive, so
            # quote data cannot reach this raise (pinned in the smoke tests).
            raise LongCallSimSkip("non_positive_debit", f"debit={debit:.4f}")
        entry_cost = cost_model.leg_cost(ticker=ticker, price=debit, side="buy")
        settlement = settle_underlying_close(underlying_loader, ticker, expiry.date())
        value = max(settlement - strike, 0.0)
        pnl_dollars = (value - debit) * CONTRACT_MULTIPLIER
        return pnl_row(
            ticker=ticker,
            trade_date=trade_date,
            expiry=expiry,
            dte=dte,
            structure="long_call",
            entry_premium=debit,
            is_credit=False,
            settlement_underlying=settlement,
            pnl_dollars=pnl_dollars,
            cost_dollars=entry_cost,
            legs=[{"type": "C", "side": "buy", "strike": strike, "price": debit}],
        )

    return run_event_panel(
        triggers,
        structure="long_call",
        price_one=price_one,
        chain_loader=chain_loader,
        underlying_loader=underlying_loader,
        cost_model=cost_model,
        logger=LOGGER,
    )
