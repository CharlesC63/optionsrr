"""SPY-signal confluence engine for the second 0DTE study (Tier-H).

Pre-registration: ``optionsr_logs/decisions/ZERO_DTE_CONFLUENCE_STUDY_PREREG_2026-06-05.md``.

Two frozen RULE-BASED composites over the SAME 21 canonical signed edges as study 1
(``triggers.build_all_triggers``), recomputed on SPY (a traded instrument with real
non-zero volume — so the volume-gated MomentumContinuation, inert on the I:SPX
index, now fires), across 3m/5m/15m:

* **C1_confluence** (single-TF): ``net_vote = Σ_i sign(edge_i)`` over the 21
  indicators (undefined/zero edge abstains); a LONG event is a crossing **up** to
  ``net_vote >= +K``, a SHORT event a crossing **down** to ``<= -K``; ``K = 5`` FIXED.
* **C2_mtf** (multi-timeframe): the fast-TF (3m/5m) C1 crossing GATED by the 15m
  ``net_vote`` sign agreement, causally aligned (no lookahead).

Plus the **M** family: the single canonical MomentumContinuation trigger on SPY.

Nothing is fitted — LOCK-017's ≤5-feature trained-primary-model cap is not
implicated. The frame constants, the per-session resample rule, and ``K`` are FROZEN
by the pre-registration.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.sims.zero_dte_study.stage_a import WINDOWS, run_stage_a
from optionsr.sims.zero_dte_study.triggers import TriggerSignals, build_all_triggers

# --- frozen frame constants (pre-reg §3/§7) ---------------------------------
FRAMES: tuple[str, ...] = ("3m", "5m", "15m")
FRAME_MIN: dict[str, int] = {"3m": 3, "5m": 5, "15m": 15}
ENTRY_FRAMES: tuple[str, ...] = ("3m", "5m")  # C2 entry timeframes
HTF: str = "15m"  # C2 higher-timeframe agreement frame

# hold_min -> bar count per frame; max(1, round(hold_min / frame_min)) (pre-reg §7).
# On 15m, holds {5,10,15} all resolve to 1 bar (15 min) — reported but flagged.
FRAME_HOLDS: dict[str, dict[int, int]] = {
    "3m": {5: 2, 10: 3, 15: 5, 30: 10, 60: 20},
    "5m": {5: 1, 10: 2, 15: 3, 30: 6, 60: 12},
    "15m": {5: 1, 10: 1, 15: 1, 30: 2, 60: 4},
}

K_CONFLUENCE: int = 5  # FROZEN, never swept (pre-reg §1)

_RTH_LO = 9 * 60 + 30  # 09:30 ET (minute of day)
_RTH_HI = 16 * 60  # 16:00 ET (exclusive)
_OHLCV = ["open", "high", "low", "close", "volume"]


# --- resampler (pre-reg §3.1) ------------------------------------------------


def resample_ohlcv_1m(df_1m: pd.DataFrame, frame_min: int) -> pd.DataFrame:
    """Resample a 1m RTH bar frame to ``frame_min`` minutes — bar-START labelled,
    RTH-only (``09:30 <= label < 16:00`` ET), ET-anchored **per session**.

    ``df_1m``: columns ``timestamp`` (UTC tz-aware), ``open/high/low/close/volume``
    and optionally ``vwap``/``n_trades``. Returns the same column schema with a UTC
    tz-aware ``timestamp`` column on a fresh ``RangeIndex``. Per-session resampling
    anchored to each session's 09:30 first bar is DST-immune.
    """
    if df_1m.empty:
        return df_1m.copy()

    et = pd.to_datetime(df_1m["timestamp"], utc=True).dt.tz_convert("America/New_York")
    work = df_1m.copy()
    work.index = pd.DatetimeIndex(et)
    work = work.sort_index()
    mins = work.index.hour * 60 + work.index.minute
    work = work[(mins >= _RTH_LO) & (mins < _RTH_HI)]
    if work.empty:
        return df_1m.iloc[0:0].copy()

    agg: dict[str, str] = {
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
    }
    has_vwap = "vwap" in work.columns
    has_ntr = "n_trades" in work.columns
    if has_ntr:
        agg["n_trades"] = "sum"

    rule = f"{frame_min}min"
    parts: list[pd.DataFrame] = []
    for _day, day_df in work.groupby(work.index.normalize(), sort=True):
        spec = dict(agg)
        if has_vwap:
            day_df = day_df.assign(
                _vw=day_df["vwap"].astype(float) * day_df["volume"].astype(float)
            )
            spec["_vw"] = "sum"
        res = day_df.resample(rule, label="left", closed="left", origin="start").agg(spec)
        res = res.dropna(subset=["open"])  # drop empty bins
        if has_vwap:
            vol = res["volume"].to_numpy(dtype=float)
            with np.errstate(invalid="ignore", divide="ignore"):
                res["vwap"] = np.where(
                    vol > 0,
                    res["_vw"].to_numpy(dtype=float) / vol,
                    res["close"].to_numpy(dtype=float),
                )
            res = res.drop(columns=["_vw"])
        parts.append(res)

    out = pd.concat(parts).sort_index()
    omins = out.index.hour * 60 + out.index.minute
    out = out[(omins >= _RTH_LO) & (omins < _RTH_HI)]
    out.index.name = "_et"
    out = out.reset_index()
    out["timestamp"] = pd.DatetimeIndex(out["_et"]).tz_convert("UTC")
    cols = (
        ["timestamp", *_OHLCV] + (["vwap"] if has_vwap else []) + (["n_trades"] if has_ntr else [])
    )
    return out[cols].reset_index(drop=True)


def to_indexed(df: pd.DataFrame) -> pd.DataFrame:
    """Set a frame's tz-aware UTC ``DatetimeIndex`` from its ``timestamp`` column and
    keep only the OHLCV columns the engine consumes (matches study-1 loader shape)."""
    return df.set_index(pd.DatetimeIndex(df["timestamp"]))[_OHLCV]


# --- the confluence vote (pre-reg §1) ----------------------------------------


def net_vote(df: pd.DataFrame, triggers: dict[str, TriggerSignals] | None = None) -> pd.Series:
    """``net_vote_t = Σ_i sign(edge_i,t)`` over the 21 canonical edges; an undefined
    (NaN) or zero edge abstains (vote 0). Range ``[-21, +21]``."""
    triggers = triggers if triggers is not None else build_all_triggers(df)
    acc = np.zeros(len(df), dtype=float)
    for sig in triggers.values():
        v = np.sign(sig.edge.to_numpy(dtype=float))
        acc += np.where(np.isfinite(v), v, 0.0)
    return pd.Series(acc, index=df.index, name="net_vote")


def _cross_up_ge(s: pd.Series, k: float) -> pd.Series:
    """First bar that crosses **up** to ``>= k`` (``s_t >= k`` and ``s_{t-1} < k``)."""
    return ((s >= k) & (s.shift(1) < k)).fillna(False).astype(bool)


def _cross_down_le(s: pd.Series, k: float) -> pd.Series:
    """First bar that crosses **down** to ``<= -k`` (``s_t <= -k`` and ``s_{t-1} > -k``)."""
    return ((s <= -k) & (s.shift(1) > -k)).fillna(False).astype(bool)


def build_c1(
    df: pd.DataFrame,
    *,
    k: int = K_CONFLUENCE,
    triggers: dict[str, TriggerSignals] | None = None,
    nv: pd.Series | None = None,
) -> TriggerSignals:
    """C1 single-TF confluence as one synthetic ``TriggerSignals`` (edge = net_vote,
    crossing-entry fires at ``±k``)."""
    nv = nv if nv is not None else net_vote(df, triggers)
    return TriggerSignals(
        name="C1_confluence",
        edge=nv.astype(float),
        long_fire=_cross_up_ge(nv, k),
        short_fire=_cross_down_le(nv, k),
    )


def align_htf_vote(htf_vote: pd.Series, entry_index: pd.DatetimeIndex) -> pd.Series:
    """Causally align the 15m ``net_vote`` onto ``entry_index`` (pre-reg §1): each
    entry bar at start-label ``t`` gets the most recent 15m bar whose CLOSE time
    (``label + 15min``) is ``<= t``. ``entry_index`` must be monotonic increasing."""
    if len(htf_vote) == 0:
        return pd.Series(np.full(len(entry_index), np.nan), index=entry_index, name="htf_vote")
    close_time = htf_vote.index + pd.Timedelta(minutes=FRAME_MIN[HTF])
    src = (
        pd.DataFrame({"close_time": close_time, "vote": htf_vote.to_numpy(dtype=float)})
        .sort_values("close_time")
        .reset_index(drop=True)
    )
    tgt = pd.DataFrame({"t": pd.DatetimeIndex(entry_index)})
    merged = pd.merge_asof(tgt, src, left_on="t", right_on="close_time", direction="backward")
    return pd.Series(merged["vote"].to_numpy(dtype=float), index=entry_index, name="htf_vote")


def build_c2(
    entry_df: pd.DataFrame,
    htf_vote: pd.Series,
    *,
    k: int = K_CONFLUENCE,
    triggers: dict[str, TriggerSignals] | None = None,
    nv: pd.Series | None = None,
) -> TriggerSignals:
    """C2 multi-timeframe alignment: fast-TF C1 crossing GATED by 15m ``net_vote``
    sign agreement. Edge = entry-frame net_vote (event-conditional path-IC, pre-reg
    §5)."""
    nv = nv if nv is not None else net_vote(entry_df, triggers)
    aligned = align_htf_vote(htf_vote, entry_df.index)
    htf_long = (aligned > 0).fillna(False).to_numpy(dtype=bool)
    htf_short = (aligned < 0).fillna(False).to_numpy(dtype=bool)
    long_fire = _cross_up_ge(nv, k).to_numpy(dtype=bool) & htf_long
    short_fire = _cross_down_le(nv, k).to_numpy(dtype=bool) & htf_short
    return TriggerSignals(
        name="C2_mtf",
        edge=nv.astype(float),
        long_fire=pd.Series(long_fire, index=entry_df.index),
        short_fire=pd.Series(short_fire, index=entry_df.index),
    )


# --- Stage-A across the three families (pre-reg §5/§8) -----------------------


@dataclass(frozen=True)
class FrameTriggers:
    """Per-frame precomputed triggers + net_vote (built once, reused across families)."""

    trig: dict[str, dict[str, TriggerSignals]]
    nv: dict[str, pd.Series]


def build_frame_triggers(frames: dict[str, pd.DataFrame]) -> FrameTriggers:
    trig = {f: build_all_triggers(frames[f]) for f in frames}
    nv = {f: net_vote(frames[f], trig[f]) for f in frames}
    return FrameTriggers(trig=trig, nv=nv)


def family_indicator(
    frames: dict[str, pd.DataFrame],
    frame: str,
    family: str,
    ft: FrameTriggers,
    indicator: str | None = None,
) -> TriggerSignals:
    """The ``TriggerSignals`` for ``(family, frame)``.

    Families: ``C1`` / ``C2`` synthetic composites; ``M`` the canonical
    MomentumContinuation single; ``I`` a generic single named indicator (the
    visual-package scoreboard runs every canonical indicator this way — pass its
    ``indicator`` name)."""
    if family == "C1":
        return build_c1(frames[frame], nv=ft.nv[frame])
    if family == "C2":
        return build_c2(frames[frame], ft.nv[HTF], nv=ft.nv[frame])
    if family == "M":
        return ft.trig[frame]["MomentumContinuation"]
    if family == "I":
        if indicator is None:
            raise ValueError("family 'I' requires an indicator name")
        return ft.trig[frame][indicator]
    raise ValueError(f"unknown family {family!r}")


# (family, frame, synthetic/real indicator name) — the 8 Stage-A blocks (pre-reg §8).
STAGE_A_PLAN: tuple[tuple[str, str, str], ...] = (
    *(("C1", f, "C1_confluence") for f in FRAMES),
    *(("C2", f, "C2_mtf") for f in ENTRY_FRAMES),
    *(("M", f, "MomentumContinuation") for f in FRAMES),
)


def run_confluence_stage_a(
    frames: dict[str, pd.DataFrame], ft: FrameTriggers | None = None
) -> pd.DataFrame:
    """Run the full 320-cell confluence Stage-A grid (pre-reg §8). ``frames`` maps
    '3m'/'5m'/'15m' -> RTH OHLCV frame with a tz-aware UTC ``DatetimeIndex``. Adds
    ``family`` and ``frame`` columns; otherwise identical schema to ``run_stage_a``."""
    ft = ft if ft is not None else build_frame_triggers(frames)
    parts: list[pd.DataFrame] = []
    for family, frame, name in STAGE_A_PLAN:
        sig = family_indicator(frames, frame, family, ft)
        sub = run_stage_a(frames[frame], {name: sig}, holds=FRAME_HOLDS[frame])
        sub.insert(0, "family", family)
        sub.insert(1, "frame", frame)
        parts.append(sub)
    return pd.concat(parts, ignore_index=True)


# --- Stage-B events (SPY-timed, I:SPX spot) + delta-1 (pre-reg §10/§10.1) -----


def build_confluence_events(
    passers: pd.DataFrame,
    frames: dict[str, pd.DataFrame],
    ispx_frames: dict[str, pd.DataFrame],
    ft: FrameTriggers | None = None,
) -> pd.DataFrame:
    """Build the Stage-B events frame for each confluence passer.

    Entry/exit are determined on the **SPY** frame (time-stop at the hold tier, or
    level-invalidation = breach of the entry SPY bar's opposite extreme, whichever
    first; clamped to the session close). Option ``entry_spot``/``exit_spot`` are the
    **I:SPX** frame close, label-aligned (I:SPX resampled to the same frame, reindexed
    onto the SPY frame index with forward-fill); events with no I:SPX spot are skipped
    (and counted by the caller via the row drop). ``indicator`` is frame-qualified
    ('C1_confluence@3m') so ``run_stage_b``'s group key is unique per frame. Extra
    ``spy_entry``/``spy_exit`` columns carry the SPY close for the delta-1 table.

    Also records, per event, the **intra-hold I:SPX excursion in SPX points over the
    FULL hold window** ``[entry, hold_expiry]`` (``hold_expiry_pos`` = ``min(i +
    hold_bars, session_end)``, the time-stop bar — NOT the early level-invalidation
    ``exit_pos``): ``mfe`` (max favorable, >= 0), ``mae`` (max adverse, <= 0), and
    ``reach10`` (did MFE reach >= +10 SPX pts). Favorable/adverse are signed by
    direction; excursion uses the I:SPX bar high/low. These descriptive columns feed
    the visual-package scoreboard; they are ignored by the Stage-B / delta-1 paths.
    """
    ft = ft if ft is not None else build_frame_triggers(frames)
    rows: list[dict] = []
    # Group passers by frame so the per-frame setup (ET conversion, I:SPX reindex) is
    # computed once per frame instead of once per passer (the scoreboard runs ~2500).
    for frame, fgrp in passers.groupby("frame", sort=False):
        spy = frames[frame]
        et = spy.index.tz_convert("America/New_York")
        et_naive = et.tz_localize(None)
        minute = (et.hour * 60 + et.minute).to_numpy()
        dates = np.array(list(et.date))
        spy_close = spy["close"].to_numpy(dtype=float)
        low = spy["low"].to_numpy(dtype=float)
        high = spy["high"].to_numpy(dtype=float)
        n = len(spy)

        ispx = ispx_frames[frame]
        spot = ispx["close"].reindex(spy.index, method="ffill").to_numpy(dtype=float)
        spot_high = ispx["high"].reindex(spy.index, method="ffill").to_numpy(dtype=float)
        spot_low = ispx["low"].reindex(spy.index, method="ffill").to_numpy(dtype=float)

        for _, p in fgrp.iterrows():
            family = p["family"]
            sig = family_indicator(frames, frame, family, ft, indicator=p["indicator"])
            is_long = p["direction"] == "long"
            fire = (sig.long_fire if is_long else sig.short_fire).to_numpy(dtype=bool)
            edge = sig.edge.to_numpy(dtype=float)
            lo_w, hi_w = WINDOWS[p["window"]]
            in_w = (minute >= lo_w) & (minute < hi_w)
            hold_bars = FRAME_HOLDS[frame][int(p["hold_min"])]
            qual = f"{p['indicator']}@{frame}"
            for i in np.flatnonzero(fire & in_w):
                end = i
                while end + 1 < n and dates[end + 1] == dates[i]:
                    end += 1
                ts = min(i + hold_bars, end)
                ex = ts
                for j in range(i + 1, ts + 1):
                    breach = low[j] < low[i] if is_long else high[j] > high[i]
                    if breach:
                        ex = j
                        break
                es, xs = spot[i], spot[ex]
                if not (np.isfinite(es) and np.isfinite(xs)):
                    continue
                mfe, mae, reach10 = _hold_excursion(spot_high, spot_low, i, ts, es, is_long)
                xs_exp = spot[ts] if np.isfinite(spot[ts]) else xs  # I:SPX close at hold-expiry
                rows.append(
                    {
                        "indicator": qual,
                        "direction": p["direction"],
                        "window": p["window"],
                        "hold_min": int(p["hold_min"]),
                        "entry_pos": int(i),
                        "exit_pos": int(ex),
                        "hold_expiry_pos": int(ts),
                        "entry_spot": float(es),
                        "exit_spot": float(xs),
                        "spot_at_expiry": float(xs_exp),
                        "entry_et": et_naive[i].to_pydatetime(),
                        "exit_et": et_naive[ex].to_pydatetime(),
                        "expiry": dates[i],
                        "edge": float(edge[i]),
                        "is_long": is_long,
                        "spy_entry": float(spy_close[i]),
                        "spy_exit": float(spy_close[ex]),
                        "mfe": mfe,
                        "mae": mae,
                        "reach10": reach10,
                    }
                )
    return pd.DataFrame(rows)


def _hold_excursion(
    spot_high: np.ndarray, spot_low: np.ndarray, i: int, ts: int, entry: float, is_long: bool
) -> tuple[float, float, bool]:
    """Intra-hold I:SPX excursion in SPX points over the full hold window ``[i+1, ts]``
    (bars after entry through the time-stop bar). Returns ``(mfe>=0, mae<=0, reach10)``
    signed by direction (long: favorable=up; short: favorable=down)."""
    hi = spot_high[i + 1 : ts + 1]
    lo = spot_low[i + 1 : ts + 1]
    hi = hi[np.isfinite(hi)]
    lo = lo[np.isfinite(lo)]
    if hi.size == 0 or lo.size == 0:
        return 0.0, 0.0, False
    if is_long:
        mfe = float(hi.max() - entry)  # up is favorable
        mae = float(lo.min() - entry)  # down is adverse (<= 0)
    else:
        mfe = float(entry - lo.min())  # down is favorable
        mae = float(entry - hi.max())  # up is adverse (<= 0)
    return mfe, mae, bool(mfe >= 10.0)


def delta1_table(events: pd.DataFrame, *, tick: float = 0.01) -> pd.DataFrame:
    """Informational (NOT a gate, pre-reg §10.1): per-passer SPY underlying return
    net of a 1-tick round-trip cost (``2 * tick / entry_SPY``). One row per passer."""
    if events.empty:
        return pd.DataFrame(
            columns=[
                "indicator",
                "direction",
                "window",
                "hold_min",
                "n_events",
                "mean_net_ret",
                "net_sharpe",
                "hit_rate",
            ]
        )
    keys = ["indicator", "direction", "window", "hold_min"]
    rows: list[dict] = []
    for (ind, dirn, win, hold), grp in events.groupby(keys, sort=False):
        se = grp["spy_entry"].to_numpy(dtype=float)
        sx = grp["spy_exit"].to_numpy(dtype=float)
        sgn = 1.0 if bool(grp["is_long"].iloc[0]) else -1.0
        with np.errstate(invalid="ignore", divide="ignore"):
            net = sgn * (sx - se) / se - 2.0 * tick / se
        net = net[np.isfinite(net)]
        n = int(net.size)
        mean = float(net.mean()) if n else float("nan")
        std = float(net.std(ddof=1)) if n > 1 else float("nan")
        sharpe = (mean / std * math.sqrt(252.0)) if (n > 1 and std > 0) else float("nan")
        hit = float(np.mean(net > 0)) if n else float("nan")
        rows.append(
            {
                "indicator": ind,
                "direction": dirn,
                "window": win,
                "hold_min": int(hold),
                "n_events": n,
                "mean_net_ret": mean,
                "net_sharpe": sharpe,
                "hit_rate": hit,
            }
        )
    return pd.DataFrame(rows)
