"""Spread-stress harness (institutional #54) -- REPORT-ONLY.

Execution realism already bounds quote noise conservatively (it charges the
FULL quoted bid/ask spread at every fill). This module adds the missing STRESS
harness: it re-prices a completed campaign at *fractions* of the quoted spread
and tabulates the four-metric sensitivity (net Sharpe / DSR / mean net-PnL) at
each, so a reviewer can see whether the edge survives TIGHTER (more optimistic)
and, if asked, WIDER fills.

Gate boundary (BINDING). The deterministic ship gate is UNCHANGED: it always
evaluates the conservative full-spread (``1.0x``) ``net_stopfill``. This module
never calls ``evaluate_gate``, never compares a metric to a ``SHIP_*`` constant,
and never emits an advancement verdict. It reuses :func:`stage_b_gate` purely to
READ the same metric *definitions* the gate uses (events/yr Sharpe, deflated
Sharpe), so the reported sensitivity is gate-faithful without duplicating any
formula or touching a locked constant (LOCK-027). Everything here is diagnostic.

Re-price model. Gross PnL and every NON-spread cost (commission, exchange /
clearing / regulatory fees) are invariant to the quoted spread -- only the
half-spread crossed at fill scales with it. So a fraction ``m`` of the quoted
spread re-prices each event as::

    net_pnl(m) = net_pnl(1.0) + (1.0 - m) * spread_cost_1x(event)

where ``spread_cost_1x = n_legs * CostModel.half_spread_dollars(ticker)`` is the
pinned per-contract half-spread (``config/costs.yaml``, LOCK-005) times the
structure's quoted-leg count. At ``m == 1.0`` the baseline is reproduced exactly
(a self-check); ``m < 1.0`` models tighter / more-optimistic fills and ``m > 1.0``
wider fills. This is a REAL per-event spread re-price (it applies the actual
pinned half-spread schedule and leg count), unlike the ``cost_sensitivity``
sketch in ``memo/empirics.py`` which re-deducts a proxy fraction of ``mean|pnl|``.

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

from optionsr.lib.afml.gates import stage_b_gate
from optionsr.sleeves._common.sim_helpers import CostModel

__all__ = [
    "DEFAULT_SPREAD_MULTS",
    "STRUCTURE_QUOTED_LEGS",
    "PriceEvents",
    "SpreadStressRow",
    "SpreadStressSummary",
    "panel_pricer",
    "quoted_legs_for",
    "render_spread_stress_markdown",
    "run_spread_stress",
    "scale_spread",
    "spread_cost_1x",
]

# Report-only stress grid (institutional #54). 1.0x is the conservative,
# gate-evaluated full-spread baseline; 0.75/0.50 probe tighter fills. Callers
# may pass values > 1.0 to probe wider fills -- the re-price is symmetric.
DEFAULT_SPREAD_MULTS: tuple[float, ...] = (1.0, 0.75, 0.50)

# Quoted (bid/ask) legs crossed per structure. The PR-SIM-01 sims settle to
# intrinsic at expiry with NO exit transaction (OCC auto-exercise / worthless
# expiry), so only the entry legs cross the spread. Mirrors the leg counts the
# sims build; iron condor = 4 legs (2 puts + 2 calls).
STRUCTURE_QUOTED_LEGS: dict[str, int] = {
    "long_call": 1,
    "long_put": 1,
    "debit_vertical": 2,
    "put_debit_vertical": 2,
    "call_credit_vertical": 2,
    "put_credit_vertical": 2,
    "iron_condor": 4,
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
    baseline_mult: float = 1.0

    def as_dict(self) -> dict[str, object]:
        """Plain-dict form (for embedding / logging), mirroring ``coverage``."""
        return {
            "structure": self.structure,
            "n_legs": self.n_legs,
            "n_study": self.n_study,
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


def quoted_legs_for(structure: str) -> int:
    """Quoted-leg count for ``structure``; raises for an unmapped structure so a
    silent wrong leg count can never bias the re-price."""
    try:
        return STRUCTURE_QUOTED_LEGS[structure]
    except KeyError as exc:
        raise KeyError(
            f"no quoted-leg count for structure {structure!r}; "
            f"known: {sorted(STRUCTURE_QUOTED_LEGS)}"
        ) from exc


def scale_spread(cost_model: CostModel, mult: float) -> CostModel:
    """Return a copy of ``cost_model`` with ONLY the three half-spread tiers
    scaled by ``mult``; every non-spread field (commissions, fees, tier ticker
    sets) is untouched. Isolates the quoted-spread contribution so a sim re-run
    under this model changes fills' spread cost and nothing else."""
    if mult < 0.0:
        raise ValueError(f"spread multiplier must be >= 0 (got {mult})")
    return replace(
        cost_model,
        mega_cap_half_spread_cents=cost_model.mega_cap_half_spread_cents * mult,
        large_cap_half_spread_cents=cost_model.large_cap_half_spread_cents * mult,
        mid_cap_half_spread_cents=cost_model.mid_cap_half_spread_cents * mult,
    )


