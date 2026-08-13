"""Shared option-structure sim primitives (PR-SIM-01).

Extracted from ``sleeves/A/debit_vertical_sim.py`` so the Sleeve-A directional /
vertical PnL simulators share ONE cost model, ONE expiry/strike-selection path,
ONE quote-validation rule, ONE structured-skip convention, and ONE PnL column
contract. ``debit_vertical_sim`` re-exports the moved names (``CostModel``,
``_pick_expiry``, ``_require_quote``, ``_leg_in_chain``, ``_repo_config_path``)
for back-compat; the five PR-SIM-01 sims import from here.

ORATS chain convention (``hist-eod-strikes`` wide rows): ``strike``, ``delta``
(the **call** delta), ``callBidPrice/callAskPrice``, ``putBidPrice/putAskPrice``,
``expirDate``, ``dte``. The put delta is ``call_delta - 1``, so a put's absolute
delta at a strike is ``1 - call_delta`` — :func:`pick_put_by_abs_delta` maps a
target ``|put delta|`` onto the call-delta column accordingly.

Settlement convention (the PR-SIM-01 sims): self-determined exit — pick the
expiry nearest ``target_dte`` inside ``[low, high]`` and **mark to intrinsic at
that expiry** against the underlying close (the campaign runner supplies only
``ticker``/``trade_date``, so the sim owns the hold, exactly like the
iron-condor sim). No exit transaction cost is charged on an intrinsic expiry
settlement (OCC auto-exercise / worthless expiry).

Delisting mid-hold — pinned convention (R-8): when the settlement-date
underlying print is absent (the name delisted / merged / was acquired between
entry and the chosen expiry, so its bars end mid-hold), the event raises the
structured skip ``missing_settlement_underlying`` and is EXCLUDED from the PnL
sample — never terminal-return modeled, never carried at a stale mark. The
campaign runner surfaces skip counts into the campaign artifact
(``sim_skips``) so the exclusion is ledger-visible; the exclusion bias
(delistings correlate with extreme moves) is disclosed in the A1 known-debt
flags.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import numpy as np
import pandas as pd
import yaml

from optionsr.sleeves._common.quote_filters import QuoteFilterConfig, filter_entry_chain

__all__ = [
    "CONTRACT_MULTIPLIER",
    "PNL_COLUMNS",
    "SKIP_COLUMNS",
    "SLIPPAGE_TIERS",
    "CostModel",
    "OptionSimSkip",
    "QuoteFilterConfig",
    "filter_entry_chain",
    "load_entry_chain",
    "pick_call_by_delta",
    "pick_put_by_abs_delta",
    "pnl_row",
    "r5_leg_liquidity_gate",
    "run_event_panel",
    "settle_underlying_close",
]

CONTRACT_MULTIPLIER: Final[int] = 100  # shares per option contract

# Shared PnL / skip schema for every PR-SIM-01 structure. ``net_pnl`` is the
# column the campaign runner's ``_series`` join consumes; the rest are
# diagnostics. ``entry_credit_or_debit`` is always a positive premium (a debit
# for long structures, a credit for short structures; ``is_credit`` disambiguates).
PNL_COLUMNS: Final[tuple[str, ...]] = (
    "ticker",
    "trade_date",
    "expiry",
    "dte",
    "structure",
    "entry_credit_or_debit",
    "is_credit",
    "settlement_underlying",
    "pnl_dollars",
    "pnl_pct",
    "cost_dollars",
    "net_pnl",
    "legs_json",
)

SKIP_COLUMNS: Final[tuple[str, ...]] = ("ticker", "trade_date", "reason", "detail")


class OptionSimSkip(RuntimeError):
    """Raised internally to short-circuit a single event with a skip reason.

    Per-structure sims subclass this (``LongCallSimSkip`` etc.) so callers can
    still catch a named type, while the shared :func:`run_event_panel` catches
    the base and records ``reason``/``detail`` into the skips frame.
    """

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail


# --- Cost model (config/costs.yaml) ------------------------------------------


def _repo_config_path() -> Path:
    # src/optionsr/sleeves/_common/sim_helpers.py -> repo root is parents[4]
    return Path(__file__).resolve().parents[4] / "config" / "costs.yaml"


# The four slippage tiers of config/costs.yaml, in resolution order.
SLIPPAGE_TIERS: Final[tuple[str, ...]] = ("mega_cap", "large_cap", "mid_cap", "small_cap")


@dataclass(frozen=True, slots=True)
class CostModel:
    """Per-leg, per-side option transaction-cost model loaded from costs.yaml.

    All dollar figures are *per contract*. ``half_spread_cents`` is the
    per-share half-spread in cents; one contract is 100 shares, so the dollar
    half-spread per contract equals the cents figure (``cents/100 $/share · 100
    shares``). Moved verbatim from ``debit_vertical_sim`` (PR-SIM-01).

    Tier membership is config-driven: each slippage tier may declare an
    optional ``tickers`` list, and the slippage block may declare an optional
    ``default_tier`` for every undeclared name (absent both, the historical
    large-cap fallback applies). A ticker in two tiers is a load-time error —
    membership must be deterministic, never order-dependent.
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
    small_cap_half_spread_cents: float
    large_cap_tickers: frozenset[str] = frozenset()
    mid_cap_tickers: frozenset[str] = frozenset()
    small_cap_tickers: frozenset[str] = frozenset()
    default_tier: str = "large_cap"

    def __post_init__(self) -> None:
        if self.default_tier not in SLIPPAGE_TIERS:
            raise ValueError(
                f"default_tier must be one of {SLIPPAGE_TIERS} (got {self.default_tier!r})"
            )
        seen: dict[str, str] = {}
        for tier in SLIPPAGE_TIERS:
            for sym in getattr(self, f"{tier}_tickers"):
                if sym in seen:
                    raise ValueError(
                        f"ticker {sym!r} appears in both {seen[sym]!r} and {tier!r} "
                        f"slippage tiers; membership must be unambiguous"
                    )
                seen[sym] = tier

    @classmethod
    def from_yaml(cls, path: Path | None = None) -> CostModel:
        if path is None:
            path = _repo_config_path()
        with Path(path).open() as fh:
            raw = yaml.safe_load(fh)
        broker = raw["broker"]
        slippage = raw["slippage"]
        slip = slippage["tiers"]
        reg = raw["regulatory"]

        def _tickers(tier: str) -> frozenset[str]:
            return frozenset(str(t).upper() for t in slip[tier].get("tickers", ()))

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
            small_cap_half_spread_cents=float(slip["small_cap"]["half_spread_cents_per_contract"]),
            large_cap_tickers=_tickers("large_cap"),
            mid_cap_tickers=_tickers("mid_cap"),
            small_cap_tickers=_tickers("small_cap"),
            default_tier=str(slippage.get("default_tier", "large_cap")),
        )

    def tier_for(self, ticker: str) -> str:
        """Slippage-tier name for ``ticker``: exact membership in a declared
        ``tickers`` list, else ``default_tier``. Load-time validation guarantees
        the tier sets are disjoint, so the lookup order cannot matter."""
        sym = ticker.upper()
        for tier in SLIPPAGE_TIERS:
            if sym in getattr(self, f"{tier}_tickers"):
                return tier
        return self.default_tier

    def half_spread_dollars(self, ticker: str, *, iv_rank_multiplier: float = 1.0) -> float:
        """Per-contract half-spread in dollars for ``ticker``'s liquidity tier.

        The tier comes from :meth:`tier_for` (declared membership, else
        ``default_tier``). Under the ratified costs.yaml (LOCK-005 am-001,
        2026-07-30): mega_cap and the 13-name pilot ETF roster resolve by
        membership, XSP is mid_cap by membership, and every undeclared name —
        including the ~12,252-ticker ORATS screen universe — gets the mid_cap
        ``default_tier`` (the file's own "universe baseline"). Derivation:
        optionsr_logs/memos/COSTS_TIER_PROPOSAL_2026-07-30.md.
        """
        cents = {
            "mega_cap": self.mega_cap_half_spread_cents,
            "large_cap": self.large_cap_half_spread_cents,
            "mid_cap": self.mid_cap_half_spread_cents,
            "small_cap": self.small_cap_half_spread_cents,
        }[self.tier_for(ticker)]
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
        SEC §31 notional fee + ORF + TAF. The 1%-of-premium commission cap is
        applied to the broker commission.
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


