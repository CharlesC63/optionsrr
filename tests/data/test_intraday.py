"""Tests for the intraday loader (PR-0DTE-Data-Foundation, Task 2).

Hermetic — no network. Exercises the fail-loud guards (duplicate rejection, the
index-SPX refusal, ET-based RTH classification + session-gap detection) and the
loudly-flagged SPY->SPX proxy.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.data import intraday as I


def _spy_day(date: str, res_min: int = 15) -> pd.DataFrame:
    """One ET trading day of 04:00-20:00 bars (UW-style extended hours)."""
    start = pd.Timestamp(f"{date} 04:00", tz="America/New_York")
    end = pd.Timestamp(f"{date} 20:00", tz="America/New_York")
    ts = pd.date_range(start, end, freq=f"{res_min}min", inclusive="left").tz_convert("UTC")
    n = len(ts)
    rng = np.random.default_rng(1)
    px = 500 + np.cumsum(rng.normal(0, 0.2, n))
    return pd.DataFrame(
        {
            "timestamp": ts,
            "open": px,
            "high": px + 0.5,
            "low": px - 0.5,
            "close": px,
            "volume": 1000.0,
            "market": "regular",  # UW labels everything regular -> must not be trusted
        }
    )


def test_rth_classification_is_et_time_based():
    df = _spy_day("2026-06-01", 15)
    rep = I.integrity_report(df, "SPY", "15m")
    # 09:30-16:00 ET at 15m = 26 bars; the rest (04:00-09:30, 16:00-20:00) are nonRTH.
    assert rep.n_rth_bars == 26
    assert rep.n_nonrth_bars == len(df) - 26
    assert rep.n_duplicates == 0


def test_write_dedups_and_load_filters_rth(tmp_path):
    df1 = _spy_day("2026-06-01", 15)
    df2 = _spy_day("2026-06-02", 15)
    I.write_intraday(df1, "SPY", "15m", cache_dir=tmp_path)
    I.write_intraday(pd.concat([df1, df2]), "SPY", "15m", cache_dir=tmp_path)  # overlap
    full = pd.read_parquet(tmp_path / "SPY" / "15m.parquet")
    assert full["timestamp"].duplicated().sum() == 0  # append-only dedup
    rth = I.load_intraday("SPY", "15m", cache_dir=tmp_path)
    et = pd.to_datetime(rth["timestamp"], utc=True).dt.tz_convert("America/New_York")
    assert (et.dt.hour >= 9).all() and (et.dt.hour < 16).all()
    assert len(rth) == 52  # two trading days x 26 RTH bars


def test_session_gap_detection(tmp_path):
    # 2026-06-01 (Mon) and 2026-06-03 (Wed) present; 2026-06-02 (Tue) missing.
    df = pd.concat([_spy_day("2026-06-01", 15), _spy_day("2026-06-03", 15)])
    rep = I.integrity_report(df, "SPY", "15m")
    assert "2026-06-02" in rep.missing_sessions


def test_load_index_spx_raises(tmp_path):
    with pytest.raises(I.IntradayUnavailableError, match="not available"):
        I.load_intraday("SPX", "15m", cache_dir=tmp_path)


def test_corrupt_cache_with_dups_raises(tmp_path):
    df = _spy_day("2026-06-01", 15)
    dup = pd.concat([df, df.iloc[[0]]])  # inject a duplicate timestamp
    path = tmp_path / "SPY" / "15m.parquet"
    path.parent.mkdir(parents=True)
    dup.to_parquet(path, index=False)  # bypass write_intraday's dedup
    with pytest.raises(ValueError, match="corrupt"):
        I.load_intraday("SPY", "15m", cache_dir=tmp_path)


def test_spx_proxy_is_flagged_and_scaled(tmp_path):
    I.write_intraday(_spy_day("2026-06-01", 15), "SPY", "15m", cache_dir=tmp_path)
    spy = I.load_intraday("SPY", "15m", cache_dir=tmp_path)
    px = I.load_spx_proxy_intraday("15m", cache_dir=tmp_path, ratio=10.0)
    assert px["is_proxy"].all()
    assert (px["proxy_source"] == "SPYx10").all()
    np.testing.assert_allclose(px["close"].to_numpy(), spy["close"].to_numpy() * 10.0)