def spread_cost_1x(cost_model: CostModel, ticker: str, n_legs: int) -> float:
    """Per-event quoted-spread cost at 1.0x: ``n_legs`` half-spreads at the
    ticker's liquidity tier (price-independent, per the half-spread model)."""
    return float(n_legs) * cost_model.half_spread_dollars(ticker)


def panel_pricer(
    panel: pd.DataFrame,
    *,
    structure: str,
    cost_model: CostModel,
    net_pnl_col: str = "net_pnl",
    ticker_col: str = "ticker",
    time_col: str = "trade_date",
    n_legs: int | None = None,
) -> PriceEvents:
    """Build a READ-ONLY ``price_events`` seam over a persisted priced panel.

    Holds each event's baseline ``net_pnl`` (which already charged the recorded
    full spread) fixed and scales ONLY the pinned quoted-spread dollars::

        net_pnl(m) = net_pnl(1.0) + (1.0 - m) * n_legs * half_spread(ticker)

    so ``m == 1.0`` reproduces the panel exactly. The panel is never mutated.
    ``n_legs`` defaults to the structure's quoted-leg count.
    """
    legs = quoted_legs_for(structure) if n_legs is None else n_legs
    base_net = panel[net_pnl_col].to_numpy(dtype=float)
    tickers = panel[ticker_col].astype(str).tolist()
    spread_1x = np.array([spread_cost_1x(cost_model, t, legs) for t in tickers], dtype=float)
    times: list[dt.datetime | dt.date] | None = None
    if time_col in panel.columns:
        times = [pd.Timestamp(t).to_pydatetime() for t in panel[time_col]]

    def _price(mult: float) -> tuple[Sequence[float], Sequence[dt.datetime | dt.date] | None]:
        return base_net + (1.0 - mult) * spread_1x, times

    return _price


def run_spread_stress(
    price_events: PriceEvents,
    *,
    structure: str,
    n_legs: int,
    n_study: int,
    spread_mults: Sequence[float] = DEFAULT_SPREAD_MULTS,
) -> SpreadStressSummary:
    """Re-price at each spread multiplier and tabulate net Sharpe / DSR / mean
    net-PnL. ``price_events(mult)`` returns the re-priced ``(net_pnls,
    event_times)`` at that fraction of the quoted spread.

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
        rows=tuple(rows), structure=structure, n_legs=n_legs, n_study=n_study
    )


def _fmt(x: float, places: int = 4) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    return f"{x:.{places}f}"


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
    lines += [
        "",
        (
            f"_Real spread re-price of the {summary.structure} campaign "
            f"({summary.n_legs} quoted legs) at fractions of the pinned half-spread "
            "(config/costs.yaml, LOCK-005). 1.0x is the conservative, gate-evaluated "
            "full-spread baseline; 0.75/0.50 model tighter fills. REPORT-ONLY -- the "
            "ship gate still evaluates the full-spread net_stopfill and this table "
            "changes no verdict._"
        ),
        "",
    ]
    return lines
