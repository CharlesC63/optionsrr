"""Directional debit-vertical (call spread) PnL simulator — Sleeve A.

The genuinely-new build of the PR-Sleeve-A-Trend-MetaLabel campaign: the
repo has an iron-condor sim (``strategies/strategy_005_vrp_ic_index/
iron_condor_sim.py``) but **no directional option-expression sim**. This
module prices a long debit **call vertical** per trend event, held to the
**triple-barrier exit** when the caller supplies one (NOT necessarily to
expiry) and to the chosen expiry otherwise, so the meta-labeler is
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
   ``target_dte`` within ``[target_dte_low, target_dte_high]`` (default band
   18-28, target 23 — the original frozen behaviour; configurable per
   campaign since PR-SIM-DV-FIX, e.g. the Squeeze-Ultra etch's ~30 DTE).
   Skip if no eligible expiry.
3. **Strike selection (ORATS call-delta column ``delta``):**
   - long  call = strike with call delta closest to ``long_delta``
     (default 0.50)
   - short call = strike with call delta closest to ``short_delta``
     (default 0.30), **strictly above** the long strike → a debit (long
     lower / short higher) call spread.
4. **Entry debit** = ``long_call_mid − short_call_mid`` — the B4 mid-fill
   convention (SESSION-27 add.18): each leg fills at its own bid/ask MID
   and ``leg_cost`` charges the config half-spread on top (the pre-B4
   ask/bid crossing double-counted the spread). Skip if debit ≤ 0 or any
   crossed / missing quote side. Spread width = ``short_K − long_K``; max
   value = width.
5. **Hold to the triple-barrier exit** ``t1`` (optional per event; when the
   ``exit_date`` column is absent — the campaign runner's LOCK-031
   one-row-per-(ticker, trade_date) trigger frame — the sim self-determines
   the hold: to the chosen expiry, settled at intrinsic, exactly like the
   iron-condor and PR-SIM-01 sims):
   - ``t1`` on/after the chosen expiry → **settle at intrinsic at expiry**
     against the underlying close: ``clip(S_exp − long_K, 0, width)``.
   - ``t1`` before expiry → **mark-to-market off the exit-date chain** for
     the same (expiry, strikes): close at the legs' MIDs →
     ``long_mid(t1) − short_mid(t1)``, clipped to ``[0, width]``, with
     exit ``leg_cost`` charged on top (B4 convention). If the exit-date
     chain (or those exact legs, or EITHER side of either leg's quote)
     is unavailable — or an exit market is crossed — fall back to
     **intrinsic at the exit-date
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
from typing import Final

import numpy as np
import pandas as pd

from optionsr.sleeves._common.quote_filters import QuoteFilterConfig, filter_entry_chain
from optionsr.sleeves._common.sim_helpers import (
    CONTRACT_MULTIPLIER,
    CostModel,
    OptionSimSkip,
    _leg_in_chain,
    _pick_expiry,
    _repo_config_path,
    _require_quote,
    mid_fill_price,
    r5_leg_liquidity_gate,
)

__all__ = [
    "CONTRACT_MULTIPLIER",
    "CostModel",
    "DebitVerticalSimSkip",
    "OptionSimSkip",
    "PNL_COLUMNS",
    "SKIP_COLUMNS",
    "simulate_debit_vertical_pnl",
    # Re-exported for back-compat — moved to sleeves/_common/sim_helpers.py
    # (PR-SIM-01). Importers of these names from this module still resolve.
    "_leg_in_chain",
    "_pick_expiry",
    "_repo_config_path",
    "_require_quote",
]

LOGGER = logging.getLogger("sleeve_A.debit_vertical_sim")

# The original frozen parameters (PR-Sleeve-A-Trend-MetaLabel), now the
# ``None`` -> default resolution targets of the configurable signature
# (PR-SIM-DV-FIX): a call that passes no overrides prices exactly as before.
DEFAULT_LONG_DELTA: Final[float] = 0.50
DEFAULT_SHORT_DELTA: Final[float] = 0.30
DEFAULT_TARGET_DTE_LOW: Final[int] = 18
DEFAULT_TARGET_DTE_HIGH: Final[int] = 28
DEFAULT_TARGET_DTE: Final[int] = 23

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


class DebitVerticalSimSkip(OptionSimSkip):
    """Raised internally to short-circuit a single event with a skip reason.

    Subclasses the shared :class:`OptionSimSkip` (PR-SIM-01) so the moved
    helpers (which raise the base) and this module's own raises are caught by a
    single ``except OptionSimSkip`` in the event loop; the ``reason`` / ``detail``
    contract is unchanged.
    """


# --- Strike / expiry selection helpers ---------------------------------------
# ``CostModel``, ``_repo_config_path``, ``_pick_expiry``, ``_require_quote`` and
# ``_leg_in_chain`` were moved to ``sleeves/_common/sim_helpers.py`` (PR-SIM-01)
# and are imported above; the call-specific strike pickers stay local.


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


# --- Public API --------------------------------------------------------------


def simulate_debit_vertical_pnl(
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
    quote_filter: QuoteFilterConfig | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Simulate long debit call-vertical PnL on a trend-event panel.

    Args:
        triggers: One row per entry event. Required columns ``ticker``,
            ``trade_date`` (entry). Optional column ``exit_date`` (the
            triple-barrier ``t1`` close date); when absent — or NaT/None on a
            given row — the sim self-determines that event's hold: to the
            chosen expiry, settled at intrinsic (PR-SIM-DV-FIX; the
            iron-condor convention) — so the campaign runner's
            ``[ticker, trade_date]`` trigger frame (the LOCK-031 structural
            unit) prices without knowing exit dates.
            A ``(trade_date, ticker)``-MultiIndex is reset.
        chain_loader: ``(ticker, date) -> chain_df_or_None`` over ORATS
            ``hist-eod-strikes`` columns (``strike, delta, callBidPrice,
            callAskPrice, expirDate, dte``). Called for both entry and exit
            dates. Return None / empty → skip (entry) or intrinsic fallback
            (exit).
        underlying_loader: ``(ticker, date) -> close_or_None`` for intrinsic
            settlement.
        cost_model: cost model; defaults to ``CostModel.from_yaml()``.
        long_delta / short_delta: |call-delta| targets for the long / short
            legs; ``None`` -> the original frozen defaults (0.50 / 0.30).
        target_dte_low / target_dte_high / target_dte: expiry-selection band
            and target; ``None`` -> the original frozen defaults (18 / 28 /
            23). The PR-SIM-01 uniform-dispatch convention: the campaign
            runner passes the EdgeSpec's values verbatim and ``None`` means
            "the sim's own default".
        min_leg_oi / min_leg_volume / max_leg_rel_spread: the shared R5
            per-leg liquidity gate (``sim_helpers.r5_leg_liquidity_gate``,
            fail-closed) applied to BOTH entry legs; defaults carried
            VERBATIM from the iron-condor sim's code-default site
            (BACKTEST_WFV_AUDIT_2026-08-04 G3).

    Returns:
        ``(pnl_df, skips_df)`` with columns :data:`PNL_COLUMNS` /
        :data:`SKIP_COLUMNS`.
    """
    if cost_model is None:
        cost_model = CostModel.from_yaml()

    ld = DEFAULT_LONG_DELTA if long_delta is None else float(long_delta)
    sd = DEFAULT_SHORT_DELTA if short_delta is None else float(short_delta)
    dte_low = DEFAULT_TARGET_DTE_LOW if target_dte_low is None else int(target_dte_low)
    dte_high = DEFAULT_TARGET_DTE_HIGH if target_dte_high is None else int(target_dte_high)
    dte_target = DEFAULT_TARGET_DTE if target_dte is None else int(target_dte)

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

    needed = {"ticker", "trade_date"}
    missing = needed - set(flat.columns)
    if missing:
        raise KeyError(f"triggers missing columns {sorted(missing)}")
    has_exit_date = "exit_date" in flat.columns

    pnl_rows: list[dict] = []
    skip_rows: list[dict] = []

    for _, row in flat.iterrows():
        ticker = str(row["ticker"]).upper()
        trade_date = pd.Timestamp(row["trade_date"]).date()
        # Per-row optionality matches the column-level contract: a NaT/None
        # exit_date in a mixed triple-barrier frame self-determines the hold
        # exactly like an absent column (it must not leak NaT into _settle's
        # date comparison, which would degrade to an internal_error skip).
        raw_exit = row["exit_date"] if has_exit_date else None
        exit_date = None if raw_exit is None or pd.isna(raw_exit) else pd.Timestamp(raw_exit).date()
        try:
            pnl_rows.append(
                _price_one_event(
                    ticker=ticker,
                    trade_date=trade_date,
                    exit_date=exit_date,
                    chain_loader=chain_loader,
                    underlying_loader=underlying_loader,
                    cost_model=cost_model,
                    long_delta=ld,
                    short_delta=sd,
                    target_dte_low=dte_low,
                    target_dte_high=dte_high,
                    target_dte=dte_target,
                    min_leg_oi=min_leg_oi,
                    min_leg_volume=min_leg_volume,
                    max_leg_rel_spread=max_leg_rel_spread,
                    quote_filter=quote_filter,
                )
            )
        except OptionSimSkip as skip:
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
    exit_date: dt.date | None,
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    cost_model: CostModel,
    long_delta: float,
    short_delta: float,
    target_dte_low: int,
    target_dte_high: int,
    target_dte: int,
    min_leg_oi: int,
    min_leg_volume: int,
    max_leg_rel_spread: float,
    quote_filter: QuoteFilterConfig | None = None,
) -> dict:
    """Price a single event; raise :class:`DebitVerticalSimSkip` to skip it.

    ``exit_date=None`` (no caller-supplied triple-barrier ``t1``) holds the
    spread to the chosen expiry and settles at intrinsic — the same
    self-determined hold as the iron-condor / PR-SIM-01 sims.

    ``quote_filter`` runs the standard quote-hygiene battery
    (:mod:`optionsr.sleeves._common.quote_filters`, institutional #53) over the
    entry chain before strike selection. Default (``None`` -> report mode) is a
    count-only pass that leaves the chain untouched — selection, PnL and every
    gate verdict are byte-identical to the pre-battery behaviour.
    """
    chain = chain_loader(ticker, trade_date)
    if chain is None or len(chain) == 0:
        raise DebitVerticalSimSkip("missing_chain", f"{ticker}@{trade_date}")
    chain = chain.copy()
    chain["expirDate"] = pd.to_datetime(chain["expirDate"])
    chain = filter_entry_chain(chain, config=quote_filter, logger=LOGGER)

    expiry = _pick_expiry(chain, low=target_dte_low, high=target_dte_high, target=target_dte)
    if exit_date is None:
        exit_date = expiry.date()
    exp_chain = chain[chain["expirDate"] == expiry].sort_values("strike").reset_index(drop=True)

    long_call = _pick_long_call(exp_chain, target_delta=long_delta)
    long_K = float(long_call["strike"])
    short_call = _pick_short_call(exp_chain, target_delta=short_delta, long_strike=long_K)
    short_K = float(short_call["strike"])
    if short_K <= long_K:
        raise DebitVerticalSimSkip("crossed_strikes", f"short_K={short_K} <= long_K={long_K}")
    width = short_K - long_K

    # R5 per-leg liquidity gate (shared, fail-closed) on BOTH actual entry
    # legs — same placement as the iron-condor sim: after leg selection,
    # before quote validation/pricing (BACKTEST_WFV_AUDIT_2026-08-04 G3).
    r5_leg_liquidity_gate(
        [(long_call, "long_call", "call"), (short_call, "short_call", "call")],
        min_leg_oi=min_leg_oi,
        min_leg_volume=min_leg_volume,
        max_leg_rel_spread=max_leg_rel_spread,
        skip_exc=DebitVerticalSimSkip,
    )

    # B4 mid-fill convention (SESSION-27 add.18): mids + leg_cost on top.
    long_mid = mid_fill_price(long_call, "callBidPrice", "callAskPrice", leg="long")
    short_mid = mid_fill_price(short_call, "callBidPrice", "callAskPrice", leg="short")
    entry_debit = long_mid - short_mid
    if entry_debit <= 0:
        raise DebitVerticalSimSkip("non_positive_debit", f"debit={entry_debit:.4f}")

    entry_cost = cost_model.leg_cost(
        ticker=ticker, price=long_mid, side="buy"
    ) + cost_model.leg_cost(ticker=ticker, price=short_mid, side="sell")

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
        two-sided → close both legs at their MIDs + 2-leg exit ``leg_cost``
        (B4, SESSION-27 add.18; old: sell long at bid / buy short at ask).
      * ``"intrinsic_exit"`` — exit before expiry but the exit-date chain /
        legs are unavailable, a leg is missing either quote side, or its
        market is crossed → intrinsic vs the exit-date underlying close;
        no exit trade cost (we could not transact).

    Delisting mid-hold — pinned convention (R-8): a missing settlement print
    (``missing_expiry_underlying`` on the expiry path,
    ``missing_exit_underlying`` on the pre-expiry fallback) EXCLUDES the event
    from the PnL sample as a structured skip — never terminal-return modeled,
    never a stale carry-forward mark. The campaign runner surfaces skip counts
    into the campaign artifact (``sim_skips``); the exclusion bias is disclosed
    in the A1 known-debt flags.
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
            # B4 mid-fill convention on the EXIT crossing too (add.18): both
            # legs mark at their own mids + leg_cost; a leg missing either
            # side OR a crossed market falls back to the intrinsic path
            # below (tolerance kept).
            try:
                long_mid = mid_fill_price(long_row, "callBidPrice", "callAskPrice", leg="exit_long")
                short_mid = mid_fill_price(
                    short_row, "callBidPrice", "callAskPrice", leg="exit_short"
                )
            except OptionSimSkip:
                long_mid = None
            if long_mid is not None:
                value = float(np.clip(long_mid - short_mid, 0.0, width))
                exit_cost = cost_model.leg_cost(
                    ticker=ticker, price=long_mid, side="sell"
                ) + cost_model.leg_cost(ticker=ticker, price=short_mid, side="buy")
                return value, "mtm_chain", None, exit_cost

    # Fallback: intrinsic at the exit-date underlying close.
    s = underlying_loader(ticker, exit_date)
    if s is None or not np.isfinite(s):
        raise DebitVerticalSimSkip("missing_exit_underlying", f"{ticker}@exit={exit_date}")
    value = float(np.clip(float(s) - long_K, 0.0, width))
    return value, "intrinsic_exit", float(s), 0.0
