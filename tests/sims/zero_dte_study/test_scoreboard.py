"""Hermetic tests for the visual-package regime binner + indicator scoreboard.

Pins: the intra-hold I:SPX MFE/MAE/reach10 excursion math; the pre-declared regime
bins (vol tercile cuts, trend stack, causal prior-close shift, event assignment); the
scoreboard per-cell aggregation (hit_rate, reach10_pct, MFE/MAE percentiles, delta-1,
INSUFFICIENT flag) and the regime selectors (ALL + vol + vol x trend).
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from optionsr.sims.zero_dte_study.confluence import _hold_excursion
from optionsr.sims.zero_dte_study.regime import (
    build_regime_model,
    daily_from_intraday,
    realized_vol_5d,
    trend_bin,
    vol_bin,
    vol_tercile_cuts,
)
from optionsr.sims.zero_dte_study.scoreboard import (
    MIN_N,
    SQUEEZE_DAILY,
    _agg_cell,
    _daily_squeeze,
    aggregate,
    attach_regime,
    scoreboard_passers,
)

# --- engine intra-hold excursion (pre-reg-engine extension) ------------------


class TestHoldExcursion:
    def test_long_mfe_mae_reach10(self):
        hi = np.array([100.0, 105.0, 103.0, 110.0])
        lo = np.array([99.0, 98.0, 101.0, 95.0])
        mfe, mae, reach10 = _hold_excursion(hi, lo, i=0, ts=3, entry=100.0, is_long=True)
        assert mfe == 10.0  # max high over bars 1..3 (110) - entry (100)
        assert mae == -5.0  # min low over bars 1..3 (95) - entry (100)
        assert reach10 is True

    def test_short_flips_favorable(self):
        hi = np.array([100.0, 105.0, 103.0, 110.0])
        lo = np.array([99.0, 98.0, 101.0, 95.0])
        mfe, mae, reach10 = _hold_excursion(hi, lo, i=0, ts=3, entry=100.0, is_long=False)
        assert mfe == 5.0  # short favorable = entry(100) - min low(95)
        assert mae == -10.0  # short adverse = entry(100) - max high(110)
        assert reach10 is False  # 5 < 10

    def test_empty_window_is_zero(self):
        hi = np.array([100.0, 101.0])
        assert _hold_excursion(hi, hi - 1, i=1, ts=1, entry=100.0, is_long=True) == (
            0.0,
            0.0,
            False,
        )


# --- regime binner -----------------------------------------------------------


def _daily(dates: list[str], closes: list[float]) -> pd.DataFrame:
    return pd.DataFrame({"date": [dt.date.fromisoformat(d) for d in dates], "close": closes})


class TestRegime:
    def test_daily_from_intraday_collapses_sessions(self):
        ts = pd.to_datetime(["2025-01-06 14:30", "2025-01-06 20:55", "2025-01-07 14:30"], utc=True)
        df = pd.DataFrame(
            {
                "timestamp": ts,
                "open": [1.0, 2, 3],
                "high": [9, 8, 7],
                "low": [0.5, 0.4, 0.3],
                "close": [4.0, 5, 6],
                "volume": [1, 1, 1],
            }
        )
        daily = daily_from_intraday(df)
        assert len(daily) == 2
        d0 = daily.iloc[0]
        assert d0["open"] == 1.0 and d0["close"] == 5.0 and d0["high"] == 9.0 and d0["low"] == 0.4

    def test_realized_vol_matches_formula(self):
        closes = pd.Series(np.exp(np.cumsum([0.0, 0.01, -0.01, 0.02, -0.02, 0.015])))
        rv = realized_vol_5d(closes)
        assert np.isnan(rv.iloc[4])  # warmup (needs 5 log returns)
        lr = np.log(closes / closes.shift(1)).to_numpy()[1:6]
        # approx, not exact: pandas rolling-std vs np.std can differ by a few ULPs across
        # pandas versions (the formula/convention is what is pinned).
        assert rv.iloc[5] == pytest.approx(np.std(lr, ddof=0) * np.sqrt(252))

    def test_vol_bin_and_trend_bin(self):
        rv = pd.Series([0.1, 0.2, 0.3, 0.4, 0.5, 0.6])
        lo, hi = vol_tercile_cuts(rv)
        assert vol_bin(0.1, lo, hi) == "LOW"
        assert vol_bin(0.35, lo, hi) == "MID"
        assert vol_bin(0.6, lo, hi) == "HIGH"
        assert vol_bin(float("nan"), lo, hi) == ""
        assert trend_bin(105, 102, 100) == "UP"
        assert trend_bin(95, 98, 100) == "DOWN"
        assert trend_bin(101, 100, 102) == "FLAT"

    def test_regime_model_is_causal_prior_close(self):
        # 60 rising days then assign — the session regime is the PRIOR close's regime.
        dates = [f"2024-{m:02d}-{d:02d}" for m in (1, 2, 3) for d in range(1, 21)]
        closes = list(100 + np.arange(60, dtype=float))
        model = build_regime_model(_daily(dates, closes))
        sess = model.sessions
        # session t inherits as-of-close regime of t-1 (shifted): row 30's trend_bin
        # equals the trend computed at close of row 29.
        from optionsr.indicators.tos._primitives import sma
        from optionsr.sims.zero_dte_study.regime import trend_bin as tb

        c = _daily(dates, closes)["close"]
        s20, s50 = sma(c, 20), sma(c, 50)
        expect_29 = tb(c.iloc[29], s20.iloc[29], s50.iloc[29])
        assert sess["trend_bin"].iloc[30] == expect_29
        # event assignment maps entry date -> that session's bins
        ev_dates = np.array([dt.date.fromisoformat(dates[30])])
        got = model.assign(ev_dates)
        assert got["trend_bin"].iloc[0] == sess["trend_bin"].iloc[30]


# --- scoreboard --------------------------------------------------------------


def test_daily_squeeze_variant_named():
    idx = pd.date_range("2025-01-06 14:30", periods=120, freq="5min", tz="UTC")
    c = 400 + np.cumsum(np.random.default_rng(0).normal(0, 0.3, 120))
    df = pd.DataFrame(
        {
            "open": c,
            "high": c + 0.3,
            "low": c - 0.3,
            "close": c,
            "volume": np.random.default_rng(1).integers(1000, 9000, 120).astype(float),
        },
        index=idx,
    )
    sig = _daily_squeeze(df)
    assert sig.name == SQUEEZE_DAILY
    assert len(sig.edge) == 120


def test_scoreboard_passers_grid():
    p = scoreboard_passers(("A", "B"))
    # 2 indicators x 3 frames x 2 dir x 4 windows x 5 holds
    assert len(p) == 2 * 3 * 2 * 4 * 5
    assert set(p["family"]) == {"I"}


def _events(n: int, *, vol_bin_val: str, exits_up: bool, mfe: float) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "indicator": ["X@5m"] * n,
            "frame": ["5m"] * n,
            "direction": ["long"] * n,
            "window": ["OPEN"] * n,
            "hold_min": [5] * n,
            "expiry": [dt.date(2025, 1, 6)] * n,
            "is_long": [True] * n,
            "entry_spot": [5000.0] * n,
            "exit_spot": [5001.0 if exits_up else 4999.0] * n,
            "spy_entry": [500.0] * n,
            "spy_exit": [500.1 if exits_up else 499.9] * n,
            "mfe": [mfe] * n,
            "mae": [-3.0] * n,
            "reach10": [mfe >= 10.0] * n,
            "vol_bin": [vol_bin_val] * n,
            "trend_bin": ["UP"] * n,
        }
    )


class TestScoreboardAgg:
    def test_agg_cell_metrics_and_sufficiency(self):
        ev = _events(40, vol_bin_val="LOW", exits_up=True, mfe=12.0)
        ev["dir_ret_ispx"] = 1.0  # all favorable
        ev["d1_net"] = 0.0001
        a = _agg_cell(ev)
        assert a["n_events"] == 40 and a["sufficient"] is True  # _agg_cell returns Python bool
        assert a["hit_rate"] == 1.0 and a["reach10_pct"] == 1.0
        assert a["mfe_median"] == 12.0 and a["mae_p25"] == -3.0
        small = _agg_cell(ev.head(10))
        assert small["n_events"] == 10 and small["sufficient"] is False  # < MIN_N

    def test_attach_regime_derives_metrics(self):
        ev = _events(2, vol_bin_val="LOW", exits_up=True, mfe=5.0).drop(
            columns=["vol_bin", "trend_bin"]
        )

        # mimic a real regime model that maps the date -> (LOW, UP)
        class _M:
            def assign(self, dates):
                return pd.DataFrame(
                    {"vol_bin": ["LOW"] * len(dates), "trend_bin": ["UP"] * len(dates)}
                )

        out = attach_regime(ev, _M())
        assert (out["vol_bin"] == "LOW").all()
        # long, exit_spot>entry_spot -> dir_ret_ispx > 0 ; d1_net = (.1/500) - .02/500
        assert out["dir_ret_ispx"].iloc[0] == 1.0
        assert out["d1_net"].iloc[0] == pytest.approx((500.1 - 500.0) / 500.0 - 0.02 / 500.0)

    def test_aggregate_emits_all_vol_and_voltrend_selectors(self):
        ev = pd.concat(
            [
                _events(35, vol_bin_val="LOW", exits_up=True, mfe=12.0),
                _events(20, vol_bin_val="HIGH", exits_up=False, mfe=2.0),
            ],
            ignore_index=True,
        )
        ev["dir_ret_ispx"] = np.where(ev["exit_spot"] > ev["entry_spot"], 1.0, -1.0)
        ev["d1_net"] = 0.0001
        out = aggregate(ev)
        sel = set(zip(out["vol_bin"], out["trend_bin"], strict=True))
        assert ("ALL", "ALL") in sel  # unconditioned row
        assert ("LOW", "ALL") in sel and ("HIGH", "ALL") in sel  # vol primary
        assert ("LOW", "UP") in sel  # vol x trend secondary
        all_row = out[(out["vol_bin"] == "ALL") & (out["trend_bin"] == "ALL")].iloc[0]
        assert all_row["n_events"] == 55
        low_row = out[(out["vol_bin"] == "LOW") & (out["trend_bin"] == "ALL")].iloc[0]
        assert low_row["n_events"] == 35 and bool(low_row["sufficient"])  # numpy.bool_ in frame
        high_row = out[(out["vol_bin"] == "HIGH") & (out["trend_bin"] == "ALL")].iloc[0]
        assert not bool(high_row["sufficient"])  # 20 < MIN_N
        assert MIN_N == 30
