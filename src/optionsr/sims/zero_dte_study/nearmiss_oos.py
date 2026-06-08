"""Out-of-sample re-adjudication of the IC-screen near-miss backlog (campaign #4).

FROZEN by ``optionsr_logs/decisions/ZERO_DTE_NEARMISS_OOS_PREREG_2026-06-08.md``
(committed before this code - the git-order audit anchor). Re-adjudicates the 10
cells that survived FULL-GRID Bonferroni across 0DTE studies 1-2 yet were killed
**solely** by the all-bars path-IC screen LOCK-027 §1 demoted (audit Finding 2).

The test is on SPY history strictly DISJOINT from the discovery window (quarantined:
ET date ≥ 2024-06-03). **Pure delta-1 SPY - no options, no I:SPX, ORATS untouched.**
The single-indicator cells were discovered on I:SPX 5m (study #1) and the confluence
cells on SPY 3m (study #2); both reconstruct the identical price-based signal on the
SPY frame and trade the delta-1 SPY expression (the prereg's stated mandate; I:SPX is
unavailable pre-2024). The engine reuses ``confluence.py`` / ``stage_a.py`` verbatim;
the new logic is the frozen backlog, the per-cell verdict composition, and the
grid-level BH-FDR across the 10 cells.

**LOCK-027 (§7 single-source).** No threshold is hand-rolled here: the power gate,
drift-null binomial, √(events/yr) Sharpe, and DSR come from
``optionsr.lib.afml.gates.delta1_oos_verdict``; the economic-effect t and the BH-FDR
come from ``gates.newey_west_tstat`` / ``gates.benjamini_hochberg``; all thresholds are
the canonical ``gates`` constants. The screen/ship literals (0.95 / 0.04 / 0.55) appear
nowhere in this module (the §7 tripwire stays green).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.lib.afml.gates import (
    BH_FDR_Q,
    STAGE_A_MIN_EVENTS,
    STAGE_A_MIN_TSTAT,
    benjamini_hochberg,
    delta1_oos_verdict,
    max_overlapping_holds,
    newey_west_tstat,
)
from optionsr.sims.zero_dte_study.confluence import (
    FRAME_HOLDS,
    FRAME_MIN,
    build_confluence_events,
    build_frame_triggers,
    family_indicator,
    resample_ohlcv_1m,
    to_indexed,
)
from optionsr.sims.zero_dte_study.oos_trial import (
    TICK,
    assert_oos_only,
)
from optionsr.sims.zero_dte_study.stage_a import run_stage_a

# Binding DSR deflation count = the pre-registered backlog size (pre-reg §2/§6).
N_TRIAL4 = 10


@dataclass(frozen=True)
class BacklogCell:
    """One frozen near-miss cell (pre-reg §2). ``family`` routes the signal:
    ``'I'`` = generic single named indicator (5m), ``'C1'``/``'C2'`` = the
    confluence composites (3m entry, 15m HTF agreement)."""

    label: str
    family: str
    frame: str
    indicator: str
    direction: str
    window: str
    hold_min: int


# The frozen backlog (pre-reg §2; N_trial4 = 10). Order is the prereg table order.
BACKLOG: tuple[BacklogCell, ...] = (
    BacklogCell("EmaFibStack/MIDDAY/h30", "I", "5m", "EmaFibStack", "long", "MIDDAY", 30),
    BacklogCell("EmaFibStack/MIDDAY/h60", "I", "5m", "EmaFibStack", "long", "MIDDAY", 60),
    BacklogCell(
        "KdeSupportResistance/OPEN/h30", "I", "5m", "KdeSupportResistance", "long", "OPEN", 30
    ),
    BacklogCell("GannSwing/MIDDAY/h60", "I", "5m", "GannSwing", "long", "MIDDAY", 60),
    BacklogCell(
        "ChandeAdaptiveDonchian/OPEN/h15", "I", "5m", "ChandeAdaptiveDonchian", "long", "OPEN", 15
    ),
    BacklogCell(
        "ChandeAdaptiveDonchian/MIDDAY/h30",
        "I",
        "5m",
        "ChandeAdaptiveDonchian",
        "long",
        "MIDDAY",
        30,
    ),
    BacklogCell(
        "ChandeAdaptiveDonchian/MIDDAY/h60",
        "I",
        "5m",
        "ChandeAdaptiveDonchian",
        "long",
        "MIDDAY",
        60,
    ),
    BacklogCell("MaLines/MIDDAY/h60", "I", "5m", "MaLines", "long", "MIDDAY", 60),
    BacklogCell("C1_confluence@3m/MIDDAY/h60", "C1", "3m", "C1_confluence", "long", "MIDDAY", 60),
    BacklogCell("C2_mtf@3m/MIDDAY/h60", "C2", "3m", "C2_mtf", "long", "MIDDAY", 60),
)

# The SPY frames the backlog needs: 5m (single-indicator cells), 3m (confluence
# entry), 15m (C2 higher-timeframe agreement). Built once and reused.
REQUIRED_FRAMES: tuple[str, ...] = ("3m", "5m", "15m")


def build_oos_frames(spy_1m_oos: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Resample an OOS-only SPY 1m frame (``timestamp`` UTC column) to the three
    frames the backlog needs and re-assert the quarantine on each (pre-reg §4)."""
    frames = {f: to_indexed(resample_ohlcv_1m(spy_1m_oos, FRAME_MIN[f])) for f in REQUIRED_FRAMES}
    for f, df in frames.items():
        assert_oos_only(df, f"spy {f} (build_oos_frames)")
    return frames


