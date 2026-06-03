"""Directional debit-vertical (call spread) PnL simulator — Sleeve A.

The genuinely-new build of the PR-Sleeve-A-Trend-MetaLabel campaign: the
repo has an iron-condor sim (``strategies/strategy_005_vrp_ic_index/
iron_condor_sim.py``) but **no directional option-expression sim**. This
module prices a long debit **call vertical** per trend event, held to the
**triple-barrier exit** (NOT necessarily to expiry), so the meta-labeler is
judged on *modeled option P&L*, never on the underlying price move — the
exact trap (theta / IV / spread) that flattered Strategy 005's +1.16.

It deliberately mirrors ``iron_condor_sim.py``'s shape: a pure pricing
function over a trigger panel, two injected loaders (chain + underlying),
a stable PnL/skips column contract, and a structured per-event skip reason.
It writes nothing and imports no pipeline code (Quants allow-list clean).

Per-event flow
--------------

1. **Entry date** ``T`` — load the ORATS ``hist-eod-strikes`` chain at ``T``.
2. **Expiry** — pick the expiry whose calendar-DTE is closest to
   ``target_dte`` within ``[target_dte_low, target_dte_high]`` (frozen band
   18–28; the cached ``dte18-28`` slice). Skip if no eligible expiry.
3. **Strike selection (ORATS call-delta column ``delta``):**
   - long  call = strike with call delta closest to ``long_delta`` (0.50)
   - short call = strike with call delta closest to ``short_delta`` (0.30),
     **strictly above** the long strike → a debit (long lower / short
     higher) call spread.
4. **Entry debit** = ``long_call_ask − short_call_bid`` (buy the long at the
   ask, sell the short at the bid). Skip if debit ≤ 0 or any crossed /
   missing quote. Spread width = ``short_K − long_K``; max value = width.
5. **Hold to the triple-barrier exit** ``t1`` (supplied per event):
   - ``t1`` on/after the chosen expiry → **settle at intrinsic at expiry**
     against the underlying close: ``clip(S_exp − long_K, 0, width)``.
   - ``t1`` before expiry → **mark-to-market off the exit-date chain** for
     the same (expiry, strikes): close by selling the long at its bid and
     buying the short at its ask → ``long_bid(t1) − short_ask(t1)``,
     clipped to ``[0, width]``. If the exit-date chain (or those exact
     legs) is unavailable, fall back to **intrinsic at the exit-date
     underlying close** and record ``settle_mode = "intrinsic_exit"``.
6. **Costs** — ``config/costs.yaml`` applied per leg per side: commission +
   exchange + clearing fees on every leg traded, a tier-based half-spread
   crossed on entry (2 legs) and on an off-chain exit (2 legs), plus
   sell-side regulatory fees (ORF / TAF / SEC §31). An intrinsic
   expiry settlement charges no exit cost (OCC auto-exercise;
   ``apply_commission_on_expiration: false``).
7. **net_pnl** = ``(exit_value − entry_debit) · 100 − total_cost``.

The skips DataFrame is the single source of truth for event coverage.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np
import pandas as pd
import yaml

__all__ = [
    "CostModel",
    "DebitVerticalSimSkip",
    "PNL_COLUMNS",
    "SKIP_COLUMNS",
    "simulate_debit_vertical_pnl",
]

LOGGER = logging.getLogger("sleeve_A.debit_vertical_sim")

CONTRACT_MULTIPLIER: Final[int] = 100  # shares per option contract

PNL_COLUMNS: Final[tuple[str, ...]] = (
    "ticker",
    "trade_date",
    "exit_date",
    "expiry",
    "dte",
    "long_K",
    "short_K",
    "width",
    "entry_debit",
    "exit_value",
    "settle_mode",
    "settlement_underlying",
    "pnl_dollars",
    "cost_dollars",
    "net_pnl",
    "ret_on_debit",
)

SKIP_COLUMNS: Final[tuple[str, ...]] = (
    "ticker",
    "trade_date",
    "reason",
    "detail",
)


class DebitVerticalSimSkip(RuntimeError):
    """Raised internally to short-circuit a single event with a skip reason."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail


# --- Cost model (config/costs.yaml) ------------------------------------------