# --- Expiry / strike / quote selection ---------------------------------------


def _pick_expiry(chain: pd.DataFrame, *, low: int, high: int, target: int) -> pd.Timestamp:
    """Pick the expiry whose DTE is closest to ``target`` within [low, high]."""
    if "expirDate" not in chain.columns or "dte" not in chain.columns:
        raise OptionSimSkip("chain_schema", f"missing expirDate/dte (got {list(chain.columns)})")
    by_exp = chain.groupby("expirDate")["dte"].first()
    eligible = by_exp[(by_exp >= low) & (by_exp <= high)]
    if eligible.empty:
        raise OptionSimSkip(
            "no_eligible_expiry",
            f"no expiry in dte [{low}, {high}]; available={sorted(by_exp.tolist())}",
        )
    chosen = (eligible - target).abs().idxmin()
    return pd.Timestamp(chosen)


def pick_call_by_delta(
    exp_chain: pd.DataFrame,
    *,
    target_delta: float,
    above: float | None = None,
    below: float | None = None,
) -> pd.Series:
    """Row whose **call** delta is closest to ``target_delta``.

    ``above`` / ``below`` constrain selection to strikes strictly above / below a
    reference strike (used to enforce vertical leg ordering). Raises
    :class:`OptionSimSkip` when no strike satisfies the constraint.
    """
    cands = exp_chain
    if above is not None:
        cands = cands[cands["strike"] > above]
    if below is not None:
        cands = cands[cands["strike"] < below]
    if len(cands) == 0:
        raise OptionSimSkip(
            "no_strike_in_range",
            f"no strike with above={above} below={below} (target call delta {target_delta})",
        )
    distance = (cands["delta"] - target_delta).abs()
    return cands.iloc[int(distance.to_numpy().argmin())]


