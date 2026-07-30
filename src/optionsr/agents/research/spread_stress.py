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

Re-price model -- must match the panel's ACTUAL cost basis. Two Sleeve-A sim
families charge execution cost in structurally different ways, so the harness
re-prices each on the basis its sim used (a single half-spread model applied to
both would be wrong -- the earlier revision mis-priced the bps-of-credit
iron-condor by crediting back a fabricated per-leg half-spread):

* ``per_leg_half_spread`` -- the PR-SIM-01 directional / vertical sims
  (``long_call``, ``debit_vertical``, the verticals) charge a SEPARABLE per-leg
  half-spread via ``CostModel.leg_cost`` on entry-only legs; commissions and
  fees are invariant to the quoted spread. Only ``n_legs`` half-spreads scale::

      net_pnl(m) = net_pnl(1.0) + (1.0 - m) * n_legs * half_spread_dollars(ticker)

  (``config/costs.yaml``, LOCK-005). This is the true "fraction of the quoted
  spread" re-price for those sims.

* ``bps_of_credit`` -- the iron-condor sim (``sleeves/A/iron_condor_sim.py``)
  charges a flat ``cost_dollars = credit * (cost_bps/1e4) * 100`` proxy that
  bundles spread + fees into one figure; there is NO separable half-spread to
  scale. Here the whole recorded ``cost_dollars`` is the execution-stress target::

      net_pnl(m) = net_pnl(1.0) + (1.0 - m) * cost_dollars(event)

  This is provably identical to re-running the sim with ``cost_bps`` scaled by
  ``m`` (``cost_dollars`` is linear in ``cost_bps``), so the closed-form panel
  re-price equals an actual sim re-run -- the strongest possible faithfulness.

At ``m == 1.0`` the baseline is reproduced for either basis; ``m < 1.0`` models
tighter / more-optimistic fills and ``m > 1.0`` wider fills. Both are REAL
per-event re-prices tied to the panel's own recorded costs, unlike the
``cost_sensitivity`` sketch in ``memo/empirics.py`` which re-deducts a proxy
fraction of ``mean|pnl|``.

A NON-VACUOUS self-check guards the basis: :func:`reconcile_bps_of_credit`
recomputes the panel's cost from its ``entry_credit`` column and the declared
bps and asserts it equals the recorded ``cost_dollars`` (a half-spread-priced
panel FAILS this), and :func:`reconcile_per_leg_half_spread` asserts the
half-spread stress base never exceeds the total recorded cost. These catch a
panel / basis mismatch that the ``m == 1.0`` identity (delta term identically
zero) cannot.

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
from optionsr.sleeves._common.sim_helpers import CONTRACT_MULTIPLIER, CostModel

