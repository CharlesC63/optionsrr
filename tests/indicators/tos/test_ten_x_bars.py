"""Golden-vector tests for the clean-room 10x Bar indicator.

Every sub-part is exercised: shape/dtype, a hand-checked value or structural
invariant, and NaN/warmup handling. Reference logic (ORIGINALS §6)::

    long  = DIp > DIm and ADX > ADXThreshold
    short = DIm > DIp and ADX > ADXThreshold
    color/scan = +1 long / 0 neutral / -1 short
    aVol = SMA(volume, 20);  pVol = 100*(volume - aVol[1])/aVol[1]
    pDot = pVol >= 50
    volumeStrength = hl2 on (pDot and directional), else NaN
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.tos import _primitives as P
from optionsr.indicators.tos.ten_x_bars import TenXBars, TenXBarsParams

SUBPARTS = (
    "adx",
    "plus_di",
    "minus_di",
    "volume_avg",
    "volume_pct",
    "volume_strength",
    "color",
    "signal",
    "long",
    "short",
    "pdot",
)


def _frame(high, low, close, volume) -> pd.DataFrame:
    n = len(close)
    return pd.DataFrame(
        {
            "open": np.asarray(close, dtype=float),
            "high": np.asarray(high, dtype=float),
            "low": np.asarray(low, dtype=float),
            "close": np.asarray(close, dtype=float),
            "volume": np.asarray(volume, dtype=float),
        },
        index=pd.RangeIndex(n),
    )


def _uptrend_frame(n: int = 120, vol: float = 1000.0) -> pd.DataFrame:
    close = np.linspace(10.0, 40.0, n)
    high = close + 0.5
    low = close - 0.5
    volume = np.full(n, vol)
    return _frame(high, low, close, volume)


def _downtrend_frame(n: int = 120, vol: float = 1000.0) -> pd.DataFrame:
    close = np.linspace(40.0, 10.0, n)
    high = close + 0.5
    low = close - 0.5
    volume = np.full(n, vol)
    return _frame(high, low, close, volume)


# --- contract / structure ----------------------------------------------------


def test_returns_indicator_result_with_all_subparts():
    res = TenXBars().compute(_uptrend_frame())
    assert isinstance(res, IndicatorResult)
    assert res.name == "10x Bar"
    for key in SUBPARTS:
        assert key in res.metadata, f"missing sub-part {key}"
        s = res.metadata[key]
        assert isinstance(s, pd.Series), f"{key} is not a Series"
        assert len(s) == len(res.values)
        assert s.index.equals(res.values.index)
        assert np.issubdtype(s.to_numpy().dtype, np.number), f"{key} not numeric"


def test_values_is_color_and_equals_signal_and_scan():
    res = TenXBars().compute(_uptrend_frame())
    pd.testing.assert_series_equal(res.values, res.metadata["color"], check_names=False)
    pd.testing.assert_series_equal(res.metadata["color"], res.metadata["signal"], check_names=False)
    # color is the {-1, 0, +1} alphabet only.
    assert set(np.unique(res.values.to_numpy())).issubset({-1.0, 0.0, 1.0})


def test_params_recorded():
    res = TenXBars().compute(_uptrend_frame())
    assert res.params["dmi_length"] == 14
    assert res.params["adx_threshold"] == 20.0
    assert res.params["volume_averaging_length"] == 20
    assert res.params["volume_percent_threshold"] == 50.0
    assert res.params["show_volume_strength_on_yellow"] is False


# --- DMI / ADX sub-parts match the primitives exactly ------------------------


def test_dmi_subparts_match_primitives():
    df = _uptrend_frame()
    res = TenXBars().compute(df)
    np.testing.assert_allclose(
        res.metadata["adx"].to_numpy(),
        P.adx(df["high"], df["close"], df["low"], 14).to_numpy(),
    )
    np.testing.assert_allclose(
        res.metadata["plus_di"].to_numpy(),
        P.plus_di(df["high"], df["close"], df["low"], 14).to_numpy(),
    )
    np.testing.assert_allclose(
        res.metadata["minus_di"].to_numpy(),
        P.minus_di(df["high"], df["close"], df["low"], 14).to_numpy(),
    )


# --- color / long / short directional logic ----------------------------------


def test_uptrend_is_green_long():
    res = TenXBars().compute(_uptrend_frame())
    # Late in a clean uptrend: DI+ > DI-, ADX well above 20 -> green / +1.
    assert res.values.iloc[-1] == 1.0
    assert res.metadata["long"].iloc[-1] == 1.0
    assert res.metadata["short"].iloc[-1] == 0.0
    # color must equal long minus short bar-by-bar.
    expected = res.metadata["long"] - res.metadata["short"]
    pd.testing.assert_series_equal(res.values, expected, check_names=False)


def test_downtrend_is_red_short():
    res = TenXBars().compute(_downtrend_frame())
    assert res.values.iloc[-1] == -1.0
    assert res.metadata["short"].iloc[-1] == 1.0
    assert res.metadata["long"].iloc[-1] == 0.0


def test_warmup_is_neutral_zero_not_nan():
    # Bar 0 has NaN/zero DMI; the color must be neutral 0, never NaN.
    res = TenXBars().compute(_uptrend_frame())
    assert res.values.iloc[0] == 0.0
    assert not res.values.isna().any()
    assert res.metadata["long"].iloc[0] == 0.0
    assert res.metadata["short"].iloc[0] == 0.0


def test_long_and_short_are_mutually_exclusive():
    df = pd.concat([_uptrend_frame(60), _downtrend_frame(60)], ignore_index=True)
    df.index = pd.RangeIndex(len(df))
    res = TenXBars().compute(df)
    both = (res.metadata["long"] > 0) & (res.metadata["short"] > 0)
    assert not both.any()


def test_adx_threshold_gates_color():
    # With an impossibly high ADX threshold, no bar can be directional.
    df = _uptrend_frame()
    res = TenXBars(TenXBarsParams(adx_threshold=999.0)).compute(df)
    assert (res.values == 0.0).all()
    assert (res.metadata["long"] == 0.0).all()
    assert (res.metadata["short"] == 0.0).all()


# --- volume_avg / volume_pct -------------------------------------------------


def test_volume_avg_is_sma_with_warmup_nan():
    df = _uptrend_frame(n=30, vol=1000.0)
    res = TenXBars().compute(df)
    vavg = res.metadata["volume_avg"]
    # SMA(20): NaN for the first 19 bars, then equals the constant volume.
    assert vavg.iloc[:19].isna().all()
    assert vavg.iloc[19] == pytest.approx(1000.0)


def test_volume_pct_hand_computed():
    # Constant volume except a spike on the last bar so aVol[1] is well defined.
    n = 25
    close = np.linspace(10.0, 40.0, n)
    high = close + 0.5
    low = close - 0.5
    volume = np.full(n, 1000.0)
    volume[-1] = 1800.0  # last-bar spike
    df = _frame(high, low, close, volume)
    res = TenXBars().compute(df)
    vpct = res.metadata["volume_pct"]
    # aVol[1] at the last bar = SMA over bars [-21..-2] (all 1000) = 1000.
    # pVol = 100*(1800 - 1000)/1000 = 80.
    assert vpct.iloc[-1] == pytest.approx(80.0)
    # On a constant-volume bar (e.g. bar 21): volume == aVol[1] == 1000 -> 0%.
    assert vpct.iloc[21] == pytest.approx(0.0)


def test_volume_pct_warmup_nan():
    # aVol[1] needs 20 averaged bars + a 1-bar lag -> defined from bar 20 on.
    res = TenXBars().compute(_uptrend_frame(n=30))
    vpct = res.metadata["volume_pct"]
    assert vpct.iloc[:20].isna().all()
    assert np.isfinite(vpct.iloc[20])


# --- pdot gate + volume_strength ---------------------------------------------


def test_pdot_fires_only_when_pct_at_or_above_threshold():
    n = 26
    close = np.linspace(10.0, 40.0, n)
    high = close + 0.5
    low = close - 0.5
    volume = np.full(n, 1000.0)
    volume[-1] = 1600.0  # +60% vs prior avg -> pDot true (>=50)
    volume[-2] = 1400.0  # +40% vs prior avg -> pDot false (<50)
    df = _frame(high, low, close, volume)
    res = TenXBars().compute(df)
    assert res.metadata["pdot"].iloc[-1] == 1.0
    assert res.metadata["pdot"].iloc[-2] == 0.0


def test_volume_strength_is_hl2_on_directional_spike_else_nan():
    n = 26
    close = np.linspace(10.0, 40.0, n)  # clean uptrend -> directional (long)
    high = close + 0.5
    low = close - 0.5
    volume = np.full(n, 1000.0)
    volume[-1] = 1600.0  # +60% spike on a long bar
    df = _frame(high, low, close, volume)
    res = TenXBars().compute(df)
    vs = res.metadata["volume_strength"]
    # Last bar: pDot true AND long -> hl2 = (high+low)/2 = close.
    expected_hl2 = (high[-1] + low[-1]) / 2.0
    assert vs.iloc[-1] == pytest.approx(expected_hl2)
    # No other bar has a >=50% spike -> all NaN before the last bar.
    assert vs.iloc[:-1].isna().all()


def test_volume_strength_nan_on_spike_without_direction():
    # A volume spike on a NEUTRAL bar must not paint (default flag = No).
    n = 26
    close = np.full(n, 25.0)  # flat -> ADX collapses -> neutral
    high = close + 0.5
    low = close - 0.5
    volume = np.full(n, 1000.0)
    volume[-1] = 5000.0  # huge spike
    df = _frame(high, low, close, volume)
    res = TenXBars().compute(df)
    assert res.values.iloc[-1] == 0.0  # neutral bar
    assert res.metadata["pdot"].iloc[-1] == 1.0  # gate is open...
    assert np.isnan(res.metadata["volume_strength"].iloc[-1])  # ...but not painted


def test_show_volume_strength_on_yellow_paints_neutral_bars():
    n = 26
    close = np.full(n, 25.0)  # flat -> neutral bars
    high = close + 0.5
    low = close - 0.5
    volume = np.full(n, 1000.0)
    volume[-1] = 5000.0
    df = _frame(high, low, close, volume)
    res = TenXBars(TenXBarsParams(show_volume_strength_on_yellow=True)).compute(df)
    assert res.values.iloc[-1] == 0.0  # still neutral
    # With the flag on, the gate reduces to pDot alone -> painted.
    assert res.metadata["volume_strength"].iloc[-1] == pytest.approx(25.0)


# --- causality / no look-ahead -----------------------------------------------


def test_causal_prefix_stability():
    # Value at bar t must not change when future bars are appended/truncated.
    df = _uptrend_frame(n=120)
    full = TenXBars().compute(df)
    cut = 80
    trunc = TenXBars().compute(df.iloc[:cut])
    for key in ("adx", "plus_di", "minus_di", "volume_avg", "volume_pct", "color"):
        a = full.metadata[key].iloc[:cut].to_numpy()
        b = trunc.metadata[key].to_numpy()
        np.testing.assert_allclose(a, b, equal_nan=True, err_msg=f"non-causal {key}")
