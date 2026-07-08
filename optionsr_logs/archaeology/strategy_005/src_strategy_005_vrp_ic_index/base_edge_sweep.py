"""Structural sweep over the iron-condor base strategy (diagnostic 3.5).

PR #92 surfaced that the iron-condor base strategy as parameterized
(16Δ-wing / 30Δ-short / ~30 DTE / hold-to-expiry) is unprofitable on
the VRP-IC-Index triggered subset (Sharpe = -1.75). This module sweeps
27 structural variants (3 wing × 3 DTE × 3 management) to find any
combination with positive base-Sharpe before escalating to diagnostic 4
(L2/regime feature swap).

Management style — intra-trade MTM
----------------------------------

For the ``close_at_*`` variants we need the iron-condor's
mark-to-market price each trading day from entry to expiry. The ORATS
chain cache only covers entry-day chains for the 775 triggered events;
pulling chains for every intermediate (ticker, day, dte_window) would
be ~10k cold chain pulls (~3 hours).

Pragmatic approach: price each leg via Black-Scholes using the entry
day's per-leg implied vol (derived from the entry chain's delta) and
the underlying's daily close (already in the Massive cache). This is
a model approximation — documented in the diff memo. The structural
signal the handoff wants ("does early management help on average?") is
preserved; per-event MTM exit timing is approximate to within ~1 day.
"""

from __future__ import annotations

import datetime as dt
import logging
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

import numpy as np
import pandas as pd
from scipy.stats import norm

from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
    CONTRACT_MULTIPLIER,
    IronCondorSimSkip,
    _entry_credit,
    _expiry_pnl,
    _pick_expiry,
    _pick_long_call,
    _pick_long_put,
    _pick_short_call,
    _pick_short_put,
)

__all__ = [
    "ManagementStyle",
    "VariantSpec",
    "VariantResult",
    "sweep_base_edge",
    "summarize_variants",
    "sweep_management_knob",
    "MANAGEMENT_KNOB_SUMMARY_COLUMNS",
    "MANAGEMENT_KNOB_EVENT_COLUMNS",
]

LOGGER = logging.getLogger("strategy_005.base_edge_sweep")

ManagementStyle = str
"""Management-style identifier.

Accepted shapes:
- ``"hold_to_expiry"`` — never close early.
- ``"close_at_NNpct"`` where ``NN`` is an integer in [1, 99] — close when MTM
  PnL ≥ NN% of entry credit. PR #93 hard-coded {25, 50}; PR-VolSell-
  Management-Knob-Sweep (this PR) generalises to any integer percent so
  ``sweep_management_knob`` can probe the local maximum.
"""


def _parse_close_threshold_fraction(management_style: str) -> float | None:
    """Return the close-at fraction (e.g. 0.25 for ``close_at_25pct``) or None.

    None signals ``hold_to_expiry`` semantics. Raises ``ValueError`` if the
    style string is malformed (e.g. ``close_at_25percent``).
    """
    if management_style == "hold_to_expiry":
        return None
    if management_style.startswith("close_at_") and management_style.endswith("pct"):
        inner = management_style[len("close_at_") : -len("pct")]
        try:
            pct = int(inner)
        except ValueError as e:
            raise ValueError(
                f"management_style {management_style!r}: expected integer pct "
                f"between close_at_ and pct, got {inner!r}"
            ) from e
        if not 1 <= pct <= 99:
            raise ValueError(f"management_style {management_style!r}: pct={pct} must be in [1, 99]")
        return pct / 100.0
    raise ValueError(
        f"unknown management_style {management_style!r}; expected "
        f"'hold_to_expiry' or 'close_at_NNpct'"
    )


SUMMARY_COLUMNS: Final[tuple[str, ...]] = (
    "wing_delta",
    "target_dte",
    "management_style",
    "variant_id",
    "n_events",
    "n_skips",
    "win_rate",
    "mean_pnl",
    "median_pnl",
    "std_pnl",
    "total_pnl",
    "max_drawdown",
    "base_sharpe",
    "sortino",
    "profit_factor",
    "mean_dte_held",
)

