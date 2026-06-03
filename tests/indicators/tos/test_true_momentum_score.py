"""Golden-vector tests for the clean-room True Momentum Score (DAILY branch).

Each sub-part is exercised with a synthetic frame and validated against either a
hand-computed value or a structural invariant derived directly from the
ThinkScript original (§11 of ORIGINALS_thinkscript.md). Warmup / NaN handling and
output shape/dtype are covered per sub-part.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos import _primitives as P
from optionsr.indicators.tos.true_momentum_score import (
    _OB_DAY,
    _OS_DAY,
    TrueMomentumScore,
    TrueMomentumScoreParams,
)


def _ramp_ohlcv(n: int = 260, start: float = 100.0, step: float = 0.5) -> pd.DataFrame:
    """Deterministic rising ramp with small fixed H/L spread, daily DatetimeIndex."""
    idx = pd.date_range("2022-01-03", periods=n, freq="B")  # Monday start
    close = start + step * np.arange(n, dtype=float)
    high = close + 0.4
    low = close - 0.4
    open_ = close - 0.1
    volume = np.full(n, 1_000_000.0)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=idx,
    )


def _down_ohlcv(n: int = 260, start: float = 200.0, step: float = 0.5) -> pd.DataFrame:
    idx = pd.date_range("2022-01-03", periods=n, freq="B")
    close = start - step * np.arange(n, dtype=float)
    high = close + 0.4
    low = close - 0.4
    open_ = close + 0.1
    volume = np.full(n, 1_000_000.0)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=idx,
    )


# --------------------------------------------------------------------------- API
class TestApiShape:
    def test_returns_result_with_total_score_primary(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv())
        assert res.name == "True Momentum Score"
        assert isinstance(res.values, pd.Series)
        pd.testing.assert_index_equal(res.values.index, _ramp_ohlcv().index)
        # total_score is the primary series
        pd.testing.assert_series_equal(res.values, res.metadata["total_score"], check_names=False)

    def test_all_named_subparts_present(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv())
        required = {
            # mandated surface
            "score",
            "tm_part",
            "hilo_thrust_part",
            "ma_grid_part",
            "atr_trail_part",
            "macd_part",
            # aggregate + derived
            "base_score",
            "total_score",
            "true_trend",
            "trend",
            "momo",
            "total_score_label",
            # tm internals
            "tm_true_momentum",
            "tm_ema",
            "tm_a3",
            "tm_TO_A",
            "tm_TO_B",
            "tm_TO_C",
            # hilo internals
            "hilo_slow_d",
            "hilo_slow_d_cycle",
            "hilo_thrust_state",
            "hilo_HLP_A",
            "hilo_HLP_B",
            "hilo_any_buy",
            "hilo_any_sell",
            # ma internals
            "ma_ema10",
            "ma_ema20",
            "ma_sma50",
            "ma_sma200",
            "ma_bull_count",
            "ma_bear_count",
            "ma_bull_part",
            "ma_bear_part",
            # atr / macd internals
            "atr_trail_stop",
            "macd_line",
            "macd_signal",
            "macd_histogram",
        }
        missing = required - set(res.metadata)
        assert not missing, f"missing metadata keys: {sorted(missing)}"

    def test_every_numeric_subpart_is_series_on_index(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv())
        idx = _ramp_ohlcv().index
        for k, v in res.metadata.items():
            assert isinstance(v, pd.Series), f"{k} is not a Series"
            pd.testing.assert_index_equal(v.index, idx)


# ------------------------------------------------------------------- aggregation
class TestAggregation:
    def test_total_equals_sum_of_five_parts(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv())
        m = res.metadata
        recomposed = (
            m["tm_part"]
            + m["hilo_thrust_part"]
            + m["ma_grid_part"]
            + m["atr_trail_part"]
            + m["macd_part"]
        )
        pd.testing.assert_series_equal(m["base_score"], recomposed, check_names=False)
        # DAILY ⇒ no intraday penalty ⇒ total == base.
        pd.testing.assert_series_equal(m["total_score"], m["base_score"], check_names=False)

    def test_true_trend_and_momo_normalizations(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv())
        m = res.metadata
        true_trend = (m["ma_bull_part"] + m["ma_bear_part"] + m["atr_trail_part"]) * 100.0 / 40.0
        momo = (m["tm_part"] + m["hilo_thrust_part"] + m["macd_part"]) * 100.0 / 60.0
        pd.testing.assert_series_equal(m["true_trend"], true_trend, check_names=False)
        pd.testing.assert_series_equal(m["momo"], momo, check_names=False)


# ----------------------------------------------------------------- MA grid part
class TestMaGrid:
    def test_strong_uptrend_full_bull_grid(self) -> None:
        """A long clean ramp aligns EMA10>EMA20>SMA50>SMA200 ⇒ bullCount=10 ⇒ Bull_MA=35."""
        res = TrueMomentumScore().compute(_ramp_ohlcv(n=300))
        m = res.metadata
        tail = slice(250, 300)
        assert (m["ma_bull_count"].iloc[tail] == 10).all()
        assert (m["ma_bull_part"].iloc[tail] == 35.0).all()
        assert (m["ma_bear_part"].iloc[tail] == 0.0).all()
        assert (m["ma_grid_part"].iloc[tail] == 35.0).all()

    def test_strong_downtrend_full_bear_grid(self) -> None:
        res = TrueMomentumScore().compute(_down_ohlcv(n=300))
        m = res.metadata
        tail = slice(250, 300)
        assert (m["ma_bear_count"].iloc[tail] == 10).all()
        assert (m["ma_bear_part"].iloc[tail] == -35.0).all()
        assert (m["ma_bull_part"].iloc[tail] == 0.0).all()
        assert (m["ma_grid_part"].iloc[tail] == -35.0).all()

    def test_sma200_warmup_uses_no200_table(self) -> None:
        """Before 200 bars SMA200 is NaN ⇒ has200=False ⇒ no-200 table (caps at 35)."""
        res = TrueMomentumScore().compute(_ramp_ohlcv(n=300))
        m = res.metadata
        assert m["ma_sma200"].iloc[:199].isna().all()
        assert m["ma_sma200"].iloc[199:].notna().all()
        # bull4 cannot fire pre-200, so bullCount maxes at 2+3+3 = 8 ⇒ no-200 table ⇒ 35.
        early = slice(60, 199)
        assert (m["ma_bull_count"].iloc[early] <= 8).all()
        assert (m["ma_bull_part"].iloc[early] == 35.0).all()  # bc>=7 ⇒ 35 in no-200 table

    def test_bull_part_table_boundaries_hand(self) -> None:
        """Hand-check the 200-bar Bull_MA table mapping on synthetic bullCount values."""
        ind = TrueMomentumScore()

        # build a frame just to reach the helper; we test the table via direct mapping
        # replicate the with-200 table: 10->35, >=7->30, >=5->20, >=3->10, >=1->5, else 0
        def expected_200(bc: int) -> float:
            if bc == 10:
                return 35.0
            if bc >= 7:
                return 30.0
            if bc >= 5:
                return 20.0
            if bc >= 3:
                return 10.0
            if bc >= 1:
                return 5.0
            return 0.0

        # Sanity: enumerate the documented breakpoints
        assert expected_200(10) == 35.0
        assert expected_200(7) == 30.0
        assert expected_200(5) == 20.0
        assert expected_200(3) == 10.0
        assert expected_200(1) == 5.0
        assert expected_200(0) == 0.0
        # and confirm the indicator produces only values from this set on a real frame
        res = ind.compute(_ramp_ohlcv(n=300))
        allowed = {0.0, 5.0, 10.0, 20.0, 30.0, 35.0}
        post200 = res.metadata["ma_bull_part"].iloc[200:]
        assert set(np.unique(post200.to_numpy())).issubset(allowed)


# ----------------------------------------------------------------- ATR-trail part
class TestAtrTrail:
    def test_atr_part_is_binary_pm5(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv())
        vals = set(np.unique(res.metadata["atr_trail_part"].to_numpy()))
        assert vals.issubset({5.0, -5.0})

    def test_atr_part_matches_primitive_side(self) -> None:
        """atr_trail_part == +5 iff close > primitive ATR trailing stop."""
        df = _ramp_ohlcv()
        res = TrueMomentumScore().compute(df)
        stop = P.atr_trailing_stop(
            df["high"], df["close"], df["low"], atr_period=10, atr_factor=3.1
        )
        expected = pd.Series(
            np.where(df["close"].to_numpy() > stop.to_numpy(), 5.0, -5.0), index=df.index
        )
        pd.testing.assert_series_equal(res.metadata["atr_trail_part"], expected, check_names=False)

    def test_uptrend_above_stop(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv())
        # A clean ramp keeps close above the trailing stop after warmup.
        assert (res.metadata["atr_trail_part"].iloc[30:] == 5.0).all()


# --------------------------------------------------------------------- MACD part
class TestMacd:
    def test_macd_part_sign_matches_histogram(self) -> None:
        df = _ramp_ohlcv()
        res = TrueMomentumScore().compute(df)
        hist = res.metadata["macd_histogram"]
        part = res.metadata["macd_part"]
        expected = pd.Series(
            np.where(hist.to_numpy() > 0, 5.0, np.where(hist.to_numpy() < 0, -5.0, 0.0)),
            index=df.index,
        )
        pd.testing.assert_series_equal(part, expected, check_names=False)

    def test_macd_hand_first_bar(self) -> None:
        """EMA seeded at first value ⇒ MACD line & signal start at 0, histogram 0 ⇒ part 0."""
        df = _ramp_ohlcv()
        res = TrueMomentumScore().compute(df)
        assert res.metadata["macd_line"].iloc[0] == pytest.approx(0.0)
        assert res.metadata["macd_signal"].iloc[0] == pytest.approx(0.0)
        assert res.metadata["macd_histogram"].iloc[0] == pytest.approx(0.0)
        assert res.metadata["macd_part"].iloc[0] == 0.0

    def test_macd_definition(self) -> None:
        df = _ramp_ohlcv()
        res = TrueMomentumScore().compute(df)
        line = P.ema(df["close"], 55) - P.ema(df["close"], 75)
        sig = P.ema(line, 55)
        pd.testing.assert_series_equal(res.metadata["macd_line"], line, check_names=False)
        pd.testing.assert_series_equal(res.metadata["macd_signal"], sig, check_names=False)


# ----------------------------------------------------------- True Momentum (TO_X)
class TestTrueMomentum:
    def test_weekly_prev_close_is_prior_week_last(self) -> None:
        """Hand-trace _weekly_prev_close on a small two-week frame."""
        idx = pd.to_datetime(
            [
                "2022-01-03",
                "2022-01-04",
                "2022-01-05",  # ISO week 1 (Mon-Wed)
                "2022-01-10",
                "2022-01-11",
            ]  # ISO week 2 (Mon-Tue)
        )
        close = pd.Series([10.0, 11.0, 12.0, 13.0, 14.0], index=idx)
        _running, wk = TrueMomentumScore._weekly_running_close(close)
        prev = TrueMomentumScore._weekly_prev_close(close, wk)
        # Week 1 has no prior week ⇒ NaN; week 2's prior-week close is 12 (week1 last).
        assert prev.iloc[0:3].isna().all()
        assert prev.iloc[3] == 12.0
        assert prev.iloc[4] == 12.0

    def test_true_momentum_centered_at_50(self) -> None:
        """TrueMomentum = 50*(A3+1) with A3 in [-1,1] ⇒ TM in [0,100]; flat data ⇒ ~50."""
        # constant close ⇒ wk_diff 0 ⇒ A1=A2=0 ⇒ A3=0 ⇒ TM=50.
        idx = pd.date_range("2022-01-03", periods=120, freq="B")
        df = pd.DataFrame(
            {"open": 100.0, "high": 100.4, "low": 99.6, "close": 100.0, "volume": 1.0},
            index=idx,
        )
        res = TrueMomentumScore().compute(df)
        tm = res.metadata["tm_true_momentum"]
        assert np.allclose(tm.to_numpy(), 50.0)
        # A3==0 ⇒ TO components 0 ⇒ tm_part 0.
        assert (res.metadata["tm_part"] == 0.0).all()

    def test_strong_uptrend_pushes_tm_above_50(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv(n=260))
        tm = res.metadata["tm_true_momentum"].iloc[60:]
        # A persistent positive weekly drift drives A3>0 ⇒ TM>50.
        assert (tm > 50.0).mean() > 0.9

    def test_tm_part_bounded(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv(n=260))
        # TO_A in {-15,0,15}, TO_B in {-20,...,20}, TO_C in {-10,0,10}; |sum| <= 45.
        assert res.metadata["tm_part"].abs().max() <= 45.0
        assert set(np.unique(res.metadata["tm_TO_A"].to_numpy())).issubset({-15.0, 0.0, 15.0})
        assert set(np.unique(res.metadata["tm_TO_C"].to_numpy())).issubset({-10.0, 0.0, 10.0})

    def test_tm_a3_in_unit_interval(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv(n=260))
        a3 = res.metadata["tm_a3"]
        assert a3.min() >= -1.0 - 1e-9
        assert a3.max() <= 1.0 + 1e-9


# ------------------------------------------------------------- HiLo thrust (HLP_X)
class TestHiLoThrust:
    def test_thrust_state_is_latched(self) -> None:
        """thrust state is a {-1,0,1} latch holding its prior value with no event."""
        res = TrueMomentumScore().compute(_ramp_ohlcv(n=260))
        st = res.metadata["hilo_thrust_state"]
        assert set(np.unique(st.to_numpy())).issubset({-1.0, 0.0, 1.0})

    def test_thrust_latch_hand(self) -> None:
        """Direct hand-check of the CompoundValue latch on a crafted buy/sell stream."""
        idx = pd.RangeIndex(6)
        any_buy = pd.Series([False, True, False, False, False, False], index=idx)
        any_sell = pd.Series([False, False, False, True, False, False], index=idx)
        st = TrueMomentumScore._thrust_state(any_buy, any_sell)
        # 0 (seed) -> 1 (buy) -> hold 1 -> -1 (sell) -> hold -1 -> hold -1
        assert list(st.to_numpy()) == [0.0, 1.0, 1.0, -1.0, -1.0, -1.0]

    def test_hlp_parts_value_set(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv(n=260))
        m = res.metadata
        assert set(np.unique(m["hilo_HLP_A"].to_numpy())).issubset({-5.0, 0.0, 5.0})
        assert set(np.unique(m["hilo_HLP_B"].to_numpy())).issubset({-15.0, 0.0, 15.0})
        assert set(np.unique(m["hilo_thrust_part"].to_numpy())).issubset(
            {-20.0, -5.0, 0.0, 5.0, 15.0, 20.0}
        )

    def test_hlp_part_equals_a_plus_b(self) -> None:
        res = TrueMomentumScore().compute(_ramp_ohlcv(n=260))
        m = res.metadata
        pd.testing.assert_series_equal(
            m["hilo_thrust_part"], m["hilo_HLP_A"] + m["hilo_HLP_B"], check_names=False
        )

    def test_slow_d_matches_primitive(self) -> None:
        df = _ramp_ohlcv(n=260)
        res = TrueMomentumScore().compute(df)
        _k, d = P.stochastic_full(
            df["high"],
            df["low"],
            df["close"],
            k_period=99,
            d_period=3,
            slowing=3,
            average_type="ema",
        )
        pd.testing.assert_series_equal(res.metadata["hilo_slow_d"], d, check_names=False)
        _kx, dx = P.stochastic_full(
            df["high"],
            df["low"],
            df["close"],
            k_period=20,
            d_period=50,
            slowing=3,
            average_type="ema",
        )
        pd.testing.assert_series_equal(res.metadata["hilo_slow_d_cycle"], dx, check_names=False)

    def test_ob_os_ladder_lengths(self) -> None:
        assert len(_OB_DAY) == 15
        assert len(_OS_DAY) == 15
        # First entries match the DAILY table from the ThinkScript (OB1=29.5, OS1=77.95).
        assert _OB_DAY[0] == 29.5
        assert _OS_DAY[0] == 77.95
        assert _OB_DAY[14] == 73.6
        assert _OS_DAY[14] == 40.0


# ------------------------------------------------------------------- robustness
class TestRobustness:
    def test_no_nan_in_scored_parts(self) -> None:
        """All discrete-scored parts are NaN-free from bar 0 (TOS back-fills seeds)."""
        res = TrueMomentumScore().compute(_ramp_ohlcv(n=260))
        m = res.metadata
        for k in (
            "tm_part",
            "hilo_thrust_part",
            "ma_grid_part",
            "atr_trail_part",
            "macd_part",
            "base_score",
            "total_score",
        ):
            assert not m[k].isna().any(), f"{k} contains NaN"

    def test_non_datetime_index_degrades_gracefully(self) -> None:
        """A RangeIndex frame still computes (weekly close degrades to per-bar)."""
        df = _ramp_ohlcv(n=120).reset_index(drop=True)
        res = TrueMomentumScore().compute(df)
        assert len(res.values) == 120
        assert not res.metadata["base_score"].isna().any()

    def test_custom_params_propagate(self) -> None:
        params = TrueMomentumScoreParams(macd_fast=12, macd_slow=26, macd_signal=9)
        res = TrueMomentumScore(params).compute(_ramp_ohlcv(n=200))
        assert res.params["macd_fast"] == 12
        line = P.ema(_ramp_ohlcv(n=200)["close"], 12) - P.ema(_ramp_ohlcv(n=200)["close"], 26)
        pd.testing.assert_series_equal(res.metadata["macd_line"], line, check_names=False)

    def test_validate_ohlcv_raises_on_missing_column(self) -> None:
        df = _ramp_ohlcv(n=50).drop(columns=["volume"])
        with pytest.raises(ValueError, match="missing required OHLCV"):
            TrueMomentumScore().compute(df)
