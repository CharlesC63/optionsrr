"""Spread-stress harness (institutional #54) -- REPORT-ONLY.

Execution realism already bounds quote noise conservatively (it charges the
FULL modeled execution cost at every fill). This module adds the missing STRESS
harness: it re-prices a completed campaign at *fractions* of the quoted-spread /
execution cost and tabulates the four-metric sensitivity (net Sharpe / DSR /
mean net-PnL) at each, so a reviewer can see whether the edge survives TIGHTER
(more optimistic) and, if asked, WIDER fills.

Gate boundary (BINDING). The deterministic ship gate is UNCHANGED: it always
evaluates the conservative full-cost (``1.0x``) ``net_stopfill``. This module
never calls ``evaluate_gate``, never compares a metric to a ``SHIP_*`` constant,
and never emits an advancement verdict. It reuses :func:`stage_b_gate` purely to
READ the same metric *definitions* the gate uses (events/yr Sharpe, deflated
Sharpe), so the reported sensitivity is gate-faithful without duplicating any
formula or touching a locked constant (LOCK-027). Everything here is diagnostic.

Re-price model -- must match the panel's ACTUAL cost basis. Every Sleeve-A sim
now charges the same schedule -- a SEPARABLE per-leg cost via
``CostModel.leg_cost`` on entry-only legs (``config/costs.yaml``, LOCK-005) --
so the harness has a single basis:

* ``per_leg_half_spread`` -- the PR-SIM-01 directional / vertical sims AND the
  iron-condor sim (four entry legs since the condor cost-model fix; its old
  ``credit * bps`` proxy -- the 37-220x understatement -- is gone, and every
  panel priced on that retired ``bps_of_credit`` basis is void, so that basis
  was removed with it). Commissions and fees are invariant to the quoted
  spread; only ``n_legs`` half-spreads scale::

      net_pnl(m) = net_pnl(1.0) + (1.0 - m) * n_legs * half_spread_dollars(ticker)

  This is the true "fraction of the quoted spread" re-price for those sims.

At ``m == 1.0`` the baseline is reproduced; ``m < 1.0`` models tighter /
more-optimistic fills and ``m > 1.0`` wider fills. Each row is a REAL per-event
re-price tied to the panel's own recorded costs, unlike the
``cost_sensitivity`` sketch in ``memo/empirics.py`` which re-deducts a proxy
fraction of ``mean|pnl|``.

A NON-VACUOUS self-check guards the basis: :func:`reconcile_per_leg_half_spread`
asserts the half-spread stress base never exceeds the total recorded cost. This
catches a panel / basis mismatch that the ``m == 1.0`` identity (delta term
identically zero) cannot.

The harness is driven through the ``price_events`` seam (a ``mult -> (net_pnls,
event_times)`` callable): :func:`panel_pricer` re-prices a persisted priced
panel READ-ONLY, and a campaign-runner adapter can re-run the sim under a
:func:`scale_spread` cost model -- both behind one seam, both hermetically
testable with a synthetic pricer.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from optionsr.lib.afml.dsr import SIGMA_SR_BASIS_NOTE
from optionsr.lib.afml.gates import stage_b_gate
from optionsr.sleeves._common.sim_helpers import CostModel

__all__ = [
    "COST_BASIS_PER_LEG_HALF_SPREAD",
    "DEFAULT_SPREAD_MULTS",
    "STRUCTURE_COST_BASIS",
    "STRUCTURE_QUOTED_LEGS",
    "PriceEvents",
    "SpreadStressRow",
    "SpreadStressSummary",
    "cost_basis_for",
    "panel_pricer",
    "quoted_legs_for",
    "reconcile_per_leg_half_spread",
    "render_spread_stress_markdown",
    "run_spread_stress",
    "scale_spread",
    "spread_cost_1x",
]

# Report-only stress grid (institutional #54). 1.0x is the conservative,
# gate-evaluated full-cost baseline; 0.75/0.50 probe tighter fills. Callers
# may pass values > 1.0 to probe wider fills -- the re-price is symmetric.
DEFAULT_SPREAD_MULTS: tuple[float, ...] = (1.0, 0.75, 0.50)

# The single Sleeve-A execution-cost basis (see module docstring). The retired
# ``bps_of_credit`` basis described only the pre-fix iron-condor cost proxy;
# every panel priced on it is void, so it was removed with the proxy.
COST_BASIS_PER_LEG_HALF_SPREAD = "per_leg_half_spread"

# Quoted (bid/ask) legs crossed per structure. The Sleeve-A sims settle to
# intrinsic at expiry with NO exit transaction (OCC auto-exercise / worthless
# expiry), so only the entry legs cross the spread. The iron condor crosses
# FOUR entry legs (short put/call at their bids, long wings at their asks).
STRUCTURE_QUOTED_LEGS: dict[str, int] = {
    "long_call": 1,
    "long_put": 1,
    "debit_vertical": 2,
    "put_debit_vertical": 2,
    "call_credit_vertical": 2,
    "put_credit_vertical": 2,
    "iron_condor": 4,
}

# The execution-cost basis each structure's sim actually used. Every wired
# structure now charges the shared per-leg CostModel schedule; the mapping stays
# authoritative (unmapped structures raise) so a future sim with a different
# cost shape must declare its basis before it can be stressed.
STRUCTURE_COST_BASIS: dict[str, str] = {
    "long_call": COST_BASIS_PER_LEG_HALF_SPREAD,
    "long_put": COST_BASIS_PER_LEG_HALF_SPREAD,
    "debit_vertical": COST_BASIS_PER_LEG_HALF_SPREAD,
    "put_debit_vertical": COST_BASIS_PER_LEG_HALF_SPREAD,
    "call_credit_vertical": COST_BASIS_PER_LEG_HALF_SPREAD,
    "put_credit_vertical": COST_BASIS_PER_LEG_HALF_SPREAD,
    "iron_condor": COST_BASIS_PER_LEG_HALF_SPREAD,
}

# A ``mult -> (net_pnls, event_times)`` re-pricing seam.
PriceEvents = Callable[[float], "tuple[Sequence[float], Sequence[dt.datetime | dt.date] | None]"]


@dataclass(frozen=True)
class SpreadStressRow:
    """One re-priced row of the sensitivity table. All fields are report-only."""

    spread_mult: float
    n_events: int
    mean_net_pnl: float
    net_sharpe: float
    dsr: float


@dataclass(frozen=True)
class SpreadStressSummary:
    """The full spread-stress table for a campaign. Report-only diagnostic."""

    rows: tuple[SpreadStressRow, ...]
    structure: str
    n_legs: int
    n_study: int
    cost_basis: str = COST_BASIS_PER_LEG_HALF_SPREAD
    baseline_mult: float = 1.0

    def as_dict(self) -> dict[str, object]:
        """Plain-dict form (for embedding / logging), mirroring ``coverage``."""
        return {
            "structure": self.structure,
            "n_legs": self.n_legs,
            "n_study": self.n_study,
            "cost_basis": self.cost_basis,
            "baseline_mult": self.baseline_mult,
            "rows": [
                {
                    "spread_mult": r.spread_mult,
                    "n_events": r.n_events,
                    "mean_net_pnl": r.mean_net_pnl,
                    "net_sharpe": r.net_sharpe,
                    "dsr": r.dsr,
                }
                for r in self.rows
            ],
        }


def cost_basis_for(structure: str) -> str:
    """Execution-cost basis for ``structure``; raises for an unmapped structure so
    a silent wrong basis can never bias the re-price."""
    try:
        return STRUCTURE_COST_BASIS[structure]
    except KeyError as exc:
        raise KeyError(
            f"no cost basis for structure {structure!r}; " f"known: {sorted(STRUCTURE_COST_BASIS)}"
        ) from exc


def quoted_legs_for(structure: str) -> int:
    """Quoted-leg count for a ``per_leg_half_spread`` ``structure``; raises for
    an unmapped structure so a silent wrong leg count can never bias the
    re-price."""
    try:
        return STRUCTURE_QUOTED_LEGS[structure]
    except KeyError as exc:
        raise KeyError(
            f"no quoted-leg count for structure {structure!r} "
            f"(only per-leg-half-spread structures have one); "
            f"known: {sorted(STRUCTURE_QUOTED_LEGS)}"
        ) from exc


def scale_spread(cost_model: CostModel, mult: float) -> CostModel:
    """Return a copy of ``cost_model`` with ONLY the four half-spread tiers
    scaled by ``mult``; every non-spread field (commissions, fees, tier ticker
    sets, default tier) is untouched. Isolates the quoted-spread contribution so
    a sim re-run under this model changes fills' spread cost and nothing else.
    Used by the ``per_leg_half_spread`` sim-re-run path."""
    if mult < 0.0:
        raise ValueError(f"spread multiplier must be >= 0 (got {mult})")
    return replace(
        cost_model,
        mega_cap_half_spread_cents=cost_model.mega_cap_half_spread_cents * mult,
        large_cap_half_spread_cents=cost_model.large_cap_half_spread_cents * mult,
        mid_cap_half_spread_cents=cost_model.mid_cap_half_spread_cents * mult,
        small_cap_half_spread_cents=cost_model.small_cap_half_spread_cents * mult,
    )


def spread_cost_1x(cost_model: CostModel, ticker: str, n_legs: int) -> float:
    """Per-event quoted-spread cost at 1.0x: ``n_legs`` half-spreads at the
    ticker's liquidity tier (price-independent, per the half-spread model)."""
    return float(n_legs) * cost_model.half_spread_dollars(ticker)


