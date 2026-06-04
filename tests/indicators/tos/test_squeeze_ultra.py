"""Hand-computed golden-vector tests for clean-room Squeeze Ultra.

Each sub-part exposed in ``IndicatorResult.metadata`` is exercised: shape/dtype,
a hand-checked value or a structural invariant, and NaN/warmup handling. Cross-
checks against the already-tested primitives (``optionsr.indicators.tos
._primitives``) pin the band/momentum math; the squeeze ladder and ideal-squeeze
logic are pinned with constructed scenarios.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos import _primitives as P
from optionsr.indicators.tos.squeeze_ultra import (
    SqueezeUltra,
    _stdev,
)

LENGTH = 21


def _ohlcv(close, high=None, low=None, volume=None) -> pd.DataFrame:
    close = np.asarray(close, dtype=float)
    n = len(close)
    if high is None:
        high = close + 1.0
    if low is None:
        low = close - 1.0
    if volume is None:
        volume = np.full(n, 1_000.0)
    return pd.DataFrame(
        {
            "open": close,
            "high": np.asarray(high, dtype=float),
            "low": np.asarray(low, dtype=float),
            "close": close,
            "volume": np.asarray(volume, dtype=float),
        }
    )


def _trend(n=80, start=100.0, step=0.5, amp=0.0, noise_seed=0):
    """Deterministic up-trend with optional sinusoidal wiggle."""
    rng = np.random.default_rng(noise_seed)
    t = np.arange(n)
    base = start + step * t + amp * np.sin(t / 5.0)
    if noise_seed:
        base = base + rng.normal(0, 0.1, n)
    return base


# --- contract / shape / dtype -----------------------------------------------


def test_result_contract_and_all_subparts_present():
    df = _ohlcv(_trend())
    res = SqueezeUltra().compute(df)

    assert res.name == "Squeeze Ultra"
    # Primary value is the histogram.
    assert res.values.name == "histogram"
    assert len(res.values) == len(df)

    expected = {
        "histogram",
        "squeeze_type",
        "bb_upper",
        "bb_mid",
        "bb_stdev",
        "shift",
        "sma_basis",
        "kc_upper_high",
        "kc_upper_mid",
        "kc_upper_low",
        "bolkel_delta_high",
        "bolkel_delta_mid",
        "bolkel_delta_low",
        "ema8",
        "ema13",
        "ema21",
        "is_bullish",
        "is_sloping_up",
        "ideal_squeeze",
        "is_ideal",
    }
    assert set(res.metadata) == expected
    for k, v in res.metadata.items():
        assert isinstance(v, pd.Series), k
        assert len(v) == len(df), k
        # Every metadata series is numeric.
        assert np.issubdtype(v.dtype, np.number), k
        # Index alignment.
        assert v.index.equals(df.index), k


def test_params_recorded():
    res = SqueezeUltra().compute(_ohlcv(_trend()))
    assert res.params["length"] == 21
    assert res.params["n_bb"] == 2.0
    assert res.params["nk_high"] == 1.0
    assert res.params["nk_mid"] == 1.5
    assert res.params["nk_low"] == 2.0
    assert (res.params["ema_fast"], res.params["ema_mid"], res.params["ema_slow"]) == (8, 13, 21)


def test_validate_ohlcv_rejects_missing_columns():
    df = pd.DataFrame({"close": [1.0, 2.0, 3.0]})
    with pytest.raises(ValueError):
        SqueezeUltra().compute(df)


# --- Bollinger band sub-parts (cross-check vs primitives) --------------------


def test_bb_upper_equals_ema_plus_nbb_stdev():
    df = _ohlcv(_trend(noise_seed=7))
    res = SqueezeUltra().compute(df)
    close = df["close"]
    ema = P.ema(close, LENGTH)
    sd = close.rolling(LENGTH, min_periods=LENGTH).std(ddof=0)
    expected = ema + 2.0 * sd
    pd.testing.assert_series_equal(res.metadata["bb_upper"], expected, check_names=False)
    # bb_mid is the plain EMA basis.
    pd.testing.assert_series_equal(res.metadata["bb_mid"], ema, check_names=False)


def test_stdev_is_population_ddof0():
    # Hand value: stdev of [1,2,3,4,5] population = sqrt(2.0).
    x = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    out = _stdev(x, 5)
    assert np.isnan(out.iloc[:4]).all()  # warmup
    assert out.iloc[4] == pytest.approx(np.sqrt(2.0))
    # Population != sample here (sample would be sqrt(2.5)).
    assert out.iloc[4] != pytest.approx(np.std([1, 2, 3, 4, 5], ddof=1))


def test_bb_stdev_warmup_nan():
    res = SqueezeUltra().compute(_ohlcv(_trend()))
    sd = res.metadata["bb_stdev"]
    assert sd.iloc[: LENGTH - 1].isna().all()
    assert sd.iloc[LENGTH - 1 :].notna().all()


# --- Keltner-style ladder sub-parts ------------------------------------------


def test_shift_is_ema_of_true_range():
    df = _ohlcv(_trend(noise_seed=3))
    res = SqueezeUltra().compute(df)
    tr = P.true_range(df["high"], df["close"], df["low"])
    expected = P.ema(tr, LENGTH)
    pd.testing.assert_series_equal(res.metadata["shift"], expected, check_names=False)


def test_keltner_bands_and_ordering():
    df = _ohlcv(_trend(noise_seed=5))
    res = SqueezeUltra().compute(df)
    sma = P.sma(df["close"], LENGTH)
    shift = res.metadata["shift"]
    pd.testing.assert_series_equal(res.metadata["sma_basis"], sma, check_names=False)
    np.testing.assert_allclose(
        res.metadata["kc_upper_high"].to_numpy(),
        (sma + shift * 1.0).to_numpy(),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        res.metadata["kc_upper_mid"].to_numpy(),
        (sma + shift * 1.5).to_numpy(),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        res.metadata["kc_upper_low"].to_numpy(),
        (sma + shift * 2.0).to_numpy(),
        equal_nan=True,
    )
    # shift >= 0 (TR>=0), so High band is tightest (smallest) and Low widest.
    valid = res.metadata["kc_upper_high"].notna()
    h = res.metadata["kc_upper_high"][valid]
    m = res.metadata["kc_upper_mid"][valid]
    lo = res.metadata["kc_upper_low"][valid]
    assert (h <= m + 1e-12).all()
    assert (m <= lo + 1e-12).all()


def test_bolkel_deltas_match_definition():
    df = _ohlcv(_trend(noise_seed=11))
    res = SqueezeUltra().compute(df)
    bb = res.metadata["bb_upper"]
    np.testing.assert_allclose(
        res.metadata["bolkel_delta_high"].to_numpy(),
        (bb - res.metadata["kc_upper_high"]).to_numpy(),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        res.metadata["bolkel_delta_mid"].to_numpy(),
        (bb - res.metadata["kc_upper_mid"]).to_numpy(),
        equal_nan=True,
    )
    np.testing.assert_allclose(
        res.metadata["bolkel_delta_low"].to_numpy(),
        (bb - res.metadata["kc_upper_low"]).to_numpy(),
        equal_nan=True,
    )


# --- squeeze_type ladder -----------------------------------------------------


def test_squeeze_type_dtype_and_domain():
    res = SqueezeUltra().compute(_ohlcv(_trend(noise_seed=2)))
    st = res.metadata["squeeze_type"]
    assert st.dtype == np.int8
    assert set(np.unique(st.to_numpy())).issubset({0, 1, 2, 3})


def test_squeeze_type_warmup_is_zero():
    # Before the bands are defined (first LENGTH-1 bars), there is no squeeze.
    res = SqueezeUltra().compute(_ohlcv(_trend()))
    st = res.metadata["squeeze_type"]
    assert (st.iloc[: LENGTH - 1] == 0).all()


def test_squeeze_type_ladder_monotone_logic():
    # Construct directly from the ladder rule and confirm the indicator agrees:
    # 3 if dH<=0, elif 2 if dM<=0, elif 1 if dL<=0, else 0 (with warmup->0).
    df = _ohlcv(_trend(amp=4.0, noise_seed=13))  # wiggle => contractions
    res = SqueezeUltra().compute(df)
    dH = res.metadata["bolkel_delta_high"]
    dM = res.metadata["bolkel_delta_mid"]
    dL = res.metadata["bolkel_delta_low"]
    expected = np.select(
        [
            (dH <= 0) & dH.notna(),
            (dM <= 0) & dM.notna(),
            (dL <= 0) & dL.notna(),
        ],
        [3, 2, 1],
        default=0,
    ).astype(np.int8)
    # warmup forced to 0
    expected = np.where(dL.isna().to_numpy(), 0, expected).astype(np.int8)
    np.testing.assert_array_equal(res.metadata["squeeze_type"].to_numpy(), expected)


def test_squeeze_type_high_implies_lower_levels_squeezed():
    # By construction dH > dM > dL (since kc_high < kc_mid < kc_low), so
    # whenever the High squeeze fires, Mid and Low deltas are also <= 0.
    df = _ohlcv(_trend(amp=6.0, noise_seed=21))
    res = SqueezeUltra().compute(df)
    st = res.metadata["squeeze_type"]
    dM = res.metadata["bolkel_delta_mid"]
    dL = res.metadata["bolkel_delta_low"]
    high_mask = st == 3
    if high_mask.any():
        assert (dM[high_mask] <= 1e-12).all()
        assert (dL[high_mask] <= 1e-12).all()


# --- TTM momentum histogram --------------------------------------------------


def test_histogram_matches_primitive():
    df = _ohlcv(_trend(noise_seed=4))
    res = SqueezeUltra().compute(df)
    expected = P.ttm_squeeze_histogram(df["high"], df["close"], df["low"], LENGTH)
    pd.testing.assert_series_equal(res.metadata["histogram"], expected, check_names=False)
    pd.testing.assert_series_equal(res.values, expected, check_names=False)


def test_histogram_warmup_nan():
    res = SqueezeUltra().compute(_ohlcv(_trend()))
    h = res.metadata["histogram"]
    # Inertia(.., 21) over a (.., 21) midline => first 2*(21-1)=40 bars are NaN.
    assert h.iloc[: 2 * (LENGTH - 1)].isna().all()
    assert h.iloc[2 * (LENGTH - 1) :].notna().all()


# --- EMA trend stack ---------------------------------------------------------


def test_ema_stack_matches_primitive():
    df = _ohlcv(_trend(noise_seed=6))
    res = SqueezeUltra().compute(df)
    pd.testing.assert_series_equal(res.metadata["ema8"], P.ema(df["close"], 8), check_names=False)
    pd.testing.assert_series_equal(res.metadata["ema13"], P.ema(df["close"], 13), check_names=False)
    pd.testing.assert_series_equal(res.metadata["ema21"], P.ema(df["close"], 21), check_names=False)


def test_is_bullish_on_strong_uptrend():
    # A clean monotone up-trend => EMA8 > EMA13 > EMA21 once warmed up.
    df = _ohlcv(_trend(n=120, step=1.0))
    res = SqueezeUltra().compute(df)
    ib = res.metadata["is_bullish"]
    assert set(np.unique(ib.to_numpy())).issubset({0.0, 1.0})
    # Late in a strong uptrend it must be bullish.
    assert ib.iloc[-1] == 1.0


def test_is_bullish_zero_on_strong_downtrend():
    df = _ohlcv(_trend(n=120, start=200.0, step=-1.0))
    res = SqueezeUltra().compute(df)
    assert res.metadata["is_bullish"].iloc[-1] == 0.0


def test_is_sloping_up_matches_lagged_ema_comparison():
    df = _ohlcv(_trend(noise_seed=9))
    res = SqueezeUltra().compute(df)
    ema13 = P.ema(df["close"], 13)
    ema21 = P.ema(df["close"], 21)
    expected = ((ema13 > ema13.shift(1)) & (ema21 > ema21.shift(1))).astype(float)
    pd.testing.assert_series_equal(res.metadata["is_sloping_up"], expected, check_names=False)
    # First bar: shift(1) is NaN => comparison False => 0.0 (no look-ahead).
    assert res.metadata["is_sloping_up"].iloc[0] == 0.0


# --- ideal squeeze -----------------------------------------------------------


def test_ideal_squeeze_definition_and_nan_elsewhere():
    df = _ohlcv(_trend(amp=5.0, noise_seed=17))
    res = SqueezeUltra().compute(df)
    is_ideal = res.metadata["is_ideal"]
    ideal = res.metadata["ideal_squeeze"]
    st = res.metadata["squeeze_type"]
    ib = res.metadata["is_bullish"]
    isu = res.metadata["is_sloping_up"]

    # is_ideal must equal the conjunction of its three drivers.
    expected_ideal = ((ib == 1.0) & (isu == 1.0) & (st == 2)).astype(float)
    pd.testing.assert_series_equal(is_ideal, expected_ideal, check_names=False)

    # ideal_squeeze is 0.0 exactly where is_ideal, NaN elsewhere.
    ideal_mask = is_ideal == 1.0
    assert (ideal[ideal_mask] == 0.0).all()
    assert ideal[~ideal_mask].isna().all()


def test_ideal_squeeze_forced_scenario():
    # Force the ideal condition: strong, accelerating uptrend that also enters
    # a Mid (type-2) squeeze. We assert that on EVERY type-2 bar within a
    # bullish, up-sloping stack, ideal fires; and ideal never fires off type-2.
    df = _ohlcv(_trend(n=140, step=0.8, amp=3.0, noise_seed=23))
    res = SqueezeUltra().compute(df)
    st = res.metadata["squeeze_type"]
    ib = res.metadata["is_bullish"] == 1.0
    isu = res.metadata["is_sloping_up"] == 1.0
    ideal = res.metadata["ideal_squeeze"]

    fires = ideal == 0.0
    # ideal only on type-2 squeeze bars
    assert (st[fires] == 2).all()
    # and only when bullish + sloping up
    assert ib[fires].all()
    assert isu[fires].all()
    # conversely, every (type2 & bullish & sloping) bar fires
    must_fire = (st == 2) & ib & isu
    assert (ideal[must_fire] == 0.0).all()


# --- causality / truncation invariance ---------------------------------------


def test_causal_truncation_invariance():
    # Value at bar t must not depend on bars > t: truncating the input at t
    # must leave all outputs up to t unchanged.
    df = _ohlcv(_trend(n=90, amp=4.0, noise_seed=31))
    full = SqueezeUltra().compute(df)
    cut = 70
    trunc = SqueezeUltra().compute(df.iloc[: cut + 1])
    for key in full.metadata:
        a = full.metadata[key].iloc[: cut + 1].to_numpy()
        b = trunc.metadata[key].to_numpy()
        np.testing.assert_allclose(a, b, equal_nan=True, err_msg=key)