def pick_put_by_abs_delta(
    exp_chain: pd.DataFrame,
    *,
    target_abs_delta: float,
    above: float | None = None,
    below: float | None = None,
) -> pd.Series:
    """Row whose **|put delta|** is closest to ``target_abs_delta``.

    Put delta = call delta - 1, so ``|put delta| = 1 - call_delta``; the target
    maps onto the call-delta column as ``1 - target_abs_delta``.
    """
    return pick_call_by_delta(
        exp_chain, target_delta=1.0 - target_abs_delta, above=above, below=below
    )


def _require_quote(leg: pd.Series, field: str, label: str) -> float:
    v = leg.get(field)
    if v is None or pd.isna(v) or float(v) < 0:
        raise OptionSimSkip("missing_quote", f"{label}.{field}={v}")
    return float(v)


def mid_fill_price(
    row: pd.Series,
    bid_field: str,
    ask_field: str,
    *,
    leg: str = "",
    skip_exc: type[Exception] = OptionSimSkip,
) -> float:
    """The B4 fill convention (SESSION-27 add.18): every leg fills at its own
    bid/ask MID; ``CostModel.leg_cost`` (fees + half-spread) is charged on top.

    This implements the ``half_spread_crossed``-from-mid model that
    ``config/costs.yaml`` documents — replacing the pre-B4 idiom (fill at
    bid/ask AND charge half-spread again ≈ 1.5x the spread paid). A leg
    missing EITHER side, a non-positive side, or a crossed market skips
    LOUDLY — never a silent one-sided price. Population effects of the
    both-sides requirement are part of the B4 before/after measurement.

    ``skip_exc`` is the per-sim structured-skip class, constructed as
    ``skip_exc(reason, detail)`` — the same seam ``r5_leg_liquidity_gate``
    carries, needed because ``IronCondorSimSkip`` predates and does not
    subclass :class:`OptionSimSkip`: a bare base-class raise inside the
    condor's event loop would be recorded as ``internal_error``.
    """
    bid = row.get(bid_field)
    ask = row.get(ask_field)
    if bid is None or pd.isna(bid) or float(bid) <= 0:
        raise skip_exc("missing_quote_side", f"{leg}.{bid_field}={bid}")
    if ask is None or pd.isna(ask) or float(ask) <= 0:
        raise skip_exc("missing_quote_side", f"{leg}.{ask_field}={ask}")
    bid_f, ask_f = float(bid), float(ask)
    if bid_f > ask_f:
        raise skip_exc("crossed_quote", f"{leg}: bid {bid_f} > ask {ask_f}")
    return (bid_f + ask_f) / 2.0


def _leg_in_chain(
    exit_chain: pd.DataFrame, *, expiry: pd.Timestamp, strike: float
) -> pd.Series | None:
    """Locate the (expiry, strike) row in a chain, or None."""
    rows = exit_chain[(exit_chain["expirDate"] == expiry) & (exit_chain["strike"] == strike)]
    if rows.empty:
        return None
    return rows.iloc[0]


