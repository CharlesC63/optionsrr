"""Golden-vector tests for the causal Swing Levels rebuild.

The synthetic OHLCV frame below is hand-computed with ``look_forward = 2`` and
``look_backward = 2`` so every pivot, its confirmation bar, and the resulting
latched levels can be checked by eye. See the per-test docstrings for the
arithmetic. Causality / truncation-invariance is exercised explicitly.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos.swing_levels import SwingLevels, SwingLevelsParams

# ---------------------------------------------------------------------------
# Hand-computed fixture (look_forward = look_backward = 2)
# ---------------------------------------------------------------------------
# index:  0   1   2   3    4   5   6   7    8   9  10
LOW = [10.0, 9.0, 5.0, 9.0, 10.0, 8.0, 11.0, 12.0, 7.0, 13.0, 14.0]
HIGH = [12.0, 13.0, 20.0, 14.0, 11.0, 18.0, 12.0, 11.0, 22.0, 10.0, 9.0]
#
# Swing LOW pivots (low[k] < min(low[k+1],low[k+2]) and low[k] <= min(low[k-2],low[k-1])):
#   k=2 low=5  -> confirmed at bar 4
#   k=5 low=8  -> confirmed at bar 7
#   k=8 low=7  -> confirmed at bar 10
# Swing HIGH pivots (mirror with > forward, >= backward):
#   k=2 high=20 -> confirmed at bar 4
#   k=5 high=18 -> confirmed at bar 7
#   k=8 high=22 -> confirmed at bar 10


def _frame() -> pd.DataFrame:
    n = len(LOW)
    return pd.DataFrame(
        {
            "open": np.linspace(10.0, 12.0, n),
            "high": HIGH,
            "low": LOW,
            "close": [(h + lo) / 2 for h, lo in zip(HIGH, LOW, strict=False)],
            "volume": np.full(n, 1000.0),
        }
    )


@pytest.fixture()
def result():
    params = SwingLevelsParams(look_forward=2, look_backward=2)
    return SwingLevels(params).compute(_frame())


# ---------------------------------------------------------------------------
# Structure / contract
# ---------------------------------------------------------------------------


def test_subparts_present_and_shaped(result):
    """All enumerated sub-parts exist, are float Series, aligned to the index."""
    expected = {
        "swing_high",
        "swing_low",
        "bars_since_swing_high",
        "bars_since_swing_low",
        "swing_high_confirmed",
        "swing_low_confirmed",
        "swing_high_pivot",
        "swing_low_pivot",
    }
    assert expected <= set(result.metadata)
    n = len(LOW)
    for name in expected:
        s = result.metadata[name]
        assert isinstance(s, pd.Series), name
        assert len(s) == n, name
        assert s.dtype == float, name


def test_primary_values_mirror_swing_high(result):
    """Primary ``values`` is the swing_high latch."""
    pd.testing.assert_series_equal(result.values, result.metadata["swing_high"], check_names=False)


def test_params_recorded(result):
    assert result.params["look_forward"] == 2
    assert result.params["look_backward"] == 2
    dev = result.params["causal_deviation"].lower()
    assert "look-ahead" in dev and "k+look_forward" in dev


# ---------------------------------------------------------------------------
# Swing LOW latch — exact golden vector
# ---------------------------------------------------------------------------


def test_swing_low_latched_levels(result):
    """NaN until first confirmation at bar 4, then 5 -> 8 -> 7."""
    sl = result.metadata["swing_low"]
    expected = [
        np.nan,
        np.nan,
        np.nan,
        np.nan,  # bars 0-3: nothing confirmed yet
        5.0,
        5.0,
        5.0,  # bars 4-6: pivot k=2 (low=5)
        8.0,
        8.0,
        8.0,  # bars 7-9: pivot k=5 (low=8)
        7.0,  # bar 10: pivot k=8 (low=7)
    ]
    np.testing.assert_array_equal(sl.to_numpy(), np.array(expected, float))


def test_swing_low_confirmation_bars(result):
    """Confirmations fire exactly at bars 4, 7, 10."""
    conf = result.metadata["swing_low_confirmed"].to_numpy()
    assert list(np.flatnonzero(conf == 1.0)) == [4, 7, 10]
    assert set(np.unique(conf)) <= {0.0, 1.0}


def test_bars_since_swing_low(result):
    """0 on each confirmation bar; +1 each bar; NaN before first confirmation."""
    bs = result.metadata["bars_since_swing_low"]
    expected = [
        np.nan,
        np.nan,
        np.nan,
        np.nan,
        0.0,
        1.0,
        2.0,  # since conf at 4
        0.0,
        1.0,
        2.0,  # since conf at 7
        0.0,  # since conf at 10
    ]
    np.testing.assert_array_equal(bs.to_numpy(), np.array(expected, float))


def test_swing_low_pivot_placed_at_pivot_bar(result):
    """Raw pivot lows sit at k=2,5,8 (diagnostic), NaN elsewhere."""
    pv = result.metadata["swing_low_pivot"].to_numpy()
    assert pv[2] == 5.0 and pv[5] == 8.0 and pv[8] == 7.0
    others = [i for i in range(len(LOW)) if i not in (2, 5, 8)]
    assert np.isnan(pv[others]).all()


# ---------------------------------------------------------------------------
# Swing HIGH latch — exact golden vector (mirror)
# ---------------------------------------------------------------------------


def test_swing_high_latched_levels(result):
    sh = result.metadata["swing_high"]
    expected = [
        np.nan,
        np.nan,
        np.nan,
        np.nan,
        20.0,
        20.0,
        20.0,  # pivot k=2 high=20
        18.0,
        18.0,
        18.0,  # pivot k=5 high=18
        22.0,  # pivot k=8 high=22
    ]
    np.testing.assert_array_equal(sh.to_numpy(), np.array(expected, float))


def test_swing_high_confirmation_and_bars_since(result):
    conf = result.metadata["swing_high_confirmed"].to_numpy()
    assert list(np.flatnonzero(conf == 1.0)) == [4, 7, 10]
    bs = result.metadata["bars_since_swing_high"].to_numpy()
    expected = [np.nan] * 4 + [0.0, 1.0, 2.0, 0.0, 1.0, 2.0, 0.0]
    np.testing.assert_array_equal(bs, np.array(expected, float))


def test_swing_high_pivot_placed_at_pivot_bar(result):
    pv = result.metadata["swing_high_pivot"].to_numpy()
    assert pv[2] == 20.0 and pv[5] == 18.0 and pv[8] == 22.0


# ---------------------------------------------------------------------------
# Warmup / NaN handling
# ---------------------------------------------------------------------------


def test_warmup_no_confirmation_before_lf(result):
    """No confirmation can occur before bar look_forward (=2)."""
    for name in ("swing_high_confirmed", "swing_low_confirmed"):
        conf = result.metadata[name].to_numpy()
        assert (conf[:2] == 0.0).all()
    # Levels are NaN until the first confirmation bar.
    assert result.metadata["swing_low"].iloc[:4].isna().all()
    assert result.metadata["swing_high"].iloc[:4].isna().all()


# ---------------------------------------------------------------------------
# Causality: truncation-invariance (THE deviation's reason for existing)
# ---------------------------------------------------------------------------


def test_truncation_invariance(result):
    """swing_*[t] depends only on bars 0..t.

    Recomputing on the frame truncated at any bar t must reproduce swing_*[t]
    exactly (NaN-for-NaN). This is the property the look-ahead original lacks.
    """
    df = _frame()
    params = SwingLevelsParams(look_forward=2, look_backward=2)
    full = result
    for t in range(len(df)):
        trunc = SwingLevels(params).compute(df.iloc[: t + 1])
        for name in ("swing_high", "swing_low", "bars_since_swing_high", "bars_since_swing_low"):
            a = full.metadata[name].iloc[t]
            b = trunc.metadata[name].iloc[t]
            if np.isnan(a) or np.isnan(b):
                assert np.isnan(a) and np.isnan(b), (name, t, a, b)
            else:
                assert a == b, (name, t, a, b)


# ---------------------------------------------------------------------------
# Strict-forward / weak-backward asymmetry on equal lows
# ---------------------------------------------------------------------------


def test_equal_low_run_last_bar_is_pivot():
    """On a flat run of equal lows, the LAST bar wins (strict forward test).

    lows: ... 9, 5, 5, 9 ...  -> with lf=lb=1, only the second 5 strictly beats
    its forward neighbour (9); the first 5 ties its forward neighbour (5) and
    fails the strict ``low < fLow`` test. Confirmed at that bar + 1.
    """
    low = [9.0, 5.0, 5.0, 9.0, 9.0]
    high = [9.0, 9.0, 9.0, 9.0, 9.0]
    n = len(low)
    df = pd.DataFrame(
        {
            "open": low,
            "high": high,
            "low": low,
            "close": low,
            "volume": np.full(n, 1.0),
        }
    )
    res = SwingLevels(SwingLevelsParams(look_forward=1, look_backward=1)).compute(df)
    conf = res.metadata["swing_low_confirmed"].to_numpy()
    # pivot at k=2 (the second 5) -> confirmed at bar 3.
    assert list(np.flatnonzero(conf == 1.0)) == [3]
    assert res.metadata["swing_low"].iloc[3] == 5.0


# ---------------------------------------------------------------------------
# OHLCV validation
# ---------------------------------------------------------------------------


def test_missing_columns_raises():
    bad = pd.DataFrame({"high": [1.0], "low": [1.0]})
    with pytest.raises(ValueError):
        SwingLevels().compute(bad)


def test_default_params_are_daily_canonical():
    p = SwingLevelsParams()
    assert p.look_forward == 100
    assert p.look_backward == 100
