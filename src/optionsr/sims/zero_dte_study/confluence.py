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

import logging
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.lib.afml.gates import events_per_year, finalize_stage_a_grid
from optionsr.sims.zero_dte_study.stage_a import WINDOWS, run_stage_a
from optionsr.sims.zero_dte_study.triggers import TriggerSignals, build_all_triggers

LOGGER = logging.getLogger("optionsr.sims.zero_dte_study.confluence")

# I:SPX staleness guard (LOCK-027 §1 / Task-1.3): an event whose entry or exit
# label sits more than this many minutes after the last REAL I:SPX bar (per
# session) is skipped — the ffill reindex would otherwise inject prior-session
# spot (the audit's 2024-08-22 / 2025-09-09 corruption).
MAX_STALENESS_MIN: float = 5.0
# A session is a half-day if its last RTH bar starts before 15:00 ET (early
# 13:00 close ⇒ last 3m/5m/15m bar ~12:55; normal sessions end 15:45-15:57).
HALF_DAY_LAST_BAR_MIN: int = 15 * 60
# Loader coverage assertion (Task-1.4): a session with a full SPY 1m RTH count
# but a starved I:SPX 1m count is the corrupt-session signature.
SPY_FULL_1M_BARS: int = 380
ISPX_MIN_1M_BARS: int = 300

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
    ``family`` and ``frame`` columns; otherwise identical schema to ``run_stage_a``.

    The LOCK-027 §1(c) Benjamini-Hochberg FDR is applied ONCE across the full
    concatenated 320-cell grid (not per block), so the discovery family is the
    whole study — each block is run with ``apply_grid_fdr=False`` and finalized
    here together."""
    ft = ft if ft is not None else build_frame_triggers(frames)
    parts: list[pd.DataFrame] = []
    for family, frame, name in STAGE_A_PLAN:
        sig = family_indicator(frames, frame, family, ft)
        sub = run_stage_a(
            frames[frame], {name: sig}, holds=FRAME_HOLDS[frame], apply_grid_fdr=False
        )
        sub.insert(0, "family", family)
        sub.insert(1, "frame", frame)
        parts.append(sub)
    return finalize_stage_a_grid(pd.concat(parts, ignore_index=True))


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
    hold_bars, session_end)``, the time-stop bar — NOT the early breach-close
    ``exit_pos``): ``mfe`` (max favorable, >= 0), ``mae`` (max adverse, <= 0), and
    ``reach10`` (did MFE reach >= +10 SPX pts). Favorable/adverse are signed by
    direction; excursion uses the I:SPX bar high/low. These descriptive columns feed
    the visual-package scoreboard; they are ignored by the Stage-B / delta-1 paths.

    **LOCK-027 amendments (machinery).** (§1/Task-1.3) An **I:SPX staleness guard**
    skips any event whose entry or exit label is more than ``MAX_STALENESS_MIN``
    minutes after the last real I:SPX bar in that session (the ffill would inject
    prior-session spot); the skip count is reported in ``df.attrs["n_skipped_stale"]``.
    (§4) The level-invalidation exit is the **breach_close_exit** (it is NOT a stop
    order — it exits at the breach bar's CLOSE); the conservative true stop-level
    fill ``spy_exit_stopfill`` (``min(low[i], open[j])`` long / ``max(high[i],
    open[j])`` short on the breach bar) is recorded alongside ``spy_exit`` for the
    delta-1 gate. (§3/Finding 4) ``is_half_day`` is tagged per event and POWER
    session-last-bar events (``fwd ≡ 0`` guaranteed-loss artifact) are excluded
    (count in ``df.attrs["n_excluded_power_lastbar"]``).
    """
    ft = ft if ft is not None else build_frame_triggers(frames)
    rows: list[dict] = []
    n_skipped_stale = 0
    n_excluded_power_lastbar = 0
    # Group passers by frame so the per-frame setup (ET conversion, I:SPX reindex) is
    # computed once per frame instead of once per passer (the scoreboard runs ~2500).
    for frame, fgrp in passers.groupby("frame", sort=False):
        spy = frames[frame]
        et = spy.index.tz_convert("America/New_York")
        et_naive = et.tz_localize(None)
        minute = (et.hour * 60 + et.minute).to_numpy()
        dates = np.array(list(et.date))
        spy_open = spy["open"].to_numpy(dtype=float)
        spy_close = spy["close"].to_numpy(dtype=float)
        low = spy["low"].to_numpy(dtype=float)
        high = spy["high"].to_numpy(dtype=float)
        n = len(spy)

        ispx = ispx_frames[frame]
        spot = ispx["close"].reindex(spy.index, method="ffill").to_numpy(dtype=float)
        spot_high = ispx["high"].reindex(spy.index, method="ffill").to_numpy(dtype=float)
        spot_low = ispx["low"].reindex(spy.index, method="ffill").to_numpy(dtype=float)
        fresh = _ispx_freshness(spy.index, ispx.index)

        for _, p in fgrp.iterrows():
            family = p["family"]
            sig = family_indicator(frames, frame, family, ft, indicator=p["indicator"])
            is_long = p["direction"] == "long"
            fire = (sig.long_fire if is_long else sig.short_fire).to_numpy(dtype=bool)
            edge = sig.edge.to_numpy(dtype=float)
            lo_w, hi_w = WINDOWS[p["window"]]
            in_w = (minute >= lo_w) & (minute < hi_w)
            is_power = p["window"] == "POWER"
            hold_bars = FRAME_HOLDS[frame][int(p["hold_min"])]
            qual = f"{p['indicator']}@{frame}"
            for i in np.flatnonzero(fire & in_w):
                end = i
                while end + 1 < n and dates[end + 1] == dates[i]:
                    end += 1
                # POWER session-last-bar events have fwd ≡ 0 (guaranteed loss): exclude.
                if is_power and i == end:
                    n_excluded_power_lastbar += 1
                    continue
                ts = min(i + hold_bars, end)
                ex = ts
                breached = False
                for j in range(i + 1, ts + 1):
                    breach = low[j] < low[i] if is_long else high[j] > high[i]
                    if breach:
                        ex = j
                        breached = True
                        break
                # I:SPX staleness guard: skip if entry or exit label is stale.
                if not (fresh[i] and fresh[ex]):
                    n_skipped_stale += 1
                    continue
                es, xs = spot[i], spot[ex]
                if not (np.isfinite(es) and np.isfinite(xs)):
                    continue
                # breach_close_exit (engine) at the breach bar's close; the
                # conservative stop-level fill is the true stop price (LOCK-027 §4).
                if breached:
                    stop_fill = min(low[i], spy_open[ex]) if is_long else max(high[i], spy_open[ex])
                else:
                    stop_fill = spy_close[ex]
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
                        "breached": bool(breached),
                        "entry_spot": float(es),
                        "exit_spot": float(xs),
                        "spot_at_expiry": float(xs_exp),
                        "entry_et": et_naive[i].to_pydatetime(),
                        "exit_et": et_naive[ex].to_pydatetime(),
                        "expiry": dates[i],
                        "edge": float(edge[i]),
                        "is_long": is_long,
                        "spy_entry": float(spy_close[i]),
                        "spy_exit": float(spy_close[ex]),  # breach_close_exit (engine)
                        "spy_exit_stopfill": float(stop_fill),  # true stop-level fill
                        "is_half_day": bool(minute[end] < HALF_DAY_LAST_BAR_MIN),
                        "mfe": mfe,
                        "mae": mae,
                        "reach10": reach10,
                    }
                )
    out = pd.DataFrame(rows)
    out.attrs["n_skipped_stale"] = int(n_skipped_stale)
    out.attrs["n_excluded_power_lastbar"] = int(n_excluded_power_lastbar)
    if n_skipped_stale or n_excluded_power_lastbar:
        LOGGER.info(
            "build_confluence_events: skipped %d stale-I:SPX events, excluded %d "
            "POWER last-bar events",
            n_skipped_stale,
            n_excluded_power_lastbar,
        )
    return out