def settle_underlying_close(
    underlying_loader: Callable[[str, dt.date], float | None],
    ticker: str,
    on_date: dt.date,
) -> float:
    """Underlying close for intrinsic settlement; skip if missing/non-finite.

    R-8 pinned convention: a missing print here is the delisting-mid-hold shape
    (bars end before the sim's exit date) — the event is excluded as the
    structured skip ``missing_settlement_underlying``, never terminal-return
    modeled or carried at a stale mark (module docstring, "Delisting mid-hold").
    """
    s = underlying_loader(ticker, on_date)
    if s is None or not np.isfinite(s):
        raise OptionSimSkip("missing_settlement_underlying", f"{ticker}@{on_date}")
    return float(s)


# --- R5 per-leg liquidity gate (shared, fail-closed) --------------------------


def r5_leg_liquidity_gate(
    legs: Sequence[tuple[pd.Series, str, str]],
    *,
    min_leg_oi: int = 1,
    min_leg_volume: int = 1,
    max_leg_rel_spread: float = 0.60,
    skip_exc: type[Exception] = OptionSimSkip,
) -> None:
    """R5: every ACTUAL traded leg must be liquid on ITS OWN side, or skip.

    Hoisted VERBATIM from ``sleeves/A/iron_condor_sim.py`` (O-5 red-team rail
    R5) so all seven structure sims share ONE fail-closed liquidity primitive
    with one skip-reason taxonomy (BACKTEST_WFV_AUDIT_2026-08-04 G3: the
    economics screen must not compare liquidity-screened condor economics
    against fantasy-liquidity economics elsewhere).

    ``legs`` is ``(row, label, side)`` with side in ``{"call", "put"}``; the
    row must carry ``{side}OpenInterest`` / ``{side}Volume`` /
    ``{side}BidPrice`` / ``{side}AskPrice``. A chain without per-leg liquidity
    columns skips fail-closed (``liquidity_columns_missing``) — a sim never
    fills at fantasy prices.

    The parameter defaults (``1`` / ``1`` / ``0.60``) are carried VERBATIM
    from the condor sim's code-default site (``iron_condor_sim.py``,
    ``simulate_iron_condor_pnl``); they are code defaults, NOT operator
    config — relocating them into operator-set config is a separate operator
    act (LOCK-040 §D6.1; audit §2 correction to Gap 3).

    ``skip_exc`` is the per-sim structured-skip class, constructed as
    ``skip_exc(reason, detail)`` — the condor passes ``IronCondorSimSkip``
    (which predates :class:`OptionSimSkip`) so its skip taxonomy and catch
    semantics stay byte-identical.
    """
    for leg, label, side in legs:
        oi_col = f"{side}OpenInterest"
        vol_col = f"{side}Volume"
        bid_col = f"{side}BidPrice"
        ask_col = f"{side}AskPrice"
        oi = leg.get(oi_col)
        vol = leg.get(vol_col)
        if oi is None or vol is None or pd.isna(oi) or pd.isna(vol):
            raise skip_exc(
                "liquidity_columns_missing",
                f"{label}: chain lacks {oi_col}/{vol_col} — R5 gate is fail-closed",
            )
        if float(oi) < min_leg_oi or float(vol) < min_leg_volume:
            raise skip_exc(
                "leg_liquidity",
                f"{label}: oi={oi} vol={vol} (need oi>={min_leg_oi}, vol>={min_leg_volume})",
            )
        bid_raw = leg.get(bid_col)
        ask_raw = leg.get(ask_col)
        # pd.isna-guard BEFORE float(): a pd.NA on a nullable/object-dtype
        # chain would raise TypeError inside float() and land as
        # internal_error instead of a structured skip (B4 verifier finding;
        # mirrors this gate's own oi/vol handling above).
        bid = float("nan") if bid_raw is None or pd.isna(bid_raw) else float(bid_raw)
        ask = float("nan") if ask_raw is None or pd.isna(ask_raw) else float(ask_raw)
        if not (bid > 0.0):
            raise skip_exc("leg_liquidity", f"{label}: bid={bid} (need bid>0)")
        mid = (bid + ask) / 2.0
        rel_spread = (ask - bid) / mid if mid > 0 else float("inf")
        if rel_spread > max_leg_rel_spread:
            raise skip_exc(
                "leg_liquidity",
                f"{label}: rel_spread={rel_spread:.3f} > cap {max_leg_rel_spread}",
            )


# --- Output row + per-event panel runner -------------------------------------


