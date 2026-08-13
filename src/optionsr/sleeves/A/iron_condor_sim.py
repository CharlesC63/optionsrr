"""Iron-condor PnL simulator for Strategy 005 (diagnostic 3 of 4).

Replaces the synthetic straddle PnL proxy + 30% flat-path injection
with a real iron-condor (16Δ-wing / 30Δ-short) priced off ORATS
``hist-eod-strikes`` and settled at expiry against the Massive-loader
underlying close. Per-event PnL is the canonical short-condor expiry
payoff net of the FOUR per-leg entry costs from the shared
:class:`~optionsr.sleeves._common.sim_helpers.CostModel`
(``config/costs.yaml``, LOCK-005 — the same schedule the vertical sims
charge).

Per-event flow
--------------

1. **Entry date** ``T`` — load the ORATS chain at ``T`` for the trigger
   ticker (one row per (strike, expiry) with combined call+put bid/ask
   and call-delta).
2. **Expiry** — pick the (calendar-DTE) closest-to-30 expiry in the
   ``[target_dte_low, target_dte_high]`` window. Skip the event if no
   eligible expiry exists.
3. **Strike selection (per ORATS call-delta; put delta = call - 1):**
   - short put  = strike with absolute put delta closest to
     ``short_delta`` (default 0.30) → call delta ≈ ``1 - 0.30 = 0.70``
   - long put   = strike with |put delta| closest to ``wing_delta``
     (default 0.16), strictly below short-put strike → call delta ≈ 0.84
   - short call = strike with call delta closest to ``short_delta``
     → call delta ≈ 0.30
   - long call  = strike with call delta closest to ``wing_delta``,
     strictly above short-call strike → call delta ≈ 0.16
4. **Entry credit** = ``(short_put_mid + short_call_mid) -
   (long_put_mid + long_call_mid)`` — the B4 mid-fill convention
   (SESSION-27 add.18): every leg fills at its own bid/ask MID and
   ``leg_cost`` charges the config half-spread on top. Skip if credit
   ≤ 0 or any crossed/missing quote side.
5. **Hold to expiry.** Settle on the underlying close at the expiry
   date (Massive-loader OHLCV).
6. **Per-event PnL (per contract)** =
   ``entry_credit - max(0, short_put_K - close) - max(0, close -
   short_call_K) + max(0, long_put_K - close) + max(0, close -
   long_call_K)``. Multiplied by 100 (contract multiplier).
7. **Cost** = the sum of four ``CostModel.leg_cost`` charges at the
   entry MID fills — ``sell`` on the two short legs, ``buy`` on the two
   long wings (fees + config half-spread per leg). Entry-only: the sim
   settles to intrinsic at expiry, and the PR-SIM-01 convention charges
   no exit transaction cost on an intrinsic expiry settlement
   (``sim_helpers`` module docstring; OCC auto-exercise / worthless
   expiry) — exactly the convention the vertical sims use.

This module is **read-only** — it does not write to S3, does not
modify production code paths, and only invokes already-existing
loaders. The skips DataFrame is the single source of truth for
event-level event coverage.

REALISM SPEC (O-5, 2026-07-10 build — the red-team-mandated statement)
----------------------------------------------------------------------

1. **Fill model — MID + half-spread charged ONCE** (amended by B4,
   SESSION-27 add.18; the O-5 original read "CROSSED SPREAD, never
   mid" — that idiom, combined with ``leg_cost``'s half-spread, paid
   the spread ~1.5x and is retired). Entry credit = (short_put_mid +
   short_call_mid) - (long_put_mid + long_call_mid); ``leg_cost``
   charges fees + the config half-spread per leg on top — the
   ``half_spread_crossed``-from-mid model ``config/costs.yaml``
   documents. Spread friction is still paid in full, exactly once.
2. **Expiry selection + management.** Calendar-DTE expiry closest to 30
   in ``[target_dte_low, target_dte_high]`` (defaults 25-45); HOLD TO
   EXPIRY, no management/rolling. Skips (no eligible expiry, crossed
   wings, non-positive credit, missing quotes, failed liquidity gate)
   are honest sample loss, reported in the skips frame.
3. **Settlement realism — KNOWN BIAS.** Settlement is the single RAW
   underlying close at expiry. American-style equity early assignment is
   NOT modeled (bias: understates short-leg losses on deep ITM /
   dividend-capture assignment). Index options are NOT handled (SPX
   monthlies settle AM on SET, not the close) — index roots carry no
   Massive stock bars, fail liquid_priced, and stay out of scope.
4. **Price-source basis.** Entry legs price off ORATS EOD chain quotes;
   settlement uses the Massive RAW close. Both are as-traded EOD prints;
   residual basis = ORATS underlying (stkPx) vs Massive close snapshot
   differences, unreconciled and assumed immaterial at EOD granularity
   (logged here so it is a stated assumption, not a silent one).
5. **R5 per-leg liquidity gate.** Every one of the FOUR actual legs must
   show open interest ≥ ``min_leg_oi`` (default 1), volume ≥
   ``min_leg_volume`` (default 1), bid > 0, and relative spread
   (ask - bid) / mid ≤ ``max_leg_rel_spread`` (default 0.60) on its own
   side's quotes. Chains lacking per-leg liquidity columns are SKIPPED
   (``liquidity_columns_missing``) — fail-closed, a name is never filled
   at fantasy prices. This gate is the difference between a real edge
   and an artifact.
6. **Delisting mid-hold — PINNED CONVENTION (R-8), KNOWN BIAS.** A
   position whose settlement print is absent at the chosen expiry (the
   name delisted / merged / was acquired between entry and expiry, so
   its bars end mid-hold) is EXCLUDED from the PnL sample via the
   structured skip ``missing_underlying_close`` — never terminal-return
   modeled (no deal-terms / final-distribution data in the lake), never
   carried at a stale mark. The campaign runner surfaces the skip
   counts into the campaign artifact (``sim_skips``) so the exclusion
   is ledger-visible, and the A1 known-debt flags disclose the bias:
   delistings correlate with extreme moves (bankruptcy collapse /
   deal-price pinning), so exclusion can flatter short-premium PnL and
   understate long-premium tail wins.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable, Sequence
from typing import Final

import numpy as np
import pandas as pd

from optionsr.sleeves._common.quote_filters import QuoteFilterConfig, filter_entry_chain
from optionsr.sleeves._common.sim_helpers import CostModel, mid_fill_price, r5_leg_liquidity_gate

__all__ = [
    "IronCondorSimSkip",
    "simulate_iron_condor_pnl",
]

LOGGER = logging.getLogger("strategy_005.iron_condor_sim")

CONTRACT_MULTIPLIER: Final[int] = 100  # shares per option contract

# Per-event PnL/skips output column set — stable schema so the label
# wiring downstream of this module can rely on column names.
PNL_COLUMNS: Final[tuple[str, ...]] = (
    "ticker",
    "trade_date",
    "expiry",
    "dte",
    "short_put_K",
    "long_put_K",
    "short_call_K",
    "long_call_K",
    "entry_credit",
    "settlement",
    "pnl_dollars",
    "pnl_pct_credit",
    "cost_dollars",
    "net_pnl",
)

SKIP_COLUMNS: Final[tuple[str, ...]] = (
    "ticker",
    "trade_date",
    "reason",
    "detail",
)


class IronCondorSimSkip(RuntimeError):
    """Raised internally to short-circuit a single event with a skip reason."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail


# --- Strike-selection helpers ------------------------------------------------


def _pick_expiry(chain: pd.DataFrame, *, low: int, high: int) -> pd.Timestamp:
    """Pick the expiry closest to 30 DTE in [low, high]. Raise skip if none."""
    if "expirDate" not in chain.columns or "dte" not in chain.columns:
        raise IronCondorSimSkip(
            "chain_schema", f"missing expirDate/dte columns (got {list(chain.columns)})"
        )
    # Group by expiry → unique DTE per expiry (chain rows share dte per expiry)
    by_exp = chain.groupby("expirDate")["dte"].first()
    eligible = by_exp[(by_exp >= low) & (by_exp <= high)]
    if eligible.empty:
        raise IronCondorSimSkip(
            "no_eligible_expiry",
            f"no expiry in dte [{low}, {high}]; available={sorted(by_exp.tolist())}",
        )
    # Closest to 30 DTE
    target = 30
    distance = (eligible - target).abs()
    chosen = distance.idxmin()
    return pd.Timestamp(chosen)


def _pick_short_put(chain: pd.DataFrame, *, target_abs_delta: float) -> pd.Series:
    """Short put = strike with |put delta| closest to target. Call delta ≈ 1 - target."""
    target_call_delta = 1.0 - target_abs_delta
    distance = (chain["delta"] - target_call_delta).abs()
    return chain.iloc[distance.idxmin()]


