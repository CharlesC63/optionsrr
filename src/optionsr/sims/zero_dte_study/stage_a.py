"""Stage-A underlying screen for the 0DTE signal study (Tier-H).

Per the pre-registration (§4/§9): for each cell ``(indicator, direction, window,
hold)`` compute the event count, directional hit-rate, mean signed return, and the
**path-IC** (Spearman of the signed ``edge`` vs the forward I:SPX return over
in-window bars). Forward returns truncate at the 16:00 ET session close (0DTE — no
overnight carry). The locked purged CPCV (``PurgedCPCV(6, 2, 0.01)``) is run for
fold-stability reporting only — the triggers are rule-based (no fitting), so the
full in-window path IS the OOS path (manual §5.9 path-level inference).

Pass rule (pre-registered, FROZEN): ``path-IC >= 0.04`` AND ``n_events >= 30`` AND
one-sided binomial ``hit_rate > 0.5`` at ``p < 0.05``. Every cell is reported.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import binomtest, spearmanr

from optionsr.lib.afml.cpcv import PurgedCPCV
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

PASS_IC = 0.04
PASS_MIN_EVENTS = 30
PASS_ALPHA = 0.05


@dataclass(frozen=True)
class StageACell:
    indicator: str
    direction: str  # "long" | "short"
    window: str
    hold_min: int
    n_events: int
    hit_rate: float
    mean_ret: float
    path_ic: float
    ic_fold_mean: float
    ic_fold_std: float
    binom_p: float
    passed: bool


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
    in_window: np.ndarray,
    fire: np.ndarray,
    edge: np.ndarray,
    fwd_ret_long: np.ndarray,
    path_ic: float,
    ic_fold_mean: float,
    ic_fold_std: float,
) -> StageACell:
    """Build one Stage-A cell. ``fwd_ret_long`` is the long-convention return; the
    short cell flips its sign for hit-rate/mean."""
    ev = in_window & fire & np.isfinite(fwd_ret_long)
    n = int(ev.sum())
    rets = fwd_ret_long[ev]
    if direction == "short":
        rets = -rets
    if n > 0:
        hit_rate = float(np.mean(rets > 0))
        mean_ret = float(np.mean(rets))
        wins = int(np.sum(rets > 0))
        binom_p = float(binomtest(wins, n, 0.5, alternative="greater").pvalue)
    else:
        hit_rate = mean_ret = float("nan")
        binom_p = 1.0
    passed = bool(
        np.isfinite(path_ic)
        and path_ic >= PASS_IC
        and n >= PASS_MIN_EVENTS
        and hit_rate > 0.5
        and binom_p < PASS_ALPHA
    )
    return StageACell(
        indicator=indicator,
        direction=direction,
        window=window,
        hold_min=hold_min,
        n_events=n,
        hit_rate=hit_rate,
        mean_ret=mean_ret,
        path_ic=path_ic,
        ic_fold_mean=ic_fold_mean,
        ic_fold_std=ic_fold_std,
        binom_p=binom_p,
        passed=passed,
    )


def run_stage_a(
    df: pd.DataFrame,
    triggers: dict[str, TriggerSignals] | None = None,
    *,
    holds: dict[int, int] | None = None,
) -> pd.DataFrame:
    """Run the full Stage-A grid (N indicators x long/short x 4 windows x 5 holds).

    ``df`` must be an RTH OHLCV frame with a tz-aware (UTC) ``DatetimeIndex``.
    ``holds`` maps nominal hold minutes -> bar count for this frame (defaults to the
    5-min mapping ``HOLDS``; the confluence study passes a per-frame mapping). The
    nominal hold minutes (dict keys) are what label each cell's ``hold_min``, so a
    cell is identified by ``(indicator, direction, window, hold_min)`` independent of
    frame. Returns one row per cell, every cell reported.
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
            for hold_min in holds:
                fwd = fwd_cache[hold_min]
                in_fin = in_window & np.isfinite(edge) & np.isfinite(fwd)
                path_ic = _path_ic(edge[in_window], fwd[in_window])
                ic_m, ic_s = _cpcv_fold_ic(edge[in_fin], fwd[in_fin])
                for direction, fire in (("long", long_fire), ("short", short_fire)):
                    rows.append(
                        evaluate_cell(
                            indicator=name,
                            direction=direction,
                            window=window,
                            hold_min=hold_min,
                            in_window=in_window,
                            fire=fire,
                            edge=edge,
                            fwd_ret_long=fwd,
                            path_ic=path_ic,
                            ic_fold_mean=ic_m,
                            ic_fold_std=ic_s,
                        )
                    )
    return pd.DataFrame([vars(c) for c in rows])