def _qual(cell: BacklogCell) -> str:
    """The frame-qualified indicator key ``build_confluence_events`` assigns."""
    return f"{cell.indicator}@{cell.frame}"


def _cell_nets(
    grp: pd.DataFrame, exit_col: str, *, is_long: bool, tick: float = TICK
) -> np.ndarray:
    """Per-event delta-1 net for one cell's events on ``exit_col`` (pre-reg §4):
    ``net = sgn*(exit - entry)/entry - 2*tick/entry``. ``spy_exit`` = engine
    (breach-bar close); ``spy_exit_stopfill`` = conservative true stop-level fill."""
    se = grp["spy_entry"].to_numpy(dtype=float)
    sx = grp[exit_col].to_numpy(dtype=float)
    sgn = 1.0 if is_long else -1.0
    with np.errstate(invalid="ignore", divide="ignore"):
        net = sgn * (sx - se) / se - 2.0 * tick / se
    return net[np.isfinite(net)]


@dataclass(frozen=True)
class NearMissCellStats:
    """Per-cell OOS statistics, computed BEFORE the grid-level BH-FDR (which needs
    all 10 drift-null p-values) and the final verdict are assigned."""

    cell: BacklogCell
    hold_bars: int
    stage_a_n: int
    drift_null: float
    binom_p: float  # drift-null one-sided binomial (LOCK-027 §1a) - the gating p
    binom_p_vs_half: float  # legacy vs-0.5 (reported)
    path_ic: float  # diagnostic only (LOCK-027 §1)
    delta1_n: int
    mean_net_stopfill: float
    mean_net_engine: float
    net_sharpe: float
    sharpe_legacy252: float
    hit_rate: float
    dsr: float
    t_stat: float  # cluster-robust Newey-West HAC t on net_stopfill (LOCK-027 §1b)
    events_per_year: float
    min_btl_events: float
    crit_binom: bool
    crit_economic: bool
    crit_advance: bool  # net_sharpe>1 AND DSR>0.95 (gates.delta1_oos_verdict.crit_delta1)


def _stage_a_binom(
    frames: dict[str, pd.DataFrame], ft, cell: BacklogCell
) -> tuple[int, float, float, float, float]:
    """The OOS drift-null Stage-A stats for one cell (LOCK-027 §1a), via the
    canonical ``run_stage_a`` on the cell's frame and signal. Returns
    ``(n_events, drift_null, binom_p_driftnull, binom_p_vs_half, path_ic)``."""
    spy = frames[cell.frame]
    sig = family_indicator(frames, cell.frame, cell.family, ft, indicator=cell.indicator)
    sa = run_stage_a(
        spy, {cell.indicator: sig}, holds=FRAME_HOLDS[cell.frame], apply_grid_fdr=False
    )
    row = sa[
        (sa["indicator"] == cell.indicator)
        & (sa["direction"] == cell.direction)
        & (sa["window"] == cell.window)
        & (sa["hold_min"] == cell.hold_min)
    ]
    if not len(row):
        return 0, 0.5, 1.0, 1.0, float("nan")
    r = row.iloc[0]
    return (
        int(r["n_events"]),
        float(r["drift_null"]),
        float(r["binom_p"]),
        float(r["binom_p_vs_half"]),
        float(r["path_ic"]),
    )