def pnl_row(
    *,
    ticker: str,
    trade_date: dt.date,
    expiry: pd.Timestamp,
    dte: int,
    structure: str,
    entry_premium: float,
    is_credit: bool,
    settlement_underlying: float,
    pnl_dollars: float,
    cost_dollars: float,
    legs: list[Mapping[str, Any]],
) -> dict[str, Any]:
    """Build one :data:`PNL_COLUMNS` row. ``entry_premium`` is the positive debit
    (long) or credit (short); ``pnl_dollars`` excludes cost; ``net_pnl`` is
    ``pnl_dollars - cost_dollars``; ``pnl_pct`` is net return on premium."""
    net_pnl = pnl_dollars - cost_dollars
    premium_notional = abs(entry_premium) * CONTRACT_MULTIPLIER
    return {
        "ticker": ticker,
        "trade_date": pd.Timestamp(trade_date),
        "expiry": expiry,
        "dte": int(dte),
        "structure": structure,
        "entry_credit_or_debit": float(entry_premium),
        "is_credit": bool(is_credit),
        "settlement_underlying": float(settlement_underlying),
        "pnl_dollars": float(pnl_dollars),
        "pnl_pct": float(net_pnl / premium_notional) if premium_notional else float("nan"),
        "cost_dollars": float(cost_dollars),
        "net_pnl": float(net_pnl),
        "legs_json": json.dumps(list(legs)),
    }


def run_event_panel(
    triggers: pd.DataFrame,
    *,
    structure: str,
    price_one: Callable[..., dict[str, Any]],
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    cost_model: CostModel | None,
    logger: logging.Logger,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Shared per-event loop for the PR-SIM-01 sims.

    Resets a ``(trade_date, ticker)``-MultiIndex, validates the ``ticker`` /
    ``trade_date`` columns, calls ``price_one(ticker=..., trade_date=...,
    chain_loader=..., underlying_loader=..., cost_model=...)`` per event, and
    collects priced rows + structured skips. ``price_one`` raises
    :class:`OptionSimSkip` (or a subclass) to skip a single event.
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

    missing = {"ticker", "trade_date"} - set(flat.columns)
    if missing:
        raise KeyError(f"triggers missing columns {sorted(missing)}")

    pnl_rows: list[dict[str, Any]] = []
    skip_rows: list[dict[str, Any]] = []

    for _, row in flat.iterrows():
        ticker = str(row["ticker"]).upper()
        trade_date = pd.Timestamp(row["trade_date"]).date()
        try:
            pnl_rows.append(
                price_one(
                    ticker=ticker,
                    trade_date=trade_date,
                    chain_loader=chain_loader,
                    underlying_loader=underlying_loader,
                    cost_model=cost_model,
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
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("%s sim error %s@%s: %s", structure, ticker, trade_date, exc)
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
    logger.info(
        "%s sim: %d priced, %d skipped (%.1f%%)",
        structure,
        len(pnl_df),
        len(skips_df),
        100.0 * len(skips_df) / max(1, len(pnl_df) + len(skips_df)),
    )
    return pnl_df, skips_df


def load_entry_chain(
    chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    *,
    ticker: str,
    trade_date: dt.date,
    low: int,
    high: int,
    target: int,
    quote_filter: QuoteFilterConfig | None = None,
) -> tuple[pd.DataFrame, pd.Timestamp, int]:
    """Load + normalise the entry chain, pick the expiry, return the per-expiry
    strike slice (sorted by strike), the chosen expiry, and its DTE.

    ``quote_filter`` is the standard quote-hygiene battery
    (:mod:`optionsr.sleeves._common.quote_filters`, institutional #53) applied
    to the raw chain before expiry / strike selection. It defaults to the
    report-only config: the battery runs and tallies per-screen drop counts
    (stashed on ``chain.attrs``) but leaves the chain untouched, so selection —
    and every downstream gate verdict — is byte-identical to the pre-battery
    behaviour. Pass a ``drop``-mode config to enforce the screens.
    """
    chain = chain_loader(ticker, trade_date)
    if chain is None or len(chain) == 0:
        raise OptionSimSkip("missing_chain", f"{ticker}@{trade_date}")
    chain = chain.copy()
    chain["expirDate"] = pd.to_datetime(chain["expirDate"])
    chain = filter_entry_chain(chain, config=quote_filter)
    expiry = _pick_expiry(chain, low=low, high=high, target=target)
    exp_chain = chain[chain["expirDate"] == expiry].sort_values("strike").reset_index(drop=True)
    return exp_chain, expiry, int(exp_chain["dte"].iloc[0])
