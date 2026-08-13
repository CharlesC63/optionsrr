"""Put credit-vertical (bull put spread) PnL simulator — Sleeve A (PR-SIM-01).

Short the higher-strike put, long the lower-strike put (a credit; max loss =
strike width - credit). Held to the chosen expiry and settled at intrinsic
against the underlying close. Strikes are selected by ``|put delta|`` (short
~30Δ higher, long ~15Δ lower). Read-only.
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
    "PutCreditVerticalSimSkip",
    "simulate_put_credit_vertical_pnl",
]

LOGGER = logging.getLogger("sleeve_A.put_credit_vertical_sim")

DEFAULT_SHORT_DELTA = 0.30  # |put delta| of the short (higher-strike) put
DEFAULT_LONG_DELTA = 0.15  # |put delta| of the long (lower-strike) put

# Frozen expiry-selection defaults (the PR-SIM-01 convention), applied when no
# per-edge policy is passed. PR-SYS-WIRES-046 moved the DTE params to the
# debit-vertical ``| None = None`` convention so a campaign can price the
# expiry band its spec pre-registered (EDGE-15: 7-14 around a 10-DTE target).
DEFAULT_TARGET_DTE_LOW = 25
DEFAULT_TARGET_DTE_HIGH = 45
DEFAULT_TARGET_DTE = 35


def _entry_credit_and_cost(
    *, short_leg: pd.Series, long_leg: pd.Series, ticker: str, cost_model: CostModel
) -> tuple[float, float, float, float]:
    """B4 mid-fill convention (SESSION-27 add.18): each leg fills at its own
    bid/ask MID; ``leg_cost`` (fees + half-spread) is charged on top — the
    ``half_spread_crossed``-from-mid model config/costs.yaml documents."""
    short_mid = mid_fill_price(short_leg, "putBidPrice", "putAskPrice", leg="short_put")
    long_mid = mid_fill_price(long_leg, "putBidPrice", "putAskPrice", leg="long_put")
    credit = short_mid - long_mid
    if credit <= 0:
        raise PutCreditVerticalSimSkip("non_positive_credit", f"credit={credit:.4f}")
    entry_cost = cost_model.leg_cost(
        ticker=ticker, price=short_mid, side="sell"
    ) + cost_model.leg_cost(ticker=ticker, price=long_mid, side="buy")
    return credit, entry_cost, short_mid, long_mid


class PutCreditVerticalSimSkip(OptionSimSkip):
    """Raised internally to short-circuit a single put-credit-vertical event."""


def simulate_put_credit_vertical_pnl(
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
    """Simulate bull-put-spread PnL on a ``ticker``/``trade_date`` trigger panel.

    Short put |delta| = ``short_delta`` (default 0.30); long put |delta| =
    ``long_delta`` (default 0.15), strictly below the short strike. The
    ``target_dte*`` expiry policy follows the debit-vertical None-defaulting
    convention (PR-SYS-WIRES-046): ``None`` keeps the frozen 25-45/35 band;
    a campaign passes its pre-registered band through the runner (EDGE-15:
    7-14 around a 10-DTE target). ``min_leg_oi`` / ``min_leg_volume`` /
    ``max_leg_rel_spread`` drive the shared fail-closed R5 per-leg liquidity
    gate on BOTH traded legs (defaults carried VERBATIM from the iron-condor
    sim; BACKTEST_WFV_AUDIT_2026-08-04 G3). Returns ``(pnl_df, skips_df)``
    with :data:`PNL_COLUMNS` / :data:`SKIP_COLUMNS`.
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
        short_leg = pick_put_by_abs_delta(exp_chain, target_abs_delta=sd)
        short_K = float(short_leg["strike"])
        long_leg = pick_put_by_abs_delta(exp_chain, target_abs_delta=ld, below=short_K)
        long_K = float(long_leg["strike"])
        if long_K >= short_K:
            raise PutCreditVerticalSimSkip(
                "crossed_strikes", f"long_K={long_K} >= short_K={short_K}"
            )
        width = short_K - long_K

        # R5 per-leg liquidity gate (shared, fail-closed) — same placement as
        # the iron-condor sim: after leg selection, before quote validation.
        r5_leg_liquidity_gate(
            [(short_leg, "short_put", "put"), (long_leg, "long_put", "put")],
            min_leg_oi=min_leg_oi,
            min_leg_volume=min_leg_volume,
            max_leg_rel_spread=max_leg_rel_spread,
            skip_exc=PutCreditVerticalSimSkip,
        )

        credit, entry_cost, short_mid, long_mid = _entry_credit_and_cost(
            short_leg=short_leg, long_leg=long_leg, ticker=ticker, cost_model=cost_model
        )

        settlement = settle_underlying_close(underlying_loader, ticker, expiry.date())
        liability = float(
            np.clip(max(short_K - settlement, 0.0) - max(long_K - settlement, 0.0), 0.0, width)
        )
        pnl_dollars = (credit - liability) * CONTRACT_MULTIPLIER
        return pnl_row(
            ticker=ticker,
            trade_date=trade_date,
            expiry=expiry,
            dte=dte,
            structure="put_credit_vertical",
            entry_premium=credit,
            is_credit=True,
            settlement_underlying=settlement,
            pnl_dollars=pnl_dollars,
            cost_dollars=entry_cost,
            legs=[
                {"type": "P", "side": "sell", "strike": short_K, "price": short_mid},
                {"type": "P", "side": "buy", "strike": long_K, "price": long_mid},
            ],
        )

    return run_event_panel(
        triggers,
        structure="put_credit_vertical",
        price_one=price_one,
        chain_loader=chain_loader,
        underlying_loader=underlying_loader,
        cost_model=cost_model,
        logger=LOGGER,
    )