def compute_cell_stats(
    frames: dict[str, pd.DataFrame], events: pd.DataFrame, ft, cell: BacklogCell
) -> NearMissCellStats:
    """All per-cell OOS statistics for ``cell`` (no verdict yet - BH-FDR and the
    taxonomy are assigned at grid level by :func:`run_nearmiss_oos`)."""
    hold_bars = FRAME_HOLDS[cell.frame][cell.hold_min]
    sa_n, drift, binp, binp_half, pic = _stage_a_binom(frames, ft, cell)

    grp = events[
        (events["indicator"] == _qual(cell))
        & (events["direction"] == cell.direction)
        & (events["window"] == cell.window)
        & (events["hold_min"] == cell.hold_min)
    ]
    is_long = cell.direction == "long"
    net_engine = _cell_nets(grp, "spy_exit", is_long=is_long)
    net_stopfill = (
        _cell_nets(grp, "spy_exit_stopfill", is_long=is_long)
        if "spy_exit_stopfill" in grp.columns
        else net_engine
    )
    times = grp["entry_et"] if "entry_et" in grp.columns else None

    # Canonical power/binomial/√(events/yr)-Sharpe/DSR verdict primitive (LOCK-027 §7).
    v = delta1_oos_verdict(
        net_stopfill=net_stopfill, binom_p=binp, event_times=times, n_trials=N_TRIAL4
    )
    # Economic-effect leg (LOCK-027 §1b): cluster-robust HAC t on net_stopfill, lag =
    # overlapping-hold horizon on the event bar positions.
    lag = max_overlapping_holds(grp["entry_pos"].to_numpy(dtype=int), hold_bars) if len(grp) else 0
    t_stat = newey_west_tstat(net_stopfill, lag) if net_stopfill.size else float("nan")
    crit_economic = bool(
        np.isfinite(v.mean_net)
        and v.mean_net > 0.0
        and np.isfinite(t_stat)
        and t_stat >= STAGE_A_MIN_TSTAT
    )

    return NearMissCellStats(
        cell=cell,
        hold_bars=hold_bars,
        stage_a_n=sa_n,
        drift_null=drift,
        binom_p=binp,
        binom_p_vs_half=binp_half,
        path_ic=pic,
        delta1_n=v.n_events,
        mean_net_stopfill=v.mean_net,
        mean_net_engine=float(net_engine.mean()) if net_engine.size else float("nan"),
        net_sharpe=v.net_sharpe,
        sharpe_legacy252=v.sharpe_legacy252,
        hit_rate=v.hit_rate,
        dsr=v.dsr,
        t_stat=t_stat,
        events_per_year=v.events_per_year,
        min_btl_events=v.min_btl_events,
        crit_binom=v.crit_binom,
        crit_economic=crit_economic,
        crit_advance=v.crit_delta1,
    )


def classify_verdict(
    *,
    n_events: int,
    min_btl_events: float,
    crit_binom: bool,
    crit_economic: bool,
    crit_bh: bool,
    crit_advance: bool,
) -> str:
    """The frozen pre-reg §5 verdict taxonomy (pure; unit-tested in isolation).

    ``UNDERPOWERED`` (n<30): no verdict, no cemetery. ``FAIL``: cemetery row.
    ``STAGE-A-CONFIRMED-UFA``: OOS direction confirmed but n<minBTL - advances to
    paper, not live, no cemetery. ``SURVIVE``: confirmed, powered, clears live econ.
    """
    if n_events < STAGE_A_MIN_EVENTS:
        return "UNDERPOWERED"
    stage_a_confirmed = crit_binom and crit_economic and crit_bh
    if not stage_a_confirmed:
        return "FAIL"
    if n_events < min_btl_events:
        return "STAGE-A-CONFIRMED-UFA"
    return "SURVIVE" if crit_advance else "FAIL"


