"""Structure translation (Task 2.4) — what a +10 SPX-point underlying move is worth in
the operator's actual 0DTE structures (DESCRIPTIVE, NO predictive claims).

Reuses the study-1 machinery ONLY (``zero_dte_pricer`` + ``zero_dte_costs`` + the 39
ALREADY-CACHED prior-EOD ORATS smiles from #110 — ZERO new options pulls). For each
cached smile date, prices six directional structures at a representative open time and
reprices after the +10-pt favorable move at 10/60 min and after 0 move at 10/30/60 min,
reporting net P&L per +10-pt move, the breakeven move, and the theta cost of sitting
still — both net of the crossed half-spread AND at patient mid fills.
"""

from __future__ import annotations

import datetime as dt
import glob
import os
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.sims.zero_dte_costs import (
    PRICER_ERROR_ATM_PTS,
    PRICER_ERROR_PTS,
    CostModel,
    calibrate_cost_model,
)
from optionsr.sims.zero_dte_pricer import Leg, Smile, price_structure, year_fraction_to_close
from optionsr.sims.zero_dte_study.stage_b import (
    build_credit_vertical,
    build_debit_vertical,
    load_prior_eod_smile,
)

_RATE = 0.04
_STRIKE_GRID = 5.0
_SMILE_CACHE = Path("data/cache/orats_0dte_smiles")
OPEN_HOUR, OPEN_MIN = 9, 45  # representative OPEN-window entry time
TARGET = 10.0  # the operator's +10 SPX-point favorable target

# (label, is_call_side, builder) — six directional structures the operator trades.
# is_call_side True => favorable move is +10 up; False => favorable is +10 down.
STRUCTURES = (
    "long_call",
    "long_put",
    "call_debit_vertical",
    "put_debit_vertical",
    "put_credit_spread",
    "call_credit_spread",
)


def _snap(x: float) -> float:
    return round(x / _STRIKE_GRID) * _STRIKE_GRID


def _pv(legs: list[Leg], s: float, t0: dt.datetime, dm: int, exp: dt.date, smile: Smile) -> float:
    """Price ``legs`` at spot ``s``, ``dm`` minutes after ``t0`` (frozen smile)."""
    return price_structure(legs, s, t0 + dt.timedelta(minutes=dm), exp, smile, _RATE)


def _legs(kind: str, spot: float, smile: Smile, tte: float) -> tuple[list[Leg], bool]:
    """Return (legs, is_call_side). Call-side structures favor +10 up; puts favor down."""
    if kind == "long_call":
        return [Leg(_snap(spot), True, 1.0)], True
    if kind == "long_put":
        return [Leg(_snap(spot), False, 1.0)], False
    if kind == "call_debit_vertical":
        return build_debit_vertical(spot, True), True
    if kind == "put_debit_vertical":
        return build_debit_vertical(spot, False), False
    if kind == "put_credit_spread":
        return build_credit_vertical(spot, True, smile, max(tte, 1e-6)), True
    if kind == "call_credit_spread":
        return build_credit_vertical(spot, False, smile, max(tte, 1e-6)), False
    raise ValueError(kind)


def zero_cost_model() -> CostModel:
    """Patient-mid model: zero half-spread, zero floor (round_trip_cost -> 0)."""
    edges = np.round(np.arange(-0.030, 0.0301, 0.005), 4)
    return CostModel(bin_edges=edges, half_spread_by_bin=np.zeros(len(edges) - 1), floor=0.0)


def load_crossed_cost_model() -> CostModel:
    chain = pd.read_parquet(sorted(Path("data/capture/zero_dte/chain").glob("date=*.parquet"))[0])
    spot = float(
        pd.read_parquet(sorted(Path("data/capture/zero_dte/spot").glob("date=*.parquet"))[0])[
            "spot"
        ]
        .dropna()
        .iloc[0]
    )
    return calibrate_cost_model(chain, spot)


def cached_smile_dates() -> list[dt.date]:
    return sorted(
        dt.date.fromisoformat(os.path.basename(f).replace("SPX_", "").replace(".parquet", ""))
        for f in glob.glob(str(_SMILE_CACHE / "*.parquet"))
    )


