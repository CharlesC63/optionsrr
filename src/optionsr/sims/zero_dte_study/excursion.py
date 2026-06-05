"""Excursion & exit analysis for the 0DTE visual-trading package (DESCRIPTIVE only).

Answers the operator's "when do I exit / is +10 SPX pts realistic" with three
descriptive views, all in I:SPX points, NO predictive claims:

* **Baseline reach** (unconditional): for every I:SPX 1m bar, the max favorable reach
  (the larger of up-reach / down-reach) over the next H minutes, distributed by
  session window x horizon x vol-tercile -> is +10 pts a normal or a tail move.
* **ATR-scaled target:** +10 pts expressed as a multiple of the median H-min reach
  per regime, with a vol-scaled target recommendation.
* **Conditional curves:** for a chosen event set (the validated KDE OPEN long, or a
  top scoreboard cell), minute-by-minute MFE/MAE percentiles + P(reach +10 by minute
  m) + the staleness table P(reach +10 eventually | not yet by minute m), with and
  without the entry-bar-low stop respected.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sims.zero_dte_study.regime import RegimeModel
from optionsr.sims.zero_dte_study.stage_a import WINDOWS

HORIZONS = (5, 10, 15, 30, 60)  # minutes (= bars on a 1m frame)
TARGET_PTS = 10.0


def _session_reach(
    high: np.ndarray, low: np.ndarray, close: np.ndarray, horizon: int
) -> np.ndarray:
    """Max favorable reach (max of up-reach, down-reach), in points, over the next
    ``horizon`` bars within one session (forward window ``[i+1, i+horizon]``)."""
    n = len(close)
    out = np.full(n, np.nan)
    for i in range(n - 1):
        j = min(i + horizon, n - 1)
        up = high[i + 1 : j + 1].max() - close[i]
        dn = close[i] - low[i + 1 : j + 1].min()
        out[i] = max(up, dn)
    return out


def baseline_excursion(ispx_1m: pd.DataFrame, regime: RegimeModel) -> pd.DataFrame:
    """Unconditional max-favorable-reach distribution by window x horizon x vol-tercile.

    ``ispx_1m``: ``timestamp`` (UTC) + OHLC. Returns one row per (window, horizon_min,
    vol_bin) with ``n, reach_median, reach_p75, reach_p90, p_reach10``."""
    et = pd.to_datetime(ispx_1m["timestamp"], utc=True).dt.tz_convert("America/New_York")
    df = ispx_1m.assign(_date=et.dt.date, _min=et.dt.hour * 60 + et.dt.minute)
    sess_regime = regime.sessions.set_index("date")["vol_bin"]

    recs: list[dict] = []
    reach_by_h: dict[int, np.ndarray] = {}
    for h in HORIZONS:
        cols = []
        for _date, g in df.groupby("_date", sort=True):
            cols.append(
                _session_reach(
                    g["high"].to_numpy(float),
                    g["low"].to_numpy(float),
                    g["close"].to_numpy(float),
                    h,
                )
            )
        reach_by_h[h] = np.concatenate(cols)
    vol = df["_date"].map(sess_regime).to_numpy()
    minute = df["_min"].to_numpy()

    for win, (lo, hi) in WINDOWS.items():
        in_w = (minute >= lo) & (minute < hi)
        for h in HORIZONS:
            r = reach_by_h[h]
            for vb in ("ALL", "LOW", "MID", "HIGH"):
                mask = in_w & np.isfinite(r) & ((vol == vb) if vb != "ALL" else True)
                rr = r[mask]
                if rr.size == 0:
                    continue
                recs.append(
                    {
                        "window": win,
                        "horizon_min": h,
                        "vol_bin": vb,
                        "n": int(rr.size),
                        "reach_median": float(np.median(rr)),
                        "reach_p75": float(np.percentile(rr, 75)),
                        "reach_p90": float(np.percentile(rr, 90)),
                        "p_reach10": float(np.mean(rr >= TARGET_PTS)),
                    }
                )
    return pd.DataFrame(recs)


def atr_scaled_target(baseline: pd.DataFrame) -> pd.DataFrame:
    """+10 pts as a multiple of the median reach per (window x horizon x vol_bin), and a
    vol-scaled target = the median reach (the ~50%-achievable move)."""
    out = baseline.copy()
    out["ten_pt_reach_multiple"] = TARGET_PTS / out["reach_median"].replace(0, np.nan)
    out["vol_scaled_target_pts"] = out["reach_median"].round(1)
    return out


def conditional_curves(
    entry_pos: np.ndarray,
    entry_date: np.ndarray,
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    date_key: np.ndarray,
    is_long: bool,
    *,
    max_min: int = 60,
    respect_stop: bool = False,
    entry_low: np.ndarray | None = None,
) -> pd.DataFrame:
    """Minute-by-minute MFE/MAE percentiles + P(reach +10 by minute m) for the events at
    ``entry_pos`` on a 1m I:SPX frame. ``respect_stop`` truncates each path at the first
    bar where the entry-bar SPY low is breached (``entry_low`` required)."""
    mfe_paths, mae_paths, reached_at = [], [], []
    n = len(close)
    for k, i in enumerate(entry_pos):
        end = i
        while end + 1 < n and date_key[end + 1] == date_key[i]:
            end += 1
        entry = close[i]
        mfe_run, mae_run = -np.inf, np.inf
        mfe_series, mae_series = [], []
        hit_min = np.nan
        for m in range(1, max_min + 1):
            j = i + m
            if j > end:
                mfe_series.append(np.nan)
                mae_series.append(np.nan)
                continue
            if respect_stop and entry_low is not None and low[j] < entry_low[k]:
                mfe_series.append(np.nan)
                mae_series.append(np.nan)
                continue
            fav = (high[j] - entry) if is_long else (entry - low[j])
            adv = (low[j] - entry) if is_long else (entry - high[j])
            mfe_run = max(mfe_run, fav)
            mae_run = min(mae_run, adv)
            mfe_series.append(mfe_run)
            mae_series.append(mae_run)
            if np.isnan(hit_min) and mfe_run >= TARGET_PTS:
                hit_min = m
        mfe_paths.append(mfe_series)
        mae_paths.append(mae_series)
        reached_at.append(hit_min)

    mfe_arr = np.array(mfe_paths, dtype=float)
    mae_arr = np.array(mae_paths, dtype=float)
    reached = np.array(reached_at, dtype=float)
    rows = []
    for m in range(1, max_min + 1):
        col_mfe = mfe_arr[:, m - 1]
        col_mae = mae_arr[:, m - 1]
        col_mfe = col_mfe[np.isfinite(col_mfe)]
        col_mae = col_mae[np.isfinite(col_mae)]
        p_by = float(np.mean(reached <= m)) if reached.size else float("nan")
        # staleness: P(reach +10 eventually | not yet by minute m)
        not_yet = (reached > m) | np.isnan(reached)
        later = (reached > m) & np.isfinite(reached)
        p_cond = float(later.sum() / not_yet.sum()) if not_yet.sum() else float("nan")
        rows.append(
            {
                "minute": m,
                "n_live": int(col_mfe.size),
                "mfe_p25": float(np.percentile(col_mfe, 25)) if col_mfe.size else np.nan,
                "mfe_median": float(np.median(col_mfe)) if col_mfe.size else np.nan,
                "mfe_p75": float(np.percentile(col_mfe, 75)) if col_mfe.size else np.nan,
                "mae_median": float(np.median(col_mae)) if col_mae.size else np.nan,
                "p_reach10_by_m": p_by,
                "p_reach10_eventually_given_not_by_m": p_cond,
            }
        )
    return pd.DataFrame(rows)