def _repo_config_path() -> Path:
    # src/optionsr/sleeves/A/debit_vertical_sim.py -> repo root is parents[4]
    return Path(__file__).resolve().parents[4] / "config" / "costs.yaml"


@dataclass(frozen=True, slots=True)
class CostModel:
    """Per-leg, per-side option transaction-cost model loaded from costs.yaml.

    All dollar figures are *per contract*. ``half_spread_cents`` is the
    per-share half-spread in cents; one contract is 100 shares, so the
    dollar half-spread per contract equals the cents figure
    (``cents/100 $/share · 100 shares``).
    """

    commission_per_contract: float
    exchange_fee_per_contract: float
    clearing_fee_per_contract: float
    min_commission_per_order: float
    max_commission_pct_of_premium: float
    sec_section_31_per_dollar_notional: float
    orf_per_contract: float
    taf_per_contract: float
    mega_cap_tickers: frozenset[str]
    mega_cap_half_spread_cents: float
    large_cap_half_spread_cents: float
    mid_cap_half_spread_cents: float

    @classmethod
    def from_yaml(cls, path: Path | None = None) -> CostModel:
        if path is None:
            path = _repo_config_path()
        with Path(path).open() as fh:
            raw = yaml.safe_load(fh)
        broker = raw["broker"]
        slip = raw["slippage"]["tiers"]
        reg = raw["regulatory"]
        return cls(
            commission_per_contract=float(broker["commission_per_contract_usd"]),
            exchange_fee_per_contract=float(broker["exchange_fee_per_contract_usd"]),
            clearing_fee_per_contract=float(broker["clearing_fee_per_contract_usd"]),
            min_commission_per_order=float(broker["min_commission_per_order_usd"]),
            max_commission_pct_of_premium=float(broker["max_commission_pct_of_premium"]),
            sec_section_31_per_dollar_notional=float(reg["sec_section_31_per_dollar_notional"]),
            orf_per_contract=float(reg["orf_per_contract_usd"]),
            taf_per_contract=float(reg["taf_per_contract_usd"]),
            mega_cap_tickers=frozenset(str(t).upper() for t in slip["mega_cap"]["tickers"]),
            mega_cap_half_spread_cents=float(slip["mega_cap"]["half_spread_cents_per_contract"]),
            large_cap_half_spread_cents=float(slip["large_cap"]["half_spread_cents_per_contract"]),
            mid_cap_half_spread_cents=float(slip["mid_cap"]["half_spread_cents_per_contract"]),
        )

    def half_spread_dollars(self, ticker: str, *, iv_rank_multiplier: float = 1.0) -> float:
        """Per-contract half-spread in dollars for ``ticker``'s liquidity tier.

        mega-cap (SPY/QQQ/…) → 1.0¢; everything else defaults to the
        large-cap sector-ETF tier (2.5¢) — the conservative-for-this-universe
        choice (most of the 23 pilot ETFs are broad sector ETFs).
        """
        if ticker.upper() in self.mega_cap_tickers:
            cents = self.mega_cap_half_spread_cents
        else:
            cents = self.large_cap_half_spread_cents
        return cents * iv_rank_multiplier

    def leg_cost(
        self,
        *,
        ticker: str,
        price: float,
        side: str,
        iv_rank_multiplier: float = 1.0,
    ) -> float:
        """Total per-contract cost of trading one option leg.

        ``side`` is ``"buy"`` or ``"sell"``. Sell legs additionally incur the
        SEC §31 notional fee + ORF + TAF. The IBKR 1%-of-premium commission
        cap is applied to the broker commission.
        """
        notional = abs(price) * CONTRACT_MULTIPLIER
        commission = min(
            self.commission_per_contract,
            self.max_commission_pct_of_premium / 100.0 * notional,
        )
        cost = (
            commission
            + self.exchange_fee_per_contract
            + self.clearing_fee_per_contract
            + self.half_spread_dollars(ticker, iv_rank_multiplier=iv_rank_multiplier)
        )
        if side == "sell":
            cost += (
                self.orf_per_contract
                + self.taf_per_contract
                + self.sec_section_31_per_dollar_notional * notional
            )
        elif side != "buy":
            raise ValueError(f"side must be 'buy' or 'sell' (got {side!r})")
        return float(cost)