def _breakeven_move(
    legs: list[Leg],
    spot: float,
    now: dt.datetime,
    exp: dt.date,
    smile: Smile,
    cost: float,
    up: bool,
) -> float:
    """Smallest favorable move (0..25 pts, 0.5 steps) at fixed t0 where dV >= cost."""
    base = price_structure(legs, spot, now, exp, smile, _RATE)
    for m in np.arange(0.0, 25.01, 0.5):
        s = spot + m if up else spot - m
        if price_structure(legs, s, now, exp, smile, _RATE) - base - cost >= 0:
            return float(m)
    return float("nan")


def translate(ispx_1m: pd.DataFrame, *, crossed: CostModel | None = None) -> pd.DataFrame:
    """Per (date x structure) P&L translation; returns the long per-event frame."""
    crossed = crossed if crossed is not None else load_crossed_cost_model()
    # Patient-mid P&L = the raw structure dV (no cost subtracted); the crossed column
    # subtracts ``crossed.round_trip_cost`` (zero_cost_model() is the explicit no-cost
    # equivalent, exported for callers/tests).
    et = pd.to_datetime(ispx_1m["timestamp"], utc=True).dt.tz_convert("America/New_York")
    work = ispx_1m.assign(_d=et.dt.date, _h=et.dt.hour, _m=et.dt.minute)

    rows: list[dict] = []
    for d in cached_smile_dates():
        sub = work[(work["_d"] == d) & (work["_h"] == OPEN_HOUR) & (work["_m"] == OPEN_MIN)]
        if sub.empty:
            continue
        spot = float(sub["close"].iloc[0])
        smile = load_prior_eod_smile(d)
        if smile is None:
            continue
        t0 = dt.datetime(d.year, d.month, d.day, OPEN_HOUR, OPEN_MIN)
        tte = year_fraction_to_close(t0, d)
        for kind in STRUCTURES:
            legs, up = _legs(kind, spot, smile, tte)
            strikes = [leg.strike for leg in legs]
            rt = crossed.round_trip_cost(strikes, spot)
            base = price_structure(legs, spot, t0, d, smile, _RATE)
            fav = spot + TARGET if up else spot - TARGET
            dv_10 = _pv(legs, fav, t0, 10, d, smile) - base  # +10 move after 10 min
            dv_60 = _pv(legs, fav, t0, 60, d, smile) - base  # +10 move after 60 min
            theta10 = _pv(legs, spot, t0, 10, d, smile) - base
            theta30 = _pv(legs, spot, t0, 30, d, smile) - base
            theta60 = _pv(legs, spot, t0, 60, d, smile) - base
            rows.append(
                {
                    "date": d.isoformat(),
                    "structure": kind,
                    "spot": spot,
                    "entry_value": base,
                    "rt_cost": rt,
                    "pnl_10_crossed": dv_10 - rt,
                    "pnl_10_patient": dv_10,
                    "pnl_60_crossed": dv_60 - rt,
                    "pnl_60_patient": dv_60,
                    "theta_10": theta10,
                    "theta_30": theta30,
                    "theta_60": theta60,
                    "breakeven_move_crossed": _breakeven_move(legs, spot, t0, d, smile, rt, up),
                    "breakeven_move_patient": _breakeven_move(legs, spot, t0, d, smile, 0.0, up),
                }
            )
    return pd.DataFrame(rows)


def summarize(per_event: pd.DataFrame) -> pd.DataFrame:
    """Median per-structure P&L translation across the cached dates."""
    metrics = [
        "pnl_10_crossed",
        "pnl_10_patient",
        "pnl_60_crossed",
        "pnl_60_patient",
        "theta_10",
        "theta_30",
        "theta_60",
        "breakeven_move_crossed",
        "breakeven_move_patient",
        "rt_cost",
    ]
    g = per_event.groupby("structure", sort=False)
    out = g[metrics].median().reset_index()
    out["n_dates"] = g.size().to_numpy()
    out["pricer_band_pts"] = PRICER_ERROR_PTS
    out["pricer_band_atm_pts"] = PRICER_ERROR_ATM_PTS
    return out