def reconcile_per_leg_half_spread(
    panel: pd.DataFrame,
    *,
    cost_model: CostModel,
    n_legs: int,
    ticker_col: str = "ticker",
    cost_col: str = "cost_dollars",
) -> float:
    """NON-VACUOUS basis check for a ``per_leg_half_spread`` panel.

    Asserts the per-event half-spread stress base (``n_legs *
    half_spread_dollars(ticker)``) never EXCEEDS the total recorded
    ``cost_dollars`` -- the quoted-spread component cannot be larger than the
    whole modeled cost. Catches an over-large half-spread add-back that would
    over-credit tighter fills. Returns the max (stress_base - recorded_cost); a
    positive value fails. If the panel has no ``cost_col`` the check is skipped
    (returns ``nan``) -- some persisted panels drop the cost column.
    """
    if cost_col not in panel.columns:
        return float("nan")
    tickers = panel[ticker_col].astype(str).tolist()
    stress = np.array([spread_cost_1x(cost_model, t, n_legs) for t in tickers], dtype=float)
    recorded = panel[cost_col].to_numpy(dtype=float)
    excess = float(np.max(stress - recorded)) if stress.size else 0.0
    if excess > 1e-6:
        raise ValueError(
            f"per-leg half-spread stress base exceeds recorded cost by {excess:.6g} "
            f"on at least one event; the quoted spread cannot exceed the whole cost "
            f"-- wrong n_legs / basis for this panel"
        )
    return excess


