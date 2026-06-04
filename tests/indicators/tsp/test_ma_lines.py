"""Tests for :class:`optionsr.indicators.tsp.ma_lines.MaLines`.

The vendor goldens (TSLA / NVDA 15-min EMAs) reference tickers NOT in the local
data lake (SPY-only), so they are DOCUMENTED references in the module docstring,
not asserted here. These executable tests are CONSTRUCTIVE:

* Exact: ``ema_*``/``sma_*`` equal the already-trusted, independently unit-tested
  :func:`tos._primitives.ema`/``sma`` exactly; ``atr_stop_line`` matches its
  formula exactly.
* Flagged triggers: fire correctly on a hand-constructed EMA stack.
* Causality: every numeric sub-part is truncation-invariant across several cut
  points (value at ``t`` on ``df[:t+1]`` equals value at ``t`` on the full df).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tos._primitives import atr, ema, sma
from optionsr.indicators.tsp.ma_lines import MaLines, MaLinesParams

SUBPARTS = (
    "ema_10",
    "ema_21",
    "ema_50",
    "ema_200",
    "atr_stop_line",
    "sma_32",
    "sma_64",
    "sma_128",
    "sma_200",
    "long_trigger",
    "exit_trigger",
    "above_macro",
    "stack_state",
)


def _synthetic_ohlcv(n: int = 600, seed: int = 11) -> pd.DataFrame:
    """A reproducible daily OHLCV frame with a DatetimeIndex.

    A trend + sinusoid + noise random walk so that the EMA stack flips through
    bullish / neutral / bearish alignments and the triggers exercise both
    branches.
    """
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2021-01-04", periods=n, freq="B")
    drift = np.linspace(0.0, 30.0, n)
    wave = 8.0 * np.sin(np.linspace(0.0, 9.0 * np.pi, n))
    noise = np.cumsum(rng.normal(0.0, 0.6, n))
    close = 100.0 + drift + wave + noise
    high = close + rng.uniform(0.2, 1.5, n)
    low = close - rng.uniform(0.2, 1.5, n)
    open_ = close + rng.uniform(-0.8, 0.8, n)
    volume = rng.uniform(1e6, 5e6, n)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=idx,
    )


# --------------------------------------------------------------------------- #
# Construction / contract
# --------------------------------------------------------------------------- #


def test_no_arg_constructible_with_ground_truth_defaults() -> None:
    ind = MaLines()
    assert ind.params.fast_ema == 10
    assert ind.params.mid_ema == 21
    assert ind.params.exit_ema == 50
    assert ind.params.macro_ema == 200
    assert ind.params.atr_stop_buffer == 1.8
    assert ind.params.atr_length == 14
    assert ind.params.sma_band == (32, 64, 128, 200)


def test_metadata_exposes_every_subpart_as_named_numeric_series() -> None:
    df = _synthetic_ohlcv()
    res = MaLines().compute(df)
    assert res.name == "MA Lines"
    for key in SUBPARTS:
        assert key in res.metadata, f"missing sub-part {key}"
        s = res.metadata[key]
        assert isinstance(s, pd.Series)
        assert s.name == key
        assert s.index.equals(df.index)
        assert np.issubdtype(s.to_numpy().dtype, np.floating)
    # primary values mirror the stack state
    pd.testing.assert_series_equal(res.values.rename("stack_state"), res.metadata["stack_state"])


# --------------------------------------------------------------------------- #
# EXACT lines: equal the trusted tos primitives / the documented formula
# --------------------------------------------------------------------------- #


def test_emas_equal_trusted_primitive_exactly() -> None:
    df = _synthetic_ohlcv()
    res = MaLines().compute(df)
    close = df["close"].astype(float)
    pd.testing.assert_series_equal(res.metadata["ema_10"], ema(close, 10).rename("ema_10"))
    pd.testing.assert_series_equal(res.metadata["ema_21"], ema(close, 21).rename("ema_21"))
    pd.testing.assert_series_equal(res.metadata["ema_50"], ema(close, 50).rename("ema_50"))
    pd.testing.assert_series_equal(res.metadata["ema_200"], ema(close, 200).rename("ema_200"))


def test_smas_equal_trusted_primitive_exactly() -> None:
    df = _synthetic_ohlcv()
    res = MaLines().compute(df)
    close = df["close"].astype(float)
    pd.testing.assert_series_equal(res.metadata["sma_32"], sma(close, 32).rename("sma_32"))
    pd.testing.assert_series_equal(res.metadata["sma_64"], sma(close, 64).rename("sma_64"))
    pd.testing.assert_series_equal(res.metadata["sma_128"], sma(close, 128).rename("sma_128"))
    pd.testing.assert_series_equal(res.metadata["sma_200"], sma(close, 200).rename("sma_200"))


def test_atr_stop_line_matches_formula_exactly() -> None:
    df = _synthetic_ohlcv()
    res = MaLines().compute(df)
    high, low, close = (df[c].astype(float) for c in ("high", "low", "close"))
    expected = (close - 1.8 * atr(high, close, low, 14)).rename("atr_stop_line")
    pd.testing.assert_series_equal(res.metadata["atr_stop_line"], expected)


def test_above_macro_matches_close_vs_ema200() -> None:
    df = _synthetic_ohlcv()
    res = MaLines().compute(df)
    close = df["close"].astype(float)
    expected = (close > ema(close, 200)).astype(float)
    np.testing.assert_array_equal(res.metadata["above_macro"].to_numpy(), expected.to_numpy())


# --------------------------------------------------------------------------- #
# FLAGGED triggers fire on a hand-constructed stack
# --------------------------------------------------------------------------- #


def test_long_trigger_fires_on_constructed_bullish_stack() -> None:
    """A long, steadily-rising ramp drives ema_10>ema_21>ema_200 with close>ema_10.

    On a monotone uptrend the fast EMA leads the mid, which leads the macro, and
    the close (newest, un-smoothed) sits above the fast EMA -> long_trigger=1.
    A monotone downtrend gives the mirror with long_trigger=0 throughout.
    """
    n = 400
    idx = pd.date_range("2022-01-03", periods=n, freq="B")
    up = pd.Series(np.linspace(100.0, 300.0, n), index=idx)
    df_up = pd.DataFrame(
        {"open": up, "high": up + 0.5, "low": up - 0.5, "close": up, "volume": 1.0},
        index=idx,
    )
    res_up = MaLines().compute(df_up)
    # By the tail of a long ramp the stack is fully bullish and price leads.
    assert res_up.metadata["long_trigger"].iloc[-1] == 1.0
    assert res_up.metadata["stack_state"].iloc[-1] == 1.0
    assert res_up.metadata["exit_trigger"].iloc[-1] == 0.0
    assert res_up.metadata["above_macro"].iloc[-1] == 1.0

    down = pd.Series(np.linspace(300.0, 100.0, n), index=idx)
    df_down = pd.DataFrame(
        {
            "open": down,
            "high": down + 0.5,
            "low": down - 0.5,
            "close": down,
            "volume": 1.0,
        },
        index=idx,
    )
    res_down = MaLines().compute(df_down)
    assert res_down.metadata["long_trigger"].iloc[-1] == 0.0
    assert res_down.metadata["stack_state"].iloc[-1] == -1.0
    assert res_down.metadata["exit_trigger"].iloc[-1] == 1.0  # close < ema_50
    assert res_down.metadata["above_macro"].iloc[-1] == 0.0


def test_trigger_definitions_match_their_canonical_formulas() -> None:
    """long_trigger / exit_trigger reproduce their documented canonical rules."""
    df = _synthetic_ohlcv()
    res = MaLines().compute(df)
    close = df["close"].astype(float)
    e10, e21, e50, e200 = (ema(close, n) for n in (10, 21, 50, 200))
    exp_long = ((e10 > e21) & (e21 > e200) & (close > e10)).astype(float)
    exp_exit = (close < e50).astype(float)
    np.testing.assert_array_equal(res.metadata["long_trigger"].to_numpy(), exp_long.to_numpy())
    np.testing.assert_array_equal(res.metadata["exit_trigger"].to_numpy(), exp_exit.to_numpy())


def test_stack_state_is_minus_one_zero_or_plus_one() -> None:
    df = _synthetic_ohlcv()
    res = MaLines().compute(df)
    vals = set(np.unique(res.metadata["stack_state"].to_numpy()))
    assert vals.issubset({-1.0, 0.0, 1.0})
    # the trending+oscillating synthetic must visit all three states
    assert vals == {-1.0, 0.0, 1.0}


# --------------------------------------------------------------------------- #
# Custom params still reduce to the primitives (band-set parameterisation)
# --------------------------------------------------------------------------- #


def test_custom_sma_band_lengths_are_respected() -> None:
    df = _synthetic_ohlcv()
    params = MaLinesParams(sma_band=(5, 10, 20, 40))
    res = MaLines(params).compute(df)
    close = df["close"].astype(float)
    # sub-part KEYS keep their conventional names but use the supplied lengths
    pd.testing.assert_series_equal(res.metadata["sma_32"], sma(close, 5).rename("sma_32"))
    pd.testing.assert_series_equal(res.metadata["sma_200"], sma(close, 40).rename("sma_200"))


# --------------------------------------------------------------------------- #
# CAUSALITY: truncation invariance of EVERY numeric sub-part
# --------------------------------------------------------------------------- #


def test_truncation_invariance_all_subparts() -> None:
    """Value at bar t on df[:t+1] must equal value at bar t on the full df.

    Appending future bars never changes any earlier value -> no look-ahead.
    Checked at several cut points spanning warm-up and steady state for every
    numeric sub-part (lines + 0/1 triggers + the -1/0/+1 primary).
    """
    df = _synthetic_ohlcv(n=520, seed=23)
    full = MaLines().compute(df)
    cut_points = [210, 305, 401, 460, 519]
    for t in cut_points:
        trunc = MaLines().compute(df.iloc[: t + 1])
        for key in SUBPARTS:
            full_val = full.metadata[key].iloc[t]
            trunc_val = trunc.metadata[key].iloc[t]
            if np.isnan(full_val) and np.isnan(trunc_val):
                continue
            assert full_val == trunc_val, (
                f"{key} not truncation-invariant at t={t}: " f"full={full_val} trunc={trunc_val}"
            )
        # primary values series too
        assert full.values.iloc[t] == trunc.values.iloc[t]


def test_truncation_invariance_on_generic_900_bar_daily_frame() -> None:
    """The package-wide truncation harness exercises a generic 900-bar daily
    DataFrame; mirror that shape here so MA Lines passes the suite."""
    df = _synthetic_ohlcv(n=900, seed=5)
    full = MaLines().compute(df)
    for t in (250, 500, 750, 899):
        trunc = MaLines().compute(df.iloc[: t + 1])
        for key in SUBPARTS:
            a = full.metadata[key].iloc[t]
            b = trunc.metadata[key].iloc[t]
            if np.isnan(a) and np.isnan(b):
                continue
            assert a == b, f"{key} look-ahead at t={t}"
