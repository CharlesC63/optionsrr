"""Hermetic tests for the confluence engine (no network).

Pins the load-bearing, pre-registered mechanics
(``ZERO_DTE_CONFLUENCE_STUDY_PREREG_2026-06-05.md``):
the 1m->3m/15m resampler (bar-START labels, RTH-only, per-session ET anchor),
the ``net_vote = Σ sign(edge)`` composite, the K=5 crossing-entry fires, the causal
15m MTF alignment, the frozen FRAME_HOLDS table (incl. the 15m sub-bar degeneracy),
the full 320-cell Stage-A grid, and Stage-B event sourcing (entry/exit on SPY,
spot from I:SPX) + the delta-1 table.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.sims.zero_dte_study.confluence import (
    FRAME_HOLDS,
    K_CONFLUENCE,
    align_htf_vote,
    build_c1,
    build_c2,
    build_confluence_events,
    delta1_table,
    net_vote,
    resample_ohlcv_1m,
    run_confluence_stage_a,
)
from optionsr.sims.zero_dte_study.stage_a import WINDOWS
from optionsr.sims.zero_dte_study.triggers import TriggerSignals

_UTC_0930 = "2026-01-05 14:30"  # 09:30 ET (EST, UTC-5) on a Monday


def _one_session_1m(n: int = 390, *, with_vwap: bool = False) -> pd.DataFrame:
    """One RTH session of 1m bars, close[i]=i, high=i+0.5, low=i-0.5, volume=1."""
    ts = pd.date_range(_UTC_0930, periods=n, freq="1min", tz="UTC")
    close = np.arange(n, dtype=float)
    df = pd.DataFrame(
        {
            "timestamp": ts,
            "open": close,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": np.ones(n),
        }
    )
    if with_vwap:
        df["vwap"] = close
        df["n_trades"] = np.ones(n, dtype=int)
    return df


# --- resampler (pre-reg §3.1) ------------------------------------------------


class TestResampler:
    def test_15m_bar_boundaries_and_agg(self):
        out = resample_ohlcv_1m(_one_session_1m(with_vwap=True), 15)
        assert len(out) == 26  # 390 RTH min / 15 = 26 bars, 09:30 .. 15:45
        first = out.iloc[0]
        # bar 09:30 covers 1m i=0..14 (bar-START, RTH [09:30,16:00))
        assert first["open"] == 0.0
        assert first["high"] == 14.5
        assert first["low"] == -0.5
        assert first["close"] == 14.0
        assert first["volume"] == 15.0
        assert first["vwap"] == pytest.approx(np.arange(15).mean())  # vol-weighted
        # bar-START labels in UTC: first 14:30Z (09:30 ET), last 20:45Z (15:45 ET)
        assert out["timestamp"].iloc[0] == pd.Timestamp(_UTC_0930, tz="UTC")
        assert out["timestamp"].iloc[-1] == pd.Timestamp("2026-01-05 20:45", tz="UTC")

    def test_3m_bar_count_and_tail(self):
        out = resample_ohlcv_1m(_one_session_1m(), 3)
        assert len(out) == 130  # 09:30 .. 15:57
        first = out.iloc[0]  # covers i=0,1,2
        assert (first["open"], first["close"], first["volume"]) == (0.0, 2.0, 3.0)
        assert out["timestamp"].iloc[-1] == pd.Timestamp("2026-01-05 20:57", tz="UTC")  # 15:57 ET

    def test_rth_filter_drops_out_of_session_bars(self):
        # Prepend a pre-market 09:00 bar and append a 16:30 bar: both must be dropped.
        base = _one_session_1m(n=60)  # 09:30..10:29
        extra = pd.DataFrame(
            {
                "timestamp": [
                    pd.Timestamp("2026-01-05 14:00", tz="UTC"),  # 09:00 ET pre-market
                    pd.Timestamp("2026-01-05 21:30", tz="UTC"),  # 16:30 ET post
                ],
                "open": [1.0, 1.0],
                "high": [1.0, 1.0],
                "low": [1.0, 1.0],
                "close": [1.0, 1.0],
                "volume": [9.0, 9.0],
            }
        )
        out = resample_ohlcv_1m(pd.concat([extra, base], ignore_index=True), 15)
        mins = out["timestamp"].dt.tz_convert("America/New_York").dt.hour * 60 + (
            out["timestamp"].dt.tz_convert("America/New_York").dt.minute
        )
        assert (mins >= 9 * 60 + 30).all() and (mins < 16 * 60).all()
        assert out["timestamp"].iloc[0] == pd.Timestamp(_UTC_0930, tz="UTC")

    def test_two_sessions_each_anchored_to_0930(self):
        s1 = _one_session_1m()
        s2 = s1.copy()
        s2["timestamp"] = s2["timestamp"] + pd.Timedelta(days=1)
        out = resample_ohlcv_1m(pd.concat([s1, s2], ignore_index=True), 3)
        assert len(out) == 260  # 130 per session, no cross-session bin
        et = out["timestamp"].dt.tz_convert("America/New_York")
        firsts = out[(et.dt.hour == 9) & (et.dt.minute == 30)]
        assert len(firsts) == 2  # each session starts fresh at 09:30


# --- net_vote (pre-reg §1) ---------------------------------------------------


def _sig(name: str, edge: list[float], idx: pd.Index) -> TriggerSignals:
    e = pd.Series(edge, index=idx, dtype=float)
    z = pd.Series(False, index=idx)
    return TriggerSignals(name=name, edge=e, long_fire=z, short_fire=z)


class TestNetVote:
    def test_sum_of_signs_nan_and_zero_abstain(self):
        idx = pd.RangeIndex(4)
        trig = {
            "A": _sig("A", [1.0, -1.0, 0.0, np.nan], idx),
            "B": _sig("B", [2.0, -3.0, 0.0, 5.0], idx),
            "C": _sig("C", [-1.0, -1.0, 1.0, np.nan], idx),
        }
        nv = net_vote(pd.DataFrame(index=idx), trig)
        # bar0: +1+1-1=1 ; bar1: -1-1-1=-3 ; bar2: 0+0+1=1 ; bar3: 0(nan)+1+0(nan)=1
        assert nv.tolist() == [1.0, -3.0, 1.0, 1.0]


# --- C1 crossing-entry (pre-reg §1, operator-confirmed) ----------------------


class TestC1Crossing:
    def test_fires_only_on_crossing_not_plateau(self):
        nv = pd.Series([4, 5, 6, 5, 4, -4, -5, -6, -5], dtype=float)
        c1 = build_c1(pd.DataFrame(index=nv.index), nv=nv, k=K_CONFLUENCE)
        # long fires only at the up-cross into >=5 (bar1); plateau bars 2,3 do NOT
        assert c1.long_fire.tolist() == [
            False,
            True,
            False,
            False,
            False,
            False,
            False,
            False,
            False,
        ]
        # short fires only at the down-cross into <=-5 (bar6)
        assert c1.short_fire.tolist() == [
            False,
            False,
            False,
            False,
            False,
            False,
            True,
            False,
            False,
        ]
        assert c1.name == "C1_confluence"
        assert c1.edge.tolist() == nv.tolist()  # edge IS net_vote


# --- causal 15m alignment + C2 gating (pre-reg §1/§5) ------------------------


class TestMTFAlignment:
    def test_align_is_causal_uses_only_closed_15m_bars(self):
        # two 15m bars labelled 09:30 (closes 09:45) and 09:45 (closes 10:00)
        htf_idx = pd.DatetimeIndex(
            [pd.Timestamp("2026-01-05 14:30", tz="UTC"), pd.Timestamp("2026-01-05 14:45", tz="UTC")]
        )
        htf = pd.Series([3.0, -2.0], index=htf_idx)
        entry = pd.DatetimeIndex(
            [
                pd.Timestamp("2026-01-05 14:42", tz="UTC"),  # 09:42: no 15m closed yet
                pd.Timestamp("2026-01-05 14:45", tz="UTC"),  # 09:45: 09:30-bar just closed
                pd.Timestamp("2026-01-05 14:48", tz="UTC"),  # 09:48: still the 09:30-bar
            ]
        )
        aligned = align_htf_vote(htf, entry)
        assert np.isnan(aligned.iloc[0])
        assert aligned.iloc[1] == 3.0
        assert aligned.iloc[2] == 3.0  # 09:45-bar (closes 10:00) NOT yet visible

    def test_c2_gates_fast_crossing_by_15m_sign(self):
        idx = pd.DatetimeIndex(
            [pd.Timestamp(f"2026-01-05 14:{m}", tz="UTC") for m in (42, 45, 48, 51)]
        )
        entry_df = pd.DataFrame(index=idx)
        nv = pd.Series([4.0, 5.0, 5.0, 5.0], index=idx)  # C1 up-cross at bar1 only
        htf = pd.Series([1.0], index=pd.DatetimeIndex([pd.Timestamp("2026-01-05 14:30", tz="UTC")]))
        # 15m agrees (>0): C2 long fires at the cross (bar1)
        c2_pos = build_c2(entry_df, htf, nv=nv, k=K_CONFLUENCE)
        assert c2_pos.long_fire.tolist() == [False, True, False, False]
        # 15m disagrees (<0): the gate blocks the same cross
        c2_neg = build_c2(entry_df, -htf, nv=nv, k=K_CONFLUENCE)
        assert c2_neg.long_fire.tolist() == [False, False, False, False]


# --- frozen FRAME_HOLDS table (pre-reg §7) -----------------------------------


def test_frame_holds_frozen_and_15m_degeneracy():
    assert FRAME_HOLDS["3m"] == {5: 2, 10: 3, 15: 5, 30: 10, 60: 20}
    assert FRAME_HOLDS["5m"] == {5: 1, 10: 2, 15: 3, 30: 6, 60: 12}
    assert FRAME_HOLDS["15m"] == {5: 1, 10: 1, 15: 1, 30: 2, 60: 4}
    # 15m sub-bar degeneracy: nominal holds 5/10/15 all resolve to a single bar
    assert FRAME_HOLDS["15m"][5] == FRAME_HOLDS["15m"][10] == FRAME_HOLDS["15m"][15] == 1
    assert K_CONFLUENCE == 5


# --- full 320-cell Stage-A grid (pre-reg §8) ---------------------------------


def _synth_frame(freq: str, ppd: int, days: int, seed: int) -> pd.DataFrame:
    """Multi-session RTH frame with real (non-zero) volume; tz-aware UTC index."""
    blocks = []
    for d in pd.bdate_range("2026-01-05", periods=days):
        start = pd.Timestamp(f"{d.date()} 14:30", tz="UTC")  # 09:30 ET (EST)
        blocks.append(pd.date_range(start, periods=ppd, freq=freq, tz="UTC"))
    idx = pd.DatetimeIndex(np.concatenate([b.values for b in blocks])).tz_localize("UTC")
    n = len(idx)
    rng = np.random.default_rng(seed)
    close = 500 + np.cumsum(rng.normal(0, 0.5, n))
    return pd.DataFrame(
        {
            "open": close,
            "high": close + np.abs(rng.normal(0, 0.3, n)),
            "low": close - np.abs(rng.normal(0, 0.3, n)),
            "close": close,
            "volume": rng.integers(1_000, 100_000, n).astype(float),
        },
        index=idx,
    )


def test_run_confluence_stage_a_full_320_grid():
    frames = {
        "3m": _synth_frame("3min", 130, 4, 1),
        "5m": _synth_frame("5min", 78, 6, 2),
        "15m": _synth_frame("15min", 25, 20, 3),
    }
    res = run_confluence_stage_a(frames)
    assert len(res) == 320
    assert (res["family"] == "C1").sum() == 120  # 3 TFs x 2 x 4 x 5
    assert (res["family"] == "C2").sum() == 80  # 2 TFs x 2 x 4 x 5
    assert (res["family"] == "M").sum() == 120  # 3 TFs x 2 x 4 x 5
    assert set(res.loc[res["family"] == "C2", "frame"]) == {"3m", "5m"}
    assert set(res["window"]) == set(WINDOWS)
    assert set(res["hold_min"]) == set(FRAME_HOLDS["5m"])
    assert res["passed"].dtype == bool


# --- Stage-B events: SPY-timed, I:SPX spot (pre-reg §10) ----------------------


class TestStageBEvents:
    def _scenario(self, hold_min: int, spy_low_breach_at: int | None = None):
        from optionsr.sims.zero_dte_study.confluence import FrameTriggers

        idx = pd.date_range(_UTC_0930, periods=12, freq="5min", tz="UTC")  # 09:30..10:25
        close = 100.0 + np.arange(12)
        low = close - 1.0
        high = close + 1.0
        if spy_low_breach_at is not None:
            low[spy_low_breach_at] = -999.0  # force a level-invalidation breach
        spy = pd.DataFrame(
            {"open": close, "high": high, "low": low, "close": close, "volume": np.ones(12)},
            index=idx,
        )
        ispx = spy.copy()
        ispx["close"] = spy["close"] + 5000.0  # I:SPX spot distinct from SPY
        # net_vote crosses up to >=K only at bar 2 (09:40, in OPEN)
        nv = pd.Series([0, 0, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5], index=idx, dtype=float)
        ft = FrameTriggers(trig={"5m": {}}, nv={"5m": nv})
        passers = pd.DataFrame(
            [
                {
                    "family": "C1",
                    "frame": "5m",
                    "indicator": "C1_confluence",
                    "direction": "long",
                    "window": "OPEN",
                    "hold_min": hold_min,
                }
            ]
        )
        return passers, {"5m": spy}, {"5m": ispx}, ft

    def test_entry_spot_is_ispx_not_spy_and_frame_qualified(self):
        passers, frames, ispx, ft = self._scenario(hold_min=5)
        ev = build_confluence_events(passers, frames, ispx, ft=ft)
        assert len(ev) == 1
        row = ev.iloc[0]
        assert row["indicator"] == "C1_confluence@5m"  # frame-qualified group key
        assert row["entry_pos"] == 2 and row["exit_pos"] == 3  # hold 5m -> 1 bar
        assert row["entry_spot"] == 5102.0 and row["exit_spot"] == 5103.0  # I:SPX
        assert row["spy_entry"] == 102.0 and row["spy_exit"] == 103.0  # SPY for delta-1
        assert bool(row["is_long"]) and row["edge"] == 5.0

    def test_level_invalidation_exits_early(self):
        # hold 15min -> 3 bars on 5m; force a SPY low breach at entry+1
        passers, frames, ispx, ft = self._scenario(hold_min=15, spy_low_breach_at=3)
        ev = build_confluence_events(passers, frames, ispx, ft=ft)
        assert ev.iloc[0]["exit_pos"] == 3  # breach at bar 3 beats the 3-bar time-stop (bar 5)

    def test_delta1_table_nets_one_tick_roundtrip(self):
        passers, frames, ispx, ft = self._scenario(hold_min=5)
        ev = build_confluence_events(passers, frames, ispx, ft=ft)
        d1 = delta1_table(ev, tick=0.01)
        assert len(d1) == 1
        row = d1.iloc[0]
        # long: (103-102)/102 - 2*0.01/102
        assert row["mean_net_ret"] == pytest.approx((103 - 102) / 102 - 0.02 / 102)
        assert row["n_events"] == 1 and row["hit_rate"] == 1.0