def _pick_long_put(
    chain: pd.DataFrame, *, target_abs_delta: float, short_put_strike: float
) -> pd.Series:
    """Long put = strike strictly below short-put strike with |put delta| closest to wing."""
    candidates = chain[chain["strike"] < short_put_strike]
    if candidates.empty:
        raise IronCondorSimSkip("no_long_put_below_short", f"short_put_K={short_put_strike}")
    target_call_delta = 1.0 - target_abs_delta
    distance = (candidates["delta"] - target_call_delta).abs()
    return candidates.iloc[distance.argmin()]


def _pick_short_call(chain: pd.DataFrame, *, target_abs_delta: float) -> pd.Series:
    """Short call = strike with call delta closest to target."""
    distance = (chain["delta"] - target_abs_delta).abs()
    return chain.iloc[distance.idxmin()]


def _pick_long_call(
    chain: pd.DataFrame, *, target_abs_delta: float, short_call_strike: float
) -> pd.Series:
    """Long call = strike strictly above short-call strike with call delta closest to wing."""
    candidates = chain[chain["strike"] > short_call_strike]
    if candidates.empty:
        raise IronCondorSimSkip("no_long_call_above_short", f"short_call_K={short_call_strike}")
    distance = (candidates["delta"] - target_abs_delta).abs()
    return candidates.iloc[distance.argmin()]


def _entry_credit(
    *,
    short_put: pd.Series,
    long_put: pd.Series,
    short_call: pd.Series,
    long_call: pd.Series,
) -> float:
    """Credit = (short mids) - (long mids); ``leg_cost`` charged on top (B4).

    The pre-check loop below is the RETAINED pre-B4 admission rail: it
    requires all four price fields present/non-negative on every leg —
    including sides the structure never trades — and labels its skips
    ``missing_quote``. B4 deliberately keeps it so the conversion changes
    ONLY the fill convention, never the admitted population beyond the
    both-sides/crossed checks ``mid_fill_price`` adds (whose skips carry
    ``missing_quote_side`` / ``crossed_quote``, the shared taxonomy). The
    resulting label split for NaN/negative vs zero sides is documented in
    the B4 measurement memo; unifying it is a B3/R1-era cleanup, not B4's.
    """
    for leg, label in (
        (short_put, "short_put"),
        (long_put, "long_put"),
        (short_call, "short_call"),
        (long_call, "long_call"),
    ):
        for px in ("callBidPrice", "callAskPrice", "putBidPrice", "putAskPrice"):
            v = leg.get(px)
            if v is None or pd.isna(v) or v < 0:
                raise IronCondorSimSkip("missing_quote", f"{label}.{px}={v}")
    # B4 mid-fill convention (SESSION-27 add.18): four mids + leg_cost on top.
    # skip_exc: IronCondorSimSkip predates OptionSimSkip and is the only class
    # this sim's event loop records structurally.
    credit = (
        mid_fill_price(
            short_put, "putBidPrice", "putAskPrice", leg="short_put", skip_exc=IronCondorSimSkip
        )
        + mid_fill_price(
            short_call, "callBidPrice", "callAskPrice", leg="short_call", skip_exc=IronCondorSimSkip
        )
        - mid_fill_price(
            long_put, "putBidPrice", "putAskPrice", leg="long_put", skip_exc=IronCondorSimSkip
        )
        - mid_fill_price(
            long_call, "callBidPrice", "callAskPrice", leg="long_call", skip_exc=IronCondorSimSkip
        )
    )
    if credit <= 0:
        raise IronCondorSimSkip("non_positive_credit", f"credit={credit:.4f}")
    return credit


def _r5_leg_liquidity_gate(
    legs: Sequence[tuple[pd.Series, str, str]],
    *,
    min_leg_oi: int,
    min_leg_volume: int,
    max_leg_rel_spread: float,
) -> None:
    """R5: every ACTUAL traded leg must be liquid on ITS OWN side, or skip.

    ``legs`` is ``(row, label, side)`` with side in {"call", "put"}. A chain
    without per-leg liquidity columns skips fail-closed — the sim never fills
    at fantasy prices (red-team rail R5).

    The implementation was HOISTED VERBATIM to the shared
    :func:`~optionsr.sleeves._common.sim_helpers.r5_leg_liquidity_gate`
    (BACKTEST_WFV_AUDIT_2026-08-04 G3) so all seven structure sims share one
    fail-closed primitive; this wrapper keeps the condor's skip class
    (:class:`IronCondorSimSkip`) and behaviour byte-identical.
    """
    r5_leg_liquidity_gate(
        legs,
        min_leg_oi=min_leg_oi,
        min_leg_volume=min_leg_volume,
        max_leg_rel_spread=max_leg_rel_spread,
        skip_exc=IronCondorSimSkip,
    )