__all__ = [
    "COST_BASIS_BPS_OF_CREDIT",
    "COST_BASIS_PER_LEG_HALF_SPREAD",
    "DEFAULT_SPREAD_MULTS",
    "IRON_CONDOR_COST_BPS",
    "STRUCTURE_COST_BASIS",
    "STRUCTURE_QUOTED_LEGS",
    "PriceEvents",
    "SpreadStressRow",
    "SpreadStressSummary",
    "cost_basis_for",
    "panel_pricer",
    "quoted_legs_for",
    "reconcile_bps_of_credit",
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

# The two Sleeve-A execution-cost bases (see module docstring).
COST_BASIS_PER_LEG_HALF_SPREAD = "per_leg_half_spread"
COST_BASIS_BPS_OF_CREDIT = "bps_of_credit"

# Round-trip bps-of-credit charged by the iron-condor sim
# (``sleeves/A/iron_condor_sim.py`` default ``cost_bps=5.0``).
IRON_CONDOR_COST_BPS: float = 5.0

# Quoted (bid/ask) legs crossed per structure, for the ``per_leg_half_spread``
# basis ONLY. The PR-SIM-01 sims settle to intrinsic at expiry with NO exit
# transaction (OCC auto-exercise / worthless expiry), so only the entry legs
# cross the spread. iron_condor is INTENTIONALLY absent -- its sim charges a
# bps-of-credit proxy with no separable per-leg half-spread (see
# ``STRUCTURE_COST_BASIS``), so a quoted-leg count would misdescribe it.
STRUCTURE_QUOTED_LEGS: dict[str, int] = {
    "long_call": 1,
    "long_put": 1,
    "debit_vertical": 2,
    "put_debit_vertical": 2,
    "call_credit_vertical": 2,
    "put_credit_vertical": 2,
}

# The execution-cost basis each structure's sim actually used. Drives which
# re-price model :func:`panel_pricer` applies (a wrong basis silently mis-prices
# the stress, so this mapping is authoritative and unmapped structures raise).
STRUCTURE_COST_BASIS: dict[str, str] = {
    "long_call": COST_BASIS_PER_LEG_HALF_SPREAD,
    "long_put": COST_BASIS_PER_LEG_HALF_SPREAD,
    "debit_vertical": COST_BASIS_PER_LEG_HALF_SPREAD,
    "put_debit_vertical": COST_BASIS_PER_LEG_HALF_SPREAD,
    "call_credit_vertical": COST_BASIS_PER_LEG_HALF_SPREAD,
    "put_credit_vertical": COST_BASIS_PER_LEG_HALF_SPREAD,
    "iron_condor": COST_BASIS_BPS_OF_CREDIT,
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
    """Quoted-leg count for a ``per_leg_half_spread`` ``structure``; raises for an
    unmapped structure (e.g. the bps-of-credit iron_condor) so a silent wrong leg
    count can never bias the re-price."""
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


def reconcile_bps_of_credit(
    panel: pd.DataFrame,
    *,
    cost_bps: float = IRON_CONDOR_COST_BPS,
    credit_col: str = "entry_credit",
    cost_col: str = "cost_dollars",
    atol: float = 1e-6,
) -> float:
    """NON-VACUOUS basis check for a ``bps_of_credit`` panel.

    Recomputes each event's execution cost from its recorded ``entry_credit`` and
    the declared ``cost_bps`` (``credit * cost_bps/1e4 * 100``) and asserts it
    equals the recorded ``cost_dollars``. A panel priced on ANY other basis (a
    per-leg half-spread, a different bps) FAILS this -- unlike the ``m == 1.0``
    identity, it detects a panel / basis mismatch. Returns the max abs error.
    """
    credit = panel[credit_col].to_numpy(dtype=float)
    recorded = panel[cost_col].to_numpy(dtype=float)
    expected = credit * (cost_bps / 1e4) * CONTRACT_MULTIPLIER
    max_err = float(np.max(np.abs(recorded - expected))) if recorded.size else 0.0
    if not np.allclose(recorded, expected, atol=atol, rtol=0.0):
        raise ValueError(
            f"panel cost does not reconcile to the {cost_bps}bps-of-credit basis "
            f"(max abs err {max_err:.6g}); this panel was NOT priced on "
            f"bps-of-credit -- refusing to re-price it on that basis"
        )
    return max_err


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
    cost_col: str = "cost_dollars",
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

    * ``bps_of_credit`` (whole recorded ``cost_col`` is the stress target)::

        net_pnl(m) = net_pnl(1.0) + (1.0 - m) * cost_dollars(event)

    ``m == 1.0`` reproduces the panel exactly. The panel is never mutated.
    ``n_legs`` defaults to the structure's quoted-leg count (half-spread basis).
    """
    basis = cost_basis_for(structure) if cost_basis is None else cost_basis
    base_net = panel[net_pnl_col].to_numpy(dtype=float)

    if basis == COST_BASIS_PER_LEG_HALF_SPREAD:
        legs = quoted_legs_for(structure) if n_legs is None else n_legs
        tickers = panel[ticker_col].astype(str).tolist()
        stress_base = np.array([spread_cost_1x(cost_model, t, legs) for t in tickers], dtype=float)
    elif basis == COST_BASIS_BPS_OF_CREDIT:
        # The whole recorded modeled cost is the execution-stress target: scaling
        # cost_dollars by m == re-running the sim with cost_bps scaled by m.
        stress_base = panel[cost_col].to_numpy(dtype=float)
    else:
        raise ValueError(
            f"unknown cost_basis {basis!r}; "
            f"expected one of {COST_BASIS_PER_LEG_HALF_SPREAD!r}, "
            f"{COST_BASIS_BPS_OF_CREDIT!r}"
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
    if summary.cost_basis == COST_BASIS_BPS_OF_CREDIT:
        return (
            f"_Real re-price of the {summary.structure} campaign at fractions of "
            f"its modeled execution cost (flat {IRON_CONDOR_COST_BPS}bps-of-credit "
            "basis, matching sleeves/A/iron_condor_sim.py; there is no separable "
            "quoted half-spread to scale). Scaling the recorded cost_dollars by m "
            "equals re-running the sim with cost_bps scaled by m. 1.0x is the "
            "conservative, gate-evaluated full-cost baseline; 0.75/0.50 model "
            "tighter fills. REPORT-ONLY -- the ship gate still evaluates the "
            "full-cost net_stopfill and this table changes no verdict._"
        )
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
