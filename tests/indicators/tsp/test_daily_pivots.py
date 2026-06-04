"""Tests for :class:`optionsr.indicators.tsp.daily_pivots.DailyPivots`.

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` section 10
("Daily Pivot Breakout") is a STORE LINK ONLY — no param string and no on-screen
golden values were captured ("link only, no params", classed *B-flagged*). There
is therefore NO vendor golden vector to reproduce. These tests instead pin the
**canonical floor-trader pivot formula** against values computed by hand on
small frames whose prior session we fully control, plus the structural causality
guarantee (constant-within-session, truncation-invariant). The unconfirmed
``method='floor'`` choice is asserted to be surfaced and any other variant to
fail loud.

DOCUMENTED REFERENCE (not executable — data not in the local lake): the upload's
SPY 5-min last bar reads O 754.60 H 754.85 L 753.90 C 754.19 and $SPX 5-min
C 7556.82, but no prior-session H/L/C and no pivot levels were captured for the
"Daily Pivot Breakout" tool, so no numeric golden can be asserted. The formula
is instead validated constructively below.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tsp.daily_pivots import DailyPivots, DailyPivotsParams

SUBPARTS = ("pivot_p", "r1", "r2", "r3", "s1", "s2", "s3")


def _daily_frame(
    highs: list[float], lows: list[float], closes: list[float], opens: list[float] | None = None
) -> pd.DataFrame:
    n = len(highs)
    idx = pd.date_range("2026-01-02", periods=n, freq="D")
    return pd.DataFrame(
        {
            "open": opens if opens is not None else closes,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": [1_000.0] * n,
        },
        index=idx,
    )


class TestFloorFormulaByHand:
    def test_daily_prior_bar_levels(self) -> None:
        # Prior bar (bar 0): H=110, L=90, C=105.
        #   P  = (110 + 90 + 105) / 3 = 101.66666...
        #   R1 = 2P - L = 113.33333...   S1 = 2P - H = 93.33333...
        #   R2 = P + (H - L) = P + 20    S2 = P - 20
        #   R3 = H + 2(P - L) = 110 + 2*11.66667 = 133.33333...
        #   S3 = L - 2(H - P) =  90 - 2*8.33333  =  73.33333...
        df = _daily_frame(highs=[110, 120], lows=[90, 100], closes=[105, 110])
        res = DailyPivots().compute(df)

        h, lo, c = 110.0, 90.0, 105.0
        p = (h + lo + c) / 3.0
        expected = {
            "pivot_p": p,
            "r1": 2 * p - lo,
            "s1": 2 * p - h,
            "r2": p + (h - lo),
            "s2": p - (h - lo),
            "r3": h + 2 * (p - lo),
            "s3": lo - 2 * (h - p),
        }
        # Bar 1 (index position 1) uses bar 0 as its prior session.
        for key, want in expected.items():
            got = float(res.metadata[key].iloc[1])
            assert got == pytest.approx(want, abs=1e-9), key

        # Primary values series == pivot_p.
        assert res.values.equals(res.metadata["pivot_p"])
        assert res.values.name == "pivot_p"

    def test_first_session_is_nan(self) -> None:
        # The first bar has no prior completed session -> all sub-parts NaN.
        df = _daily_frame(highs=[110, 120], lows=[90, 100], closes=[105, 110])
        res = DailyPivots().compute(df)
        for key in (*SUBPARTS, "prior_high", "prior_low", "prior_close"):
            assert np.isnan(res.metadata[key].iloc[0]), key

    def test_levels_step_each_bar_from_prior_bar(self) -> None:
        # On a daily frame the prior session is the prior bar, so each bar's P
        # equals the floor pivot of the immediately preceding bar's H/L/C.
        highs = [110.0, 120.0, 130.0, 140.0]
        lows = [90.0, 100.0, 110.0, 120.0]
        closes = [105.0, 115.0, 125.0, 135.0]
        df = _daily_frame(highs, lows, closes)
        res = DailyPivots().compute(df)
        for t in range(1, len(df)):
            want_p = (highs[t - 1] + lows[t - 1] + closes[t - 1]) / 3.0
            assert float(res.metadata["pivot_p"].iloc[t]) == pytest.approx(want_p, abs=1e-9)
        # prior_* diagnostics mirror the prior bar exactly.
        assert res.metadata["prior_high"].tolist()[1:] == highs[:-1]
        assert res.metadata["prior_low"].tolist()[1:] == lows[:-1]
        assert res.metadata["prior_close"].tolist()[1:] == closes[:-1]


class TestIntradayConstantWithinDay:
    def test_pivots_use_prior_day_aggregate_and_are_flat_intraday(self) -> None:
        # Day 1 (three 5-min-ish bars): aggregate H=max(101,103,102)=103,
        # L=min(99,98,100)=98, C=last=101.5.
        # Day 2 (two bars): every Day-2 bar must show the SAME pivots built from
        # Day-1's aggregate H/L/C, and those pivots are constant across Day 2.
        idx = pd.DatetimeIndex(
            [
                "2026-01-02 09:30",
                "2026-01-02 12:00",
                "2026-01-02 15:55",
                "2026-01-05 09:30",
                "2026-01-05 15:55",
            ]
        )
        df = pd.DataFrame(
            {
                "open": [100.0, 101.0, 100.5, 101.0, 102.0],
                "high": [101.0, 103.0, 102.0, 104.0, 105.0],
                "low": [99.0, 98.0, 100.0, 101.0, 100.5],
                "close": [100.5, 102.0, 101.5, 103.0, 104.0],
                "volume": [1_000.0] * 5,
            },
            index=idx,
        )
        res = DailyPivots().compute(df)

        h, lo, c = 103.0, 98.0, 101.5  # Day-1 aggregate
        p = (h + lo + c) / 3.0
        expected = {
            "pivot_p": p,
            "r1": 2 * p - lo,
            "s1": 2 * p - h,
            "r2": p + (h - lo),
            "s2": p - (h - lo),
            "r3": h + 2 * (p - lo),
            "s3": lo - 2 * (h - p),
        }
        # Day-1 bars (positions 0..2) have no prior session -> NaN.
        for key in SUBPARTS:
            assert np.isnan(res.metadata[key].iloc[:3]).all(), key
        # Day-2 bars (positions 3,4) carry the prior-day-derived levels, equal
        # to each other (constant within the day) and to the hand value.
        for key, want in expected.items():
            day2 = res.metadata[key].iloc[3:]
            assert float(day2.iloc[0]) == pytest.approx(want, abs=1e-9), key
            assert float(day2.iloc[1]) == pytest.approx(want, abs=1e-9), key
        # prior_* diagnostics reflect Day-1 aggregate on Day-2 bars.
        assert res.metadata["prior_high"].iloc[3:].tolist() == [h, h]
        assert res.metadata["prior_low"].iloc[3:].tolist() == [lo, lo]
        assert res.metadata["prior_close"].iloc[3:].tolist() == [c, c]


class TestParamsAndContracts:
    def test_no_arg_constructible_with_flagged_defaults(self) -> None:
        ind = DailyPivots()
        assert ind.params.method == "floor"
        assert ind.name == "Daily Pivots"

    def test_unconfirmed_flag_surfaced_in_params(self) -> None:
        df = _daily_frame(highs=[110, 120], lows=[90, 100], closes=[105, 110])
        res = DailyPivots().compute(df)
        assert res.params["method"] == "floor"
        assert "unconfirmed" in res.params
        assert "floor" in res.params["unconfirmed"].lower()

    def test_unknown_method_fails_loud(self) -> None:
        with pytest.raises(ValueError, match="only implements method='floor'"):
            DailyPivots(DailyPivotsParams(method="woodie"))

    def test_requires_datetime_index(self) -> None:
        df = _daily_frame(highs=[110, 120], lows=[90, 100], closes=[105, 110])
        df = df.reset_index(drop=True)  # integer index
        with pytest.raises(TypeError, match="DatetimeIndex"):
            DailyPivots().compute(df)

    def test_runs_on_generic_900_bar_daily_frame(self) -> None:
        # The package truncation suite exercises Cls().compute(daily_df) on a
        # 900-bar DatetimeIndex frame; ensure that path works and is all-numeric.
        rng = np.random.default_rng(11)
        n = 900
        idx = pd.date_range("2020-01-01", periods=n, freq="B")
        close = 100 + np.cumsum(rng.normal(0, 1, n))
        high = close + rng.uniform(0.1, 2.0, n)
        low = close - rng.uniform(0.1, 2.0, n)
        df = pd.DataFrame(
            {"open": close, "high": high, "low": low, "close": close, "volume": 1.0},
            index=idx,
        )
        res = DailyPivots().compute(df)
        for key in SUBPARTS:
            s = res.metadata[key]
            assert len(s) == n
            assert s.iloc[1:].notna().all(), key  # only the first bar is NaN


class TestCausalityTruncationInvariance:
    def _frame(self, n: int, seed: int) -> pd.DataFrame:
        rng = np.random.default_rng(seed)
        idx = pd.date_range("2021-03-01", periods=n, freq="B")
        close = 50 + np.cumsum(rng.normal(0, 0.7, n))
        high = close + rng.uniform(0.05, 1.5, n)
        low = close - rng.uniform(0.05, 1.5, n)
        return pd.DataFrame(
            {"open": close, "high": high, "low": low, "close": close, "volume": 1.0},
            index=idx,
        )

    def test_all_subparts_truncation_invariant_daily(self) -> None:
        # value[t] computed on df[:t+1] must equal value[t] computed on the full
        # df, for every numeric sub-part, across several cut points. This is the
        # gate that proves there is no look-ahead.
        df = self._frame(n=420, seed=3)
        full = DailyPivots().compute(df)
        keys = (*SUBPARTS, "prior_high", "prior_low", "prior_close")
        for t in (5, 37, 119, 250, 419):
            trunc = DailyPivots().compute(df.iloc[: t + 1])
            for key in keys:
                a = full.metadata[key].iloc[t]
                b = trunc.metadata[key].iloc[t]
                if np.isnan(a) or np.isnan(b):
                    assert np.isnan(a) and np.isnan(b), (key, t)
                else:
                    assert float(a) == pytest.approx(float(b), abs=1e-12), (key, t)

    def test_truncation_invariant_intraday(self) -> None:
        # Multi-bar-per-day frame: appending later bars (even mid-session) must
        # not change any already-emitted level.
        rng = np.random.default_rng(9)
        days = pd.date_range("2026-02-02", periods=8, freq="B")
        rows_idx: list[pd.Timestamp] = []
        for d in days:
            for hh, mm in ((9, 30), (11, 0), (13, 0), (15, 55)):
                rows_idx.append(d + pd.Timedelta(hours=hh, minutes=mm))
        idx = pd.DatetimeIndex(rows_idx)
        m = len(idx)
        close = 200 + np.cumsum(rng.normal(0, 0.5, m))
        high = close + rng.uniform(0.05, 1.0, m)
        low = close - rng.uniform(0.05, 1.0, m)
        df = pd.DataFrame(
            {"open": close, "high": high, "low": low, "close": close, "volume": 1.0},
            index=idx,
        )
        full = DailyPivots().compute(df)
        for t in (3, 4, 9, 17, 26, m - 1):
            trunc = DailyPivots().compute(df.iloc[: t + 1])
            for key in SUBPARTS:
                a = full.metadata[key].iloc[t]
                b = trunc.metadata[key].iloc[t]
                if np.isnan(a) or np.isnan(b):
                    assert np.isnan(a) and np.isnan(b), (key, t)
                else:
                    assert float(a) == pytest.approx(float(b), abs=1e-12), (key, t)