def _expiry_pnl(
    *,
    credit: float,
    short_put_K: float,
    long_put_K: float,
    short_call_K: float,
    long_call_K: float,
    settlement: float,
) -> float:
    """Per-contract PnL at expiry (excluding cost). Times-100 applied by caller."""
    put_loss = max(0.0, short_put_K - settlement)
    call_loss = max(0.0, settlement - short_call_K)
    put_hedge = max(0.0, long_put_K - settlement)
    call_hedge = max(0.0, settlement - long_call_K)
    return credit - put_loss - call_loss + put_hedge + call_hedge


# --- Public API --------------------------------------------------------------


def simulate_iron_condor_pnl(
    triggers: pd.DataFrame,
    *,
    orats_chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    cost_model: CostModel | None = None,
    target_dte_low: int = 25,
    target_dte_high: int = 45,
    short_delta: float = 0.30,
    wing_delta: float = 0.16,
    min_leg_oi: int = 1,
    min_leg_volume: int = 1,
    max_leg_rel_spread: float = 0.60,
    quote_filter: QuoteFilterConfig | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Simulate iron-condor PnL on a trigger panel.

    Args:
        triggers: DataFrame with at minimum ``ticker`` and ``trade_date``
            columns OR a ``(trade_date, ticker)``-MultiIndex (will be
            reset). Each row is one entry event.
        orats_chain_loader: ``(ticker, trade_date) -> chain_df_or_None``.
            Chain frame must include strike, delta, callBidPrice,
            callAskPrice, putBidPrice, putAskPrice, expirDate, dte.
            Return None to signal "chain missing" → skip.
        underlying_loader: ``(ticker, expiry_date) -> close_or_None``.
            Return None to signal "underlying close missing" → skip.
        cost_model: Per-leg, per-side transaction-cost model (the shared
            PR-SIM-01 :class:`CostModel`). ``None`` -> loaded from the
            ratified ``config/costs.yaml`` via ``CostModel.from_yaml()``,
            exactly like the vertical sims; injectable for hermetic tests.
        target_dte_low / target_dte_high: DTE window for expiry selection.
        short_delta / wing_delta: |delta| targets for short / long legs.

    Returns:
        Tuple ``(pnl_df, skips_df)``.
        - ``pnl_df`` rows have ``PNL_COLUMNS``; one row per priced event.
        - ``skips_df`` rows have ``SKIP_COLUMNS``; one row per skipped
          event with a structured reason.
    """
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

    # PR-SIM-01 convention (mirrors ``run_event_panel``): ``None`` -> the
    # ratified config/costs.yaml schedule; tests inject a synthetic model.
    if cost_model is None:
        cost_model = CostModel.from_yaml()

    pnl_rows: list[dict] = []
    skip_rows: list[dict] = []

    for _, row in flat.iterrows():
        ticker = str(row["ticker"]).upper()
        trade_date = pd.Timestamp(row["trade_date"]).date()

        try:
            chain = orats_chain_loader(ticker, trade_date)
            if chain is None or chain.empty:
                raise IronCondorSimSkip("missing_chain", f"{ticker}@{trade_date}")

            # Normalise expirDate -> Timestamp for grouping.
            chain = chain.copy()
            chain["expirDate"] = pd.to_datetime(chain["expirDate"])
            # Standard quote-hygiene battery (institutional #53): report-only by
            # default (count, don't drop) so strike selection / PnL / gate
            # verdicts are byte-identical; pass a drop-mode config to enforce.
            chain = filter_entry_chain(chain, config=quote_filter, logger=LOGGER)

            expiry = _pick_expiry(chain, low=target_dte_low, high=target_dte_high)
            exp_chain = (
                chain[chain["expirDate"] == expiry].sort_values("strike").reset_index(drop=True)
            )

            short_put = _pick_short_put(exp_chain, target_abs_delta=short_delta)
            long_put = _pick_long_put(
                exp_chain,
                target_abs_delta=wing_delta,
                short_put_strike=float(short_put["strike"]),
            )
            short_call = _pick_short_call(exp_chain, target_abs_delta=short_delta)
            long_call = _pick_long_call(
                exp_chain,
                target_abs_delta=wing_delta,
                short_call_strike=float(short_call["strike"]),
            )

            # Strike-ordering sanity (long below short on puts, long above on calls)
            if float(long_put["strike"]) >= float(short_put["strike"]):
                raise IronCondorSimSkip(
                    "crossed_put_wings",
                    f"long_put_K={long_put['strike']} >= short_put_K={short_put['strike']}",
                )
            if float(long_call["strike"]) <= float(short_call["strike"]):
                raise IronCondorSimSkip(
                    "crossed_call_wings",
                    f"long_call_K={long_call['strike']} <= short_call_K={short_call['strike']}",
                )

            _r5_leg_liquidity_gate(
                [
                    (short_put, "short_put", "put"),
                    (long_put, "long_put", "put"),
                    (short_call, "short_call", "call"),
                    (long_call, "long_call", "call"),
                ],
                min_leg_oi=min_leg_oi,
                min_leg_volume=min_leg_volume,
                max_leg_rel_spread=max_leg_rel_spread,
            )

            credit = _entry_credit(
                short_put=short_put,
                long_put=long_put,
                short_call=short_call,
                long_call=long_call,
            )

            settlement = underlying_loader(ticker, expiry.date())
            if settlement is None or not np.isfinite(settlement):
                raise IronCondorSimSkip(
                    "missing_underlying_close",
                    f"{ticker}@expiry={expiry.date()}",
                )

            per_contract_pnl = _expiry_pnl(
                credit=credit,
                short_put_K=float(short_put["strike"]),
                long_put_K=float(long_put["strike"]),
                short_call_K=float(short_call["strike"]),
                long_call_K=float(long_call["strike"]),
                settlement=float(settlement),
            )
            pnl_dollars = per_contract_pnl * CONTRACT_MULTIPLIER
            # FOUR per-leg entry costs at the B4 MID fills (the same mids
            # _entry_credit priced): leg_cost adds fees + the config
            # half-spread per leg. Entry-only — intrinsic expiry settlement
            # charges no exit transaction (sim_helpers convention).
            cost_dollars = (
                cost_model.leg_cost(
                    ticker=ticker,
                    price=mid_fill_price(
                        short_put,
                        "putBidPrice",
                        "putAskPrice",
                        leg="short_put",
                        skip_exc=IronCondorSimSkip,
                    ),
                    side="sell",
                )
                + cost_model.leg_cost(
                    ticker=ticker,
                    price=mid_fill_price(
                        short_call,
                        "callBidPrice",
                        "callAskPrice",
                        leg="short_call",
                        skip_exc=IronCondorSimSkip,
                    ),
                    side="sell",
                )
                + cost_model.leg_cost(
                    ticker=ticker,
                    price=mid_fill_price(
                        long_put,
                        "putBidPrice",
                        "putAskPrice",
                        leg="long_put",
                        skip_exc=IronCondorSimSkip,
                    ),
                    side="buy",
                )
                + cost_model.leg_cost(
                    ticker=ticker,
                    price=mid_fill_price(
                        long_call,
                        "callBidPrice",
                        "callAskPrice",
                        leg="long_call",
                        skip_exc=IronCondorSimSkip,
                    ),
                    side="buy",
                )
            )
            net_pnl = pnl_dollars - cost_dollars

            pnl_rows.append(
                {
                    "ticker": ticker,
                    "trade_date": pd.Timestamp(trade_date),
                    "expiry": expiry,
                    "dte": int(exp_chain["dte"].iloc[0]),
                    "short_put_K": float(short_put["strike"]),
                    "long_put_K": float(long_put["strike"]),
                    "short_call_K": float(short_call["strike"]),
                    "long_call_K": float(long_call["strike"]),
                    "entry_credit": float(credit),
                    "settlement": float(settlement),
                    "pnl_dollars": float(pnl_dollars),
                    "pnl_pct_credit": (
                        float(per_contract_pnl / credit) if credit else float("nan")
                    ),
                    "cost_dollars": float(cost_dollars),
                    "net_pnl": float(net_pnl),
                }
            )

        except IronCondorSimSkip as skip:
            skip_rows.append(
                {
                    "ticker": ticker,
                    "trade_date": pd.Timestamp(trade_date),
                    "reason": skip.reason,
                    "detail": skip.detail,
                }
            )
        except Exception as exc:
            LOGGER.warning("iron-condor sim error on %s@%s: %s", ticker, trade_date, exc)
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
        "iron-condor sim: %d priced, %d skipped (%.1f%%)",
        len(pnl_df),
        len(skips_df),
        100.0 * len(skips_df) / max(1, len(pnl_df) + len(skips_df)),
    )
    return pnl_df, skips_df