EVENT_COLUMNS: Final[tuple[str, ...]] = (
    "variant_id",
    "wing_delta",
    "target_dte",
    "management_style",
    "ticker",
    "trade_date",
    "expiry",
    "exit_date",
    "exit_reason",
    "entry_credit",
    "settlement_or_mtm_close",
    "pnl_dollars",
    "net_pnl",
)


@dataclass(frozen=True)
class VariantSpec:
    wing_delta: float
    target_dte: int
    management_style: ManagementStyle

    @property
    def variant_id(self) -> str:
        return f"w{int(self.wing_delta * 100):02d}_d{self.target_dte:02d}_{self.management_style}"

    @property
    def dte_band(self) -> tuple[int, int]:
        """Map target DTE → (low, high) band per handoff."""
        if self.target_dte == 30:
            return (25, 45)
        if self.target_dte == 21:
            return (18, 28)
        if self.target_dte == 15:
            return (12, 20)
        # generic fallback: ±25% window
        lo = max(1, int(self.target_dte * 0.75))
        hi = int(self.target_dte * 1.5)
        return (lo, hi)


@dataclass(frozen=True)
class VariantResult:
    spec: VariantSpec
    events: pd.DataFrame  # per-event PnL frame
    skips: pd.DataFrame


# --- Black-Scholes helpers (vanilla European) --------------------------------


def _bs_call(S: float, K: float, T: float, r: float, sigma: float) -> float:
    """European call price, Black-Scholes (no dividend yield)."""
    if T <= 0:
        return max(0.0, S - K)
    if sigma <= 0:
        return max(0.0, S - K * math.exp(-r * T))
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    return S * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2)


def _bs_put(S: float, K: float, T: float, r: float, sigma: float) -> float:
    """European put price via put-call parity off ``_bs_call``."""
    if T <= 0:
        return max(0.0, K - S)
    if sigma <= 0:
        return max(0.0, K * math.exp(-r * T) - S)
    return _bs_call(S, K, T, r, sigma) - S + K * math.exp(-r * T)


def _implied_vol_from_entry_mid(
    *, S: float, K: float, T: float, r: float, mid_price: float, kind: str
) -> float:
    """Back out a constant IV that reprices the entry mid via bisection.

    Fast, deterministic, sufficient for MTM approximation. Returns 0.20
    on any pathological input so the BS pricer never NaNs the sweep.
    """
    if mid_price <= 0 or T <= 0:
        return 0.20
    pricer = _bs_call if kind == "c" else _bs_put
    lo, hi = 0.01, 5.0
    for _ in range(40):  # bisection — ~1e-4 precision in 40 iters
        mid = 0.5 * (lo + hi)
        p = pricer(S, K, T, r, mid)
        if p < mid_price:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-4:
            break
    return 0.5 * (lo + hi)


# --- Per-event variant runner ------------------------------------------------


def _close_lookup_for(
    underlying_loader: Callable[[str, dt.date], float | None],
    ticker: str,
    day: dt.date,
) -> float | None:
    try:
        v = underlying_loader(ticker, day)
        if v is None or not np.isfinite(v):
            return None
        return float(v)
    except Exception:  # pragma: no cover — loader exception treated as missing
        return None


def _mtm_credit_via_bs(
    *,
    spot: float,
    days_to_expiry: float,
    short_put_K: float,
    long_put_K: float,
    short_call_K: float,
    long_call_K: float,
    entry_iv: dict[str, float],
    risk_free: float = 0.04,
) -> float:
    """Black-Scholes estimate of the iron-condor's cost-to-close (mid)."""
    T = max(0.0, days_to_expiry / 365.0)
    sp = _bs_put(spot, short_put_K, T, risk_free, entry_iv["short_put"])
    lp = _bs_put(spot, long_put_K, T, risk_free, entry_iv["long_put"])
    sc = _bs_call(spot, short_call_K, T, risk_free, entry_iv["short_call"])
    lc = _bs_call(spot, long_call_K, T, risk_free, entry_iv["long_call"])
    # cost_to_close = (buy back shorts) - (sell back longs)
    return (sp + sc) - (lp + lc)