def panel_pricer(
    panel: pd.DataFrame,
    *,
    structure: str,
    cost_model: CostModel,
    cost_basis: str | None = None,
    net_pnl_col: str = "net_pnl",
    ticker_col: str = "ticker",
    time_col: str = "trade_date",
    n_legs: int | None = None,
) -> PriceEvents:
    """Build a READ-ONLY ``price_events`` seam over a persisted priced panel.

    Holds each event's baseline ``net_pnl`` (which already charged the recorded
    full cost) fixed and scales ONLY the execution-cost dollars, on the basis the
    panel's sim actually used (``cost_basis``, defaulting to the structure's
    mapping):

    * ``per_leg_half_spread``::

        net_pnl(m) = net_pnl(1.0) + (1.0 - m) * n_legs * half_spread(ticker)

    ``m == 1.0`` reproduces the panel exactly. The panel is never mutated.
    ``n_legs`` defaults to the structure's quoted-leg count.
    """
    basis = cost_basis_for(structure) if cost_basis is None else cost_basis
    base_net = panel[net_pnl_col].to_numpy(dtype=float)

    if basis == COST_BASIS_PER_LEG_HALF_SPREAD:
        legs = quoted_legs_for(structure) if n_legs is None else n_legs
        tickers = panel[ticker_col].astype(str).tolist()
        stress_base = np.array([spread_cost_1x(cost_model, t, legs) for t in tickers], dtype=float)
    else:
        raise ValueError(
            f"unknown cost_basis {basis!r}; "
            f"expected {COST_BASIS_PER_LEG_HALF_SPREAD!r} (the retired "
            f"bps_of_credit basis described only the pre-fix iron-condor "
            f"cost proxy and was removed with it)"
        )

    times: list[dt.datetime | dt.date] | None = None
    if time_col in panel.columns:
        times = [pd.Timestamp(t).to_pydatetime() for t in panel[time_col]]

    def _price(mult: float) -> tuple[Sequence[float], Sequence[dt.datetime | dt.date] | None]:
        return base_net + (1.0 - mult) * stress_base, times

    return _price