def _ispx_freshness(
    spy_index: pd.DatetimeIndex,
    ispx_index: pd.DatetimeIndex,
    *,
    max_staleness_min: float = MAX_STALENESS_MIN,
) -> np.ndarray:
    """Boolean per-SPY-label freshness of the (ffilled) I:SPX spot (LOCK-027 §1).

    A label is fresh iff the most recent real I:SPX bar at or before it is in the
    SAME ET session AND within ``max_staleness_min`` minutes. Labels with no prior
    real I:SPX bar, or whose nearest real bar is in a prior session (the ffill
    cross-session bug), or stale beyond the threshold, are NOT fresh."""
    n = len(spy_index)
    if n == 0:
        return np.zeros(0, dtype=bool)
    if len(ispx_index) == 0:
        return np.zeros(n, dtype=bool)
    spy_ns = spy_index.asi8
    ispx_ns = ispx_index.asi8
    idx = np.searchsorted(ispx_ns, spy_ns, side="right") - 1
    has_prev = idx >= 0
    safe = np.clip(idx, 0, len(ispx_ns) - 1)
    last_ns = np.where(has_prev, ispx_ns[safe], -1)
    stale_min = np.where(has_prev, (spy_ns - last_ns) / 6e10, np.inf)
    spy_ord = np.array([d.toordinal() for d in spy_index.tz_convert("America/New_York").date])
    ispx_ord = np.array([d.toordinal() for d in ispx_index.tz_convert("America/New_York").date])
    last_ord = np.where(has_prev, ispx_ord[safe], -1)
    return has_prev & (last_ord == spy_ord) & (stale_min <= max_staleness_min)