def _run_one_event(
    *,
    spec: VariantSpec,
    ticker: str,
    entry_date: dt.date,
    chain: pd.DataFrame,
    underlying_loader: Callable[[str, dt.date], float | None],
    cost_bps: float,
) -> dict | tuple[str, str]:
    """Execute one (variant, event). Returns event row dict OR (reason, detail) on skip."""
    dte_low, dte_high = spec.dte_band

    chain = chain.copy()
    chain["expirDate"] = pd.to_datetime(chain["expirDate"])
    try:
        expiry = _pick_expiry(chain, low=dte_low, high=dte_high)
    except IronCondorSimSkip as e:
        return (e.reason, e.detail)
    exp_chain = chain[chain["expirDate"] == expiry].sort_values("strike").reset_index(drop=True)

    try:
        short_put = _pick_short_put(exp_chain, target_abs_delta=0.30)
        long_put = _pick_long_put(
            exp_chain,
            target_abs_delta=spec.wing_delta,
            short_put_strike=float(short_put["strike"]),
        )
        short_call = _pick_short_call(exp_chain, target_abs_delta=0.30)
        long_call = _pick_long_call(
            exp_chain,
            target_abs_delta=spec.wing_delta,
            short_call_strike=float(short_call["strike"]),
        )
        if float(long_put["strike"]) >= float(short_put["strike"]):
            return ("crossed_put_wings", "")
        if float(long_call["strike"]) <= float(short_call["strike"]):
            return ("crossed_call_wings", "")
        credit = _entry_credit(
            short_put=short_put,
            long_put=long_put,
            short_call=short_call,
            long_call=long_call,
        )
    except IronCondorSimSkip as e:
        return (e.reason, e.detail)

    exit_date = expiry.date()
    exit_reason = spec.management_style

    if spec.management_style != "hold_to_expiry":
        # MTM exit search — bisect underlying close path each trading day
        entry_spot = _close_lookup_for(underlying_loader, ticker, entry_date)
        if entry_spot is None:
            # No entry spot ⇒ cannot back out per-leg IVs ⇒ fall back to hold-to-expiry
            exit_reason = "hold_fallback_no_entry_spot"
        else:
            entry_dte = int(exp_chain["dte"].iloc[0])

            def _leg_mid(leg, kind):
                bid = float(leg[f"{kind}BidPrice"])
                ask = float(leg[f"{kind}AskPrice"])
                return 0.5 * (bid + ask)

            entry_iv = {
                "short_put": _implied_vol_from_entry_mid(
                    S=entry_spot,
                    K=float(short_put["strike"]),
                    T=max(1, entry_dte) / 365.0,
                    r=0.04,
                    mid_price=_leg_mid(short_put, "put"),
                    kind="p",
                ),
                "long_put": _implied_vol_from_entry_mid(
                    S=entry_spot,
                    K=float(long_put["strike"]),
                    T=max(1, entry_dte) / 365.0,
                    r=0.04,
                    mid_price=_leg_mid(long_put, "put"),
                    kind="p",
                ),
                "short_call": _implied_vol_from_entry_mid(
                    S=entry_spot,
                    K=float(short_call["strike"]),
                    T=max(1, entry_dte) / 365.0,
                    r=0.04,
                    mid_price=_leg_mid(short_call, "call"),
                    kind="c",
                ),
                "long_call": _implied_vol_from_entry_mid(
                    S=entry_spot,
                    K=float(long_call["strike"]),
                    T=max(1, entry_dte) / 365.0,
                    r=0.04,
                    mid_price=_leg_mid(long_call, "call"),
                    kind="c",
                ),
            }

            threshold = _parse_close_threshold_fraction(spec.management_style)
            assert threshold is not None, "non-hold style should produce a threshold"
            # Scan trading days entry+1 → expiry-1; first day MTM ≥ threshold fires exit
            cur = entry_date + dt.timedelta(days=1)
            while cur < expiry.date():
                if cur.weekday() >= 5:
                    cur += dt.timedelta(days=1)
                    continue
                spot = _close_lookup_for(underlying_loader, ticker, cur)
                if spot is None:
                    cur += dt.timedelta(days=1)
                    continue
                days_remain = (expiry.date() - cur).days
                cost_to_close = _mtm_credit_via_bs(
                    spot=spot,
                    days_to_expiry=days_remain,
                    short_put_K=float(short_put["strike"]),
                    long_put_K=float(long_put["strike"]),
                    short_call_K=float(short_call["strike"]),
                    long_call_K=float(long_call["strike"]),
                    entry_iv=entry_iv,
                )
                fraction_captured = (credit - cost_to_close) / max(credit, 1e-9)
                if fraction_captured >= threshold:
                    per_contract_pnl = credit - cost_to_close
                    settlement = spot
                    exit_date = cur
                    pnl_dollars = per_contract_pnl * CONTRACT_MULTIPLIER
                    cost_dollars = credit * (cost_bps / 1e4) * CONTRACT_MULTIPLIER
                    return {
                        "variant_id": spec.variant_id,
                        "wing_delta": spec.wing_delta,
                        "target_dte": spec.target_dte,
                        "management_style": spec.management_style,
                        "ticker": ticker,
                        "trade_date": pd.Timestamp(entry_date),
                        "expiry": expiry,
                        "exit_date": pd.Timestamp(exit_date),
                        "exit_reason": exit_reason,
                        "entry_credit": float(credit),
                        "settlement_or_mtm_close": float(settlement),
                        "pnl_dollars": float(pnl_dollars),
                        "net_pnl": float(pnl_dollars - cost_dollars),
                    }
                cur += dt.timedelta(days=1)
            exit_reason = "hold_to_expiry"  # never hit threshold

    # hold-to-expiry settlement (or fall-through from above)
    settlement = _close_lookup_for(underlying_loader, ticker, expiry.date())
    if settlement is None:
        return ("missing_underlying_close", f"{ticker}@{expiry.date()}")
    per_contract_pnl = _expiry_pnl(
        credit=credit,
        short_put_K=float(short_put["strike"]),
        long_put_K=float(long_put["strike"]),
        short_call_K=float(short_call["strike"]),
        long_call_K=float(long_call["strike"]),
        settlement=float(settlement),
    )
    pnl_dollars = per_contract_pnl * CONTRACT_MULTIPLIER
    cost_dollars = credit * (cost_bps / 1e4) * CONTRACT_MULTIPLIER
    return {
        "variant_id": spec.variant_id,
        "wing_delta": spec.wing_delta,
        "target_dte": spec.target_dte,
        "management_style": spec.management_style,
        "ticker": ticker,
        "trade_date": pd.Timestamp(entry_date),
        "expiry": expiry,
        "exit_date": pd.Timestamp(exit_date),
        "exit_reason": exit_reason,
        "entry_credit": float(credit),
        "settlement_or_mtm_close": float(settlement),
        "pnl_dollars": float(pnl_dollars),
        "net_pnl": float(pnl_dollars - cost_dollars),
    }


