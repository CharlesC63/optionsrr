"""Golden-vector tests for HOLB / LOHB V2 (clean-room TOS translation).

Each sub-part is exercised with hand-computed expectations on a small synthetic
OHLCV frame, plus shape/dtype/warmup/NaN structural invariants.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos.holb_lohb import HolbLohb, HolbLohbParams


# ---------------------------------------------------------------------------
# Hand-traced fixture (lookback=21 -> every bar's Lowest/Highest sees all prior
# bars, i.e. a cumulative min/max). Trace done by hand in the module docstring.
#
#  t | low  high  close   lowest  low_bar  HOLB  c>HOLB  c_above  buy
#  0 | 10   12    11      10      T        12    -        0       F
#  1 | 8    11    9       8       T        11    -        0       F
#  2 | 9    13    12      8       F        11    T        1       T
#  3 | 9.5  14    13      8       F        11    T        2       F
#  4 | 10   15    14.5    8       F        11    T        3       F
#  5 | 11   16    15      8       F        11    T        4       F
#
#  t | high highest  high_bar  LOHB  c<LOHB  c_below  sell
#  0 | 12   12       T         10    -       0        F
#  1 | 11   12       F         10    T(9<10) 1        T
#  2 | 13   13       T         9     -       0        F
#  3 | 14   14       T         9.5   -       0        F
#  4 | 15   15       T         10    -       0        F
#  5 | 16   16       T         11    -       0        F
# ---------------------------------------------------------------------------
@pytest.fixture
def golden_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "open": [11.0, 9.0, 11.0, 12.0, 13.0, 14.0],
            "high": [12.0, 11.0, 13.0, 14.0, 15.0, 16.0],
            "low": [10.0, 8.0, 9.0, 9.5, 10.0, 11.0],
            "close": [11.0, 9.0, 12.0, 13.0, 14.5, 15.0],
            "volume": [100, 100, 100, 100, 100, 100],
        }
    )


@pytest.fixture
def golden_result(golden_df):
    return HolbLohb().compute(golden_df)


def test_name_and_params(golden_result):
    assert golden_result.name == "HOLB LOHB V2"
    assert golden_result.params == {"lookback": 21, "show_price_channel": True}


def test_default_params_are_canonical_daily():
    p = HolbLohbParams()
    assert p.lookback == 21
    assert p.show_price_channel is True


def test_all_subparts_present(golden_result):
    expected = {
        "highest_21",
        "lowest_21",
        "holb",
        "lohb",
        "low_bar",
        "high_bar",
        "closed_above_holb",
        "closed_below_lohb",
        "buy_signal",
        "sell_signal",
        "signal",
        "channel_high",
        "channel_low",
        "channel_mid",
    }
    assert set(golden_result.metadata) == expected


def test_shapes_and_index(golden_result, golden_df):
    for key, series in golden_result.metadata.items():
        assert isinstance(series, pd.Series), key
        assert len(series) == len(golden_df), key
        assert series.index.equals(golden_df.index), key
    assert len(golden_result.values) == len(golden_df)


# --- sub-part: highest_21 / lowest_21 (trailing extremes) ------------------
def test_highest_lowest_21(golden_result):
    highest = golden_result.metadata["highest_21"]
    lowest = golden_result.metadata["lowest_21"]
    # Cumulative max of high / min of low when lookback exceeds bar count.
    assert highest.tolist() == [12.0, 12.0, 13.0, 14.0, 15.0, 16.0]
    assert lowest.tolist() == [10.0, 8.0, 8.0, 8.0, 8.0, 8.0]


# --- sub-part: low_bar / high_bar flags ------------------------------------
def test_low_bar_high_bar_flags(golden_result):
    low_bar = golden_result.metadata["low_bar"]
    high_bar = golden_result.metadata["high_bar"]
    # low makes a new trailing low at t0 and t1 only
    assert low_bar.tolist() == [1, 1, 0, 0, 0, 0]
    assert high_bar.tolist() == [1, 0, 1, 1, 1, 1]
    assert low_bar.dtype == np.int64
    assert high_bar.dtype == np.int64


# --- sub-part: HOLB (high of last low bar, recursive carry) ----------------
def test_holb_recursion(golden_result):
    holb = golden_result.metadata["holb"]
    # latch high on low bar (t0=12, t1=11), then carry 11 forward
    assert holb.tolist() == [12.0, 11.0, 11.0, 11.0, 11.0, 11.0]


# --- sub-part: LOHB (low of last high bar, recursive carry) ----------------
def test_lohb_recursion(golden_result):
    lohb = golden_result.metadata["lohb"]
    # latch low on high bar; carry between high bars
    assert lohb.tolist() == [10.0, 10.0, 9.0, 9.5, 10.0, 11.0]


# --- sub-part: closed_above_holb / closed_below_lohb counters --------------
def test_closed_above_counter(golden_result):
    above = golden_result.metadata["closed_above_holb"]
    assert above.tolist() == [0.0, 0.0, 1.0, 2.0, 3.0, 4.0]


def test_closed_below_counter(golden_result):
    below = golden_result.metadata["closed_below_lohb"]
    assert below.tolist() == [0.0, 1.0, 0.0, 0.0, 0.0, 0.0]


# --- sub-part: buy_signal / sell_signal ------------------------------------
def test_buy_signal(golden_result):
    buy = golden_result.metadata["buy_signal"]
    # buy fires first time counter steps 0 -> 1 (t2)
    assert buy.tolist() == [False, False, True, False, False, False]
    assert buy.dtype == bool


def test_sell_signal(golden_result):
    sell = golden_result.metadata["sell_signal"]
    # sell fires first close below LOHB after a high bar (t1)
    assert sell.tolist() == [False, True, False, False, False, False]
    assert sell.dtype == bool


# --- sub-part: signal {-1,0,1} ---------------------------------------------
def test_signal_tristate(golden_result):
    signal = golden_result.metadata["signal"]
    assert signal.tolist() == [0, -1, 1, 0, 0, 0]
    assert signal.dtype == np.int64
    assert set(signal.unique()).issubset({-1, 0, 1})
    # primary values mirror the signal sub-part
    assert golden_result.values.tolist() == signal.tolist()


# --- sub-part: price channel ----------------------------------------------
def test_channel_high_low(golden_result):
    ch_high = golden_result.metadata["channel_high"]
    ch_low = golden_result.metadata["channel_low"]
    # channelHigh = Highest(high, lookback); channelLow = Lowest(low, lookback)
    assert ch_high.tolist() == [12.0, 12.0, 13.0, 14.0, 15.0, 16.0]
    assert ch_low.tolist() == [10.0, 8.0, 8.0, 8.0, 8.0, 8.0]


def test_channel_mid_is_ema(golden_result, golden_df):
    ch_mid = golden_result.metadata["channel_mid"]
    # channelMid = ExpAverage(close, lookback): seeded EMA, defined from bar 0.
    expected = golden_df["close"].ewm(span=21, adjust=False, min_periods=1).mean()
    pd.testing.assert_series_equal(
        ch_mid.reset_index(drop=True),
        expected.reset_index(drop=True),
        check_names=False,
    )
    assert not ch_mid.isna().any()


def test_channel_disabled_is_nan(golden_df):
    res = HolbLohb(HolbLohbParams(show_price_channel=False)).compute(golden_df)
    for key in ("channel_high", "channel_low", "channel_mid"):
        assert res.metadata[key].isna().all(), key
    # the swing logic still computes regardless of the channel toggle
    assert res.metadata["signal"].tolist() == [0, -1, 1, 0, 0, 0]


# --- structural / causal invariants ----------------------------------------
def test_buy_requires_close_above_latched_holb():
    # Build a case where no bar ever closes above HOLB -> no buy at all.
    df = pd.DataFrame(
        {
            "open": [10.0, 9.0, 8.0, 7.0],
            "high": [10.0, 9.0, 8.0, 7.0],
            "low": [9.0, 8.0, 7.0, 6.0],
            "close": [9.5, 8.5, 7.5, 6.5],  # always below the latched HOLB
            "volume": [1, 1, 1, 1],
        }
    )
    res = HolbLohb().compute(df)
    assert not res.metadata["buy_signal"].any()
    assert (res.metadata["closed_above_holb"] == 0.0).all()


def test_causality_prefix_invariance():
    # Value at bar t must depend only on bars 0..t: truncating the tail must
    # not change earlier outputs (no forward indexing / look-ahead).
    rng = np.random.default_rng(7)
    n = 60
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    high = close + rng.uniform(0.1, 1.0, n)
    low = close - rng.uniform(0.1, 1.0, n)
    df = pd.DataFrame(
        {
            "open": close,
            "high": high,
            "low": low,
            "close": close,
            "volume": np.full(n, 1000),
        }
    )
    full = HolbLohb().compute(df)
    cut = 40
    trunc = HolbLohb().compute(df.iloc[:cut])
    for key in (
        "holb",
        "lohb",
        "closed_above_holb",
        "closed_below_lohb",
        "signal",
        "highest_21",
        "lowest_21",
    ):
        a = full.metadata[key].iloc[:cut].reset_index(drop=True)
        b = trunc.metadata[key].reset_index(drop=True)
        pd.testing.assert_series_equal(a, b, check_names=False, check_dtype=False)


def test_warmup_first_bar_is_always_a_swing_bar(golden_result):
    # Bar 0 is simultaneously the trailing low and trailing high, so HOLB/LOHB
    # are defined from the first bar (no NaN warmup) and counters start at 0.
    assert golden_result.metadata["holb"].iloc[0] == 12.0
    assert golden_result.metadata["lohb"].iloc[0] == 10.0
    assert golden_result.metadata["closed_above_holb"].iloc[0] == 0.0
    assert golden_result.metadata["closed_below_lohb"].iloc[0] == 0.0
    assert not golden_result.metadata["holb"].isna().any()
    assert not golden_result.metadata["lohb"].isna().any()


def test_validate_ohlcv_missing_column():
    df = pd.DataFrame({"high": [1.0], "low": [1.0], "close": [1.0], "volume": [1]})
    with pytest.raises(ValueError):
        HolbLohb().compute(df)


def test_lookback_window_truncates_extremes():
    # With lookback=2 the trailing low only sees the last 2 bars: a new low bar
    # re-latches HOLB even though an earlier bar was globally lower.
    df = pd.DataFrame(
        {
            "open": [10.0, 5.0, 6.0, 7.0],
            "high": [10.0, 8.0, 9.0, 10.0],
            "low": [9.0, 4.0, 6.0, 7.0],
            "close": [9.5, 5.0, 8.5, 9.5],
            "volume": [1, 1, 1, 1],
        }
    )
    res = HolbLohb(HolbLohbParams(lookback=2)).compute(df)
    lowest = res.metadata["lowest_21"]
    # rolling(2) min of low: [9, 4, 4, 6]
    assert lowest.tolist() == [9.0, 4.0, 4.0, 6.0]
    low_bar = res.metadata["low_bar"]
    # low_bar where low == rolling-2 min: t0 (9==9), t1 (4==4); t2 (6!=4) F; t3 (7!=6) F
    assert low_bar.tolist() == [1, 1, 0, 0]