# Output column order (results CSV + decision record).
RESULT_COLUMNS: tuple[str, ...] = (
    "cell",
    "family",
    "frame",
    "indicator",
    "direction",
    "window",
    "hold_min",
    "hold_bars",
    "delta1_n",
    "stage_a_n",
    "drift_null",
    "binom_p",
    "binom_p_vs_half",
    "path_ic",
    "mean_net_stopfill",
    "mean_net_engine",
    "net_sharpe",
    "sharpe_legacy252",
    "hit_rate",
    "dsr",
    "t_stat",
    "events_per_year",
    "min_btl_events",
    "crit_n",
    "crit_binom",
    "crit_economic",
    "crit_bh",
    "crit_advance",
    "verdict",
)


def run_nearmiss_oos(spy_frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Adjudicate the 10 frozen backlog cells on the OOS SPY frames (pre-reg §4/§5).

    ``spy_frames`` maps '3m'/'5m'/'15m' -> OOS-only RTH OHLCV frames with tz-aware
    UTC ``DatetimeIndex`` (this re-asserts the quarantine). Pure delta-1: the SPY
    frame is passed as the I:SPX argument too (spot columns unused; all events fresh).
    The grid-level Benjamini-Hochberg FDR is applied across exactly these 10 cells.
    Returns one row per cell.
    """
    for f in REQUIRED_FRAMES:
        assert_oos_only(spy_frames[f], f"spy {f} (run_nearmiss_oos input)")
    ft = build_frame_triggers(spy_frames)

    passers = pd.DataFrame(
        [
            {
                "family": c.family,
                "frame": c.frame,
                "indicator": c.indicator,
                "direction": c.direction,
                "window": c.window,
                "hold_min": c.hold_min,
            }
            for c in BACKLOG
        ]
    )
    events = build_confluence_events(passers, spy_frames, spy_frames, ft)

    stats = [compute_cell_stats(spy_frames, events, ft, c) for c in BACKLOG]

    # Grid-level BH-FDR across the N_trial4 = 10 drift-null binomial p-values (§1c).
    bh_mask = benjamini_hochberg(np.array([s.binom_p for s in stats], dtype=float), BH_FDR_Q)

    rows: list[dict] = []
    for s, crit_bh in zip(stats, bh_mask, strict=True):
        verdict = classify_verdict(
            n_events=s.delta1_n,
            min_btl_events=s.min_btl_events,
            crit_binom=s.crit_binom,
            crit_economic=s.crit_economic,
            crit_bh=bool(crit_bh),
            crit_advance=s.crit_advance,
        )
        rows.append(
            {
                "cell": s.cell.label,
                "family": s.cell.family,
                "frame": s.cell.frame,
                "indicator": s.cell.indicator,
                "direction": s.cell.direction,
                "window": s.cell.window,
                "hold_min": s.cell.hold_min,
                "hold_bars": s.hold_bars,
                "delta1_n": s.delta1_n,
                "stage_a_n": s.stage_a_n,
                "drift_null": s.drift_null,
                "binom_p": s.binom_p,
                "binom_p_vs_half": s.binom_p_vs_half,
                "path_ic": s.path_ic,
                "mean_net_stopfill": s.mean_net_stopfill,
                "mean_net_engine": s.mean_net_engine,
                "net_sharpe": s.net_sharpe,
                "sharpe_legacy252": s.sharpe_legacy252,
                "hit_rate": s.hit_rate,
                "dsr": s.dsr,
                "t_stat": s.t_stat,
                "events_per_year": s.events_per_year,
                "min_btl_events": s.min_btl_events,
                "crit_n": bool(s.delta1_n >= STAGE_A_MIN_EVENTS),
                "crit_binom": s.crit_binom,
                "crit_economic": s.crit_economic,
                "crit_bh": bool(crit_bh),
                "crit_advance": s.crit_advance,
                "verdict": verdict,
            }
        )
    return pd.DataFrame(rows, columns=list(RESULT_COLUMNS))
