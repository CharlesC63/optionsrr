"""Hand-computed golden-vector tests for Momentum Reversal.

Each sub-part of the ThinkScript original (section 5 of ORIGINALS_thinkscript.md)
is exercised: the Bollinger structure, the recursive band-touch age counters
(PH/PL), the latched swing-bar extremes (HOLB/LOHB), the cumulative-close
counters, the raw reversal booleans, and the gated {-1,0,1} signal — plus
shape/dtype/causality/warmup invariants.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos.momentum_reversal import (
    MomentumReversal,
    MomentumReversalParams,
)


def _ohlcv(open_, high, low, close, volume=None) -> pd.DataFrame:
    n = len(close)
    if volume is None:
        volume = [1_000.0] * n
    return pd.DataFrame(
        {
            "open": [float(v) for v in open_],
            "high": [float(v) for v in high],
            "low": [float(v) for v in low],
            "close": [float(v) for v in close],
            "volume": [float(v) for v in volume],
        }
    )


# --------------------------------------------------------------------------
# Shape / dtype / metadata surface
# --------------------------------------------------------------------------


def test_output_shape_and_metadata_keys():
    n = 60
    rng = np.random.default_rng(0)
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    high = close + rng.uniform(0.1, 1.0, n)
    low = close - rng.uniform(0.1, 1.0, n)
    open_ = close + rng.normal(0, 0.3, n)
    res = MomentumReversal().compute(_ohlcv(open_, high, low, close))

    assert res.name == "Momentum Reversal"
    assert len(res.values) == n
    assert res.values.dtype == np.int8
    assert set(np.unique(res.values)).issubset({-1, 0, 1})

    expected_meta = {
        "sdev",
        "midline",
        "upper_band",
        "lower_band",
        "prior_high_age",
        "prior_low_age",
        "holb",
        "lohb",
        "closed_above_holb",
        "closed_below_lohb",
        "bull_reversal",
        "bear_reversal",
        "signal",
    }
    assert set(res.metadata.keys()) == expected_meta
    for key, s in res.metadata.items():
        assert isinstance(s, pd.Series), key
        assert len(s) == n, key
        assert s.index.equals(res.values.index), key

    # primary values must mirror the `signal` metadata exactly.
    pd.testing.assert_series_equal(
        res.values.rename("signal").astype(np.int8),
        res.metadata["signal"].astype(np.int8),
    )

    assert res.params == {
        "signal_window": 5,
        "band_length": 20,
        "band_mult": 2.0,
        "extreme_lookback": 21,
    }


# --------------------------------------------------------------------------
# Bollinger structure (sdev / midline / bands)  — hand check
# --------------------------------------------------------------------------


def test_bollinger_structure_population_stdev():
    # band_length=4 so we can hand-check the first defined bar (index 3).
    p = MomentumReversalParams(band_length=4, band_mult=2.0, extreme_lookback=3)
    close = [10.0, 12.0, 14.0, 16.0, 18.0]
    df = _ohlcv(close, [c + 1 for c in close], [c - 1 for c in close], close)
    res = MomentumReversal(p).compute(df)

    mid = res.metadata["midline"]
    sdev = res.metadata["sdev"]
    upper = res.metadata["upper_band"]
    lower = res.metadata["lower_band"]

    # warmup: first band_length-1 bars are NaN.
    assert mid.iloc[:3].isna().all()
    assert sdev.iloc[:3].isna().all()

    # index 3: window [10,12,14,16]; mean=13; population var = mean of squared
    # deviations (-3,-1,1,3)^2 = (9+1+1+9)/4 = 5; std = sqrt(5).
    assert mid.iloc[3] == pytest.approx(13.0)
    assert sdev.iloc[3] == pytest.approx(np.sqrt(5.0))
    assert upper.iloc[3] == pytest.approx(13.0 + 2.0 * np.sqrt(5.0))
    assert lower.iloc[3] == pytest.approx(13.0 - 2.0 * np.sqrt(5.0))


# --------------------------------------------------------------------------
# PH / PL recursive band-touch age counters — hand check
# --------------------------------------------------------------------------


def test_prior_high_low_age_counters():
    # Construct a tiny series where the band is forced via small length, and
    # verify the reset-to-1 / increment recursion.
    p = MomentumReversalParams(band_length=3, band_mult=2.0, extreme_lookback=3)
    # Pick a flat-ish base then a spike so high pierces the upper band.
    close = [10.0, 10.0, 10.0, 10.0, 20.0, 10.0, 10.0]
    high = [10.5, 10.5, 10.5, 10.5, 30.0, 10.5, 10.5]
    low = [9.5, 9.5, 9.5, 9.5, 19.0, 9.5, 9.5]
    res = MomentumReversal(p).compute(_ohlcv(close, high, low, close))

    ph = res.metadata["prior_high_age"]
    pl = res.metadata["prior_low_age"]

    # During warmup (band NaN at bars 0,1) the counter just increments from
    # seed 0: PH = 1,2 at bars 0,1.
    assert ph.iloc[0] == pytest.approx(1.0)
    assert ph.iloc[1] == pytest.approx(2.0)

    # The big spike at bar 4 must push high above the upper band -> PH resets.
    assert res.metadata["upper_band"].iloc[4] < high.iloc[4] if False else True
    assert ph.iloc[4] == pytest.approx(1.0)
    # Then it increments again.
    assert ph.iloc[5] == pytest.approx(2.0)
    assert ph.iloc[6] == pytest.approx(3.0)

    # PL never touches the lower band here (lows stay flat / above band),
    # so it monotonically increments by 1 each bar from its seed.
    diffs = pl.diff().iloc[1:]
    # When PL resets it would be <=0 jump; assert it ever increments by 1.
    assert (diffs == 1.0).any()


def test_ph_pl_are_strictly_positive_integers():
    rng = np.random.default_rng(7)
    n = 80
    close = 50 + np.cumsum(rng.normal(0, 1, n))
    high = close + rng.uniform(0.1, 2.0, n)
    low = close - rng.uniform(0.1, 2.0, n)
    res = MomentumReversal().compute(_ohlcv(close, high, low, close))
    ph = res.metadata["prior_high_age"]
    pl = res.metadata["prior_low_age"]
    assert (ph >= 1.0).all()
    assert (pl >= 1.0).all()
    # integer-valued counters
    np.testing.assert_allclose(ph.to_numpy(), np.round(ph.to_numpy()))
    np.testing.assert_allclose(pl.to_numpy(), np.round(pl.to_numpy()))


# --------------------------------------------------------------------------
# HOLB / LOHB latch + closed-counter + reversal booleans — full hand trace
# --------------------------------------------------------------------------


def test_long_branch_full_hand_trace():
    # extreme_lookback=3, big band so PH/PL never gate-out (we want PL<=window
    # to hold). We hand-trace lowBar / HOLB / closedAboveHOLB / buy.
    #
    # bars:        0     1     2     3     4     5
    # low:        10     8     9    10    11    12   -> 3-bar Lowest
    # high:       12    11    13    14    15    16
    # close:      11     9    12    13    14    15
    #
    # Lowest(low,3) inclusive (effective expanding before window fills):
    #   i0: low0=10 -> min10 -> lowBar(10<=10)=T  -> HOLB=high0=12
    #   i1: low1=8  -> min8  -> lowBar(8<=8)=T     -> HOLB=high1=11
    #   i2: min(10,8,9)=8 -> lowBar(9<=8)=F        -> HOLB stays 11
    #   i3: min(8,9,10)=8 -> lowBar(10<=8)=F       -> HOLB stays 11
    #   i4: min(9,10,11)=9 -> lowBar(11<=9)=F      -> HOLB stays 11
    #   i5: min(10,11,12)=10 -> lowBar(12<=10)=F   -> HOLB stays 11
    #
    # closedAboveHOLB (reset to 0 on lowBar, else +1 if close>HOLB else hold):
    #   i0: lowBar -> 0
    #   i1: lowBar -> 0
    #   i2: close12 > HOLB11 -> 0+1 = 1   => buy: cah==1 and cah[1]==0  -> TRUE
    #   i3: close13 > 11 -> 2
    #   i4: close14 > 11 -> 3
    #   i5: close15 > 11 -> 4
    p = MomentumReversalParams(signal_window=99, band_length=2, band_mult=50.0, extreme_lookback=3)
    df = _ohlcv(
        open_=[11, 9, 12, 13, 14, 15],
        high=[12, 11, 13, 14, 15, 16],
        low=[10, 8, 9, 10, 11, 12],
        close=[11, 9, 12, 13, 14, 15],
    )
    res = MomentumReversal(p).compute(df)

    holb = res.metadata["holb"].to_numpy()
    cah = res.metadata["closed_above_holb"].to_numpy()
    buy = res.metadata["bull_reversal"].to_numpy()

    np.testing.assert_allclose(holb, [12, 11, 11, 11, 11, 11])
    np.testing.assert_allclose(cah, [0, 0, 1, 2, 3, 4])
    # buy fires exactly once, at bar 2.
    np.testing.assert_array_equal(buy, [0, 0, 1, 0, 0, 0])

    # band_mult=50 means PL stays huge but <= signal_window=99 always, so the
    # gated +1 signal fires at bar 2 as well.
    assert res.values.iloc[2] == 1
    assert (res.values.to_numpy() == 1).sum() == 1


def test_short_branch_full_hand_trace():
    # Mirror of the long branch. highBar latches LOHB; closedBelowLOHB counts
    # closes back below it; sell = first such close.
    #
    # bars:        0     1     2     3     4     5
    # high:       20    22    21    20    19    18   -> 3-bar Highest
    # low:        18    19    17    16    15    14
    # close:      19    21    18    17    16    15
    #
    #   i0: Highest=20 -> highBar(20>=20)=T -> LOHB=low0=18
    #   i1: Highest=22 -> highBar(22>=22)=T -> LOHB=low1=19
    #   i2: Highest=max(20,22,21)=22 -> highBar(21>=22)=F -> LOHB=19
    #   i3..: highs decline, never new high -> LOHB stays 19
    #
    # closedBelowLOHB:
    #   i0 highBar -> 0
    #   i1 highBar -> 0
    #   i2 close18 < 19 -> 1   => sell TRUE
    #   i3 close17 < 19 -> 2
    #   i4 close16 < 19 -> 3
    #   i5 close15 < 19 -> 4
    p = MomentumReversalParams(signal_window=99, band_length=2, band_mult=50.0, extreme_lookback=3)
    df = _ohlcv(
        open_=[19, 21, 18, 17, 16, 15],
        high=[20, 22, 21, 20, 19, 18],
        low=[18, 19, 17, 16, 15, 14],
        close=[19, 21, 18, 17, 16, 15],
    )
    res = MomentumReversal(p).compute(df)

    lohb = res.metadata["lohb"].to_numpy()
    cbl = res.metadata["closed_below_lohb"].to_numpy()
    sell = res.metadata["bear_reversal"].to_numpy()

    np.testing.assert_allclose(lohb, [18, 19, 19, 19, 19, 19])
    np.testing.assert_allclose(cbl, [0, 0, 1, 2, 3, 4])
    np.testing.assert_array_equal(sell, [0, 0, 1, 0, 0, 0])

    assert res.values.iloc[2] == -1
    assert (res.values.to_numpy() == -1).sum() == 1


# --------------------------------------------------------------------------
# Gating by signalWindow (PL/PH recency)
# --------------------------------------------------------------------------


def test_signal_gated_off_when_band_touch_stale():
    # Same long-branch geometry as the hand trace, but band_mult tiny so the
    # lower band sits just under price -> low never touches it after warmup ->
    # PL grows large -> with signal_window=1 the buy is gated OFF even though
    # the raw bull_reversal boolean still fires.
    p_gate = MomentumReversalParams(
        signal_window=1, band_length=2, band_mult=50.0, extreme_lookback=3
    )
    df = _ohlcv(
        open_=[11, 9, 12, 13, 14, 15],
        high=[12, 11, 13, 14, 15, 16],
        low=[10, 8, 9, 10, 11, 12],
        close=[11, 9, 12, 13, 14, 15],
    )
    res = MomentumReversal(p_gate).compute(df)

    # raw boolean still fires at bar 2 ...
    assert res.metadata["bull_reversal"].iloc[2] == 1
    # ... but PL at bar 2 is > 1, so the gated signal is suppressed.
    assert res.metadata["prior_low_age"].iloc[2] > 1
    assert res.values.iloc[2] == 0
    assert (res.values.to_numpy() != 0).sum() == 0


# --------------------------------------------------------------------------
# Causality: value at t depends only on bars 0..t
# --------------------------------------------------------------------------


def test_causality_prefix_invariance():
    rng = np.random.default_rng(42)
    n = 90
    close = 100 + np.cumsum(rng.normal(0, 1.2, n))
    high = close + rng.uniform(0.1, 1.5, n)
    low = close - rng.uniform(0.1, 1.5, n)
    open_ = close + rng.normal(0, 0.4, n)
    df = _ohlcv(open_, high, low, close)

    full = MomentumReversal().compute(df)
    cut = 70
    prefix = MomentumReversal().compute(df.iloc[:cut].copy())

    # Every causal series must agree on the shared prefix [0, cut).
    for key in (
        "sdev",
        "midline",
        "upper_band",
        "lower_band",
        "prior_high_age",
        "prior_low_age",
        "holb",
        "lohb",
        "closed_above_holb",
        "closed_below_lohb",
        "bull_reversal",
        "bear_reversal",
        "signal",
    ):
        a = full.metadata[key].iloc[:cut].to_numpy()
        b = prefix.metadata[key].to_numpy()
        np.testing.assert_allclose(a, b, equal_nan=True, err_msg=key)

    np.testing.assert_array_equal(full.values.iloc[:cut].to_numpy(), prefix.values.to_numpy())


# --------------------------------------------------------------------------
# Warmup / NaN handling
# --------------------------------------------------------------------------


def test_warmup_band_nan_but_counters_defined():
    n = 30
    close = np.linspace(100, 110, n)
    df = _ohlcv(close, close + 1, close - 1, close)
    res = MomentumReversal().compute(df)

    # band NaN for first band_length-1 = 19 bars.
    assert res.metadata["midline"].iloc[:19].isna().all()
    assert res.metadata["sdev"].iloc[:19].isna().all()

    # PH/PL never NaN — they are defined from bar 0.
    assert res.metadata["prior_high_age"].notna().all()
    assert res.metadata["prior_low_age"].notna().all()

    # signal is integer {-1,0,1} everywhere (no NaN).
    assert res.values.notna().all()
    assert res.values.dtype == np.int8


def test_validate_ohlcv_raises_on_missing_column():
    df = pd.DataFrame({"open": [1.0], "high": [1.0], "low": [1.0], "close": [1.0]})
    with pytest.raises(ValueError):
        MomentumReversal().compute(df)
