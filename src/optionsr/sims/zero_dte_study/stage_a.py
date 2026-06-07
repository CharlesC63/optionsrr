"""Stage-A underlying screen for the 0DTE signal study (Tier-H).

Per the pre-registration (§4/§9) for each cell ``(indicator, direction, window,
hold)`` the engine computes the event count, directional hit-rate, mean signed
return, and the all-bars **path-IC**. Forward returns truncate at the 16:00 ET
session close (0DTE — no overnight carry). The locked purged CPCV
(``PurgedCPCV(6, 2, 0.01)``) is run for fold-stability reporting only — the
triggers are rule-based (no fitting), so the full in-window path IS the OOS path
(manual §5.9 path-level inference).

**LOCK-027 §1 screen (amended).** The all-bars path-IC ≥ 0.04 arm is DEMOTED to a
reported diagnostic (column ``path_ic`` stays, gate removed — it was the audit's
highest-confidence false-negative mechanism). The screen verdict is now produced
by the single canonical helper ``optionsr.lib.afml.gates`` (LOCK-027 §7 — no
module outside ``lib/afml/`` may hand-roll a screen verdict): a one-sided binomial
vs the in-window **drift null** (``binom_p``; the legacy vs-0.5 value is kept as
``binom_p_vs_half``), a minimum-economic-effect leg (mean net ≥ 1 bp/event AND
cluster-robust Newey-West ``t_stat`` ≥ 2), and a grid-level Benjamini-Hochberg
FDR at q = 0.10 (``bh_fdr_pass``). ``n_events ≥ 30`` unchanged. Every cell is
reported.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from optionsr.lib.afml.cpcv import PurgedCPCV
from optionsr.lib.afml.gates import (
    drift_null_prob,
    finalize_stage_a_grid,
    max_overlapping_holds,
    stage_a_screen,
)
from optionsr.sims.zero_dte_study.triggers import TriggerSignals, build_all_triggers

# ET time-of-day windows (minute-of-day bounds, [lo, hi)) — pre-reg §3.
WINDOWS: dict[str, tuple[int, int]] = {
    "OPEN": (9 * 60 + 30, 10 * 60 + 15),
    "MIDDAY": (10 * 60 + 15, 14 * 60),
    "CHARM": (14 * 60, 15 * 60 + 30),
    "POWER": (15 * 60 + 30, 16 * 60),
}
# Hold grid in 5-min bars — pre-reg §4.
HOLDS: dict[int, int] = {5: 1, 10: 2, 15: 3, 30: 6, 60: 12}


@dataclass(frozen=True)
class StageACell:
    indicator: str
    direction: str  # "long" | "short"
    window: str
    hold_min: int
    n_events: int
    hit_rate: float
    mean_ret: float
    drift_null: float
    binom_p: float  # one-sided binomial vs the in-window drift null (LOCK-027 §1)
    binom_p_vs_half: float  # legacy vs-0.5 (reported, not gating)
    mean_net_bps: float
    t_stat: float  # cluster-robust Newey-West HAC t on mean net
    path_ic: float  # DIAGNOSTIC ONLY (demoted, LOCK-027 §1)
    ic_fold_mean: float
    ic_fold_std: float
    crit_n: bool
    crit_economic: bool
    bh_fdr_pass: bool  # set at grid level by finalize_stage_a_grid
    passed: bool  # set at grid level by finalize_stage_a_grid


def _et_minute_and_date(index: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    et = index.tz_convert("America/New_York")
    minute = (et.hour * 60 + et.minute).to_numpy()
    date_key = (et.year * 10000 + et.month * 100 + et.day).to_numpy()
    return minute, date_key


def forward_returns(close: pd.Series, date_key: np.ndarray, hold_bars: int) -> np.ndarray:
    """Long-convention forward return over ``hold_bars``, truncated at session end.

    For a bar at session-local position ``k``, the exit is bar ``min(k+hold,
    last_in_session)`` — 0DTE positions never carry past the 16:00 ET close.
    """
    c = close.to_numpy(dtype=float)
    out = np.full(len(c), np.nan, dtype=float)
    # contiguous session runs (date_key is non-decreasing for a sorted RTH frame)
    start = 0
    n = len(c)
    while start < n:
        end = start
        while end + 1 < n and date_key[end + 1] == date_key[start]:
            end += 1
        for pos in range(start, end + 1):
            j = min(pos + hold_bars, end)
            if c[pos] > 0:
                out[pos] = (c[j] - c[pos]) / c[pos]
        start = end + 1
    return out


def _cpcv_fold_ic(edge: np.ndarray, ret: np.ndarray) -> tuple[float, float]:
    """Per-fold Spearman IC across PurgedCPCV test folds (stability of a fixed rule)."""
    mask = np.isfinite(edge) & np.isfinite(ret)
    e, r = edge[mask], ret[mask]
    if e.size < 60 or np.unique(e).size < 3:
        return float("nan"), float("nan")
    ics: list[float] = []
    for _train, test in PurgedCPCV(n_splits=6, test_groups=2, embargo_pct=0.01).split(e):
        if test.size < 10 or np.unique(e[test]).size < 3:
            continue
        rho, _ = spearmanr(e[test], r[test])
        if np.isfinite(rho):
            ics.append(float(rho))
    if not ics:
        return float("nan"), float("nan")
    return float(np.mean(ics)), float(np.std(ics))


def _path_ic(edge: np.ndarray, ret: np.ndarray) -> float:
    mask = np.isfinite(edge) & np.isfinite(ret)
    if mask.sum() < 30 or np.unique(edge[mask]).size < 2:
        return float("nan")
    rho, _ = spearmanr(edge[mask], ret[mask])
    return float(rho) if np.isfinite(rho) else float("nan")


def evaluate_cell(
    *,
    indicator: str,
    direction: str,
    window: str,
    hold_min: int,
    hold_bars: int,
    in_window: np.ndarray,
    fire: np.ndarray,
    edge: np.ndarray,
    fwd_ret_long: np.ndarray,
    drift_null: float,
    path_ic: float,
    ic_fold_mean: float,
    ic_fold_std: float,
) -> StageACell:
    """Build one Stage-A cell via the canonical ``gates.stage_a_screen`` (LOCK-027
    §1). ``fwd_ret_long`` is the long-convention return; the short cell flips its
    sign. ``drift_null`` is the direction-matched in-window null. ``bh_fdr_pass`` /
    ``passed`` are placeholders set later by ``finalize_stage_a_grid``."""
    ev = in_window & fire & np.isfinite(fwd_ret_long)
    rets = fwd_ret_long[ev]
    if direction == "short":
        rets = -rets
    nw_lag = max_overlapping_holds(np.flatnonzero(ev), hold_bars)
    s = stage_a_screen(rets, drift_null=drift_null, path_ic=path_ic, nw_lag=nw_lag)
    return StageACell(
        indicator=indicator,
        direction=direction,
        window=window,
        hold_min=hold_min,
        n_events=s.n_events,
        hit_rate=s.hit_rate,
        mean_ret=s.mean_ret,
        drift_null=s.drift_null,
        binom_p=s.binom_p,
        binom_p_vs_half=s.binom_p_vs_half,
        mean_net_bps=s.mean_net_bps,
        t_stat=s.t_stat,
        path_ic=s.path_ic,
        ic_fold_mean=ic_fold_mean,
        ic_fold_std=ic_fold_std,
        crit_n=s.crit_n,
        crit_economic=s.crit_economic,
        bh_fdr_pass=False,
        passed=False,
    )


def run_stage_a(
    df: pd.DataFrame,
    triggers: dict[str, TriggerSignals] | None = None,
    *,
    holds: dict[int, int] | None = None,
    apply_grid_fdr: bool = True,
) -> pd.DataFrame:
    """Run the full Stage-A grid (N indicators x long/short x 4 windows x 5 holds).

    ``df`` must be an RTH OHLCV frame with a tz-aware (UTC) ``DatetimeIndex``.
    ``holds`` maps nominal hold minutes -> bar count for this frame (defaults to
    the 5-min mapping ``HOLDS``). The nominal hold minutes label each cell's
    ``hold_min`` so a cell is identified by ``(indicator, direction, window,
    hold_min)`` independent of frame.

    The LOCK-027 §1 grid-level Benjamini-Hochberg FDR (``finalize_stage_a_grid``)
    is applied here when ``apply_grid_fdr`` is True. The confluence study sets it
    False per-block and finalizes ONCE across the full concatenated grid so the
    FDR family is the whole study, not each block.
    """
    if not isinstance(df.index, pd.DatetimeIndex) or df.index.tz is None:
        raise ValueError("run_stage_a requires a tz-aware (UTC) DatetimeIndex")
    holds = holds if holds is not None else HOLDS
    triggers = triggers or build_all_triggers(df)
    minute, date_key = _et_minute_and_date(df.index)
    fwd_cache = {h: forward_returns(df["close"], date_key, bars) for h, bars in holds.items()}

    rows: list[StageACell] = []
    for name, sig in triggers.items():
        edge = sig.edge.to_numpy(dtype=float)
        long_fire = sig.long_fire.to_numpy(dtype=bool)
        short_fire = sig.short_fire.to_numpy(dtype=bool)
        for window, (lo, hi) in WINDOWS.items():
            in_window = (minute >= lo) & (minute < hi)
            for hold_min, hold_bars in holds.items():
                fwd = fwd_cache[hold_min]
                in_fin = in_window & np.isfinite(edge) & np.isfinite(fwd)
                path_ic = _path_ic(edge[in_window], fwd[in_window])
                ic_m, ic_s = _cpcv_fold_ic(edge[in_fin], fwd[in_fin])
                # In-window drift null per direction: P(signed fwd > 0) over the
                # SAME (window, hold) population path-IC is computed on.
                pop = fwd[in_window]
                drift_long = drift_null_prob(pop)
                drift_short = drift_null_prob(-pop)
                for direction, fire, drift in (
                    ("long", long_fire, drift_long),
                    ("short", short_fire, drift_short),
                ):
                    rows.append(
                        evaluate_cell(
                            indicator=name,
                            direction=direction,
                            window=window,
                            hold_min=hold_min,
                            hold_bars=hold_bars,
                            in_window=in_window,
                            fire=fire,
                            edge=edge,
                            fwd_ret_long=fwd,
                            drift_null=drift,
                            path_ic=path_ic,
                            ic_fold_mean=ic_m,
                            ic_fold_std=ic_s,
                        )
                    )
    out = pd.DataFrame([vars(c) for c in rows])
    return finalize_stage_a_grid(out) if apply_grid_fdr else out
