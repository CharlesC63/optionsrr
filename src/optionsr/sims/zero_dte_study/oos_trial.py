"""Out-of-sample confirmatory delta-1 trial engine (third 0DTE campaign).

FROZEN by ``optionsr_logs/decisions/ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_2026-06-05.md``
(committed before this code — the audit anchor). Confirms or refutes study 2's
INFORMATIONAL delta-1 finding (``MomentumContinuation@15m / OPEN / long``) on SPY
history strictly DISJOINT from the discovery window (quarantined: ET date ≥
2024-06-03). **Pure delta-1 — no options, no I:SPX, ORATS untouched.** Reuses the
study-2 engine (``confluence.py``) verbatim; the only new logic is the quarantine
guard, the two frozen cells, and the §5 gate.
"""

from __future__ import annotations

import datetime as dt
import math
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from optionsr.lib.afml.dsr import deflated_sharpe
from optionsr.sims.zero_dte_study.confluence import (
    FRAME_HOLDS,
    build_confluence_events,
    build_frame_triggers,
)
from optionsr.sims.zero_dte_study.stage_a import run_stage_a
from optionsr.sims.zero_dte_study.triggers import build_all_triggers

# Discovery window start (study 2) — strictly excluded from this OOS trial (pre-reg §1).
QUARANTINE_START = dt.date(2024, 6, 3)
# Binding DSR deflation count = the two pre-registered cells A, B (pre-reg §7).
N_TRIAL3 = 2
TICK = 0.01  # delta1_table convention: 1 tick per side, $0.02 round-trip

# The two frozen cells (pre-reg §2): (label, nominal hold_min). On 15m,
# FRAME_HOLDS["15m"][15]=1 bar (A, the 5/10/15-nominal collapse), [60]=4 bars (B).
CELLS: tuple[tuple[str, int], ...] = (("A", 15), ("B", 60))


def assert_oos_only(
    df: pd.DataFrame, label: str = "frame", *, quarantine_start: dt.date = QUARANTINE_START
) -> None:
    """Raise if any bar's ET date is ≥ the quarantined discovery start (pre-reg §1).

    ``df`` must have a tz-aware ``DatetimeIndex``. This is the code-level guard that
    no discovery-window bar leaks into the OOS frames.
    """
    if len(df) == 0:
        return
    if not isinstance(df.index, pd.DatetimeIndex) or df.index.tz is None:
        raise ValueError("assert_oos_only requires a tz-aware DatetimeIndex")
    max_date = max(df.index.tz_convert("America/New_York").date)
    if max_date >= quarantine_start:
        raise AssertionError(
            f"OOS quarantine violated: {label} contains a bar dated {max_date} "
            f">= discovery start {quarantine_start}"
        )


def cell_delta1_nets(events: pd.DataFrame, hold_min: int, *, tick: float = TICK) -> np.ndarray:
    """Per-event delta-1 net returns for the OPEN/long cell at ``hold_min``.

    delta1_table convention (long): ``net = (spy_exit - spy_entry)/spy_entry -
    2*tick/spy_entry`` over the engine's level-invalidation/time-stop exit.
    """
    grp = events[
        (events["direction"] == "long")
        & (events["window"] == "OPEN")
        & (events["hold_min"] == hold_min)
    ]
    se = grp["spy_entry"].to_numpy(dtype=float)
    sx = grp["spy_exit"].to_numpy(dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):
        net = (sx - se) / se - 2.0 * tick / se  # long side: sign = +1
    return net[np.isfinite(net)]


@dataclass(frozen=True)
class OOSCellResult:
    cell: str
    hold_min: int
    hold_bars: int
    n_events: int
    stage_a_hit_rate: float
    binom_p: float
    path_ic: float  # informational ONLY — NOT a gate (pre-reg §5)
    delta1_n: int
    delta1_mean_net: float
    delta1_net_sharpe: float
    delta1_hit_rate: float
    delta1_dsr: float
    crit_n: bool
    crit_binom: bool
    crit_delta1: bool
    verdict: str  # SURVIVE | FAIL | UNDERPOWERED


