"""Hand-computed tests for the shared causal primitives (``tsp._common``).

These pin the highest-risk surface of the TrendSpider rebuild: causal pivot
detection (strict-forward / weak-backward), confirmation-bar latching, the
floor-trader pivot formula, and prior-completed-session aggregation. Every
property asserted here is verified against values computed by hand, not against
the implementation under test.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tsp._common import (
    causal_pivots,
    floor_pivots,
    latch_from_confirmation,
    prior_session_hlc,
    session_id,
)


def _hl(highs: list[float], lows: list[float]) -> tuple[pd.Series, pd.Series]:
    return pd.Series(highs, dtype=float), pd.Series(lows, dtype=float)


class TestCausalPivots:
    def test_single_clean_high_and_low(self) -> None:
        # A clear peak at bar 3 and a clear trough at bar 7, left=right=2.
        # Lows are kept flat-with-a-single-dip so bar 3 is a high-only pivot.
        highs = [10, 11, 12, 20, 12, 11, 10, 9, 10, 11, 12]
        lows = [9, 8, 8, 9, 8, 8, 9, 2, 9, 10, 11]
        h, lo = _hl(highs, lows)
        ev = causal_pivots(h, lo, left=2, right=2)

        # Peak at k=3 (20 strictly > {12,11} forward and >= {11,12} backward).
        assert ev.high_bar.tolist() == [3]
        assert ev.high_value.tolist() == [20.0]
        assert ev.high_confirm_bar.tolist() == [5]  # k + right
        # Trough at k=7 (2 strictly < {9,10} forward and <= {9,8}->8 backward).
        assert ev.low_bar.tolist() == [7]
        assert ev.low_value.tolist() == [2.0]
        assert ev.low_confirm_bar.tolist() == [9]

    def test_plateau_picks_last_bar_strict_forward(self) -> None:
        # Equal highs at bars 2,3,4 (value 20). Strict forward => only the LAST
        # of the run (bar 4) qualifies; bars 2,3 fail the strict forward test.
        highs = [10, 15, 20, 20, 20, 15, 10]
        lows = [9, 9, 9, 9, 9, 9, 9]
        h, lo = _hl(highs, lows)
        ev = causal_pivots(h, lo, left=2, right=2)
        assert ev.high_bar.tolist() == [4]
        assert ev.high_value.tolist() == [20.0]

    def test_no_pivot_without_complete_windows(self) -> None:
        # Monotone ramp: extremes sit at the unusable edges (no full window).
        highs = list(range(10))
        lows = list(range(10))
        h, lo = _hl([float(x) for x in highs], [float(x) for x in lows])
        ev = causal_pivots(h, lo, left=2, right=2)
        assert ev.high_bar.size == 0
        assert ev.low_bar.size == 0

    def test_pivots_are_causal_truncation_invariant(self) -> None:
        # A pivot confirmed at bar c must be identical whether computed on the
        # full series or any truncation that still includes [0..c].
        rng = np.random.default_rng(7)
        highs = pd.Series(100 + np.cumsum(rng.normal(0, 1, 200)))
        lows = highs - rng.uniform(0.5, 2.0, 200)
        full = causal_pivots(highs, lows, left=4, right=4)
        if full.high_bar.size:
            k = int(full.high_bar[0])
            c = k + 4
            trunc = causal_pivots(highs.iloc[: c + 1], lows.iloc[: c + 1], left=4, right=4)
            assert k in trunc.high_bar.tolist()
            j = trunc.high_bar.tolist().index(k)
            assert trunc.high_value[j] == full.high_value[0]


class TestLatchFromConfirmation:
    def test_latch_holds_forward_until_next(self) -> None:
        n = 10
        confirm = np.array([3, 6])
        values = np.array([100.0, 200.0])
        latched, bars_since, confirmed = latch_from_confirmation(n, confirm, values)

        assert np.isnan(latched[0]) and np.isnan(latched[2])
        assert latched[3] == 100.0 and latched[5] == 100.0
        assert latched[6] == 200.0 and latched[9] == 200.0
        assert confirmed.tolist() == [0, 0, 0, 1, 0, 0, 1, 0, 0, 0]
        assert bars_since[3] == 0.0 and bars_since[5] == 2.0
        assert bars_since[6] == 0.0 and bars_since[9] == 3.0
        assert np.isnan(bars_since[0])

    def test_events_past_end_dropped(self) -> None:
        latched, _, confirmed = latch_from_confirmation(5, np.array([2, 99]), np.array([1.0, 2.0]))
        assert latched[2] == 1.0 and latched[4] == 1.0
        assert confirmed.sum() == 1.0


class TestFloorPivots:
    def test_known_values(self) -> None:
        # H=110 L=90 C=105 -> P=(110+90+105)/3 = 101.6667
        p = floor_pivots(110.0, 90.0, 105.0)
        assert float(p["P"]) == (110.0 + 90.0 + 105.0) / 3.0
        pv = float(p["P"])
        assert float(p["R1"]) == 2 * pv - 90.0
        assert float(p["S1"]) == 2 * pv - 110.0
        assert float(p["R2"]) == pv + 20.0
        assert float(p["S2"]) == pv - 20.0
        assert float(p["R3"]) == 110.0 + 2 * (pv - 90.0)
        assert float(p["S3"]) == 90.0 - 2 * (110.0 - pv)


class TestPriorSessionHlc:
    def test_intraday_two_sessions(self) -> None:
        # Day 1: three 1h bars; Day 2: two bars. Day-2 bars must see Day-1's
        # aggregate H=max, L=min, C=last; Day-1 bars see NaN (no prior session).
        idx = pd.DatetimeIndex(
            [
                "2026-01-02 14:30",
                "2026-01-02 15:30",
                "2026-01-02 16:30",
                "2026-01-05 14:30",
                "2026-01-05 15:30",
            ]
        )
        high = pd.Series([10, 12, 11, 20, 21], index=idx, dtype=float)
        low = pd.Series([9, 8, 9, 18, 17], index=idx, dtype=float)
        close = pd.Series([9.5, 11, 10.5, 19, 20], index=idx, dtype=float)
        ph, pl, pc = prior_session_hlc(high, low, close)
        assert np.isnan(ph[:3]).all()
        assert (ph[3:] == 12.0).all()  # Day-1 max high
        assert (pl[3:] == 8.0).all()  # Day-1 min low
        assert (pc[3:] == 10.5).all()  # Day-1 last close

    def test_daily_degenerates_to_prior_bar(self) -> None:
        idx = pd.date_range("2026-01-01", periods=4, freq="D")
        high = pd.Series([10, 11, 12, 13], index=idx, dtype=float)
        low = pd.Series([5, 6, 7, 8], index=idx, dtype=float)
        close = pd.Series([7, 8, 9, 10], index=idx, dtype=float)
        ph, pl, pc = prior_session_hlc(high, low, close)
        assert np.isnan(ph[0])
        assert ph.tolist()[1:] == [10.0, 11.0, 12.0]
        assert pl.tolist()[1:] == [5.0, 6.0, 7.0]
        assert pc.tolist()[1:] == [7.0, 8.0, 9.0]


def test_session_id_distinguishes_days() -> None:
    idx = pd.DatetimeIndex(["2026-03-01 10:00", "2026-03-01 15:00", "2026-03-02 10:00"])
    sid = session_id(idx)
    assert sid[0] == sid[1] == 20260301
    assert sid[2] == 20260302