def ispx_session_coverage_warnings(
    spy_1m: pd.DataFrame,
    ispx_1m: pd.DataFrame,
    *,
    spy_min: int = SPY_FULL_1M_BARS,
    ispx_min: int = ISPX_MIN_1M_BARS,
) -> list[str]:
    """Loader assertion (LOCK-027 / Task-1.4): list sessions where SPY has a full
    1m RTH count (``>= spy_min`` bars) but I:SPX/1m is starved (``< ispx_min``) —
    the corrupt-session signature (2024-08-22 / 2025-09-09). Frames are 1m RTH
    OHLCV with a ``timestamp`` column (UTC). Emits a loud warning per offender and
    returns the offending session dates (ISO strings)."""

    def _per_session_counts(df: pd.DataFrame) -> dict[str, int]:
        if df.empty:
            return {}
        et = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert("America/New_York")
        return et.dt.date.astype(str).value_counts().to_dict()

    spy_counts = _per_session_counts(spy_1m)
    ispx_counts = _per_session_counts(ispx_1m)
    offenders: list[str] = []
    for sess, n_spy in sorted(spy_counts.items()):
        if n_spy >= spy_min and ispx_counts.get(sess, 0) < ispx_min:
            offenders.append(sess)
            LOGGER.warning(
                "I:SPX session coverage starved: %s SPY 1m=%d (>= %d) but "
                "I:SPX 1m=%d (< %d) — likely a corrupt/feed-permanent gap "
                "(LOCK-027 staleness guard will skip its events)",
                sess,
                n_spy,
                spy_min,
                ispx_counts.get(sess, 0),
                ispx_min,
            )
    return offenders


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


_DELTA1_COLUMNS = [
    "indicator",
    "direction",
    "window",
    "hold_min",
    "n_events",
    "mean_net_engine",
    "mean_net_stopfill",
    "net_sharpe_engine",
    "net_sharpe_stopfill",
    "sharpe_legacy252_stopfill",
    "hit_rate",
]


def delta1_table(events: pd.DataFrame, *, tick: float = 0.01) -> pd.DataFrame:
    """Informational (NOT a gate, pre-reg §10.1): per-passer SPY underlying return
    net of a 1-tick round-trip cost (``2 * tick / entry_SPY``). One row per passer.

    LOCK-027 §4: reports BOTH ``net_engine`` (exit at the breach bar's CLOSE) and
    ``net_stopfill`` (the conservative true stop-level fill); §3: the honest
    ``√(events/yr)`` Sharpe with the legacy ``√252`` kept for comparability."""
    if events.empty:
        return pd.DataFrame(columns=_DELTA1_COLUMNS)
    keys = ["indicator", "direction", "window", "hold_min"]
    has_stopfill = "spy_exit_stopfill" in events.columns
    rows: list[dict] = []
    for (ind, dirn, win, hold), grp in events.groupby(keys, sort=False):
        se = grp["spy_entry"].to_numpy(dtype=float)
        sx_engine = grp["spy_exit"].to_numpy(dtype=float)
        sx_stop = grp["spy_exit_stopfill"].to_numpy(dtype=float) if has_stopfill else sx_engine
        sgn = 1.0 if bool(grp["is_long"].iloc[0]) else -1.0
        epy = events_per_year(grp["entry_et"]) if "entry_et" in grp.columns else 252.0

        def _stats(sx: np.ndarray, epy: float = epy, se: np.ndarray = se, sgn: float = sgn):
            with np.errstate(invalid="ignore", divide="ignore"):
                net = sgn * (sx - se) / se - 2.0 * tick / se
            net = net[np.isfinite(net)]
            n = int(net.size)
            mean = float(net.mean()) if n else float("nan")
            std = float(net.std(ddof=1)) if n > 1 else float("nan")
            sharpe = (mean / std * math.sqrt(epy)) if (n > 1 and std > 0) else float("nan")
            legacy = (mean / std * math.sqrt(252.0)) if (n > 1 and std > 0) else float("nan")
            hit = float(np.mean(net > 0)) if n else float("nan")
            return n, mean, sharpe, legacy, hit

        n_e, mean_e, sharpe_e, _legacy_e, _hit_e = _stats(sx_engine)
        n_s, mean_s, sharpe_s, legacy_s, hit_s = _stats(sx_stop)
        rows.append(
            {
                "indicator": ind,
                "direction": dirn,
                "window": win,
                "hold_min": int(hold),
                "n_events": n_s,
                "mean_net_engine": mean_e,
                "mean_net_stopfill": mean_s,
                "net_sharpe_engine": sharpe_e,
                "net_sharpe_stopfill": sharpe_s,
                "sharpe_legacy252_stopfill": legacy_s,
                "hit_rate": hit_s,
            }
        )
    return pd.DataFrame(rows)