def evaluate_cell(
    label: str, hold_min: int, sa: pd.DataFrame, events: pd.DataFrame
) -> OOSCellResult:
    """Apply the pre-reg §5 gate to one cell from a precomputed Stage-A table + events."""
    bars = FRAME_HOLDS["15m"][hold_min]
    cell_sa = sa[
        (sa["window"] == "OPEN") & (sa["direction"] == "long") & (sa["hold_min"] == hold_min)
    ]
    n = int(cell_sa["n_events"].iloc[0]) if len(cell_sa) else 0
    hit = float(cell_sa["hit_rate"].iloc[0]) if len(cell_sa) else float("nan")
    binp = float(cell_sa["binom_p"].iloc[0]) if len(cell_sa) else 1.0
    pic = float(cell_sa["path_ic"].iloc[0]) if len(cell_sa) else float("nan")

    nets = cell_delta1_nets(events, hold_min)
    nd = int(nets.size)
    mean = float(nets.mean()) if nd else float("nan")
    std = float(nets.std(ddof=1)) if nd > 1 else float("nan")
    sharpe = (mean / std * math.sqrt(252.0)) if (nd > 1 and std > 0) else float("nan")
    d1hit = float(np.mean(nets > 0)) if nd else float("nan")
    # deflated_sharpe requires >= 30 returns; an underpowered cell (n<30) gets no DSR.
    dsr = (
        float(deflated_sharpe(pd.Series(nets), trial_count=N_TRIAL3, kurtosis_method="pearson"))
        if nd >= 30
        else float("nan")
    )

    crit_n = n >= 30
    crit_binom = bool(np.isfinite(binp) and binp < 0.05)
    crit_delta1 = bool(
        np.isfinite(mean)
        and mean > 0
        and np.isfinite(sharpe)
        and sharpe > 1.0
        and np.isfinite(dsr)
        and dsr > 0.95
    )
    if not crit_n:
        verdict = "UNDERPOWERED"
    elif crit_binom and crit_delta1:
        verdict = "SURVIVE"
    else:
        verdict = "FAIL"
    return OOSCellResult(
        cell=label,
        hold_min=hold_min,
        hold_bars=bars,
        n_events=n,
        stage_a_hit_rate=hit,
        binom_p=binp,
        path_ic=pic,
        delta1_n=nd,
        delta1_mean_net=mean,
        delta1_net_sharpe=sharpe,
        delta1_hit_rate=d1hit,
        delta1_dsr=dsr,
        crit_n=crit_n,
        crit_binom=crit_binom,
        crit_delta1=crit_delta1,
        verdict=verdict,
    )


def run_oos_trial(spy15: pd.DataFrame) -> pd.DataFrame:
    """Evaluate the two frozen cells (A, B) on the OOS 15m SPY frame.

    ``spy15`` must already be OOS-only (this re-asserts the quarantine). Pure delta-1:
    ``build_confluence_events`` is fed the SPY frame as its I:SPX argument too (the
    I:SPX-spot columns are unused — no index/option data is required). Returns one row
    per cell.
    """
    assert_oos_only(spy15, "spy15 (run_oos_trial input)")
    trig = {"MomentumContinuation": build_all_triggers(spy15)["MomentumContinuation"]}
    sa = run_stage_a(spy15, trig, holds=FRAME_HOLDS["15m"])

    ft = build_frame_triggers({"15m": spy15})
    passers = pd.DataFrame(
        [
            {
                "family": "M",
                "frame": "15m",
                "indicator": "MomentumContinuation",
                "direction": "long",
                "window": "OPEN",
                "hold_min": hm,
            }
            for _, hm in CELLS
        ]
    )
    events = build_confluence_events(passers, {"15m": spy15}, {"15m": spy15}, ft)

    return pd.DataFrame([asdict(evaluate_cell(label, hm, sa, events)) for label, hm in CELLS])
