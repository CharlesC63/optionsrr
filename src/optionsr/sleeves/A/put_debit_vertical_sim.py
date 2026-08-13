"""Put debit-vertical (bear put spread) PnL simulator — Sleeve A (PR-SIM-01).

Long the higher-strike put, short the lower-strike put (a debit; max value =
strike width). Held to the chosen expiry and settled at intrinsic against the
underlying close. Strikes are selected by ``|put delta|`` (long ~30Δ higher,
short ~15Δ lower). Read-only.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd

from optionsr.sleeves._common.sim_helpers import (
    CONTRACT_MULTIPLIER,
    PNL_COLUMNS,
    SKIP_COLUMNS,
    CostModel,
    OptionSimSkip,
    _require_quote,
    load_entry_chain,
    mid_fill_price,
    pick_put_by_abs_delta,
    pnl_row,
    r5_leg_liquidity_gate,
    run_event_panel,
    settle_underlying_close,
)

__all__ = [
    "PNL_COLUMNS",
    "SKIP_COLUMNS",
    "PutDebitVerticalSimSkip",
    "simulate_put_debit_vertical_pnl",
]

LOGGER = logging.getLogger("sleeve_A.put_debit_vertical_sim")

DEFAULT_LONG_DELTA = 0.30  # |put delta| of the long (higher-strike) put
DEFAULT_SHORT_DELTA = 0.15  # |put delta| of the short (lower-strike) put

# PR-SIM-DV-FIX convention, extended by the P0 fix package (D2 audit C2d):
# the frozen expiry-selection defaults, unchanged in value. ``None`` params
# resolve here, so the campaign runner can forward an EdgeSpec's declared
# expiry policy verbatim (None -> these defaults, byte-identical pricing).
DEFAULT_TARGET_DTE_LOW = 25
DEFAULT_TARGET_DTE_HIGH = 45
DEFAULT_TARGET_DTE = 35


class PutDebitVerticalSimSkip(OptionSimSkip):
    """Raised internally to short-circuit a single put-debit-vertical event."""


def simulate_put_debit_vertical_pnl(
    triggers: pd.DataFrame,
    *,
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    cost_model: CostModel | None = None,
    long_delta: float | None = None,
    short_delta: float | None = None,
    target_dte_low: int | None = None,
    target_dte_high: int | None = None,
    target_dte: int | None = None,
    min_leg_oi: int = 1,
    min_leg_volume: int = 1,
    max_leg_rel_spread: float = 0.60,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Simulate bear-put-spread PnL on a ``ticker``/``trade_date`` trigger panel.

    Long put |delta| = ``long_delta`` (default 0.30); short put |delta| =
    ``short_delta`` (default 0.15), strictly below the long strike.
    ``min_leg_oi`` / ``min_leg_volume`` / ``max_leg_rel_spread`` drive the shared
    fail-closed R5 per-leg liquidity gate on BOTH traded legs (defaults carried
    VERBATIM from the iron-condor sim; BACKTEST_WFV_AUDIT_2026-08-04 G3).
    Returns ``(pnl_df, skips_df)`` with :data:`PNL_COLUMNS` / :data:`SKIP_COLUMNS`.
    """
    ld = DEFAULT_LONG_DELTA if long_delta is None else float(long_delta)
    sd = DEFAULT_SHORT_DELTA if short_delta is None else float(short_delta)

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
        long_leg = pick_put_by_abs_delta(exp_chain, target_abs_delta=ld)
        long_K = float(long_leg["strike"])
        short_leg = pick_put_by_abs_delta(exp_chain, target_abs_delta=sd, below=long_K)
        short_K = float(short_leg["strike"])
        if short_K >= long_K:
            raise PutDebitVerticalSimSkip(
                "crossed_strikes", f"short_K={short_K} >= long_K={long_K}"
            )
        width = long_K - short_K

        # R5 per-leg liquidity gate (shared, fail-closed) — same placement as
        # the iron-condor sim: after leg selection, before quote validation.
        r5_leg_liquidity_gate(
            [(long_leg, "long_put", "put"), (short_leg, "short_put", "put")],
            min_leg_oi=min_leg_oi,
            min_leg_volume=min_leg_volume,
            max_leg_rel_spread=max_leg_rel_spread,
            skip_exc=PutDebitVerticalSimSkip,
        )

        # B4 mid-fill convention (SESSION-27 add.18): mids + leg_cost on top.
        long_mid = mid_fill_price(long_leg, "putBidPrice", "putAskPrice", leg="long_put")
        short_mid = mid_fill_price(short_leg, "putBidPrice", "putAskPrice", leg="short_put")
        debit = long_mid - short_mid
        if debit <= 0:
            raise PutDebitVerticalSimSkip("non_positive_debit", f"debit={debit:.4f}")

        entry_cost = cost_model.leg_cost(
            ticker=ticker, price=long_mid, side="buy"
        ) + cost_model.leg_cost(ticker=ticker, price=short_mid, side="sell")

        settlement = settle_underlying_close(underlying_loader, ticker, expiry.date())
        value = float(
            np.clip(max(long_K - settlement, 0.0) - max(short_K - settlement, 0.0), 0.0, width)
        )
        pnl_dollars = (value - debit) * CONTRACT_MULTIPLIER
        return pnl_row(
            ticker=ticker,
            trade_date=trade_date,
            expiry=expiry,
            dte=dte,
            structure="put_debit_vertical",
            entry_premium=debit,
            is_credit=False,
            settlement_underlying=settlement,
            pnl_dollars=pnl_dollars,
            cost_dollars=entry_cost,
            legs=[
                {"type": "P", "side": "buy", "strike": long_K, "price": long_mid},
                {"type": "P", "side": "sell", "strike": short_K, "price": short_mid},
            ],
        )

    return run_event_panel(
        triggers,
        structure="put_debit_vertical",
        price_one=price_one,
        chain_loader=chain_loader,
        underlying_loader=underlying_loader,
        cost_model=cost_model,
        logger=LOGGER,
    )