def _run_variant(
    *,
    spec: VariantSpec,
    triggers: pd.DataFrame,
    orats_chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    cost_bps: float,
) -> VariantResult:
    """Run one variant across all triggers."""
    event_rows: list[dict] = []
    skip_rows: list[dict] = []
    for _, row in triggers.iterrows():
        ticker = str(row["ticker"]).upper()
        entry_date = pd.Timestamp(row["trade_date"]).date()
        chain = orats_chain_loader(ticker, entry_date)
        if chain is None or chain.empty:
            skip_rows.append(
                {
                    "variant_id": spec.variant_id,
                    "ticker": ticker,
                    "trade_date": pd.Timestamp(entry_date),
                    "reason": "missing_chain",
                    "detail": "",
                }
            )
            continue
        result = _run_one_event(
            spec=spec,
            ticker=ticker,
            entry_date=entry_date,
            chain=chain,
            underlying_loader=underlying_loader,
            cost_bps=cost_bps,
        )
        if isinstance(result, tuple):
            reason, detail = result
            skip_rows.append(
                {
                    "variant_id": spec.variant_id,
                    "ticker": ticker,
                    "trade_date": pd.Timestamp(entry_date),
                    "reason": reason,
                    "detail": detail,
                }
            )
        else:
            event_rows.append(result)
    events_df = pd.DataFrame(event_rows, columns=list(EVENT_COLUMNS))
    skips_df = pd.DataFrame(
        skip_rows, columns=["variant_id", "ticker", "trade_date", "reason", "detail"]
    )
    return VariantResult(spec=spec, events=events_df, skips=skips_df)


# --- Public API --------------------------------------------------------------