# --- Strike / expiry selection helpers ---------------------------------------


def _pick_expiry(chain: pd.DataFrame, *, low: int, high: int, target: int) -> pd.Timestamp:
    """Pick the expiry whose DTE is closest to ``target`` within [low, high]."""
    if "expirDate" not in chain.columns or "dte" not in chain.columns:
        raise DebitVerticalSimSkip(
            "chain_schema", f"missing expirDate/dte (got {list(chain.columns)})"
        )
    by_exp = chain.groupby("expirDate")["dte"].first()
    eligible = by_exp[(by_exp >= low) & (by_exp <= high)]
    if eligible.empty:
        raise DebitVerticalSimSkip(
            "no_eligible_expiry",
            f"no expiry in dte [{low}, {high}]; available={sorted(by_exp.tolist())}",
        )
    chosen = (eligible - target).abs().idxmin()
    return pd.Timestamp(chosen)


def _pick_long_call(exp_chain: pd.DataFrame, *, target_delta: float) -> pd.Series:
    """Long call = strike with call delta closest to ``target_delta`` (~0.50)."""
    distance = (exp_chain["delta"] - target_delta).abs()
    return exp_chain.iloc[distance.argmin()]


def _pick_short_call(
    exp_chain: pd.DataFrame, *, target_delta: float, long_strike: float
) -> pd.Series:
    """Short call = strike strictly above long, call delta closest to ~0.30."""
    candidates = exp_chain[exp_chain["strike"] > long_strike]
    if candidates.empty:
        raise DebitVerticalSimSkip("no_short_above_long", f"long_K={long_strike}")
    distance = (candidates["delta"] - target_delta).abs()
    return candidates.iloc[distance.argmin()]


def _require_quote(leg: pd.Series, field: str, label: str) -> float:
    v = leg.get(field)
    if v is None or pd.isna(v) or float(v) < 0:
        raise DebitVerticalSimSkip("missing_quote", f"{label}.{field}={v}")
    return float(v)


def _leg_in_chain(
    exit_chain: pd.DataFrame, *, expiry: pd.Timestamp, strike: float
) -> pd.Series | None:
    """Locate the (expiry, strike) row in the exit-date chain, or None."""
    rows = exit_chain[(exit_chain["expirDate"] == expiry) & (exit_chain["strike"] == strike)]
    if rows.empty:
        return None
    return rows.iloc[0]


# --- Public API --------------------------------------------------------------