def run_spread_stress(
    price_events: PriceEvents,
    *,
    structure: str,
    n_legs: int,
    n_study: int,
    cost_basis: str = COST_BASIS_PER_LEG_HALF_SPREAD,
    spread_mults: Sequence[float] = DEFAULT_SPREAD_MULTS,
) -> SpreadStressSummary:
    """Re-price at each spread multiplier and tabulate net Sharpe / DSR / mean
    net-PnL. ``price_events(mult)`` returns the re-priced ``(net_pnls,
    event_times)`` at that fraction of the quoted-spread / execution cost.

    REPORT-ONLY: each row's metrics are read from :func:`stage_b_gate` (the
    gate's own definitions) but the gate's *verdict* is never consulted and no
    ``SHIP_*`` threshold is applied here (see module docstring).
    """
    rows: list[SpreadStressRow] = []
    for mult in spread_mults:
        net, times = price_events(float(mult))
        arr = np.asarray(net, dtype=float)
        # edges = constant -> AUC/path-IC are N/A-by-design (unused here); we read
        # only mean_pnl / net_sharpe / dsr, never the advancement verdict.
        res = stage_b_gate(
            net_pnls=arr,
            edges=np.zeros(arr.size, dtype=float),
            event_times=list(times) if times is not None else None,
            n_study=n_study,
        )
        rows.append(
            SpreadStressRow(
                spread_mult=float(mult),
                n_events=res.n_events,
                mean_net_pnl=res.mean_pnl,
                net_sharpe=res.net_sharpe,
                dsr=res.dsr,
            )
        )
    return SpreadStressSummary(
        rows=tuple(rows),
        structure=structure,
        n_legs=n_legs,
        n_study=n_study,
        cost_basis=cost_basis,
    )


def _fmt(x: float, places: int = 4) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    return f"{x:.{places}f}"


def _basis_footer(summary: SpreadStressSummary) -> str:
    return (
        f"_Real spread re-price of the {summary.structure} campaign "
        f"({summary.n_legs} quoted legs) at fractions of the pinned per-leg "
        "half-spread (config/costs.yaml, LOCK-005; commissions/fees invariant). "
        "1.0x is the conservative, gate-evaluated full-spread baseline; 0.75/0.50 "
        "model tighter fills. REPORT-ONLY -- the ship gate still evaluates the "
        "full-spread net_stopfill and this table changes no verdict._"
    )


def render_spread_stress_markdown(summary: SpreadStressSummary) -> list[str]:
    """Compact report-only markdown table for the edge memo. Returns ``[]`` for
    an empty summary so callers can splice unconditionally."""
    if not summary.rows:
        return []
    lines = [
        "### 5.7 Spread stress (report-only)",
        "",
        "| spread_mult | n_events | mean_net_pnl | net_sharpe | dsr |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in summary.rows:
        lines.append(
            f"| {_fmt(r.spread_mult, 2)} | {r.n_events} | {_fmt(r.mean_net_pnl)} | "
            f"{_fmt(r.net_sharpe, 3)} | {_fmt(r.dsr, 4)} |"
        )
    lines += ["", _basis_footer(summary), "", f"_{SIGMA_SR_BASIS_NOTE}_", ""]
    return lines
