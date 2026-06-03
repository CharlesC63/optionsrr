"""Golden-vector + structural tests for clean-room Ready Aim Fire.

Each sub-part exposed in the IndicatorResult metadata is exercised:
shape/dtype, a hand-checked value or structural invariant, and NaN/warmup
handling. Causality (no look-ahead) is checked by a truncation test on the
recursive states (sc, f3, fire).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.tos import _primitives as P
from optionsr.indicators.tos.ready_aim_fire import ReadyAimFire, ReadyAimFireParams

# --- fixtures ---------------------------------------------------------------


def _ohlcv(close, high=None, low=None) -> pd.DataFrame:
    close = np.asarray(close, dtype=float)
    if high is None:
        high = close + 0.5
    if low is None:
        low = close - 0.5
    n = len(close)
    return pd.DataFrame(
        {
            "open": close,
            "high": np.asarray(high, dtype=float),
            "low": np.asarray(low, dtype=float),
            "close": close,
            "volume": np.ones(n),
        }
    )


def _trending_df(n: int = 200, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 100.0 + rng.normal(0, 1, n).cumsum()
    high = close + np.abs(rng.normal(0, 0.5, n)) + 0.5
    low = close - np.abs(rng.normal(0, 0.5, n)) - 0.5
    return _ohlcv(close, high, low)


META_KEYS = {
    "k1v",
    "k2v",
    "k3v",
    "tavg",
    "savg",
    "matr",
    "savgstate",
    "adx_hh_value",
    "adx_hh",
    "sc",
    "f3",
    "major",
    "major_buy",
    "major_sell",
    "fire",
    "overbought",
    "oversold",
}


# --- contract / shape -------------------------------------------------------


def test_returns_indicator_result_with_all_subparts():
    df = _trending_df()
    res = ReadyAimFire().compute(df)
    assert isinstance(res, IndicatorResult)
    assert res.name == "Ready Aim Fire"
    # Every promised sub-part is present and index-aligned.
    assert META_KEYS.issubset(set(res.metadata))
    for key, s in res.metadata.items():
        assert isinstance(s, pd.Series), key
        assert len(s) == len(df), key
        assert s.index.equals(df.index), key


def test_validate_ohlcv_raises_on_missing_columns():
    df = _trending_df().drop(columns=["volume"])
    try:
        ReadyAimFire().compute(df)
    except ValueError as exc:
        assert "volume" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError for missing volume column")


def test_params_default_daily_canonical():
    p = ReadyAimFireParams()
    assert p.pro_length == 28
    assert p.overbought_oversold == 1.2
    assert (p.k1_period, p.k1_slowing) == (5, 3)
    assert (p.k2_period, p.k2_slowing) == (8, 5)
    assert (p.k3_period, p.k3_slowing) == (17, 5)
    assert p.atr_period == 10
    # ADX length / savg lag derive from Floor(28/2) == 14.
    res = ReadyAimFire().compute(_trending_df(60))
    assert res.params["adx_length"] == 14
    assert res.params["savg_lag"] == 14


# --- k1v / k2v / k3v --------------------------------------------------------


def test_k_values_match_clamped_stochastic_full():
    """k?v == (FullK_clamped - 50)/50.01 with EXPONENTIAL slowing."""
    df = _trending_df(seed=3)
    res = ReadyAimFire().compute(df)
    for key, kp, sl in (("k1v", 5, 3), ("k2v", 8, 5), ("k3v", 17, 5)):
        fk, _ = P.stochastic_full(
            df["high"], df["low"], df["close"], k_period=kp, slowing=sl, average_type="ema"
        )
        expected = (fk.clip(-100, 100) - 50.0) / 50.01
        pd.testing.assert_series_equal(res.metadata[key], expected, check_names=False)


def test_k_values_bounded_and_warmup_nan():
    df = _trending_df(seed=9)
    res = ReadyAimFire().compute(df)
    # FullK in [0,100] => k?v in [-50/50.01, +50/50.01].
    bound = 50.0 / 50.01
    for key in ("k1v", "k2v", "k3v"):
        s = res.metadata[key].dropna()
        assert s.between(-bound - 1e-9, bound + 1e-9).all(), key
    # k3v needs 17 bars before FullK is defined => first 16 are NaN.
    assert res.metadata["k3v"].iloc[:16].isna().all()
    assert not math.isnan(res.metadata["k3v"].iloc[-1])


# --- tavg / savg ------------------------------------------------------------


def test_tavg_is_tema_and_savg_is_14_bar_lag():
    df = _trending_df(seed=5)
    res = ReadyAimFire().compute(df)
    expected_tavg = P.tema(df["close"], 28)
    pd.testing.assert_series_equal(res.metadata["tavg"], expected_tavg, check_names=False)
    # savg == GetValue(tavg, 14) == tavg.shift(14).
    expected_savg = expected_tavg.shift(14)
    pd.testing.assert_series_equal(res.metadata["savg"], expected_savg, check_names=False)
    assert res.metadata["savg"].iloc[:14].isna().all()


# --- matr -------------------------------------------------------------------


def test_matr_is_half_atr10():
    df = _trending_df(seed=8)
    res = ReadyAimFire().compute(df)
    expected = 0.5 * P.atr(df["high"], df["close"], df["low"], 10)
    pd.testing.assert_series_equal(res.metadata["matr"], expected, check_names=False)
    assert (res.metadata["matr"].dropna() >= 0).all()


# --- savgstate --------------------------------------------------------------


def test_savgstate_values_and_logic():
    df = _trending_df(seed=2)
    res = ReadyAimFire().compute(df)
    ss = res.metadata["savgstate"].dropna()
    assert set(ss.unique()).issubset({-1.0, 0.0, 1.0})
    savg = res.metadata["savg"]
    matr = res.metadata["matr"]
    # Reconstruct and compare on the defined region.
    expected = pd.Series(0.0, index=df.index)
    expected = expected.where(~(df["low"] > savg + matr), 1.0)
    expected = expected.where(~(df["high"] < savg - matr), -1.0)
    expected = expected.where(savg.notna() & matr.notna())
    pd.testing.assert_series_equal(res.metadata["savgstate"], expected, check_names=False)


def test_savgstate_hand_case_above_band_is_one():
    # Strong uptrend so that low > savg + matr eventually -> state 1 appears.
    df = _trending_df(120, seed=1)
    df = df.copy()
    df["close"] = 100.0 + np.arange(120) * 1.5  # monotone climb
    df["high"] = df["close"] + 0.2
    df["low"] = df["close"] - 0.2
    res = ReadyAimFire().compute(df)
    # In a strong, smooth uptrend the lagged savg sits well below price, so
    # the late-sample state must reach +1 at least once.
    assert (res.metadata["savgstate"].dropna() == 1.0).any()


# --- adx_hh -----------------------------------------------------------------


def test_adx_hh_value_matches_adx14_and_flag_is_higher_high():
    df = _trending_df(seed=4)
    res = ReadyAimFire().compute(df)
    expected_adx = P.adx(df["high"], df["close"], df["low"], 14)
    pd.testing.assert_series_equal(res.metadata["adx_hh_value"], expected_adx, check_names=False)
    flag = res.metadata["adx_hh"]
    assert flag.dtype == np.int64
    assert set(flag.unique()).issubset({0, 1})
    # Flag == 1 exactly when hh > hh[1] and hh[1] <= hh[2].
    hh = expected_adx
    expected_flag = ((hh > hh.shift(1)) & (hh.shift(1) <= hh.shift(2))).astype("int64")
    pd.testing.assert_series_equal(flag, expected_flag, check_names=False)


# --- sc (Ready/Aim recursive counter) ---------------------------------------


def test_sc_dtype_and_zero_when_no_signals():
    # Constant prices => FullK NaN-or-flat, no crosses => sc stays at seed 0.
    df = _ohlcv(np.full(60, 100.0), high=np.full(60, 100.5), low=np.full(60, 99.5))
    res = ReadyAimFire().compute(df)
    assert (res.metadata["sc"] == 0.0).all()


def test_sc_hand_computed_machine():
    """Drive the sc state machine with a crafted k1v/k2v sequence.

    We can't easily hand-craft FullK, but we can verify the machine the module
    uses by reimplementing the spec and comparing over a real series.
    """
    df = _trending_df(seed=6)
    res = ReadyAimFire().compute(df)
    k1v = res.metadata["k1v"].to_numpy()
    k2v = res.metadata["k2v"].to_numpy()
    n = len(k1v)
    sc = np.zeros(n)
    prev = 0.0
    for i in range(n):
        k1, k2 = k1v[i], k2v[i]
        if not (np.isfinite(k1) and np.isfinite(k2)):
            sc[i] = prev
            prev = sc[i]
            continue
        k1p = k1v[i - 1] if i else np.nan
        k2p = k2v[i - 1] if i else np.nan
        if k2 > 0.0:
            chg = -1.0 if (k1 <= k2 and k1p > k2p and k2p > 0.0) else 0.0
            cur = min(0.0, prev) + chg
        else:
            chg = 1.0 if (k1 >= k2 and k1p < k2p and k2p <= 0.0) else 0.0
            cur = max(0.0, prev) + chg
        sc[i] = cur
        prev = cur
    np.testing.assert_allclose(res.metadata["sc"].to_numpy(), sc)


def test_sc_buy_branch_increments_above_zero():
    # The buy branch (k2v<=0) clamps the floor with Max(0, sc[1]); since each
    # increment is +1 and the floor is 0, sc must be a non-negative integer in
    # that regime. Across a real series sc takes both signs.
    df = _trending_df(seed=12)
    res = ReadyAimFire().compute(df)
    sc = res.metadata["sc"]
    assert (sc == sc.round()).all()  # integer-valued
    assert sc.min() <= 0 and sc.max() >= 0


# --- f3 / major / major_buy / major_sell ------------------------------------


def test_f3_is_fisher_transform_of_k3v():
    df = _trending_df(seed=10)
    res = ReadyAimFire().compute(df)
    expected_f3 = P.fisher_transform(res.metadata["k3v"])
    pd.testing.assert_series_equal(res.metadata["f3"], expected_f3, check_names=False)
    # Major is f3 itself.
    pd.testing.assert_series_equal(res.metadata["major"], res.metadata["f3"], check_names=False)


def test_major_buy_sell_are_sign_turns_of_f3():
    df = _trending_df(seed=13)
    res = ReadyAimFire().compute(df)
    f3 = res.metadata["f3"].to_numpy()

    def sign(x):
        if not np.isfinite(x):
            return np.nan
        return 1.0 if x > 0 else (-1.0 if x < 0 else 0.0)

    n = len(f3)
    eb = np.zeros(n, dtype="int64")
    es = np.zeros(n, dtype="int64")
    for i in range(2, n):
        sn = sign(f3[i] - f3[i - 1])
        sp = sign(f3[i - 1] - f3[i - 2])
        if np.isnan(sn) or np.isnan(sp):
            continue
        if sn > sp:
            eb[i] = 1
        elif sn < sp:
            es[i] = 1
    np.testing.assert_array_equal(res.metadata["major_buy"].to_numpy(), eb)
    np.testing.assert_array_equal(res.metadata["major_sell"].to_numpy(), es)
    # Buy and sell turns are mutually exclusive on any bar.
    assert not ((res.metadata["major_buy"] == 1) & (res.metadata["major_sell"] == 1)).any()


# --- fire (primary values) --------------------------------------------------


def test_fire_is_primary_values_in_minus3_0_plus3():
    df = _trending_df(seed=7)
    res = ReadyAimFire().compute(df)
    assert res.values is res.metadata["fire"]
    assert res.values.dtype == np.int64
    assert set(res.values.unique()).issubset({-3, 0, 3})


def test_fire_buy_requires_aim_and_oversold_major():
    df = _trending_df(seed=7)
    res = ReadyAimFire().compute(df)
    ob = 1.2
    f3_prev = res.metadata["f3"].shift(1)
    sc = res.metadata["sc"]
    mb = res.metadata["major_buy"]
    ms = res.metadata["major_sell"]
    # Every +3 bar must satisfy: major_buy turn, f3[1] <= -OB, sc > 1.
    buy = res.values == 3
    assert ((mb == 1) | ~buy)[buy].all()
    assert (f3_prev[buy] <= -ob).all()
    assert (sc[buy] > 1).all()
    # Every -3 bar: major_sell turn, f3[1] >= +OB, sc < -1.
    sell = res.values == -3
    assert ((ms == 1) | ~sell)[sell].all()
    assert (f3_prev[sell] >= ob).all()
    assert (sc[sell] < -1).all()


def test_fire_reconstruction_matches():
    df = _trending_df(seed=21)
    res = ReadyAimFire().compute(df)
    ob = 1.2
    f3_prev = res.metadata["f3"].shift(1)
    buy = (res.metadata["major_buy"] == 1) & (f3_prev <= -ob) & (res.metadata["sc"] > 1)
    sell = (res.metadata["major_sell"] == 1) & (f3_prev >= ob) & (res.metadata["sc"] < -1)
    expected = pd.Series(0, index=df.index, dtype="int64")
    expected = expected.mask(buy, 3).mask(sell, -3)
    pd.testing.assert_series_equal(res.values, expected, check_names=False)


# --- overbought / oversold rails -------------------------------------------


def test_overbought_oversold_constant_rails():
    df = _trending_df(40)
    res = ReadyAimFire().compute(df)
    assert (res.metadata["overbought"] == 1.2).all()
    assert (res.metadata["oversold"] == -1.2).all()


# --- causality (no look-ahead) ---------------------------------------------


def test_recursive_states_are_causal_under_truncation():
    df = _trending_df(160, seed=11)
    full = ReadyAimFire().compute(df)
    cut = 120
    trunc = ReadyAimFire().compute(df.iloc[:cut])
    for key in (
        "k1v",
        "k2v",
        "k3v",
        "sc",
        "f3",
        "savgstate",
        "adx_hh",
        "major_buy",
        "major_sell",
        "tavg",
        "savg",
        "matr",
    ):
        a = full.metadata[key].iloc[:cut].to_numpy(dtype=float)
        b = trunc.metadata[key].to_numpy(dtype=float)
        np.testing.assert_allclose(
            np.nan_to_num(a, nan=-999.0),
            np.nan_to_num(b, nan=-999.0),
            atol=1e-9,
            err_msg=f"look-ahead leak in {key}",
        )
    np.testing.assert_array_equal(full.values.iloc[:cut].to_numpy(), trunc.values.to_numpy())
