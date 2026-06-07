"""Out-of-sample confirmatory delta-1 trial engine (third 0DTE campaign).

FROZEN by ``optionsr_logs/decisions/ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_2026-06-05.md``
(committed before this code — the audit anchor). Confirms or refutes study 2's
INFORMATIONAL delta-1 finding (``MomentumContinuation@15m / OPEN / long``) on SPY
history strictly DISJOINT from the discovery window (quarantined: ET date ≥
2024-06-03). **Pure delta-1 — no options, no I:SPX, ORATS untouched.** Reuses the
study-2 engine (``confluence.py``) verbatim; the new logic is the quarantine
guard, the two frozen cells, and the §5 gate.

**LOCK-027 (amended machinery, not a re-run).** The §5 verdict is produced by the
single canonical helper ``optionsr.lib.afml.gates.delta1_oos_verdict`` (LOCK-027
§7): the power gate is now ``n_events ≥ minBTL`` (UNDERPOWERED below it — no FAIL),
per-event Sharpe is annualized by ``√(events/yr)`` (legacy ``√252`` kept), the
binomial inherits the Stage-A drift-null null, and the gate evaluates the
conservative ``net_stopfill`` (true stop-level fill) column, with ``net_engine``
(breach-bar close) reported alongside (LOCK-027 §4). The #113 FAIL verdict on
record is unchanged — this PR is machinery only.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from optionsr.lib.afml.gates import delta1_oos_verdict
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


def _open_long_subset(events: pd.DataFrame, hold_min: int) -> pd.DataFrame:
    return events[
        (events["direction"] == "long")
        & (events["window"] == "OPEN")
        & (events["hold_min"] == hold_min)
    ]


def cell_delta1_nets(
    events: pd.DataFrame, hold_min: int, *, tick: float = TICK, exit_col: str = "spy_exit"
) -> np.ndarray:
    """Per-event delta-1 net returns for the OPEN/long cell at ``hold_min``.

    delta1_table convention (long): ``net = (spy_exit - spy_entry)/spy_entry -
    2*tick/spy_entry`` over the chosen exit column — ``spy_exit`` is the engine
    (breach-bar close) exit; ``spy_exit_stopfill`` is the conservative true
    stop-level fill (LOCK-027 §4; the gate uses it). Returns the finite nets.
    """
    grp = _open_long_subset(events, hold_min)
    se = grp["spy_entry"].to_numpy(dtype=float)
    sx = grp[exit_col].to_numpy(dtype=float)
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
    path_ic: float  # informational ONLY — NOT a gate (pre-reg §5 / LOCK-027 §1)
    delta1_n: int
    delta1_mean_net: float  # on net_stopfill (the gated column, LOCK-027 §4)
    delta1_mean_net_engine: float  # breach-bar close (reported)
    delta1_net_sharpe: float  # honest √(events/yr) on net_stopfill (LOCK-027 §3)
    delta1_sharpe_legacy252: float
    delta1_hit_rate: float
    delta1_dsr: float
    events_per_year: float
    min_btl_events: float
    crit_n: bool  # powered (n_events >= minBTL); False ⇒ UNDERPOWERED
    crit_binom: bool
    crit_delta1: bool
    verdict: str  # SURVIVE | FAIL | UNDERPOWERED


def evaluate_cell(
    label: str, hold_min: int, sa: pd.DataFrame, events: pd.DataFrame
) -> OOSCellResult:
    """Apply the LOCK-027 §5 gate to one cell from a precomputed Stage-A table +
    events, via the canonical ``gates.delta1_oos_verdict``."""
    bars = FRAME_HOLDS["15m"][hold_min]
    cell_sa = sa[
        (sa["window"] == "OPEN") & (sa["direction"] == "long") & (sa["hold_min"] == hold_min)
    ]
    n = int(cell_sa["n_events"].iloc[0]) if len(cell_sa) else 0
    hit = float(cell_sa["hit_rate"].iloc[0]) if len(cell_sa) else float("nan")
    binp = float(cell_sa["binom_p"].iloc[0]) if len(cell_sa) else 1.0
    pic = float(cell_sa["path_ic"].iloc[0]) if len(cell_sa) else float("nan")

    grp = _open_long_subset(events, hold_min)
    net_engine = cell_delta1_nets(events, hold_min, exit_col="spy_exit")
    net_stopfill = (
        cell_delta1_nets(events, hold_min, exit_col="spy_exit_stopfill")
        if "spy_exit_stopfill" in events.columns
        else net_engine
    )
    times = grp["entry_et"] if "entry_et" in grp.columns else None

    v = delta1_oos_verdict(
        net_stopfill=net_stopfill, binom_p=binp, event_times=times, n_trials=N_TRIAL3
    )
    return OOSCellResult(
        cell=label,
        hold_min=hold_min,
        hold_bars=bars,
        n_events=n,
        stage_a_hit_rate=hit,
        binom_p=binp,
        path_ic=pic,
        delta1_n=v.n_events,
        delta1_mean_net=v.mean_net,
        delta1_mean_net_engine=float(net_engine.mean()) if net_engine.size else float("nan"),
        delta1_net_sharpe=v.net_sharpe,
        delta1_sharpe_legacy252=v.sharpe_legacy252,
        delta1_hit_rate=v.hit_rate,
        delta1_dsr=v.dsr,
        events_per_year=v.events_per_year,
        min_btl_events=v.min_btl_events,
        crit_n=not v.underpowered,
        crit_binom=v.crit_binom,
        crit_delta1=v.crit_delta1,
        verdict=v.verdict,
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