def sweep_base_edge(
    triggers: pd.DataFrame,
    *,
    orats_chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    wing_deltas: tuple[float, ...] = (0.16, 0.12, 0.08),
    target_dtes: tuple[int, ...] = (30, 21, 15),
    management_styles: tuple[str, ...] = (
        "hold_to_expiry",
        "close_at_25pct",
        "close_at_50pct",
    ),
    cost_bps: float = 5.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sweep the iron-condor structural grid; return (summary_df, events_df).

    summary_df: one row per (wing_delta, target_dte, management_style)
    with the columns in :data:`SUMMARY_COLUMNS`.

    events_df: one row per (variant, event) with columns
    :data:`EVENT_COLUMNS`.
    """
    if isinstance(triggers.index, pd.MultiIndex) and set(triggers.index.names) >= {
        "trade_date",
        "ticker",
    }:
        flat = triggers.reset_index()
    else:
        flat = triggers.copy()
    if "ticker" not in flat.columns or "trade_date" not in flat.columns:
        raise KeyError("triggers must have ticker and trade_date columns")

    all_events: list[pd.DataFrame] = []
    all_skips: list[pd.DataFrame] = []
    for wing in wing_deltas:
        for dte in target_dtes:
            for mgmt in management_styles:
                spec = VariantSpec(
                    wing_delta=wing,
                    target_dte=dte,
                    management_style=mgmt,  # type: ignore[arg-type]
                )
                LOGGER.info("sweep variant: %s", spec.variant_id)
                result = _run_variant(
                    spec=spec,
                    triggers=flat,
                    orats_chain_loader=orats_chain_loader,
                    underlying_loader=underlying_loader,
                    cost_bps=cost_bps,
                )
                all_events.append(result.events)
                all_skips.append(result.skips)

    events_df = (
        pd.concat(all_events, ignore_index=True)
        if all_events
        else pd.DataFrame(columns=list(EVENT_COLUMNS))
    )
    skips_df = (
        pd.concat(all_skips, ignore_index=True)
        if all_skips
        else pd.DataFrame(columns=["variant_id", "ticker", "trade_date", "reason", "detail"])
    )
    summary_df = summarize_variants(events_df, skips_df)
    return summary_df, events_df


def summarize_variants(events_df: pd.DataFrame, skips_df: pd.DataFrame) -> pd.DataFrame:
    """Per-variant summary stats from per-event PnL."""
    rows: list[dict] = []
    by_variant = events_df.groupby("variant_id") if not events_df.empty else None
    by_variant_skips = skips_df.groupby("variant_id") if not skips_df.empty else None

    variant_ids = (
        sorted(set(events_df["variant_id"]).union(set(skips_df["variant_id"])))
        if not events_df.empty or not skips_df.empty
        else []
    )

    for vid in variant_ids:
        if by_variant is not None and vid in by_variant.groups:
            ev = by_variant.get_group(vid).copy()
        else:
            ev = pd.DataFrame(columns=list(EVENT_COLUMNS))
        if by_variant_skips is not None and vid in by_variant_skips.groups:
            sk = by_variant_skips.get_group(vid)
        else:
            sk = pd.DataFrame()
        wing = float(ev["wing_delta"].iloc[0]) if not ev.empty else float("nan")
        dte = int(ev["target_dte"].iloc[0]) if not ev.empty else 0
        mgmt = str(ev["management_style"].iloc[0]) if not ev.empty else ""
        pnl = ev["net_pnl"] if not ev.empty else pd.Series([], dtype=np.float64)
        n = len(pnl)
        if n == 0:
            rows.append(
                {
                    "wing_delta": wing,
                    "target_dte": dte,
                    "management_style": mgmt,
                    "variant_id": vid,
                    "n_events": 0,
                    "n_skips": len(sk),
                    "win_rate": float("nan"),
                    "mean_pnl": float("nan"),
                    "median_pnl": float("nan"),
                    "std_pnl": float("nan"),
                    "total_pnl": 0.0,
                    "max_drawdown": float("nan"),
                    "base_sharpe": float("nan"),
                    "sortino": float("nan"),
                    "profit_factor": float("nan"),
                    "mean_dte_held": float("nan"),
                }
            )
            continue

        sorted_pnl = ev.sort_values("trade_date")["net_pnl"]
        cum = sorted_pnl.cumsum()
        running_max = cum.cummax()
        dd = (cum - running_max).min()  # most negative
        std = float(pnl.std())
        downside = pnl[pnl < 0]
        downside_std = float(downside.std()) if not downside.empty else 0.0
        gross_wins = float(pnl[pnl > 0].sum())
        gross_losses = float(-pnl[pnl < 0].sum())
        # Per-event "base Sharpe" — annualised assuming ~12 events/year per ticker
        # (775 events / 3 tickers / ~4.5 yr ≈ 57/yr/ticker; pooled 775 events
        # across 4.5 yrs ≈ 172/yr): we use sqrt(n_per_year)-scaled per-event.
        events_per_year = max(1.0, n / 4.5)
        base_sharpe = float(pnl.mean()) / std * math.sqrt(events_per_year) if std > 0 else 0.0
        sortino = (
            float(pnl.mean()) / downside_std * math.sqrt(events_per_year)
            if downside_std > 0
            else float("nan")
        )
        profit_factor = gross_wins / gross_losses if gross_losses > 0 else float("inf")
        if "exit_date" in ev.columns:
            held = (pd.to_datetime(ev["exit_date"]) - pd.to_datetime(ev["trade_date"])).dt.days
            mean_dte_held = float(held.mean())
        else:
            mean_dte_held = float("nan")
        rows.append(
            {
                "wing_delta": wing,
                "target_dte": dte,
                "management_style": mgmt,
                "variant_id": vid,
                "n_events": n,
                "n_skips": len(sk),
                "win_rate": float((pnl > 0).mean()),
                "mean_pnl": float(pnl.mean()),
                "median_pnl": float(pnl.median()),
                "std_pnl": std,
                "total_pnl": float(pnl.sum()),
                "max_drawdown": float(dd),
                "base_sharpe": base_sharpe,
                "sortino": sortino,
                "profit_factor": profit_factor,
                "mean_dte_held": mean_dte_held,
            }
        )

    return pd.DataFrame(rows, columns=list(SUMMARY_COLUMNS))


# --- Management-knob fine sweep (diagnostic 3.6) ----------------------------


MANAGEMENT_KNOB_SUMMARY_COLUMNS: Final[tuple[str, ...]] = (
    "exit_threshold_pct",
    "management_style",
    "n_events",
    "n_skips",
    "win_rate",
    "mean_pnl",
    "median_pnl",
    "std_pnl",
    "total_pnl",
    "max_drawdown",
    "base_sharpe",
    "sortino",
    "profit_factor",
    "avg_days_held",
    "pct_mtm_target_hit",
)

MANAGEMENT_KNOB_EVENT_COLUMNS: Final[tuple[str, ...]] = (
    "exit_threshold_pct",
    "management_style",
    "ticker",
    "trade_date",
    "expiry",
    "exit_date",
    "exit_reason",
    "days_held",
    "entry_credit",
    "pnl_dollars",
    "net_pnl",
)


def _canonical_exit_reason(
    *, mgmt_style: str, exit_date: pd.Timestamp, expiry: pd.Timestamp
) -> str:
    """Map per-event row's exit_date/expiry to {mtm_target_hit, expiry_settled, skipped}.

    ``skipped`` is reserved for the skips_df path (this helper only handles
    priced events that produced a row). For priced events:
    - ``hold_to_expiry`` style → ``expiry_settled``.
    - ``close_at_NNpct`` style with exit_date < expiry → ``mtm_target_hit``.
    - ``close_at_NNpct`` style with exit_date == expiry → ``expiry_settled``
      (threshold never hit; held through).
    """
    if mgmt_style == "hold_to_expiry":
        return "expiry_settled"
    if pd.Timestamp(exit_date) < pd.Timestamp(expiry):
        return "mtm_target_hit"
    return "expiry_settled"


def sweep_management_knob(
    triggers: pd.DataFrame,
    *,
    orats_chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    wing_delta: float = 0.08,
    target_dte: int = 21,
    exit_thresholds_pct: tuple[int, ...] = (15, 20, 25, 30, 35, 40, 50, 60, 75),
    include_hold_to_expiry_baseline: bool = True,
    cost_bps: float = 5.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fine-grained sweep over the management-exit threshold at fixed (wing, DTE).

    Holds ``wing_delta`` and ``target_dte`` constant; varies only the
    close-at-NN% threshold. Optionally includes a ``hold_to_expiry`` baseline
    row at the same (wing, DTE) so the no-management reference is visible
    inline.

    Reuses :func:`sweep_base_edge`'s per-event engine — the only new logic is
    the variant grid construction and the per-event canonicalisation that
    emits ``exit_reason ∈ {mtm_target_hit, expiry_settled, skipped}`` plus
    ``days_held`` and ``exit_threshold_pct`` columns.

    Returns:
        ``(summary_df, events_df)``.

        ``summary_df`` columns: see :data:`MANAGEMENT_KNOB_SUMMARY_COLUMNS`.
        ``events_df`` columns: see :data:`MANAGEMENT_KNOB_EVENT_COLUMNS`.
    """
    styles: list[str] = [f"close_at_{int(p)}pct" for p in exit_thresholds_pct]
    threshold_lookup: dict[str, int | None] = {
        s: int(p) for s, p in zip(styles, exit_thresholds_pct, strict=True)
    }
    if include_hold_to_expiry_baseline:
        styles.append("hold_to_expiry")
        threshold_lookup["hold_to_expiry"] = None

    # Validate the styles parse before any work runs (fail fast).
    for s in styles:
        _parse_close_threshold_fraction(s)

    base_summary, base_events = sweep_base_edge(
        triggers,
        orats_chain_loader=orats_chain_loader,
        underlying_loader=underlying_loader,
        wing_deltas=(wing_delta,),
        target_dtes=(target_dte,),
        management_styles=tuple(styles),
        cost_bps=cost_bps,
    )

    if base_events.empty:
        events_df = pd.DataFrame(columns=list(MANAGEMENT_KNOB_EVENT_COLUMNS))
    else:
        ev = base_events.copy()
        ev["exit_threshold_pct"] = ev["management_style"].map(
            lambda s: threshold_lookup.get(s, np.nan)
        )
        ev["exit_reason"] = [
            _canonical_exit_reason(
                mgmt_style=row["management_style"],
                exit_date=row["exit_date"],
                expiry=row["expiry"],
            )
            for _, row in ev.iterrows()
        ]
        ev["days_held"] = (
            pd.to_datetime(ev["exit_date"]) - pd.to_datetime(ev["trade_date"])
        ).dt.days.astype(np.int64)
        events_df = ev[list(MANAGEMENT_KNOB_EVENT_COLUMNS)].reset_index(drop=True)

    # Build the fine-sweep summary including the two derived columns.
    rows: list[dict] = []
    for style in styles:
        ev_style = (
            events_df[events_df["management_style"] == style]
            if not events_df.empty
            else pd.DataFrame(columns=list(MANAGEMENT_KNOB_EVENT_COLUMNS))
        )
        base_row = base_summary[base_summary["management_style"] == style]
        if base_row.empty:
            continue
        base_row = base_row.iloc[0]
        n_events = int(base_row["n_events"])
        if n_events == 0:
            n_mtm = 0
            pct_mtm = float("nan")
            avg_held = float("nan")
        else:
            n_mtm = int((ev_style["exit_reason"] == "mtm_target_hit").sum())
            pct_mtm = float(n_mtm / n_events)
            avg_held = float(ev_style["days_held"].mean()) if not ev_style.empty else float("nan")
        rows.append(
            {
                "exit_threshold_pct": threshold_lookup[style],
                "management_style": style,
                "n_events": n_events,
                "n_skips": int(base_row["n_skips"]),
                "win_rate": float(base_row["win_rate"]),
                "mean_pnl": float(base_row["mean_pnl"]),
                "median_pnl": float(base_row["median_pnl"]),
                "std_pnl": float(base_row["std_pnl"]),
                "total_pnl": float(base_row["total_pnl"]),
                "max_drawdown": float(base_row["max_drawdown"]),
                "base_sharpe": float(base_row["base_sharpe"]),
                "sortino": float(base_row["sortino"]),
                "profit_factor": float(base_row["profit_factor"]),
                "avg_days_held": avg_held,
                "pct_mtm_target_hit": pct_mtm,
            }
        )
    summary_df = pd.DataFrame(rows, columns=list(MANAGEMENT_KNOB_SUMMARY_COLUMNS))
    return summary_df, events_df