def simulate_debit_vertical_pnl(
    triggers: pd.DataFrame,
    *,
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    cost_model: CostModel | None = None,
    long_delta: float = 0.50,
    short_delta: float = 0.30,
    target_dte_low: int = 18,
    target_dte_high: int = 28,
    target_dte: int = 23,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Simulate long debit call-vertical PnL on a trend-event panel.

    Args:
        triggers: One row per entry event. Required columns ``ticker``,
            ``trade_date`` (entry), ``exit_date`` (the triple-barrier ``t1``
            close date). A ``(trade_date, ticker)``-MultiIndex is reset.
        chain_loader: ``(ticker, date) -> chain_df_or_None`` over ORATS
            ``hist-eod-strikes`` columns (``strike, delta, callBidPrice,
            callAskPrice, expirDate, dte``). Called for both entry and exit
            dates. Return None / empty → skip (entry) or intrinsic fallback
            (exit).
        underlying_loader: ``(ticker, date) -> close_or_None`` for intrinsic
            settlement.
        cost_model: cost model; defaults to ``CostModel.from_yaml()``.
        long_delta / short_delta: |call-delta| targets for the long / short
            legs (0.50 / 0.30 — FROZEN).
        target_dte_low / target_dte_high / target_dte: expiry-selection band
            and target (18 / 28 / 23 — FROZEN).

    Returns:
        ``(pnl_df, skips_df)`` with columns :data:`PNL_COLUMNS` /
        :data:`SKIP_COLUMNS`.
    """
    if cost_model is None:
        cost_model = CostModel.from_yaml()

    if len(triggers) == 0:
        return (
            pd.DataFrame(columns=list(PNL_COLUMNS)),
            pd.DataFrame(columns=list(SKIP_COLUMNS)),
        )

    if isinstance(triggers.index, pd.MultiIndex) and set(triggers.index.names) >= {
        "trade_date",
        "ticker",
    }:
        flat = triggers.reset_index()
    else:
        flat = triggers.copy()

    needed = {"ticker", "trade_date", "exit_date"}
    missing = needed - set(flat.columns)
    if missing:
        raise KeyError(f"triggers missing columns {sorted(missing)}")

    pnl_rows: list[dict] = []
    skip_rows: list[dict] = []

    for _, row in flat.iterrows():
        ticker = str(row["ticker"]).upper()
        trade_date = pd.Timestamp(row["trade_date"]).date()
        exit_date = pd.Timestamp(row["exit_date"]).date()
        try:
            pnl_rows.append(
                _price_one_event(
                    ticker=ticker,
                    trade_date=trade_date,
                    exit_date=exit_date,
                    chain_loader=chain_loader,
                    underlying_loader=underlying_loader,
                    cost_model=cost_model,
                    long_delta=long_delta,
                    short_delta=short_delta,
                    target_dte_low=target_dte_low,
                    target_dte_high=target_dte_high,
                    target_dte=target_dte,
                )
            )
        except DebitVerticalSimSkip as skip:
            skip_rows.append(
                {
                    "ticker": ticker,
                    "trade_date": pd.Timestamp(trade_date),
                    "reason": skip.reason,
                    "detail": skip.detail,
                }
            )
        except Exception as exc:  # pragma: no cover — defensive
            LOGGER.warning("debit-vertical sim error %s@%s: %s", ticker, trade_date, exc)
            skip_rows.append(
                {
                    "ticker": ticker,
                    "trade_date": pd.Timestamp(trade_date),
                    "reason": "internal_error",
                    "detail": str(exc)[:200],
                }
            )

    pnl_df = pd.DataFrame(pnl_rows, columns=list(PNL_COLUMNS))
    skips_df = pd.DataFrame(skip_rows, columns=list(SKIP_COLUMNS))
    LOGGER.info(
        "debit-vertical sim: %d priced, %d skipped (%.1f%%)",
        len(pnl_df),
        len(skips_df),
        100.0 * len(skips_df) / max(1, len(pnl_df) + len(skips_df)),
    )
    return pnl_df, skips_df


def _price_one_event(
    *,
    ticker: str,
    trade_date: dt.date,
    exit_date: dt.date,
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    cost_model: CostModel,
    long_delta: float,
    short_delta: float,
    target_dte_low: int,
    target_dte_high: int,
    target_dte: int,
) -> dict:
    """Price a single event; raise :class:`DebitVerticalSimSkip` to skip it."""
    chain = chain_loader(ticker, trade_date)
    if chain is None or len(chain) == 0:
        raise DebitVerticalSimSkip("missing_chain", f"{ticker}@{trade_date}")
    chain = chain.copy()
    chain["expirDate"] = pd.to_datetime(chain["expirDate"])

    expiry = _pick_expiry(chain, low=target_dte_low, high=target_dte_high, target=target_dte)
    exp_chain = chain[chain["expirDate"] == expiry].sort_values("strike").reset_index(drop=True)

    long_call = _pick_long_call(exp_chain, target_delta=long_delta)
    long_K = float(long_call["strike"])
    short_call = _pick_short_call(exp_chain, target_delta=short_delta, long_strike=long_K)
    short_K = float(short_call["strike"])
    if short_K <= long_K:
        raise DebitVerticalSimSkip("crossed_strikes", f"short_K={short_K} <= long_K={long_K}")
    width = short_K - long_K

    long_ask = _require_quote(long_call, "callAskPrice", "long")
    short_bid = _require_quote(short_call, "callBidPrice", "short")
    entry_debit = long_ask - short_bid
    if entry_debit <= 0:
        raise DebitVerticalSimSkip("non_positive_debit", f"debit={entry_debit:.4f}")

    entry_cost = cost_model.leg_cost(
        ticker=ticker, price=long_ask, side="buy"
    ) + cost_model.leg_cost(ticker=ticker, price=short_bid, side="sell")

    exit_value, settle_mode, settle_underlying, exit_cost = _settle(
        ticker=ticker,
        exit_date=exit_date,
        expiry=expiry,
        long_K=long_K,
        short_K=short_K,
        width=width,
        chain_loader=chain_loader,
        underlying_loader=underlying_loader,
        cost_model=cost_model,
    )

    total_cost = entry_cost + exit_cost
    pnl_dollars = (exit_value - entry_debit) * CONTRACT_MULTIPLIER
    net_pnl = pnl_dollars - total_cost
    return {
        "ticker": ticker,
        "trade_date": pd.Timestamp(trade_date),
        "exit_date": pd.Timestamp(exit_date),
        "expiry": expiry,
        "dte": int(exp_chain["dte"].iloc[0]),
        "long_K": long_K,
        "short_K": short_K,
        "width": float(width),
        "entry_debit": float(entry_debit),
        "exit_value": float(exit_value),
        "settle_mode": settle_mode,
        "settlement_underlying": (
            float(settle_underlying) if settle_underlying is not None else float("nan")
        ),
        "pnl_dollars": float(pnl_dollars),
        "cost_dollars": float(total_cost),
        "net_pnl": float(net_pnl),
        "ret_on_debit": float(net_pnl / (entry_debit * CONTRACT_MULTIPLIER)),
    }


def _settle(
    *,
    ticker: str,
    exit_date: dt.date,
    expiry: pd.Timestamp,
    long_K: float,
    short_K: float,
    width: float,
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    cost_model: CostModel,
) -> tuple[float, str, float | None, float]:
    """Return ``(exit_value, settle_mode, settle_underlying, exit_cost)``.

    Three modes:
      * ``"intrinsic_expiry"`` — exit on/after expiry → intrinsic vs the
        expiry-date underlying close; no exit trade cost.
      * ``"mtm_chain"`` — exit before expiry, exit-date chain has both legs
        → sell long at bid, buy short at ask; 2-leg exit cost.
      * ``"intrinsic_exit"`` — exit before expiry but the exit-date chain /
        legs are unavailable → intrinsic vs the exit-date underlying close;
        no exit trade cost (we could not transact).
    """
    expiry_date = expiry.date()

    if exit_date >= expiry_date:
        s = underlying_loader(ticker, expiry_date)
        if s is None or not np.isfinite(s):
            raise DebitVerticalSimSkip(
                "missing_expiry_underlying", f"{ticker}@expiry={expiry_date}"
            )
        value = float(np.clip(float(s) - long_K, 0.0, width))
        return value, "intrinsic_expiry", float(s), 0.0

    # Exit before expiry: prefer off-chain mark-to-market.
    exit_chain = chain_loader(ticker, exit_date)
    if exit_chain is not None and len(exit_chain) > 0:
        ec = exit_chain.copy()
        ec["expirDate"] = pd.to_datetime(ec["expirDate"])
        long_row = _leg_in_chain(ec, expiry=expiry, strike=long_K)
        short_row = _leg_in_chain(ec, expiry=expiry, strike=short_K)
        if long_row is not None and short_row is not None:
            long_bid = long_row.get("callBidPrice")
            short_ask = short_row.get("callAskPrice")
            if (
                long_bid is not None
                and short_ask is not None
                and not pd.isna(long_bid)
                and not pd.isna(short_ask)
                and float(long_bid) >= 0
                and float(short_ask) >= 0
            ):
                value = float(np.clip(float(long_bid) - float(short_ask), 0.0, width))
                exit_cost = cost_model.leg_cost(
                    ticker=ticker, price=float(long_bid), side="sell"
                ) + cost_model.leg_cost(ticker=ticker, price=float(short_ask), side="buy")
                return value, "mtm_chain", None, exit_cost

    # Fallback: intrinsic at the exit-date underlying close.
    s = underlying_loader(ticker, exit_date)
    if s is None or not np.isfinite(s):
        raise DebitVerticalSimSkip("missing_exit_underlying", f"{ticker}@exit={exit_date}")
    value = float(np.clip(float(s) - long_K, 0.0, width))
    return value, "intrinsic_exit", float(s), 0.0
